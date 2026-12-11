import json
import re
from typing import Any, Dict, List, Optional

import httpx

HEADERS_EM = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Referer": "https://quote.eastmoney.com/",
}

HEADERS_SINA = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Referer": "https://vip.stock.finance.sina.com.cn/",
}

HEADERS_JYGS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Origin": "https://www.jiuyangongshe.com",
    "Referer": "https://www.jiuyangongshe.com/action",
    "platform": "3",
    "Content-Type": "application/json",
}

NOISE_THEME_KEYWORDS = (
    "昨日",
    "连板",
    "涨停",
    "跌停",
    "ST",
    "融资融券",
    "深股通",
    "沪股通",
    "富时",
    "标普",
    "MSCI",
    "百元股",
    "破净",
    "微盘股",
    "次新股",
    "注册制",
    "基金重仓",
    "社保重仓",
    "QFII",
    "预盈",
    "预亏",
    "转债标的",
    "高股息精选",
    "上证",
    "深证",
    "创业板综",
    "科创板",
    "北证",
    "板块",
    "指数",
    "沪深300",
    "中证",
    "AB股",
    "AH股",
    "新股",
    "低价股",
    "高价股",
)


def _is_noise_theme(name: str) -> bool:
    for kw in NOISE_THEME_KEYWORDS:
        if kw in name:
            return True
    return False


def _to_float(v: Any) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _score_matched_bond(b: Dict[str, Any]) -> float:
    score = 50.0
    prem = b.get("premium_rt")
    if prem is not None:
        if prem < 0:
            score += 24
        elif prem <= 15:
            score += 20
        elif prem <= 30:
            score += 12
        elif prem <= 50:
            score += 2
        else:
            score -= 15

    turnover = b.get("turnover_rt") or 0.0
    if turnover >= 10:
        score += 15
    elif turnover >= 3:
        score += 9
    elif turnover < 0.5:
        score -= 12

    s_chg = b.get("sincrease_rt") or 0.0
    b_chg = b.get("increase_rt") or 0.0
    score += min(max(s_chg * 1.5, -10), 18)
    score += min(max(b_chg * 1.2, -8), 15)

    if b.get("redeem_icon") in ("R", "O") or "已公告强赎" in (b.get("redeem_status") or ""):
        if prem is not None and prem > 10:
            score -= 25

    return round(score, 1)


def _build_matched_entry(b: Dict[str, Any], theme_name: str) -> Dict[str, Any]:
    existing_c = b.get("concepts") or ""
    if theme_name and theme_name not in existing_c.split(","):
        b["concepts"] = f"{existing_c},{theme_name}".strip(",")
    return {
        "bond_id": b["bond_id"],
        "bond_nm": b["bond_nm"],
        "stock_id": b.get("stock_id"),
        "stock_nm": b.get("stock_nm"),
        "price": b.get("price"),
        "increase_rt": b.get("increase_rt"),
        "sincrease_rt": b.get("sincrease_rt"),
        "premium_rt": b.get("premium_rt"),
        "double_low": b.get("double_low"),
        "turnover_rt": b.get("turnover_rt"),
        "curr_iss_amt": b.get("curr_iss_amt"),
        "redeem_status": b.get("redeem_status") or "",
        "fit_score": _score_matched_bond(b),
    }


