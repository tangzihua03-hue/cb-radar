import json
import threading
from datetime import datetime
from typing import Any, Dict

from app.collectors.jisilu import collect_bonds
from app.collectors.market_hot import collect_hot_themes_and_match
from app.collectors.rally_news import collect_rally_news
from app.database import db_session, get_all_settings
from app.services.analyzer import (
    analyze_clauses_and_calendar,
    compute_market_temperature,
    evaluate_watchlist,
)
from app.services.notifier import build_daily_digest_markdown, send_notifications

_pipeline_lock = threading.Lock()


def is_pipeline_running() -> bool:
    return _pipeline_lock.locked()


def run_daily_collection(trigger_type: str = "manual", send_notify: bool = True) -> Dict[str, Any]:
    if not _pipeline_lock.acquire(blocking=False):
        return {"ok": False, "message": "采集任务正在运行中，请稍候。"}

    started_at = datetime.now().isoformat(timespec="seconds")
    with db_session() as conn:
        cur = conn.execute(
            "INSERT INTO task_logs(started_at, trigger_type, status, message) VALUES (?, ?, 'running', '开始采集可转债、A股热点与异动归因')",
            (started_at, trigger_type),
        )
        log_id = cur.lastrowid

    try:
        settings = get_all_settings()
        cookie = str(settings.get("jisilu_cookie") or "")
        rally_threshold = float(settings.get("rally_threshold_pct") or 5.0)

        # 1. 采集全市场可转债
        bond_res = collect_bonds(jisilu_cookie=cookie)
        bonds = bond_res["bonds"]
        trade_date = bond_res["trade_date"]
        source = bond_res["source"]
        is_complete = 1 if bond_res["is_complete"] else 0

        # 2. 采集当日 A 股热点并自动匹配关联可转债（同时回写 concepts 字段）
        hot_themes = collect_hot_themes_and_match(bonds, top_n=12, trade_date=trade_date)

        # 3. 采集正股大涨(>5%)归因与原文链接
        rally_news = collect_rally_news(bonds, trade_date=trade_date, threshold_pct=rally_threshold)

        # 4. 计算市场温度
        temp = compute_market_temperature(bonds)

        # 5. 写入 SQLite 快照
        captured_at = datetime.now().isoformat(timespec="seconds")
        with db_session() as conn:
            cur = conn.execute(
                """
                INSERT INTO snapshots(trade_date, captured_at, source, is_complete, total_bonds, summary_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (trade_date, captured_at, source, is_complete, len(bonds), json.dumps(temp, ensure_ascii=False)),
            )
            snapshot_id = cur.lastrowid

            conn.executemany(
                """
                INSERT INTO bonds(
                    snapshot_id, bond_id, bond_nm, stock_id, stock_nm,
                    price, increase_rt, sprice, sincrease_rt,
                    convert_price, convert_value, premium_rt, bond_value, bond_premium_rt,
                    double_low, curr_iss_amt, volume, turnover_rt, year_left, ytm_rt,
                    rating_cd, force_redeem_price, put_convert_price,
                    redeem_icon, redeem_dt, redeem_flag, redeem_status, adjust_status,
                    maturity_dt, last_trade_dt, last_convert_dt,
                    industry, concepts, stock_float_mv, raw_json
                ) VALUES (
                    :snapshot_id, :bond_id, :bond_nm, :stock_id, :stock_nm,
                    :price, :increase_rt, :sprice, :sincrease_rt,
                    :convert_price, :convert_value, :premium_rt, :bond_value, :bond_premium_rt,
                    :double_low, :curr_iss_amt, :volume, :turnover_rt, :year_left, :ytm_rt,
                    :rating_cd, :force_redeem_price, :put_convert_price,
                    :redeem_icon, :redeem_dt, :redeem_flag, :redeem_status, :adjust_status,
                    :maturity_dt, :last_trade_dt, :last_convert_dt,
                    :industry, :concepts, :stock_float_mv, :raw_json
                )
                """,
                [{**b, "snapshot_id": snapshot_id} for b in bonds],
            )

            conn.executemany(
                """
                INSERT INTO hot_themes(
                    snapshot_id, rank_no, theme_code, theme_name, change_pct,
                    turnover_yi, up_count, down_count, lead_stock_nm, lead_stock_pct,
                    summary, matched_bonds_json, source_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        snapshot_id,
                        th["rank_no"],
                        th["theme_code"],
                        th["theme_name"],
                        th["change_pct"],
                        th["turnover_yi"],
                        th["up_count"],
                        th["down_count"],
                        th["lead_stock_nm"],
                        th["lead_stock_pct"],
                        th["summary"],
                        json.dumps(th["matched_bonds"], ensure_ascii=False),
                        th["source_url"],
                    )
                    for th in hot_themes
                ],
            )

            conn.executemany(
                """
                INSERT INTO rally_news(
                    snapshot_id, bond_id, bond_nm, stock_id, stock_nm,
                    stock_pct, bond_pct, price, premium_rt,
                    source_category, source_name, title, summary, url, published_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        snapshot_id,
                        r["bond_id"],
                        r["bond_nm"],
                        r["stock_id"],
                        r["stock_nm"],
                        r["stock_pct"],
                        r["bond_pct"],
                        r["price"],
                        r["premium_rt"],
                        r["source_category"],
                        r["source_name"],
                        r["title"],
                        r["summary"],
                        r["url"],
                        r["published_at"],
                    )
                    for r in rally_news
                ],
            )

            wl_rows = [dict(r) for r in conn.execute("SELECT * FROM watchlist ORDER BY id ASC").fetchall()]

        # 6. 自动推送每日摘要（如果开启）
        notify_result = None
        if send_notify and settings.get("notify_on_daily_run", True):
            watch_eval = evaluate_watchlist(wl_rows, bonds)
            clauses = analyze_clauses_and_calendar(bonds)
            md_body = build_daily_digest_markdown(trade_date, temp, watch_eval, clauses, hot_themes, rally_news)
            notify_result = send_notifications(settings, f"可转债每日情报 {trade_date}", md_body, channel="all")

        finished_at = datetime.now().isoformat(timespec="seconds")
        msg = f"采集完成：{len(bonds)} 只转债、{len(hot_themes)} 个A股热点、{len(rally_news)} 条大涨归因（{source}）"
        with db_session() as conn:
            conn.execute(
                "UPDATE task_logs SET finished_at=?, status='success', message=?, snapshot_id=? WHERE id=?",
                (finished_at, msg, snapshot_id, log_id),
            )

        return {
            "ok": True,
            "snapshot_id": snapshot_id,
            "trade_date": trade_date,
            "total_bonds": len(bonds),
            "hot_themes_count": len(hot_themes),
            "rally_news_count": len(rally_news),
            "source": source,
            "notify": notify_result,
        }
    except Exception as e:
        finished_at = datetime.now().isoformat(timespec="seconds")
        with db_session() as conn:
            conn.execute(
                "UPDATE task_logs SET finished_at=?, status='failed', message=? WHERE id=?",
                (finished_at, f"采集失败：{e}", log_id),
            )
        return {"ok": False, "message": str(e)}
    finally:
        _pipeline_lock.release()
