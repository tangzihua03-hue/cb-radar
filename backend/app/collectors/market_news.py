import re
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List

import httpx

BJ_TZ = timezone(timedelta(hours=8))

HEADERS_WEB = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
}

CB_KEYWORDS = (
    "转债",
    "强赎",
    "赎回",
    "下修",
    "转股",
    "回售",
    "可转换公司债券",
    "债底",
    "溢价",
)


def _is_cb_related(text: str, bond_names: List[str]) -> bool:
    for kw in CB_KEYWORDS:
        if kw in text:
            return True
    for nm in bond_names:
        if nm and len(nm) >= 2 and nm in text:
            return True
    return False


def _fetch_sina_7x24(client: httpx.Client, limit: int = 35) -> List[Dict[str, Any]]:
    """新浪财经 7x24 小时全球/A股财经快讯（海外机房极稳）。"""
    items: List[Dict[str, Any]] = []
    try:
        resp = client.get(
            "https://zhibo.sina.com.cn/api/zhibo/feed",
            headers={**HEADERS_WEB, "Referer": "https://finance.sina.com.cn/7x24/"},
            params={
                "page": "1",
                "page_size": str(limit),
                "zhibo_id": "152",
                "tag_id": "0",
                "dire": "f",
                "dpc": "1",
                "pagesize": str(limit),
                "type": "0",
            },
        )
        if resp.status_code != 200:
            return items
        feed_list = (
            ((resp.json().get("result") or {}).get("data") or {}).get("feed") or {}
        ).get("list") or []
        for row in feed_list:
            rich = re.sub(r"<[^>]+>", "", str(row.get("rich_text") or "")).strip()
            if not rich:
                continue
            # 提取【标题】或前42字作标题
            m_title = re.match(r"^【([^】]+)】(.*)$", rich)
            if m_title:
                title = m_title.group(1).strip()
                summary = m_title.group(2).strip() or rich
            else:
                title = rich[:48] + ("..." if len(rich) > 48 else "")
                summary = rich
            create_time = str(row.get("create_time") or "").strip()
            docurl = str(row.get("docurl") or "").strip()
            tags = [str(t.get("name") or "") for t in (row.get("tag") or []) if t.get("name")]
            items.append(
                {
                    "id": f"sina_{row.get('id')}",
                    "source": "新浪财经 7×24",
                    "title": title,
                    "summary": summary[:280],
                    "published_at": create_time,
                    "url": docurl if docurl.startswith("http") else "https://finance.sina.com.cn/7x24/",
                    "tags": tags[:4],
                }
            )
    except Exception:
        pass
    return items


def _fetch_cls_7x24(client: httpx.Client, limit: int = 30) -> List[Dict[str, Any]]:
    """财联社 7x24 电报快讯（A股盘中与盘后核心催化）。"""
    items: List[Dict[str, Any]] = []
    try:
        resp = client.get(
            "https://www.cls.cn/nodeapi/updateTelegraphList",
            headers={**HEADERS_WEB, "Referer": "https://www.cls.cn/telegraph"},
            params={"app": "CailianpressWeb", "os": "web", "rn": str(limit), "sv": "7.7.5"},
        )
        if resp.status_code != 200:
            return items
        roll = (resp.json().get("data") or {}).get("roll_data") or []
        for row in roll:
            content = re.sub(r"<[^>]+>", "", str(row.get("content") or row.get("brief") or "")).strip()
            title = str(row.get("title") or "").strip()
            if not content and not title:
                continue
            if not title:
                m_t = re.match(r"^【([^】]+)】", content)
                title = m_t.group(1) if m_t else (content[:48] + ("..." if len(content) > 48 else ""))
            ts = row.get("ctime")
            pub_str = (
                datetime.fromtimestamp(int(ts), tz=BJ_TZ).strftime("%Y-%m-%d %H:%M:%S")
                if ts
                else ""
            )
            art_id = row.get("id") or ""
            url = f"https://www.cls.cn/detail/{art_id}" if art_id else "https://www.cls.cn/telegraph"
            subjects = [str(s.get("subject_name") or "") for s in (row.get("subjects") or []) if s.get("subject_name")]
            items.append(
                {
                    "id": f"cls_{art_id}",
                    "source": "财联社电报",
                    "title": title,
                    "summary": content[:280],
                    "published_at": pub_str,
                    "url": url,
                    "tags": subjects[:4],
                }
            )
    except Exception:
        pass
    return items


def collect_market_news(bonds: List[Dict[str, Any]], max_items: int = 40, timeout: float = 12.0) -> List[Dict[str, Any]]:
    """
    每小时滚动采集 A 股与可转债重要资讯快讯（财联社电报 + 新浪财经 7×24）：
    - 自动识别并标记「转债相关」快讯（含转债关键词或命中当前存续转债/正股简称）
    - 按时间倒序去重输出
    """
    bond_names = []
    for b in bonds:
        if b.get("bond_nm"):
            bond_names.append(str(b["bond_nm"]))
        if b.get("stock_nm"):
            bond_names.append(str(b["stock_nm"]))

    raw: List[Dict[str, Any]] = []
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        raw.extend(_fetch_cls_7x24(client, limit=30))
        raw.extend(_fetch_sina_7x24(client, limit=35))

    seen_titles = set()
    results: List[Dict[str, Any]] = []
    for item in raw:
        key = item["title"][:24]
        if key in seen_titles:
            continue
        seen_titles.add(key)
        full_text = f"{item['title']} {item['summary']}"
        item["is_cb_related"] = _is_cb_related(full_text, bond_names)
        results.append(item)

    results.sort(key=lambda x: x.get("published_at") or "", reverse=True)
    return results[:max_items]