def _fetch_jygs_hot_themes(
    client: httpx.Client,
    stock_to_bonds: Dict[str, List[Dict[str, Any]]],
    trade_date: str,
    top_n: int = 8,
) -> List[Dict[str, Any]]:
    """源1：韭研公社当日异动主线（最贴近A股真实热点主线，直接映射成分股对应可转债）。"""
    themes: List[Dict[str, Any]] = []
    if not trade_date:
        return themes
    try:
        resp = client.post(
            "https://app.jiuyangongshe.com/jystock-app/api/v1/action/field",
            headers=HEADERS_JYGS,
            json={"date": trade_date, "pc": 1},
        )
        if resp.status_code != 200:
            return themes
        groups = resp.json().get("data") or []
        for g in groups:
            name = str(g.get("name") or "").strip()
            if not name or _is_noise_theme(name) or name in ("其他", "公告", "ST"):
                continue
            stock_list = g.get("list") or []
            if not stock_list:
                continue
            reason = str(g.get("reason") or "").strip()
            matched_bonds: List[Dict[str, Any]] = []
            seen = set()
            lead_nm = ""
            lead_pct = 0.0
            pct_sum = 0.0
            pct_cnt = 0

            for item in stock_list:
                raw_code = str(item.get("code") or "")
                sc = "".join(ch for ch in raw_code if ch.isdigit())[-6:]
                snm = str(item.get("name") or "").strip()
                art = item.get("article") or {}
                ainfo = art.get("action_info") or {}
                chg = _to_float(ainfo.get("change_percent") or item.get("change_percent"))
                if chg > lead_pct or not lead_nm:
                    lead_nm = snm
                    lead_pct = chg
                if chg:
                    pct_sum += chg
                    pct_cnt += 1
                if sc in stock_to_bonds:
                    for b in stock_to_bonds[sc]:
                        if b["bond_id"] not in seen:
                            seen.add(b["bond_id"])
                            matched_bonds.append(_build_matched_entry(b, name))

            matched_bonds.sort(key=lambda x: x["fit_score"], reverse=True)
            avg_chg = round(pct_sum / pct_cnt, 2) if pct_cnt else 0.0
            themes.append(
                {
                    "theme_code": f"jygs_{len(themes)+1}",
                    "theme_name": f"{name}（韭研异动主线）",
                    "raw_name": name,
                    "change_pct": avg_chg,
                    "turnover_yi": 0.0,
                    "up_count": len(stock_list),
                    "down_count": 0,
                    "lead_stock_nm": lead_nm,
                    "lead_stock_pct": lead_pct,
                    "summary": (reason[:140] + "；" if reason else "")
                    + f"异动家数 {len(stock_list)} 家，匹配到 {len(matched_bonds)} 只关联可转债（入池前须核查真实主营占比）。",
                    "matched_bonds": matched_bonds[:15],
                    "source_url": "https://www.jiuyangongshe.com/action",
                }
            )
            if len(themes) >= top_n:
                break
    except Exception:
        pass
    return themes


