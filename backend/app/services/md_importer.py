import re
from typing import Any, Dict, List


def parse_markdown_watchlist(markdown: str) -> List[Dict[str, Any]]:
    """
    解析用户的《可转债个人关注规则.md》风格 Markdown 表格：
    支持形如：| 金田转债 | 113046 | B≤105，博弈正股拉升；原日涨跌幅严格<-5%的关注条件保留 |
    自动提取：
    - 债券代码（6位数字）与名称（自动纠偏 111024 -> 澳弘转债）
    - 价格条件（B≤125 / B<130 / 134元以下等，严格区分 <= 与 <）
    - 溢价率条件（q<0 / q<2% / q<10%）
    - 涨跌幅条件（日涨跌幅<-5% / 跌幅>5%）
    - 观察类型（price / premium / clause / support / theme）与原始备注
    """
    items_by_code: Dict[str, Dict[str, Any]] = {}

    for line in markdown.splitlines():
        line = line.strip()
        if not line.startswith("|") or line.startswith("|---") or line.startswith("| ---"):
            continue
        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) < 3:
            continue

        # 查找 6 位数字债券代码列
        code = ""
        name = ""
        desc = ""
        if re.fullmatch(r"\d{6}", cols[1]):
            name = re.sub(r"（.*?）|\(.*?\)", "", cols[0]).strip()
            code = cols[1]
            desc = " | ".join(cols[2:]).strip()
        elif re.fullmatch(r"\d{6}", cols[0]):
            code = cols[0]
            name = re.sub(r"（.*?）|\(.*?\)", "", cols[1]).strip()
            desc = " | ".join(cols[2:]).strip()
        else:
            continue

        if code == "111024":
            name = "澳弘转债"

        clean_desc = desc.replace("**", "")

        # 1. 解析价格条件：优先匹配明确标注 B≤ / B<= / B<
        price_op = ""
        price_target = None
        m_price = re.search(r"B\s*(<=|≤|<)\s*(\d+(?:\.\d+)?)", clean_desc, re.IGNORECASE)
        if m_price:
            raw_op = m_price.group(1)
            price_op = "<" if raw_op == "<" else "<="
            price_target = float(m_price.group(2))

        # 2. 解析溢价率条件：q<0 / q<=2% / 溢价率<10%
        premium_op = ""
        premium_target = None
        m_prem = re.search(r"(?:q|溢价率)\s*(<=|≤|<)\s*(-?\d+(?:\.\d+)?)\s*%?", clean_desc, re.IGNORECASE)
        if m_prem:
            raw_op = m_prem.group(1)
            premium_op = "<" if raw_op == "<" else "<="
            premium_target = float(m_prem.group(2))

        # 3. 解析涨跌幅条件：日涨跌幅<-5% / <-5%
        change_op = ""
        change_target = None
        m_chg = re.search(r"(?:涨跌幅|跌幅)\s*(?:严格)?\s*(<=|≤|<)\s*(-?\d+(?:\.\d+)?)\s*%", clean_desc)
        if m_chg:
            raw_op = m_chg.group(1)
            change_op = "<" if raw_op == "<" else "<="
            change_target = float(m_chg.group(2))

        # 4. 推断观察类型与标签
        watch_type = "price"
        if not price_target and premium_target is not None:
            watch_type = "premium"
        elif "下修" in clean_desc and not price_target:
            watch_type = "clause"
        elif "支撑位" in clean_desc and not price_target:
            watch_type = "support"
        elif not price_target and premium_target is None:
            watch_type = "theme"

        tags = []
        for kw in ("固态电池", "PCB", "算力", "机器人", "医药", "药房", "高股息", "锂电", "化工", "下修", "到期", "折价", "摊大饼"):
            if kw in clean_desc:
                tags.append(kw)

        # 若同一份文档下方有历史表，只保留首次出现的「当前有效总表」记录
        if code not in items_by_code:
            items_by_code[code] = {
                "bond_id": code,
                "bond_nm": name or code,
                "price_op": price_op,
                "price_target": price_target,
                "premium_op": premium_op,
                "premium_target": premium_target,
                "change_op": change_op,
                "change_target": change_target,
                "watch_type": watch_type,
                "tags": ",".join(tags),
                "notes": clean_desc[:300],
                "enabled": True,
            }

    return list(items_by_code.values())
