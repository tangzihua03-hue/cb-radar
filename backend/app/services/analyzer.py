import statistics
from typing import Any, Dict, List, Optional


BANK_KEYWORDS = ("银行", "农商", "城商")
BANK_BOND_NAMES = (
    "浦发转债", "兴业转债", "中信转债", "重银转债", "成银转债", "南银转债",
    "苏银转债", "杭银转债", "齐鲁转债", "常银转债", "紫银转债", "张行转债",
    "青农转债", "瑞丰转债", "沪农转债", "苏农转债", "江银转债", "无锡转债",
    "光大转债", "浙商转债",
)


def _is_bank_bond(b: Dict[str, Any]) -> bool:
    nm = b.get("bond_nm") or ""
    snm = b.get("stock_nm") or ""
    ind = b.get("industry") or ""
    if nm in BANK_BOND_NAMES:
        return True
    for kw in BANK_KEYWORDS:
        if kw in snm or kw in ind:
            return True
    return False


def _median(vals: List[float]) -> Optional[float]:
    if not vals:
        return None
    return round(statistics.median(vals), 2)


def _mean(vals: List[float]) -> Optional[float]:
    if not vals:
        return None
    return round(sum(vals) / len(vals), 2)


def compute_market_temperature(bonds: List[Dict[str, Any]]) -> Dict[str, Any]:
    prices = [float(b["price"]) for b in bonds if b.get("price") is not None]
    prems = [float(b["premium_rt"]) for b in bonds if b.get("premium_rt") is not None]
    dlows = [float(b["double_low"]) for b in bonds if b.get("double_low") is not None]
    vols = [float(b["volume"]) for b in bonds if b.get("volume") is not None]

    up_cnt = sum(1 for b in bonds if b.get("increase_rt") is not None and float(b["increase_rt"]) > 0)
    down_cnt = sum(1 for b in bonds if b.get("increase_rt") is not None and float(b["increase_rt"]) < 0)
    flat_cnt = len(bonds) - up_cnt - down_cnt

    # 折价唯一定义：转股溢价率 < 0%
    discount_cnt = sum(1 for b in bonds if b.get("premium_rt") is not None and float(b["premium_rt"]) < 0)
    low_price_cnt = sum(1 for b in bonds if b.get("price") is not None and float(b["price"]) < 110)
    high_price_cnt = sum(1 for b in bonds if b.get("price") is not None and float(b["price"]) >= 130)
    stock_rally_cnt = sum(1 for b in bonds if b.get("sincrease_rt") is not None and float(b["sincrease_rt"]) >= 5.0)
    total_vol_yi = round(sum(vols) / 10000.0, 2) if vols else 0.0

    med_price = _median(prices)
    med_prem = _median(prems)
    if med_price is None:
        temp_label = "暂无数据"
    elif med_price < 112:
        temp_label = "冰点/偏低估"
    elif med_price < 120:
        temp_label = "中性偏暖"
    elif med_price < 128:
        temp_label = "偏热/结构活跃"
    else:
        temp_label = "过热/注意溢价回撤"

    return {
        "total_count": len(bonds),
        "avg_price": _mean(prices),
        "median_price": med_price,
        "median_premium": med_prem,
        "median_double_low": _median(dlows),
        "up_count": up_cnt,
        "down_count": down_cnt,
        "flat_count": flat_cnt,
        "discount_count": discount_cnt,
        "low_price_count": low_price_cnt,
        "high_price_count": high_price_cnt,
        "stock_rally_count": stock_rally_cnt,
        "total_volume_yi": total_vol_yi,
        "temperature_label": temp_label,
    }


def _compare(val: Optional[float], op: str, target: Optional[float]) -> Optional[bool]:
    """严格区分 <= 与 <，用原值比较；缺失返回 None。"""
    if val is None or target is None or not op:
        return None
    if op == "<=":
        return val <= target
    if op == "<":
        return val < target
    if op == ">=":
        return val >= target
    if op == ">":
        return val > target
    return None


