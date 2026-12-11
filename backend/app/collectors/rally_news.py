import re
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
from bs4 import BeautifulSoup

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

HEADERS_SINA = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Referer": "https://vip.stock.finance.sina.com.cn/",
}

HEADERS_CLS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.cls.cn/searchPage",
    "Origin": "https://www.cls.cn",
    "Content-Type": "application/json",
}


def _is_same_or_prev_day(pub_date: str, trade_date: str) -> bool:
    if not pub_date or not trade_date:
        return False
    pub_date = pub_date[:10]
    trade_date = trade_date[:10]
    if pub_date == trade_date:
        return True
    try:
        d1 = datetime.strptime(trade_date, "%Y-%m-%d")
        d2 = datetime.strptime(pub_date, "%Y-%m-%d")
        return 0 <= (d1 - d2).days <= 1
    except Exception:
        return False


def _fetch_jygs_action_map(trade_date: str, timeout: float = 10.0) -> Dict[str, Dict[str, Any]]:
    """源1（首选）：韭研公社当日异动解析（/action/field）。"""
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
                        else "https://www.jiuyangongshe.com/action"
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
    """源2：东方财富正式公告（附真实公告原文链接）。"""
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
        is_recent = _is_same_or_prev_day(notice_date, trade_date)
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


def _fetch_cls_telegraph(client: httpx.Client, stock_nm: str, trade_date: str) -> Optional[Dict[str, Any]]:
    """源3：财联社电报搜索（捕捉盘中/盘后快讯与题材催化）。"""
    if not stock_nm:
        return None
    try:
        resp = client.post(
            "https://www.cls.cn/api/sw?app=CailianpressWeb&os=web&sv=7.7.5",
            headers=HEADERS_CLS,
            json={"type": "telegram", "keyword": stock_nm, "page": 0, "rn": 5, "os": "web", "sv": "7.7.5", "app": "CailianpressWeb"},
        )
        if resp.status_code != 200:
            return None
        rows = (((resp.json().get("data") or {}).get("telegram") or {}).get("data")) or []
        if not rows:
            return None
        top = rows[0]
        raw_text = re.sub(r"<[^>]+>", "", str(top.get("descr") or top.get("title") or "")).strip()
        if not raw_text:
            return None
        ts = top.get("time")
        pub_date = datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d") if ts else ""
        art_id = top.get("id") or ""
        url = f"https://www.cls.cn/detail/{art_id}" if art_id else "https://www.cls.cn/telegraph"
        is_recent = _is_same_or_prev_day(pub_date, trade_date)
        return {
            "source_category": "1_intraday" if is_recent else "3_old_clue",
            "source_name": "财联社·电报快讯",
            "title": raw_text[:80],
            "summary": raw_text[:240],
            "url": url,
            "published_at": pub_date or trade_date,
        }
    except Exception:
        return None


def _fetch_sina_stock_news(client: httpx.Client, stock_id: str, trade_date: str) -> Optional[Dict[str, Any]]:
    """源4：新浪财经个股新闻列表（海外机房稳定直连）。"""
    if not stock_id:
        return None
    prefix = "sh" if stock_id.startswith(("6", "9")) else "sz"
    try:
        resp = client.get(
            f"https://vip.stock.finance.sina.com.cn/corp/go.php/vCB_AllNewsStock/symbol/{prefix}{stock_id}.phtml",
            headers=HEADERS_SINA,
        )
        if resp.status_code != 200:
            return None
        html = resp.content.decode("gbk", errors="ignore")
        soup = BeautifulSoup(html, "html.parser")
        box = soup.select_one("div.datelist ul")
        if not box:
            return None
        link = box.find("a", href=True)
        if not link:
            return None
        title = link.get_text(strip=True)
        url = link["href"].strip()
        if not title or not url.startswith("http"):
            return None
        m_date = re.search(r"(\d{4}-\d{2}-\d{2})", box.get_text(" ", strip=True))
        pub_date = m_date.group(1) if m_date else ""
        is_recent = _is_same_or_prev_day(pub_date, trade_date)
        return {
            "source_category": "1_intraday" if is_recent else "3_old_clue",
            "source_name": "新浪财经·个股新闻",
            "title": title,
            "summary": f"发布日期 {pub_date or '待核实'}，点击原文查看完整新闻内容。",
            "url": url,
            "published_at": pub_date or trade_date,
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
    多源正股大涨（>= threshold_pct）异动归因：
    1. 韭研公社当日异动解析（首选）
    2. 东方财富当日正式公告
    3. 财联社当日电报快讯
    4. 新浪财经当日个股新闻
    5. 当日热点板块联动（②）
    6. 旧线索（③，保留最新公告/新闻链接并明确标出非当日）
    7. 仍无公开线索则标为 ④ 原因待核实，附新浪/东财直达核查链接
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
            old_clue: Optional[Dict[str, Any]] = None

            # 1. 韭研公社当日异动解析
            if stock_id in jygs_map:
                entry = jygs_map[stock_id]

            # 2. 东财正式公告
            if entry is None and stock_id:
                notice = _fetch_em_stock_notice(client, stock_id, trade_date)
                if notice and notice["source_category"] == "1_intraday":
                    entry = notice
                elif notice:
                    old_clue = notice

            # 3. 财联社当日电报
            if entry is None and stock_nm:
                cls_item = _fetch_cls_telegraph(client, stock_nm, trade_date)
                if cls_item and cls_item["source_category"] == "1_intraday":
                    entry = cls_item
                elif cls_item and old_clue is None:
                    old_clue = cls_item

            # 4. 新浪财经当日个股新闻
            if entry is None and stock_id:
                sina_item = _fetch_sina_stock_news(client, stock_id, trade_date)
                if sina_item and sina_item["source_category"] == "1_intraday":
                    entry = sina_item
                elif sina_item and old_clue is None:
                    old_clue = sina_item

            # 5. 当日热点板块联动（②）
            if entry is None and b.get("concepts"):
                concepts_str = "、".join((b.get("concepts") or "").split(",")[:3])
                prefix = "sh" if stock_id.startswith(("6", "9")) else "sz"
                entry = {
                    "source_category": "2_sector",
                    "source_name": "当日热点板块联动",
                    "title": f"跟随【{concepts_str}】板块活跃上涨",
                    "summary": (
                        f"当日未见新发重大公告；正股属于当日领涨板块【{concepts_str}】成分股。"
                        + (f"（最近线索：{old_clue['published_at']} {old_clue['title']}）" if old_clue else "")
                    ),
                    "url": old_clue["url"] if old_clue else f"https://finance.sina.com.cn/realstock/company/{prefix}{stock_id}/nc.shtml",
                    "published_at": trade_date,
                }

            # 6. 仅有旧线索（③）
            if entry is None and old_clue is not None:
                entry = old_clue

            # 7. 确实未命中公开线索 -> 诚实标为 ④ 原因待核实
            if entry is None:
                prefix = "sh" if stock_id.startswith(("6", "9")) else "sz"
                entry = {
                    "source_category": "4_unverified",
                    "source_name": "待人工核实",
                    "title": f"{stock_nm}({stock_id}) 正股大涨 {b.get('sincrease_rt'):+.2f}%，暂未抓取到当日公开异动解析",
                    "summary": "建议点击右侧链接查看个股资讯/公告/互动易进一步核实真实催化。",
                    "url": f"https://finance.sina.com.cn/realstock/company/{prefix}{stock_id}/nc.shtml" if stock_id else "",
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