def _fetch_sina_hot_themes(
    client: httpx.Client,
    stock_to_bonds: Dict[str, List[Dict[str, Any]]],
    top_n: int = 12,
) -> List[Dict[str, Any]]:
    """
    源2：新浪财经概念板块 + 新浪行业板块涨幅榜（对 GitHub 境外机房非常稳定）。
    1) 拉取概念板块（param=concept）和新浪行业（param=industry）
    2) 按涨幅排序取前 N，拉取每个板块成分股并映射可转债
    """
    raw_boards: List[Dict[str, Any]] = []
    endpoints = [
        ("concept", "https://money.finance.sina.com.cn/q/view/newFLJK.php?param=concept", "新浪概念"),
        ("industry", "https://vip.stock.finance.sina.com.cn/q/view/newSinaHy.php", "新浪行业"),
    ]
    for kind, url, label in endpoints:
        try:
            resp = client.get(url, headers=HEADERS_SINA)
            if resp.status_code != 200:
                continue
            text = resp.content.decode("gbk", errors="ignore")
            m = re.search(r"=\s*(\{.*\})", text, re.S)
            if not m:
                continue
            obj = json.loads(m.group(1))
            for tag, val_str in obj.items():
                parts = str(val_str).split(",")
                # 格式：tag,名称,家数,均价,涨跌额,涨跌幅%,总成交量,总成交额,领涨股代码,领涨股涨幅,领涨股现价,领涨股涨跌额,领涨股名称
                if len(parts) < 13:
                    continue
                name = parts[1].strip()
                if not name or _is_noise_theme(name):
                    continue
                chg = _to_float(parts[5])
                turnover_yi = round(_to_float(parts[7]) / 1e8, 2)
                cnt = int(_to_float(parts[2]))
                lead_pct = _to_float(parts[9])
                lead_nm = parts[12].strip()
                raw_boards.append(
                    {
                        "kind": kind,
                        "label": label,
                        "node": tag,
                        "name": name,
                        "change_pct": chg,
                        "turnover_yi": turnover_yi,
                        "count": cnt,
                        "lead_nm": lead_nm,
                        "lead_pct": lead_pct,
                    }
                )
        except Exception:
            continue

    raw_boards.sort(key=lambda x: x["change_pct"], reverse=True)
    # 概念优先 + 去重
    picked: List[Dict[str, Any]] = []
    seen_names = set()
    for b in raw_boards:
        if b["name"] in seen_names:
            continue
        seen_names.add(b["name"])
        picked.append(b)
        if len(picked) >= top_n:
            break

    themes: List[Dict[str, Any]] = []
    for bd in picked:
        matched_bonds: List[Dict[str, Any]] = []
        seen_bids = set()
        up_cnt = 0
        down_cnt = 0
        try:
            c_resp = client.get(
                "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData",
                headers=HEADERS_SINA,
                params={
                    "page": "1",
                    "num": "100",
                    "sort": "changepercent",
                    "asc": "0",
                    "node": bd["node"],
                },
            )
            if c_resp.status_code == 200:
                members = c_resp.json()
                if isinstance(members, list):
                    for m in members:
                        sc = str(m.get("code") or "").strip()
                        cp = _to_float(m.get("changepercent"))
                        if cp > 0:
                            up_cnt += 1
                        elif cp < 0:
                            down_cnt += 1
                        if sc in stock_to_bonds:
                            for bond in stock_to_bonds[sc]:
                                if bond["bond_id"] not in seen_bids:
                                    seen_bids.add(bond["bond_id"])
                                    matched_bonds.append(_build_matched_entry(bond, bd["name"]))
        except Exception:
            pass

        matched_bonds.sort(key=lambda x: x["fit_score"], reverse=True)
        themes.append(
            {
                "theme_code": bd["node"],
                "theme_name": f"{bd['name']}",
                "raw_name": bd["name"],
                "change_pct": bd["change_pct"],
                "turnover_yi": bd["turnover_yi"],
                "up_count": up_cnt or bd["count"],
                "down_count": down_cnt,
                "lead_stock_nm": bd["lead_nm"],
                "lead_stock_pct": bd["lead_pct"],
                "summary": (
                    f"[{bd['label']}] 板块涨 {bd['change_pct']:+.2f}%，成交 {bd['turnover_yi']:.1f} 亿，"
                    f"领涨股 {bd['lead_nm']}({bd['lead_pct']:+.2f}%)；匹配到 {len(matched_bonds)} 只关联可转债（入池前须核查真实主营与收入占比）。"
                ),
                "matched_bonds": matched_bonds[:15],
                "source_url": f"https://vip.stock.finance.sina.com.cn/mkt/#{bd['node']}",
            }
        )
    return themes


