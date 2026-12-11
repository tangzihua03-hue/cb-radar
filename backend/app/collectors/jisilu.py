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

NAME_CORRECTIONS = {
    "111024": "澳弘转债",
}

NOISE_REDEEM_EMPTY = {"", "-", "--", None}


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


def _calc_jisilu_turnover(volume_wan: Optional[float], curr_iss_amt_yi: Optional[float], price: Optional[float]) -> Optional[float]:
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

    # 集思录正股流通市值(亿元)有时在 stock_net_value 或 mv_ratio 中间接给出
    stock_float_mv = _to_float(cell.get("float_mv"))
    convert_amt_ratio = _to_float(cell.get("convert_amt_ratio"))  # 转债占比(%)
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
        "rp": "500",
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
                trade_date: Optional[str] = None
                for item in rows:
                    cell = item.get("cell") or {}
                    if not cell.get("bond_id"):
                        continue
                    # 跳过未上市或已摘牌
                    if cell.get("price_tips") == "待上市":
                        continue
                    if not trade_date and cell.get("last_time"):
                        # 有时 last_time 是 HH:MM:SS，这里仅作参考
                        pass
                    parsed.append(_normalize_jisilu_row(cell))
                if parsed:
                    return parsed, trade_date
            except Exception:
                continue
    return [], None


def _fetch_eastmoney_bonds(timeout: float = 20.0) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """当集思录未配置 Cookie 仅返回前 30 条时，用东财全量可转债接口补齐全市场行情，并严格按集思录口径计算溢价率与换手率。"""
    bonds_meta: Dict[str, Dict[str, Any]] = {}
    trade_date: Optional[str] = None

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        # 1. 拉取可转债基础与条款表（RPT_BOND_CB_LIST）
        for page in range(1, 5):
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
                            "REDEEM_TRIG_PRICE,RESALE_TRIG_PRICE,DELIST_DATE,LISTING_DATE"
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

        # 2. 拉取沪深可转债实时行情（push2）
        quotes: Dict[str, Dict[str, Any]] = {}
        try:
            resp = client.get(
                "https://push2.eastmoney.com/api/qt/clist/get",
                headers=HEADERS_EM,
                params={
                    "pn": "1",
                    "pz": "800",
                    "po": "1",
                    "np": "1",
                    "fltt": "2",
                    "invt": "2",
                    "fid": "f3",
                    "fs": "b:MK0354",
                    "fields": "f2,f3,f5,f6,f12,f14,f15,f16,f17,f18,f124,f232,f234,f235,f236,f237,f238,f240,f241,f242",
                },
            )
            if resp.status_code == 200:
                diff = (resp.json().get("data") or {}).get("diff") or []
                for item in diff:
                    code = str(item.get("f12") or "").strip()
                    if code:
                        quotes[code] = item
                        if not trade_date and item.get("f124"):
                            try:
                                dt = datetime.fromtimestamp(int(item["f124"]))
                                trade_date = dt.strftime("%Y-%m-%d")
                            except Exception:
                                pass
        except Exception:
            pass

        # 3. 拉取对应正股实时行情与流通市值
        stock_codes = set()
        for code, q in quotes.items():
            meta = bonds_meta.get(code) or {}
            sc = _clean_stock_code(q.get("f232") or meta.get("CONVERT_STOCK_CODE"))
            if sc:
                stock_codes.add(sc)

        stock_quotes: Dict[str, Dict[str, Any]] = {}
        stock_list = list(stock_codes)
        for idx in range(0, len(stock_list), 80):
            batch = stock_list[idx : idx + 80]
            secids = []
            for sc in batch:
                prefix = "1" if sc.startswith(("6", "9")) else "0"
                secids.append(f"{prefix}.{sc}")
            try:
                resp = client.get(
                    "https://push2.eastmoney.com/api/qt/ulist.np/get",
                    headers=HEADERS_EM,
                    params={
                        "fltt": "2",
                        "invt": "2",
                        "fields": "f2,f3,f12,f14,f21,f100",
                        "secids": ",".join(secids),
                    },
                )
                if resp.status_code == 200:
                    for s in (resp.json().get("data") or {}).get("diff") or []:
                        sc = str(s.get("f12") or "").strip()
                        if sc:
                            stock_quotes[sc] = s
            except Exception:
                continue

    results: List[Dict[str, Any]] = []
    today_dt = datetime.now()

    for code, q in quotes.items():
        price = _to_float(q.get("f2"))
        if price is None or price <= 0:
            continue
        meta = bonds_meta.get(code) or {}
        bond_nm = NAME_CORRECTIONS.get(code, str(q.get("f14") or meta.get("SECURITY_NAME_ABBR") or "").strip())
        stock_id = _clean_stock_code(q.get("f232") or meta.get("CONVERT_STOCK_CODE"))
        sq = stock_quotes.get(stock_id) or {}
        stock_nm = str(sq.get("f14") or q.get("f234") or meta.get("SECURITY_SHORT_NAME") or "").strip()

        sprice = _to_float(sq.get("f2")) or _to_float(q.get("f235"))
        sincrease_rt = _to_float(sq.get("f3")) if sq.get("f3") is not None else _to_float(q.get("f236"))
        increase_rt = _to_float(q.get("f3"))

        convert_price = _to_float(meta.get("TRANSFER_PRICE")) or _to_float(q.get("f237"))
        convert_value = None
        if sprice and convert_price and convert_price > 0:
            convert_value = round(100.0 / convert_price * sprice, 4)
        else:
            convert_value = _to_float(q.get("f238")) or _to_float(meta.get("CONVERT_VALUE"))

        premium_rt = None
        if price and convert_value and convert_value > 0:
            premium_rt = round((price / convert_value - 1.0) * 100.0, 4)
        else:
            premium_rt = _to_float(q.get("f240")) or _to_float(meta.get("TRANSFER_PREMIUM_RATIO"))

        double_low = round(price + premium_rt, 2) if (price is not None and premium_rt is not None) else None

        # 成交额(元 -> 万元)
        vol_yuan = _to_float(q.get("f6"))
        volume_wan = round(vol_yuan / 10000.0, 2) if vol_yuan is not None else None
        curr_iss_amt = _to_float(meta.get("ACTUAL_ISSUE_SCALE"))  # 亿元（东财发行规模，若集思录有剩余规模会覆盖）
        turnover_rt = _calc_jisilu_turnover(volume_wan, curr_iss_amt, price)

        maturity_raw = str(meta.get("EXPIRE_DATE") or "")[:10]
        year_left = None
        if maturity_raw and len(maturity_raw) == 10:
            try:
                mdt = datetime.strptime(maturity_raw, "%Y-%m-%d")
                year_left = round(max((mdt - today_dt).days / 365.0, 0.0), 2)
            except Exception:
                pass

        float_mv_yuan = _to_float(sq.get("f21"))
        stock_float_mv = round(float_mv_yuan / 1e8, 2) if float_mv_yuan else None
        industry = str(sq.get("f100") or "").strip()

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
                "industry": industry,
                "concepts": "",
                "stock_float_mv": stock_float_mv,
                "raw_json": json.dumps({"em_quote": q, "em_meta": meta}, ensure_ascii=False),
            }
        )

    return results, trade_date


