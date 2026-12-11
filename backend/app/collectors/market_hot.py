from typing import Any, Dict, List

import httpx

HEADERS_EM = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Referer": "https://quote.eastmoney.com/",
}

# 过滤非产业逻辑的交易类噪音概念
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
    """
    为热点映射到的可转债计算「波段弹性适配分」：
    偏好低溢价/有成交活跃度/正股当日活跃/非高危强赎标的，剔除死水债。
    """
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

    # 强赎公告或高危杀溢价降权
    if b.get("redeem_icon") in ("R", "O") or "已公告强赎" in (b.get("redeem_status") or ""):
        if prem is not None and prem > 10:
            score -= 25

    return round(score, 1)


def collect_hot_themes_and_match(bonds: List[Dict[str, Any]], top_n: int = 12, timeout: float = 15.0) -> List[Dict[str, Any]]:
    """
    每日 A 股热点采集 + 自动映射关联可转债：
    1. 拉取东财当日概念板块涨幅榜（按涨幅降序）
    2. 过滤交易类噪音板块，取 Top N 产业/题材热点
    3. 拉取每个热点板块成分股，与全市场可转债 stock_id 精确匹配
    4. 按波段弹性排序输出关联可转债，并附带真实板块链接
    """
    stock_to_bonds: Dict[str, List[Dict[str, Any]]] = {}
    for b in bonds:
        sid = b.get("stock_id")
        if sid:
            stock_to_bonds.setdefault(sid, []).append(b)

    themes_raw: List[Dict[str, Any]] = []
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        try:
            resp = client.get(
                "https://push2.eastmoney.com/api/qt/clist/get",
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
        except Exception:
            return []

        results: List[Dict[str, Any]] = []
        for idx, th in enumerate(themes_raw, start=1):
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
                    "https://push2.eastmoney.com/api/qt/clist/get",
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
                    seen_bond_ids = set()
                    for m in members:
                        sc = str(m.get("f12") or "").strip()
                        if sc in stock_to_bonds:
                            for b in stock_to_bonds[sc]:
                                bid = b["bond_id"]
                                if bid in seen_bond_ids:
                                    continue
                                seen_bond_ids.add(bid)
                                # 把命中的热点写回债券 concepts 字段（便于单券详情展示）
                                existing_c = b.get("concepts") or ""
                                if name not in existing_c.split(","):
                                    b["concepts"] = f"{existing_c},{name}".strip(",")
                                matched_bonds.append(
                                    {
                                        "bond_id": bid,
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
                                )
            except Exception:
                pass

            matched_bonds.sort(key=lambda x: x["fit_score"], reverse=True)
            summary = (
                f"板块涨 {chg:+.2f}%，成交 {turnover_yi:.1f} 亿，涨跌家数 {up_cnt}/{down_cnt}，"
                f"领涨股 {lead_nm}({lead_pct:+.2f}%)；匹配到 {len(matched_bonds)} 只关联可转债（提示：概念映射仅作初筛，入池前须核查真实主营与收入占比）。"
            )
            results.append(
                {
                    "rank_no": idx,
                    "theme_code": code,
                    "theme_name": name,
                    "change_pct": chg,
                    "turnover_yi": turnover_yi,
                    "up_count": up_cnt,
                    "down_count": down_cnt,
                    "lead_stock_nm": lead_nm,
                    "lead_stock_pct": lead_pct,
                    "summary": summary,
                    "matched_bonds": matched_bonds[:15],
                    "source_url": f"https://quote.eastmoney.com/bk/90.{code}.html",
                }
            )

    return results
