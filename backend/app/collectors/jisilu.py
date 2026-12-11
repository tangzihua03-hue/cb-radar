import json
import re
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import httpx


HEADERS_JISILU = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.jisilu.cn/data/cbnew/",
    "Origin": "https://www.jisilu.cn",
    "X-Requested-With": "XMLHttpRequest",
    "Accept": "application/json, text/javascript, */*; q=0.01",
}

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

HEADERS_TENCENT = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Referer": "https://gu.qq.com/",
}

NAME_CORRECTIONS = {
    "111024": "澳弘转债",
}


def _to_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace("%", "").replace(",", "")
    if not s or s in ("-", "--", "N/A", "null", "None"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _clean_stock_code(raw: Optional[str]) -> str:
    if not raw:
        return ""
    m = re.search(r"(\d{6})", str(raw))
    return m.group(1) if m else str(raw).strip()


def _market_prefix(code: str) -> str:
    """区分沪深市场前缀：11/6/9 开头沪市(sh)，其余深市(sz)。"""
    if code.startswith(("11", "6", "9")):
        return "sh"
    return "sz"


def _calc_jisilu_turnover(
    volume_wan: Optional[float], curr_iss_amt_yi: Optional[float], price: Optional[float]
) -> Optional[float]:
    """集思录换手率口径：成交额 / 债券市值(剩余规模 * 现价 / 100)。"""
    if volume_wan is None or curr_iss_amt_yi is None or price is None:
        return None
    if curr_iss_amt_yi <= 0 or price <= 0:
        return None
    bond_mv_wan = curr_iss_amt_yi * 10000.0 * (price / 100.0)
    if bond_mv_wan <= 0:
        return None
    return round((volume_wan / bond_mv_wan) * 100.0, 2)


def _normalize_jisilu_row(cell: Dict[str, Any]) -> Dict[str, Any]:
    bond_id = str(cell.get("bond_id") or "").strip()
    bond_nm = NAME_CORRECTIONS.get(bond_id, str(cell.get("bond_nm") or "").strip())
    stock_id = _clean_stock_code(cell.get("stock_id"))
    stock_nm = str(cell.get("stock_nm") or "").strip()

    price = _to_float(cell.get("price"))
    increase_rt = _to_float(cell.get("increase_rt"))
    sprice = _to_float(cell.get("sprice"))
    sincrease_rt = _to_float(cell.get("sincrease_rt"))
    convert_price = _to_float(cell.get("convert_price"))
    convert_value = _to_float(cell.get("convert_value"))
    if convert_value is None and sprice and convert_price and convert_price > 0:
        convert_value = round(100.0 / convert_price * sprice, 4)

    premium_rt = _to_float(cell.get("premium_rt"))
    if premium_rt is None and price and convert_value and convert_value > 0:
        premium_rt = round((price / convert_value - 1.0) * 100.0, 4)

    bond_value = _to_float(cell.get("bond_value"))
    bond_premium_rt = None
    if price is not None and bond_value is not None and bond_value > 0:
        bond_premium_rt = round((price / bond_value - 1.0) * 100.0, 2)

    double_low = _to_float(cell.get("dblow"))
    if double_low is None and price is not None and premium_rt is not None:
        double_low = round(price + premium_rt, 2)

    curr_iss_amt = _to_float(cell.get("curr_iss_amt"))  # 亿元
    volume = _to_float(cell.get("volume"))  # 万元
    turnover_rt = _to_float(cell.get("turnover_rt"))
    if turnover_rt is None:
        turnover_rt = _calc_jisilu_turnover(volume, curr_iss_amt, price)

    redeem_icon = str(cell.get("redeem_icon") or "").strip()
    redeem_status = str(cell.get("redeem_status") or cell.get("redeem_price_ratio") or "").strip()
    adjust_status = str(cell.get("adjust_condition") or cell.get("adjust_tip") or "").strip()
    redeem_dt = str(cell.get("redeem_dt") or "").strip()
    maturity_dt = str(cell.get("maturity_dt") or "").strip()
    last_trade_dt = str(cell.get("last_trade_dt") or cell.get("delist_dt") or "").strip()
    last_convert_dt = str(cell.get("last_convert_dt") or redeem_dt or "").strip()

    stock_float_mv = _to_float(cell.get("float_mv"))
    convert_amt_ratio = _to_float(cell.get("convert_amt_ratio"))
    if stock_float_mv is None and curr_iss_amt and convert_amt_ratio and convert_amt_ratio > 0:
        stock_float_mv = round(curr_iss_amt / (convert_amt_ratio / 100.0), 2)

    return {
        "bond_id": bond_id,
        "bond_nm": bond_nm,
        "stock_id": stock_id,
        "stock_nm": stock_nm,
        "price": price,
        "increase_rt": increase_rt,
        "sprice": sprice,
        "sincrease_rt": sincrease_rt,
        "convert_price": convert_price,
        "convert_value": convert_value,
        "premium_rt": premium_rt,
        "bond_value": bond_value,
        "bond_premium_rt": bond_premium_rt,
        "double_low": double_low,
        "curr_iss_amt": curr_iss_amt,
        "volume": volume,
        "turnover_rt": turnover_rt,
        "year_left": _to_float(cell.get("year_left")),
        "ytm_rt": _to_float(cell.get("ytm_rt")),
        "rating_cd": str(cell.get("rating_cd") or "").strip(),
        "force_redeem_price": _to_float(cell.get("force_redeem_price")),
        "put_convert_price": _to_float(cell.get("put_convert_price")),
        "redeem_icon": redeem_icon,
        "redeem_dt": redeem_dt,
        "redeem_flag": str(cell.get("redeem_flag") or "").strip(),
        "redeem_status": redeem_status,
        "adjust_status": adjust_status,
        "maturity_dt": maturity_dt,
        "last_trade_dt": last_trade_dt,
        "last_convert_dt": last_convert_dt,
        "industry": str(cell.get("industry") or "").strip(),
        "concepts": "",
        "stock_float_mv": stock_float_mv,
        "raw_json": json.dumps(cell, ensure_ascii=False),
    }


def _fetch_jisilu(cookie: str = "", timeout: float = 20.0) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    headers = dict(HEADERS_JISILU)
    if cookie and cookie.strip():
        headers["Cookie"] = cookie.strip()

    ts = int(time.time() * 1000)
    urls = [
        f"https://www.jisilu.cn/data/cbnew/cb_list_new/?___jsl=LST___t={ts}",
        f"https://www.jisilu.cn/data/cbnew/cb_list/?___jsl=LST___t={ts}",
    ]
    payload = {
        "fprice": "",
        "tprice": "",
        "curr_iss_amt": "",
        "volume": "",
        "svolume": "",
        "premium_rt": "",
        "ytm_rt": "",
        "market": "",
        "rating_cd": "",
        "is_search": "N",
        "btype": "C",
        "listed": "Y",
        "qflag": "N",
        "sw_cd": "",
        "bond_ids": "",
        "rp": "600",
    }

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for url in urls:
            try:
                resp = client.post(url, headers=headers, data=payload)
                if resp.status_code != 200:
                    continue
                data = resp.json()
                rows = data.get("rows") or []
                if not rows:
                    continue
                parsed: List[Dict[str, Any]] = []
                for item in rows:
                    cell = item.get("cell") or {}
                    if not cell.get("bond_id"):
                        continue
                    if cell.get("price_tips") == "待上市":
                        continue
                    parsed.append(_normalize_jisilu_row(cell))
                if parsed:
                    return parsed, None
            except Exception:
                continue
    return [], None


def _fetch_tencent_quotes(client: httpx.Client, symbols: List[str]) -> Tuple[Dict[str, Dict[str, Any]], Optional[str]]:
    """
    腾讯财经批量实时行情接口（海外机房极稳）：
    支持同时拉取可转债（sh11xxxx/sz12xxxx）与正股（sh6xxxxx/sz0xxxxx/sz3xxxxx）。
    字段索引：1=名称, 2=代码, 3=现价, 4=昨收, 30=时间戳YYYYMMDDHHMMSS, 32=涨跌幅%, 37=成交额(万), 44=流通市值(亿)
    同时返回每条记录自身的 quote_date(YYYY-MM-DD) 与全市场最新交易日，用于 100% 剔除已退市转债。
    """
    quotes: Dict[str, Dict[str, Any]] = {}
    dates_seen: List[str] = []
    for idx in range(0, len(symbols), 60):
        batch = symbols[idx : idx + 60]
        try:
            resp = client.get(
                f"https://qt.gtimg.cn/q={','.join(batch)}",
                headers=HEADERS_TENCENT,
            )
            if resp.status_code != 200:
                continue
            text = resp.content.decode("gbk", errors="ignore")
            for line in text.splitlines():
                m = re.match(r'^v_([a-z]{2}\d{6})="(.*)";?$', line.strip())
                if not m:
                    continue
                parts = m.group(2).split("~")
                if len(parts) < 38:
                    continue
                code = parts[2].strip()
                price = _to_float(parts[3])
                if not code or price is None or price <= 0:
                    continue
                quote_date = ""
                if len(parts[30]) >= 8 and parts[30][:8].isdigit():
                    raw_d = parts[30][:8]
                    quote_date = f"{raw_d[:4]}-{raw_d[4:6]}-{raw_d[6:8]}"
                    dates_seen.append(quote_date)
                quotes[code] = {
                    "name": parts[1].strip(),
                    "price": price,
                    "increase_rt": _to_float(parts[32]),
                    "volume_wan": _to_float(parts[37]),
                    "float_mv_yi": _to_float(parts[44]) if len(parts) > 44 else None,
                    "quote_date": quote_date,
                }
        except Exception:
            continue
    # 取全市场最新日期作为当前真实交易日（避免被退市债的历史时间戳污染）
    latest_date = max(dates_seen) if dates_seen else None
    return quotes, latest_date


def _fetch_sina_cb_list(client: httpx.Client) -> Dict[str, Dict[str, Any]]:
    """新浪财经沪深可转债全量实时行情列表（海外可用）。"""
    out: Dict[str, Dict[str, Any]] = {}
    for page in range(1, 10):
        try:
            resp = client.get(
                "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData",
                headers=HEADERS_SINA,
                params={
                    "page": str(page),
                    "num": "80",
                    "sort": "symbol",
                    "asc": "1",
                    "node": "hskzz_z",
                    "_s_r_a": "page",
                },
            )
            if resp.status_code != 200:
                break
            arr = resp.json()
            if not isinstance(arr, list) or not arr:
                break
            for item in arr:
                code = str(item.get("code") or "").strip()
                price = _to_float(item.get("trade"))
                if not code or price is None or price <= 0:
                    continue
                amount_yuan = _to_float(item.get("amount"))
                out[code] = {
                    "name": str(item.get("name") or "").strip(),
                    "price": price,
                    "increase_rt": _to_float(item.get("changepercent")),
                    "volume_wan": round(amount_yuan / 10000.0, 2) if amount_yuan is not None else None,
                }
            if len(arr) < 80:
                break
        except Exception:
            break
    return out


def _fetch_em_cb_metadata(client: httpx.Client) -> Dict[str, Dict[str, Any]]:
    """东方财富数据中心 RPT_BOND_CB_LIST（静态条款表，独立于 push2 行情网关，海外可访问）。"""
    bonds_meta: Dict[str, Dict[str, Any]] = {}
    for page in range(1, 6):
        try:
            resp = client.get(
                "https://datacenter-web.eastmoney.com/api/data/v1/get",
                headers=HEADERS_EM,
                params={
                    "sortColumns": "PUBLIC_START_DATE",
                    "sortTypes": "-1",
                    "pageSize": "300",
                    "pageNumber": str(page),
                    "reportName": "RPT_BOND_CB_LIST",
                    "columns": (
                        "SECURITY_CODE,SECURITY_NAME_ABBR,CONVERT_STOCK_CODE,SECURITY_SHORT_NAME,"
                        "TRANSFER_PRICE,RATING,ACTUAL_ISSUE_SCALE,CURRENT_BOND_PRICE,"
                        "CONVERT_VALUE,TRANSFER_PREMIUM_RATIO,EXPIRE_DATE,CEASE_DATE,"
                        "REDEEM_TRIG_PRICE,RESALE_TRIG_PRICE,DELIST_DATE,LISTING_DATE,"
                        "FIRST_PER_PREPLACING,CORRECODE_NAME_ABBR"
                    ),
                    "filter": "(DELIST_DATE is null)",
                },
            )
            if resp.status_code != 200:
                break
            res = resp.json().get("result") or {}
            data_list = res.get("data") or []
            if not data_list:
                break
            for row in data_list:
                code = str(row.get("SECURITY_CODE") or "").strip()
                if not code or not row.get("LISTING_DATE"):
                    continue
                bonds_meta[code] = row
            if len(data_list) < 300:
                break
        except Exception:
            break
    return bonds_meta


def _fetch_ths_cb_metadata(client: httpx.Client) -> Dict[str, Dict[str, Any]]:
    """同花顺可转债公开基础表（单接口返回全市场转债对应的正股代码、转股价、到期日、发行规模）。"""
    bonds_meta: Dict[str, Dict[str, Any]] = {}
    try:
        resp = client.get(
            "https://data.10jqka.com.cn/ipo/kzz/",
            headers={
                "User-Agent": HEADERS_SINA["User-Agent"],
                "Referer": "https://data.10jqka.com.cn/",
            },
        )
        if resp.status_code != 200:
            return bonds_meta
        data = resp.json()
        rows = data.get("list") or []
        for row in rows:
            code = str(row.get("bond_code") or "").strip()
            if not code or not row.get("listing_date"):
                continue
            bonds_meta[code] = {
                "SECURITY_CODE": code,
                "SECURITY_NAME_ABBR": str(row.get("bond_name") or "").strip(),
                "CONVERT_STOCK_CODE": str(row.get("code") or "").strip(),
                "SECURITY_SHORT_NAME": str(row.get("name") or "").strip(),
                "TRANSFER_PRICE": row.get("price"),
                "ACTUAL_ISSUE_SCALE": row.get("issue_total"),
                "EXPIRE_DATE": str(row.get("expire_date") or "")[:10],
                "RATING": str(row.get("rating") or "").strip(),
                "LISTING_DATE": str(row.get("listing_date") or "")[:10],
            }
    except Exception:
        pass
    return bonds_meta


def _fetch_multi_source_fallback(timeout: float = 20.0) -> Tuple[List[Dict[str, Any]], Optional[str], List[str]]:
    """
    多源聚合兜底（专门适配 GitHub Actions 境外机房）：
    1. 东财数据中心 RPT_BOND_CB_LIST + 同花顺公开可转债基础表 获取全市场存续转债条款（正股代码/转股价/强赎价/评级/到期日）
    2. 新浪财经 + 腾讯财经双源拉取全市场转债与对应正股实时行情、成交额与流通市值
    3. 严格按集思录口径计算转股价值、溢价率、双低与债券市值换手率
    """
    used_sources: List[str] = []
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        bonds_meta = _fetch_em_cb_metadata(client)
        if bonds_meta:
            used_sources.append("东财条款库")
        else:
            bonds_meta = _fetch_ths_cb_metadata(client)
            if bonds_meta:
                used_sources.append("同花顺条款库")

        sina_quotes = _fetch_sina_cb_list(client)
        if sina_quotes:
            used_sources.append("新浪行情")

        # 汇总所有需要查实时行情的转债与正股代码，用腾讯财经一次性补齐实时价、涨跌幅、成交额、流通市值
        all_bond_codes = sorted(set(bonds_meta.keys()) | set(sina_quotes.keys()))
        if not all_bond_codes:
            return [], None, used_sources

        stock_codes = set()
        for code in all_bond_codes:
            meta = bonds_meta.get(code) or {}
            sc = _clean_stock_code(meta.get("CONVERT_STOCK_CODE"))
            if sc:
                stock_codes.add(sc)

        tencent_symbols = [f"{_market_prefix(c)}{c}" for c in all_bond_codes] + [
            f"{_market_prefix(sc)}{sc}" for sc in sorted(stock_codes)
        ]
        tq_map, trade_date = _fetch_tencent_quotes(client, tencent_symbols)
        if tq_map:
            used_sources.append("腾讯实时行情")

    today_dt = datetime.now()
    ref_trade_date = trade_date or today_dt.strftime("%Y-%m-%d")
    results: List[Dict[str, Any]] = []

    for code in all_bond_codes:
        meta = bonds_meta.get(code) or {}
        tq = tq_map.get(code) or {}
        sq_bond = sina_quotes.get(code) or {}

        # 1. 强过滤退市/已强赎/摘牌僵尸债：
        #    若腾讯有返回该债报价，则必须为最新交易日且当日有成交；仅当腾讯未返回时才参考新浪当日成交
        tq_date = tq.get("quote_date") or ""
        tq_vol = tq.get("volume_wan") or 0.0
        sq_vol = sq_bond.get("volume_wan") or 0.0
        if tq_date:
            is_active_today = (tq_date == ref_trade_date) and (tq_vol > 0)
        else:
            is_active_today = bool(sq_bond) and (sq_vol > 0)
        if not is_active_today:
            continue

        # 2. 若到期日早于当前交易日，直接剔除
        maturity_raw = str(meta.get("EXPIRE_DATE") or "")[:10]
        if maturity_raw and len(maturity_raw) == 10 and maturity_raw < ref_trade_date:
            continue

        # 价格优先腾讯实时（仅当腾讯也是最新交易日），次选新浪
        price = (tq.get("price") if tq_date == ref_trade_date else None) or sq_bond.get("price")
        if price is None or price <= 0:
            continue

        bond_nm = NAME_CORRECTIONS.get(
            code,
            str(tq.get("name") or sq_bond.get("name") or meta.get("SECURITY_NAME_ABBR") or "").strip(),
        )
        stock_id = _clean_stock_code(meta.get("CONVERT_STOCK_CODE"))
        stock_q = tq_map.get(stock_id) or {}
        stock_nm = str(stock_q.get("name") or meta.get("SECURITY_SHORT_NAME") or "").strip()

        increase_rt = (
            tq.get("increase_rt")
            if (tq_date == ref_trade_date and tq.get("increase_rt") is not None)
            else sq_bond.get("increase_rt")
        )
        sprice = stock_q.get("price")
        sincrease_rt = stock_q.get("increase_rt")
        stock_float_mv = stock_q.get("float_mv_yi")

        convert_price = _to_float(meta.get("TRANSFER_PRICE"))
        convert_value = None
        if sprice and convert_price and convert_price > 0:
            convert_value = round(100.0 / convert_price * sprice, 4)
        else:
            convert_value = _to_float(meta.get("CONVERT_VALUE"))

        premium_rt = None
        if price and convert_value and convert_value > 0:
            premium_rt = round((price / convert_value - 1.0) * 100.0, 4)
        else:
            premium_rt = _to_float(meta.get("TRANSFER_PREMIUM_RATIO"))

        double_low = round(price + premium_rt, 2) if (price is not None and premium_rt is not None) else None

        volume_wan = (
            tq.get("volume_wan")
            if (tq_date == ref_trade_date and tq.get("volume_wan") is not None)
            else sq_bond.get("volume_wan")
        )
        curr_iss_amt = _to_float(meta.get("ACTUAL_ISSUE_SCALE"))
        turnover_rt = _calc_jisilu_turnover(volume_wan, curr_iss_amt, price)

        year_left = None
        if maturity_raw and len(maturity_raw) == 10:
            try:
                mdt = datetime.strptime(maturity_raw, "%Y-%m-%d")
                year_left = round(max((mdt - today_dt).days / 365.0, 0.0), 2)
            except Exception:
                pass

        results.append(
            {
                "bond_id": code,
                "bond_nm": bond_nm,
                "stock_id": stock_id,
                "stock_nm": stock_nm,
                "price": price,
                "increase_rt": increase_rt,
                "sprice": sprice,
                "sincrease_rt": sincrease_rt,
                "convert_price": convert_price,
                "convert_value": convert_value,
                "premium_rt": premium_rt,
                "bond_value": None,
                "bond_premium_rt": None,
                "double_low": double_low,
                "curr_iss_amt": curr_iss_amt,
                "volume": volume_wan,
                "turnover_rt": turnover_rt,
                "year_left": year_left,
                "ytm_rt": None,
                "rating_cd": str(meta.get("RATING") or "").strip(),
                "force_redeem_price": _to_float(meta.get("REDEEM_TRIG_PRICE")),
                "put_convert_price": _to_float(meta.get("RESALE_TRIG_PRICE")),
                "redeem_icon": "",
                "redeem_dt": "",
                "redeem_flag": "",
                "redeem_status": "",
                "adjust_status": "",
                "maturity_dt": maturity_raw,
                "last_trade_dt": str(meta.get("CEASE_DATE") or "")[:10],
                "last_convert_dt": "",
                "industry": "",
                "concepts": "",
                "stock_float_mv": stock_float_mv,
                "raw_json": json.dumps({"meta": meta}, ensure_ascii=False),
            }
        )

    return results, trade_date, used_sources


def collect_bonds(jisilu_cookie: str = "") -> Dict[str, Any]:
    """
    核心转债数据多源采集：
    1. 优先全量抓取集思录（配置 Cookie 后返回全市场 450+ 完整条款字段）；
    2. 若未配置 Cookie 仅返回前 30 条样本，自动调用「东财条款库 + 新浪财经 + 腾讯实时行情」
       补齐全市场 450+ 只转债实时数据，并用集思录已返回字段优先覆盖；
    3. 严守口径：不造假字段，如实标记 source 与 is_complete。
    """
    jsl_rows, jsl_date = _fetch_jisilu(cookie=jisilu_cookie)
    today_str = datetime.now().strftime("%Y-%m-%d")

    if len(jsl_rows) >= 100:
        return {
            "bonds": jsl_rows,
            "trade_date": jsl_date or today_str,
            "source": "集思录全量 (Cookie)",
            "is_complete": True,
        }

    fb_rows, fb_date, fb_sources = _fetch_multi_source_fallback()
    if fb_rows:
        merged: Dict[str, Dict[str, Any]] = {b["bond_id"]: b for b in fb_rows}
        for jb in jsl_rows:
            bid = jb["bond_id"]
            if bid in merged:
                base = merged[bid]
                for k, v in jb.items():
                    if v not in (None, ""):
                        base[k] = v
            else:
                merged[bid] = jb
        fb_tag = "+".join(fb_sources) if fb_sources else "多源行情"
        source_label = (
            f"集思录(样本) + {fb_tag}全量聚合（配置集思录Cookie可补齐强赎/下修/纯债价值）"
            if jsl_rows
            else f"{fb_tag}全量聚合（建议配置集思录Cookie获取集思录完整条款）"
        )
        return {
            "bonds": list(merged.values()),
            "trade_date": fb_date or jsl_date or today_str,
            "source": source_label,
            "is_complete": False,
        }

    if jsl_rows:
        return {
            "bonds": jsl_rows,
            "trade_date": jsl_date or today_str,
            "source": "集思录公开样本 (前30只，请配置Cookie获取全量)",
            "is_complete": False,
        }

    raise RuntimeError("集思录、新浪、腾讯与东财转债接口均未能获取到数据，请检查网络后重试。")
