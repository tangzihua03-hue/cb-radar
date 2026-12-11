#!/usr/bin/env python3
"""
GitHub Actions 云端静态数据生成脚本：
1. 读取仓库根目录 watchlist.md（个人关注规则）
2. 采集集思录/东财全市场可转债、当日 A 股热点关联转债、正股大涨(>5%)归因
3. 运行全市场温度、分层选券、强赎下修杀溢价预警、个人关注池判定
4. 输出静态 JSON 到 frontend/public/data/（latest.json + history.json + snapshots/YYYY-MM-DD.json）
5. 按配置推送每日摘要到微信(PushPlus/Server酱)/飞书/企微/钉钉/SMTP 邮件
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.services.analyzer import (
    analyze_clauses_and_calendar,
    compute_market_temperature,
    evaluate_watchlist,
    screen_stratified_bonds,
)
from app.services.md_importer import parse_markdown_watchlist

BJ_TZ = timezone(timedelta(hours=8))


def _load_watchlist(md_path: Path) -> List[Dict[str, Any]]:
    if not md_path.exists():
        return []
    text = md_path.read_text(encoding="utf-8")
    parsed = parse_markdown_watchlist(text)
    for idx, item in enumerate(parsed, start=1):
        item["id"] = idx
        item["enabled"] = 1
    return parsed


def _slim_bond(b: Dict[str, Any]) -> Dict[str, Any]:
    """去除庞大的 raw_json 字段，控制静态 JSON 体积，保证手机端秒开。"""
    return {k: v for k, v in b.items() if k != "raw_json"}


def _env_settings() -> Dict[str, Any]:
    return {
        "jisilu_cookie": os.environ.get("JISILU_COOKIE", ""),
        "rally_threshold_pct": float(os.environ.get("RALLY_THRESHOLD_PCT", "5.0") or "5.0"),
        "notify_feishu_webhook": os.environ.get("NOTIFY_FEISHU_WEBHOOK", ""),
        "notify_wecom_webhook": os.environ.get("NOTIFY_WECOM_WEBHOOK", ""),
        "notify_dingtalk_webhook": os.environ.get("NOTIFY_DINGTALK_WEBHOOK", ""),
        "notify_pushplus_token": os.environ.get("NOTIFY_PUSHPLUS_TOKEN", ""),
        "notify_serverchan_key": os.environ.get("NOTIFY_SERVERCHAN_KEY", ""),
        "notify_custom_webhook": os.environ.get("NOTIFY_CUSTOM_WEBHOOK", ""),
        "notify_smtp_host": os.environ.get("NOTIFY_SMTP_HOST", ""),
        "notify_smtp_port": int(os.environ.get("NOTIFY_SMTP_PORT", "465") or "465"),
        "notify_smtp_user": os.environ.get("NOTIFY_SMTP_USER", ""),
        "notify_smtp_pass": os.environ.get("NOTIFY_SMTP_PASS", ""),
        "notify_smtp_to": os.environ.get("NOTIFY_SMTP_TO", ""),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 CB Radar 云端静态数据")
    parser.add_argument("--watchlist", default=str(ROOT_DIR / "watchlist.md"), help="个人关注规则 Markdown 路径")
    parser.add_argument("--out-dir", default=str(ROOT_DIR / "frontend" / "public" / "data"), help="静态 JSON 输出目录")
    parser.add_argument("--notify", action="store_true", help="采集完成后发送多渠道推送")
    parser.add_argument("--recalc-only", action="store_true", help="仅基于现有 latest.json 重新计算个人关注池（用于修改 watchlist.md 后快速更新）")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    snaps_dir = out_dir / "snapshots"
    snaps_dir.mkdir(parents=True, exist_ok=True)
    latest_path = out_dir / "latest.json"
    history_path = out_dir / "history.json"

    settings = _env_settings()
    watchlist_rows = _load_watchlist(Path(args.watchlist))
    print(f"[CB Radar] 已加载个人关注规则：{len(watchlist_rows)} 条")

    if args.recalc_only and latest_path.exists():
        print("[CB Radar] 仅重算模式：复用最新快照行情并更新关注池判定...")
        payload = json.loads(latest_path.read_text(encoding="utf-8"))
        bonds = payload.get("all_bonds") or []
        payload["watchlist"] = evaluate_watchlist(watchlist_rows, bonds)
        payload["watchlist_updated_at"] = datetime.now(BJ_TZ).strftime("%Y-%m-%d %H:%M:%S")
        latest_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        trade_date = (payload.get("snapshot") or {}).get("trade_date")
        if trade_date:
            (snaps_dir / f"{trade_date}.json").write_text(
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
            )
        print("[CB Radar] 关注池重算完成。")
        return

    # 1. 全量采集（延迟导入网络采集器，保证 --recalc-only 模式零网络依赖极速运行）
    from app.collectors.jisilu import collect_bonds
    from app.collectors.market_hot import collect_hot_themes_and_match
    from app.collectors.rally_news import collect_rally_news
    from app.services.notifier import build_daily_digest_markdown, send_notifications

    print("[CB Radar] 开始采集全市场可转债行情...")
    bond_res = collect_bonds(jisilu_cookie=settings["jisilu_cookie"])
    bonds = [_slim_bond(b) for b in bond_res["bonds"]]
    trade_date = bond_res["trade_date"]
    source = bond_res["source"]
    is_complete = 1 if bond_res["is_complete"] else 0
    print(f"[CB Radar] 获取转债 {len(bonds)} 只，交易日 {trade_date}，来源：{source}")

    # 2. A 股热点与关联转债映射
    print("[CB Radar] 开始采集当日 A 股领涨热点并匹配关联可转债...")
    hot_themes = collect_hot_themes_and_match(bonds, top_n=12, trade_date=trade_date)
    print(f"[CB Radar] 匹配 A 股热点 {len(hot_themes)} 个")

    # 3. 正股大涨归因
    print("[CB Radar] 开始采集正股大涨归因与原文链接...")
    rally_news = collect_rally_news(bonds, trade_date=trade_date, threshold_pct=settings["rally_threshold_pct"])
    print(f"[CB Radar] 采集正股大涨归因 {len(rally_news)} 条")

    # 4. 核心分析
    temp = compute_market_temperature(bonds)
    watch_eval = evaluate_watchlist(watchlist_rows, bonds)
    groups = screen_stratified_bonds(bonds)
    clauses = analyze_clauses_and_calendar(bonds)

    captured_at = datetime.now(BJ_TZ).strftime("%Y-%m-%d %H:%M:%S")
    snap_id = int(trade_date.replace("-", ""))

    snapshot_meta = {
        "id": snap_id,
        "trade_date": trade_date,
        "captured_at": captured_at,
        "source": source,
        "is_complete": is_complete,
        "total_bonds": len(bonds),
    }

    # 按双低排序全市场列表
    all_bonds_sorted = sorted(
        bonds, key=lambda x: x.get("double_low") if x.get("double_low") is not None else 9999
    )

    payload = {
        "has_data": True,
        "mode": "static",
        "snapshot": snapshot_meta,
        "temperature": temp,
        "watchlist": watch_eval,
        "groups": groups,
        "clauses": clauses,
        "hot_themes": hot_themes,
        "rally_news": rally_news,
        "all_bonds": all_bonds_sorted,
    }

    # 5. 写入 latest.json 和按交易日归档快照
    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    latest_path.write_text(serialized, encoding="utf-8")
    (snaps_dir / f"{trade_date}.json").write_text(serialized, encoding="utf-8")

    # 6. 维护最近 30 天历史索引
    history: List[Dict[str, Any]] = []
    if history_path.exists():
        try:
            history = json.loads(history_path.read_text(encoding="utf-8")).get("snapshots") or []
        except Exception:
            history = []

    history = [h for h in history if h.get("trade_date") != trade_date]
    history.insert(0, {**snapshot_meta, "file": f"snapshots/{trade_date}.json", "summary": temp})
    history = history[:30]

    # 清理超过 30 天的旧快照文件
    keep_files = {f"{h['trade_date']}.json" for h in history}
    for f in snaps_dir.glob("*.json"):
        if f.name not in keep_files:
            f.unlink(missing_ok=True)

    history_path.write_text(
        json.dumps({"snapshots": history, "updated_at": captured_at}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[CB Radar] 静态数据已写入 {out_dir}（共保留 {len(history)} 天历史快照）")

    # 7. 可选推送每日摘要
    if args.notify:
        md_body = build_daily_digest_markdown(trade_date, temp, watch_eval, clauses, hot_themes, rally_news)
        notify_res = send_notifications(settings, f"可转债每日情报 {trade_date}", md_body, channel="all")
        print(f"[CB Radar] 推送结果：{notify_res}")


if __name__ == "__main__":
    main()
