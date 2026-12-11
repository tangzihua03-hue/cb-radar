from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx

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

HEADERS_EM = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Referer": "https://data.eastmoney.com/",
}


def _fetch_jygs_action_map(trade_date: str, timeout: float = 10.0) -> Dict[str, Dict[str, Any]]:
    """
    优先抓取韭研公社当日异动解析（/action/field）。
    返回 {stock_code(6位): {title, summary, url, published_at, source_name, source_category}}
    """
    result: Dict[str, Dict[str, Any]] = {}
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.post(
                "https://app.jiuyangongshe.com/jystock-app/api/v1/action/field",
                headers=HEADERS_JYGS,
                json={"date": trade_date, "pc": 1},
            )
            if resp.status_code != 200:
                return result
            data = resp.json().get("data") or []
            for group in data:
                theme_name = str(group.get("name") or "").strip()
                reason_group = str(group.get("reason") or "").strip()
                for item in group.get("list") or []:
                    raw_code = str(item.get("code") or "")
                    code = "".join(ch for ch in raw_code if ch.isdigit())[-6:]
                    if not code:
                        continue
                    article = item.get("article") or {}
                    action_info = article.get("action_info") or {}
                    expound = str(action_info.get("expound") or article.get("title") or reason_group or "").strip()
                    article_id = article.get("article_id") or ""
                    url = (
                        f"https://www.jiuyangongshe.com/a/{article_id}"
                        if article_id
                        else f"https://www.jiuyangongshe.com/action"
                    )
                    result[code] = {
                        "source_category": "1_intraday",
                        "source_name": "韭研公社·当日异动解析",
                        "title": f"[{theme_name}] {article.get('title') or item.get('name') or '当日异动'}",
                        "summary": expound[:260] if expound else f"所属异动板块：{theme_name}",
                        "url": url,
                        "published_at": trade_date,
                    }
    except Exception:
        pass
    return result


def _fetch_em_stock_notice(client: httpx.Client, stock_id: str, trade_date: str) -> Optional[Dict[str, Any]]:
    """抓取东方财富个股最新正式公告（附真实公告原文链接）。"""
    try:
        resp = client.get(
            "https://np-anotice-stock.eastmoney.com/api/security/ann",
            headers=HEADERS_EM,
            params={
                "sr": "-1",
                "page_size": "5",
                "page_index": "1",
                "ann_type": "A",
                "client_source": "web",
                "stock_list": stock_id,
                "f_node": "0",
                "s_node": "0",
            },
        )
        if resp.status_code != 200:
            return None
        items = (resp.json().get("data") or {}).get("list") or []
        if not items:
            return None
        top = items[0]
        title = str(top.get("title") or "").strip()
        notice_date = str(top.get("notice_date") or "")[:10]
        art_code = str(top.get("art_code") or "").strip()
        if not title or not art_code:
            return None
        url = f"https://data.eastmoney.com/notices/detail/{stock_id}/{art_code}.html"
        # 严格比对发布日期：当日或前一日晚间公告归为当日催化，更早则标为旧线索
        is_recent = notice_date == trade_date
        if not is_recent and notice_date and trade_date:
            try:
                d1 = datetime.strptime(trade_date, "%Y-%m-%d")
                d2 = datetime.strptime(notice_date, "%Y-%m-%d")
                if 0 <= (d1 - d2).days <= 1:
                    is_recent = True
            except Exception:
                pass
        return {
            "source_category": "1_intraday" if is_recent else "3_old_clue",
            "source_name": "东方财富·正式公告",
            "title": title,
            "summary": f"公告日期 {notice_date}，请点击原文核实具体业绩/订单/条款影响。",
            "url": url,
            "published_at": notice_date or trade_date,
        }
    except Exception:
        return None


def collect_rally_news(
    bonds: List[Dict[str, Any]],
    trade_date: str,
    threshold_pct: float = 5.0,
    max_items: int = 25,
) -> List[Dict[str, Any]]:
    """
    抓取当日正股大涨（>= threshold_pct）的转债归因：
    - 韭研公社当日异动解析优先
    - 未命中时以东财个股正式公告补齐
    - 再结合当日命中的概念热点补充板块联动线索
    - 仍无明确新线索则诚实标为 4_unverified（原因待核实），严禁编造 URL 或假归因
    """
    candidates = [
        b
        for b in bonds
        if b.get("sincrease_rt") is not None and float(b["sincrease_rt"]) >= threshold_pct
    ]
    candidates.sort(key=lambda x: float(x.get("sincrease_rt") or 0), reverse=True)
    candidates = candidates[:max_items]

    if not candidates:
        return []

    jygs_map = _fetch_jygs_action_map(trade_date)
    results: List[Dict[str, Any]] = []

    with httpx.Client(timeout=10.0, follow_redirects=True) as client:
        for b in candidates:
            stock_id = b.get("stock_id") or ""
            stock_nm = b.get("stock_nm") or ""
            entry: Optional[Dict[str, Any]] = None

            # 1. 优先命中韭研公社当日异动解析
            if stock_id in jygs_map:
                entry = jygs_map[stock_id]

            # 2. 次选东财最新公告
            if entry is None and stock_id:
                notice = _fetch_em_stock_notice(client, stock_id, trade_date)
                if notice and notice["source_category"] == "1_intraday":
                    entry = notice
                elif b.get("concepts"):
                    # 当日无新公告，但命中当日领涨热点概念 -> 标为②板块联动，同时保留旧公告链接参考
                    concepts_str = "、".join((b.get("concepts") or "").split(",")[:3])
                    entry = {
                        "source_category": "2_sector",
                        "source_name": "当日热点板块联动",
                        "title": f"跟随【{concepts_str}】板块活跃上涨",
                        "summary": (
                            f"当日未见新发重大公告；正股属于当日领涨概念【{concepts_str}】成分股。"
                            + (f"（最近公告：{notice['published_at']} {notice['title']}）" if notice else "")
                        ),
                        "url": notice["url"] if notice else f"https://quote.eastmoney.com/concept/{stock_id}.html",
                        "published_at": trade_date,
                    }
                elif notice:
                    entry = notice

            # 3. 实在未命中任何公开线索 -> 诚实标为④原因待核实，给东财个股资讯页直达链接
            if entry is None:
                market_prefix = "sh" if stock_id.startswith(("6", "9")) else "sz"
                entry = {
                    "source_category": "4_unverified",
                    "source_name": "待人工核实",
                    "title": f"{stock_nm}({stock_id}) 正股大涨 {b.get('sincrease_rt'):+.2f}%，暂未抓取到当日公开异动解析",
                    "summary": "建议点击右侧链接查看东财个股资讯与互动易/韭研公社进一步核实主营催化。",
                    "url": f"https://quote.eastmoney.com/{market_prefix}{stock_id}.html" if stock_id else "",
                    "published_at": trade_date,
                }

            results.append(
                {
                    "bond_id": b["bond_id"],
                    "bond_nm": b["bond_nm"],
                    "stock_id": stock_id,
                    "stock_nm": stock_nm,
                    "stock_pct": b.get("sincrease_rt"),
                    "bond_pct": b.get("increase_rt"),
                    "price": b.get("price"),
                    "premium_rt": b.get("premium_rt"),
                    **entry,
                }
            )

    return results
