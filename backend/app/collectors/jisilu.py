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
                    price_tips = str(cell.get("price_tips") or "")
                    if "待上市" in price_tips or "已退市" in price_tips:
                        continue
                    price = _to_float(cell.get("price"))
                    if price is None or price <= 0:
                        continue
                    parsed.append(_normalize_jisilu_row(cell))
                if parsed:
                    return parsed, None
            except Exception:
                continue
    return [], None


def _detect_latest_trade_date(timeout: float = 8.0) -> Optional[str]:
    """仅用上证指数行情时间戳确认最新 A 股真实交易日（不用于替代集思录转债数据）。"""
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get("https://qt.gtimg.cn/q=sh000001", headers={"Referer": "https://gu.qq.com/"})
            if resp.status_code == 200:
                text = resp.content.decode("gbk", errors="ignore")
                parts = text.split("~")
                if len(parts) > 30 and len(parts[30]) >= 8 and parts[30][:8].isdigit():
                    d = parts[30][:8]
                    return f"{d[:4]}-{d[4:6]}-{d[6:8]}"
    except Exception:
        pass
    return None


def collect_bonds(jisilu_cookie: str = "") -> Dict[str, Any]:
    """
    可转债核心数据唯一以集思录为准：
    - 配置有效 JISILU_COOKIE：返回集思录全市场存续转债（约 450~500 只）全部官方字段；
    - 未配置或 Cookie 过期：仅返回集思录公开接口样本（前 30 条存续债），绝不混入第三方退市债或误差转股价。
    """
    jsl_rows, jsl_date = _fetch_jisilu(cookie=jisilu_cookie)
    trade_date = jsl_date or _detect_latest_trade_date() or datetime.now().strftime("%Y-%m-%d")

    if len(jsl_rows) >= 100:
        return {
            "bonds": jsl_rows,
            "trade_date": trade_date,
            "source": "集思录全量 (已登录 Cookie)",
            "is_complete": True,
        }

    if jsl_rows:
        return {
            "bonds": jsl_rows,
            "trade_date": trade_date,
            "source": f"集思录未登录样本 (仅前 {len(jsl_rows)} 只，请在 GitHub Secrets 配置 JISILU_COOKIE 解锁全量)",
            "is_complete": False,
        }

    raise RuntimeError("集思录转债接口请求失败，请检查网络或 JISILU_COOKIE 是否有效。")