def collect_bonds(jisilu_cookie: str = "") -> Dict[str, Any]:
    """
    核心转债数据采集：
    1. 优先全量抓取集思录（配置 Cookie 后返回全市场 450+ 完整字段）；
    2. 若集思录未登录仅返回前 30 条，自动拉取东财全市场数据补齐，并用集思录已返回字段覆盖合并；
    3. 严守口径：不造假字段，如实标记 source 与 is_complete。
    """
    jsl_rows, jsl_date = _fetch_jisilu(cookie=jisilu_cookie)
    today_str = datetime.now().strftime("%Y-%m-%d")

    # 集思录已登录获取全量（一般 > 100 只）
    if len(jsl_rows) >= 100:
        return {
            "bonds": jsl_rows,
            "trade_date": jsl_date or today_str,
            "source": "集思录全量 (Cookie)",
            "is_complete": True,
        }

    # 集思录未登录或部分返回 -> 拉东财全量补齐并合并
    em_rows, em_date = _fetch_eastmoney_bonds()
    if em_rows:
        merged: Dict[str, Dict[str, Any]] = {b["bond_id"]: b for b in em_rows}
        for jb in jsl_rows:
            bid = jb["bond_id"]
            if bid in merged:
                # 集思录字段优先覆盖，同时保留东财补齐的行业/正股流通市值
                base = merged[bid]
                for k, v in jb.items():
                    if v not in (None, ""):
                        base[k] = v
            else:
                merged[bid] = jb
        source_label = (
            "集思录(前30) + 东财全量补齐 (建议配置集思录Cookie获取完整条款/纯债价值)"
            if jsl_rows
            else "东财全量兜底 (建议配置集思录Cookie获取集思录完整口径)"
        )
        return {
            "bonds": list(merged.values()),
            "trade_date": em_date or jsl_date or today_str,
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

    raise RuntimeError("集思录与东财转债接口均未能获取到数据，请检查服务器网络或稍后重试。")