def evaluate_watchlist(watchlist_rows: List[Dict[str, Any]], bonds: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    核查个人关注池，严格按「已触发 / 未触发 / 不在表内」分类，
    同时返回原值、距目标价百分比、溢价率位置及强赎条款提示。
    """
    bond_map = {b["bond_id"]: b for b in bonds}
    triggered: List[Dict[str, Any]] = []
    watching: List[Dict[str, Any]] = []
    missing: List[Dict[str, Any]] = []

    for w in watchlist_rows:
        if not w.get("enabled", 1):
            continue
        bid = w["bond_id"]
        b = bond_map.get(bid)
        if not b:
            missing.append(
                {
                    **w,
                    "status": "missing",
                    "hit_reasons": [],
                    "distance_pct": None,
                    "bond": None,
                }
            )
            continue

        hit_reasons: List[str] = []
        has_quant_rule = False

        # 1. 价格条件
        if w.get("price_op") and w.get("price_target") is not None:
            has_quant_rule = True
            p_hit = _compare(b.get("price"), w["price_op"], float(w["price_target"]))
            if p_hit:
                hit_reasons.append(f"现价 {b['price']:.3f} {w['price_op']} {w['price_target']}")

        # 2. 溢价率条件（折价 q < 0% 或 q < X%）
        if w.get("premium_op") and w.get("premium_target") is not None:
            has_quant_rule = True
            q_hit = _compare(b.get("premium_rt"), w["premium_op"], float(w["premium_target"]))
            if q_hit:
                hit_reasons.append(f"溢价率 {b['premium_rt']:.2f}% {w['premium_op']} {w['premium_target']}%")

        # 3. 涨跌幅条件（如日涨跌幅 < -5%）
        if w.get("change_op") and w.get("change_target") is not None:
            has_quant_rule = True
            c_hit = _compare(b.get("increase_rt"), w["change_op"], float(w["change_target"]))
            if c_hit:
                hit_reasons.append(f"日涨跌幅 {b['increase_rt']:+.2f}% {w['change_op']} {w['change_target']}%")

        # 距离目标价百分比
        distance_pct = None
        if w.get("price_target") and b.get("price"):
            t = float(w["price_target"])
            if t > 0:
                distance_pct = round((float(b["price"]) - t) / t * 100.0, 2)

        # 到价不等于便宜：给出自动风险附注
        cautions: List[str] = []
        prem = b.get("premium_rt")
        if prem is not None and prem >= 45:
            cautions.append(f"高溢价({prem:.1f}%)，到价须核实溢价压缩空间，防锚定效应")
        if b.get("redeem_icon") in ("R", "O") or "强赎" in (b.get("redeem_status") or ""):
            cautions.append(f"条款提示：{b.get('redeem_status') or '强赎相关'}")

        item = {
            **w,
            "status": "triggered" if hit_reasons else "watching",
            "has_quant_rule": has_quant_rule,
            "hit_reasons": hit_reasons,
            "cautions": cautions,
            "distance_pct": distance_pct,
            "bond": b,
        }
        if hit_reasons:
            triggered.append(item)
        else:
            watching.append(item)

    # 已触发按距目标价由低到高排；未触发按最接近目标价排在前面
    watching.sort(key=lambda x: x["distance_pct"] if x["distance_pct"] is not None else 9999)

    return {
        "triggered": triggered,
        "watching": watching,
        "missing": missing,
        "counts": {
            "triggered": len(triggered),
            "watching": len(watching),
            "missing": len(missing),
        },
    }


def screen_stratified_bonds(bonds: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """
    分层选券（严格遵守个人投资哲学）：
    1. offensive（波段弹性进攻池）：剔除银行债、临期现金替代债(<0.8年)、死水低换手债；
       优选有实际成交、溢价合理、具备正股驱动与跟涨弹性的标的。
    2. defensive（强债底防守池）：单独分列，不与进攻名单混淆；低价/低债底溢价/高YTM。
    3. discount（折价榜）：唯一定义 premium_rt < 0%，按溢价率升序。
    4. double_low（活跃双低榜）：剔除银行与极低换手，按双低值升序。
    """
    offensive: List[Dict[str, Any]] = []
    defensive: List[Dict[str, Any]] = []
    discount: List[Dict[str, Any]] = []
    double_low: List[Dict[str, Any]] = []

    for b in bonds:
        price = b.get("price")
        prem = b.get("premium_rt")
        vol = b.get("volume") or 0.0
        turnover = b.get("turnover_rt") or 0.0
        year_left = b.get("year_left")
        dlow = b.get("double_low")
        is_bank = _is_bank_bond(b)
        is_redeeming = b.get("redeem_icon") in ("R",) or "已公告强赎" in (b.get("redeem_status") or "")

        if price is None:
            continue

        # 折价榜：严格 premium_rt < 0%
        if prem is not None and prem < 0:
            discount.append(b)

        # 强债底防守池（单独分列）
        if price <= 116 and (b.get("ytm_rt") is None or b.get("ytm_rt") > -1.0):
            if not is_redeeming:
                defensive.append(b)

        # 以下为进攻/双低候选，强制剔除银行债与临期现金替代债
        if is_bank:
            continue
        if year_left is not None and year_left < 0.8:
            continue
        if is_redeeming and prem is not None and prem > 5:
            continue

        # 波段弹性进攻池：要求实际成交额 >= 3000 万或换手 >= 3%，价格 108~165，溢价率 <= 40%
        if (vol >= 3000 or turnover >= 3.0) and 105 <= price <= 165 and (prem is not None and prem <= 40):
            # 弹性评分：低溢价 + 高换手 + 当日正股/转债活跃度
            elasticity = (
                max(0, 35 - prem) * 1.2
                + min(turnover, 30) * 1.1
                + max((b.get("sincrease_rt") or 0) * 2.0, -5)
                + max((b.get("increase_rt") or 0) * 1.5, -5)
            )
            item = dict(b)
            item["elasticity_score"] = round(elasticity, 1)
            offensive.append(item)

        # 活跃双低榜
        if dlow is not None and (vol >= 1500 or turnover >= 1.5) and not is_redeeming:
            double_low.append(b)

    offensive.sort(key=lambda x: x.get("elasticity_score", 0), reverse=True)
    defensive.sort(key=lambda x: (x.get("price") or 999, -(x.get("ytm_rt") or -99)))
    discount.sort(key=lambda x: x.get("premium_rt") if x.get("premium_rt") is not None else 999)
    double_low.sort(key=lambda x: x.get("double_low") if x.get("double_low") is not None else 999)

    return {
        "offensive": offensive[:30],
        "defensive": defensive[:25],
        "discount": discount[:30],
        "double_low": double_low[:30],
    }


def analyze_clauses_and_calendar(bonds: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    强赎与下修条款预警（专业投资者视角）：
    1. kill_premium_alerts：重点标「杀溢价风险」（公告强赎/强赎计数/高危接近强赎 + 正溢价率），
       同时评估「转股抛压（剩余规模/正股流通市值）」。
    2. adjust_watches：下修计数/提议/不下修承诺期观察（严格区分阶段，不把满足条件写成必下修）。
    3. calendar_notes：最后交易日 / 最后转股日 / 临近到期日（作为日历备忘，不作为核心避雷主卖点）。
    """
    kill_premium_alerts: List[Dict[str, Any]] = []
    adjust_watches: List[Dict[str, Any]] = []
    calendar_notes: List[Dict[str, Any]] = []

    for b in bonds:
        price = b.get("price")
        prem = b.get("premium_rt")
        sprice = b.get("sprice")
        f_price = b.get("force_redeem_price")
        redeem_icon = (b.get("redeem_icon") or "").upper()
        redeem_status = b.get("redeem_status") or ""
        adjust_status = b.get("adjust_status") or ""
        curr_amt = b.get("curr_iss_amt")
        float_mv = b.get("stock_float_mv")

        # 转股抛压占比 = 剩余规模 / 正股流通市值
        dilution_pct = None
        if curr_amt and float_mv and float_mv > 0:
            dilution_pct = round(curr_amt / float_mv * 100.0, 2)

        # 判断是否处于强赎相关状态
        near_force_redeem = bool(sprice and f_price and f_price > 0 and sprice >= f_price * 0.95)
        is_announced = redeem_icon == "R" or "已公告强赎" in redeem_status or "最后交易日" in redeem_status
        is_counting = (
            redeem_icon in ("O", "G", "B")
            or "至少还需" in redeem_status
            or "已满足" in redeem_status
            or "暂不行使" in redeem_status
            or "不提前赎回" in redeem_status
        )

        if is_announced or is_counting or near_force_redeem:
            # 杀溢价风险分级
            if is_announced and prem is not None and prem > 5:
                risk_level = "high"
                risk_note = f"已公告强赎且存在 {prem:.2f}% 正溢价，面临直接杀溢价向 0% 收敛风险"
            elif (is_counting or near_force_redeem) and prem is not None and prem > 12:
                risk_level = "high"
                risk_note = f"处于强赎计数/触发区且溢价高达 {prem:.2f}%，一旦公告强赎回撤极大"
            elif prem is not None and prem <= 2:
                risk_level = "low"
                risk_note = f"当前溢价 {prem:.2f}%（低/零溢价），无明显杀溢价风险；关注期权时间价值归零后的赔率退化"
            else:
                risk_level = "medium"
                risk_note = f"强赎计数/触发观察期，当前溢价 {prem:.2f}%，须防强赎预期压制溢价" if prem is not None else "强赎条款观察中"

            if dilution_pct is not None and dilution_pct >= 12:
                risk_note += f"；剩余规模占正股流通市值 {dilution_pct:.1f}%，转股抛压偏重"

            kill_premium_alerts.append(
                {
                    "bond_id": b["bond_id"],
                    "bond_nm": b["bond_nm"],
                    "stock_nm": b.get("stock_nm"),
                    "price": price,
                    "premium_rt": prem,
                    "sprice": sprice,
                    "force_redeem_price": f_price,
                    "curr_iss_amt": curr_amt,
                    "dilution_pct": dilution_pct,
                    "redeem_status": redeem_status or ("正股接近/超过强赎触发价" if near_force_redeem else ""),
                    "risk_level": risk_level,
                    "risk_note": risk_note,
                }
            )

        # 下修观察
        if adjust_status or (sprice and b.get("convert_price") and b["convert_price"] > 0 and sprice / b["convert_price"] <= 0.85):
            stage = "计数/触发区（不代表必下修）"
            if "不下修" in adjust_status or "不向下修正" in adjust_status:
                stage = "明确承诺不下修期"
            elif "提议" in adjust_status or "董事会" in adjust_status:
                stage = "董事会已提议（待股东会2/3通过）"
            elif "股东" in adjust_status or "通过" in adjust_status:
                stage = "股东会表决/已通过"
            adjust_watches.append(
                {
                    "bond_id": b["bond_id"],
                    "bond_nm": b["bond_nm"],
                    "stock_nm": b.get("stock_nm"),
                    "price": price,
                    "premium_rt": prem,
                    "sprice": sprice,
                    "convert_price": b.get("convert_price"),
                    "stage": stage,
                    "adjust_status": adjust_status or "正股低于转股价85%参考线，须核查正式下修计数与不下修承诺期",
                }
            )

        # 日历备忘（最后交易日 / 最后转股日 / 0.5年内到期）
        if b.get("last_trade_dt") or b.get("redeem_dt") or (b.get("year_left") is not None and b["year_left"] <= 0.5):
            calendar_notes.append(
                {
                    "bond_id": b["bond_id"],
                    "bond_nm": b["bond_nm"],
                    "price": price,
                    "premium_rt": prem,
                    "last_trade_dt": b.get("last_trade_dt") or "",
                    "last_convert_dt": b.get("last_convert_dt") or b.get("redeem_dt") or "",
                    "maturity_dt": b.get("maturity_dt") or "",
                    "year_left": b.get("year_left"),
                    "note": "日历备忘：请分别核对最后交易日、最后转股日及到期兑付摘牌公告（沪深计税口径不同）",
                }
            )

    risk_order = {"high": 0, "medium": 1, "low": 2}
    kill_premium_alerts.sort(
        key=lambda x: (risk_order.get(x["risk_level"], 9), -(x["premium_rt"] if x["premium_rt"] is not None else -999))
    )
    adjust_watches.sort(key=lambda x: x.get("price") or 999)
    calendar_notes.sort(key=lambda x: x.get("last_trade_dt") or x.get("maturity_dt") or "9999-99-99")

    return {
        "kill_premium_alerts": kill_premium_alerts[:40],
        "adjust_watches": adjust_watches[:40],
        "calendar_notes": calendar_notes[:40],
    }