def _fetch_em_hot_themes(
    client: httpx.Client,
    stock_to_bonds: Dict[str, List[Dict[str, Any]]],
    top_n: int = 12,
) -> List[Dict[str, Any]]:
    """源3：东方财富概念板块涨幅榜（多节点容灾）。"""
    hosts = ["https://push2.eastmoney.com", "https://82.push2.eastmoney.com"]
    themes_raw: List[Dict[str, Any]] = []
    active_host: Optional[str] = None

    for host in hosts:
        try:
            resp = client.get(
                f"{host}/api/qt/clist/get",
                headers=HEADERS_EM,
                params={
                    "pn": "1",
                    "pz": "60",
                    "po": "1",
                    "np": "1",
                    "fltt": "2",
                    "invt": "2",
                    "fid": "f3",
                    "fs": "m:90+t:3+f:!50",
                    "fields": "f2,f3,f6,f12,f14,f104,f105,f128,f136",
                },
            )
            if resp.status_code == 200:
                diff = (resp.json().get("data") or {}).get("diff") or []
                for item in diff:
                    name = str(item.get("f14") or "").strip()
                    if not name or _is_noise_theme(name):
                        continue
                    themes_raw.append(item)
                    if len(themes_raw) >= top_n:
                        break
                if themes_raw:
                    active_host = host
                    break
        except Exception:
            continue

    if not themes_raw or not active_host:
        return []

    results: List[Dict[str, Any]] = []
    for th in themes_raw:
        code = str(th.get("f12") or "").strip()
        name = str(th.get("f14") or "").strip()
        chg = _to_float(th.get("f3"))
        turnover_yi = round(_to_float(th.get("f6")) / 1e8, 2)
        up_cnt = int(th.get("f104") or 0)
        down_cnt = int(th.get("f105") or 0)
        lead_nm = str(th.get("f128") or "").strip()
        lead_pct = _to_float(th.get("f136"))

        matched_bonds: List[Dict[str, Any]] = []
        try:
            c_resp = client.get(
                f"{active_host}/api/qt/clist/get",
                headers=HEADERS_EM,
                params={
                    "pn": "1",
                    "pz": "200",
                    "po": "1",
                    "np": "1",
                    "fltt": "2",
                    "invt": "2",
                    "fid": "f3",
                    "fs": f"b:{code}+f:!50",
                    "fields": "f12,f14,f3",
                },
            )
            if c_resp.status_code == 200:
                members = (c_resp.json().get("data") or {}).get("diff") or []
                seen_bids = set()
                for m in members:
                    sc = str(m.get("f12") or "").strip()
                    if sc in stock_to_bonds:
                        for b in stock_to_bonds[sc]:
                            if b["bond_id"] not in seen_bids:
                                seen_bids.add(b["bond_id"])
                                matched_bonds.append(_build_matched_entry(b, name))
        except Exception:
            pass

        matched_bonds.sort(key=lambda x: x["fit_score"], reverse=True)
        results.append(
            {
                "theme_code": code,
                "theme_name": name,
                "raw_name": name,
                "change_pct": chg,
                "turnover_yi": turnover_yi,
                "up_count": up_cnt,
                "down_count": down_cnt,
                "lead_stock_nm": lead_nm,
                "lead_stock_pct": lead_pct,
                "summary": (
                    f"[东财概念] 板块涨 {chg:+.2f}%，成交 {turnover_yi:.1f} 亿，涨跌家数 {up_cnt}/{down_cnt}，"
                    f"领涨股 {lead_nm}({lead_pct:+.2f}%)；匹配到 {len(matched_bonds)} 只关联可转债（入池前须核查真实主营与收入占比）。"
                ),
                "matched_bonds": matched_bonds[:15],
                "source_url": f"https://quote.eastmoney.com/bk/90.{code}.html",
            }
        )
    return results


def collect_hot_themes_and_match(
    bonds: List[Dict[str, Any]],
    top_n: int = 12,
    timeout: float = 15.0,
    trade_date: str = "",
) -> List[Dict[str, Any]]:
    """
    多源 A 股热点采集 + 自动映射关联可转债：
    优先级与合并策略：
    1. 韭研公社当日异动主线（最贴近游资/题材主线）
    2. 东方财富概念板块涨幅榜（多节点尝试）
    3. 新浪财经概念 + 行业板块涨幅榜（GitHub 海外机房高可用主力）
    去重后按「有匹配转债优先 + 涨幅降序」输出前 top_n 个热点。
    """
    stock_to_bonds: Dict[str, List[Dict[str, Any]]] = {}
    for b in bonds:
        sid = b.get("stock_id")
        if sid:
            stock_to_bonds.setdefault(sid, []).append(b)

    combined: List[Dict[str, Any]] = []
    seen_raw = set()

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        # 1. 韭研公社当日异动主线
        for th in _fetch_jygs_hot_themes(client, stock_to_bonds, trade_date=trade_date, top_n=6):
            rn = th.get("raw_name") or th["theme_name"]
            if rn not in seen_raw:
                seen_raw.add(rn)
                combined.append(th)

        # 2. 东财概念板块（若海外连通则纳入）
        for th in _fetch_em_hot_themes(client, stock_to_bonds, top_n=top_n):
            rn = th.get("raw_name") or th["theme_name"]
            if rn not in seen_raw:
                seen_raw.add(rn)
                combined.append(th)

        # 3. 新浪财经概念 + 行业板块（稳定补齐到 top_n+）
        if len(combined) < top_n:
            for th in _fetch_sina_hot_themes(client, stock_to_bonds, top_n=top_n + 4):
                rn = th.get("raw_name") or th["theme_name"]
                if rn not in seen_raw:
                    seen_raw.add(rn)
                    combined.append(th)

    # 优先展示匹配到了关联可转债的热点，再按涨幅降序
    combined.sort(key=lambda x: (1 if len(x.get("matched_bonds") or []) > 0 else 0, x.get("change_pct") or 0), reverse=True)
    final_list = combined[:top_n]
    for idx, item in enumerate(final_list, start=1):
        item["rank_no"] = idx
        item.pop("raw_name", None)
    return final_list
