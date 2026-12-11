import smtplib
from email.mime.text import MIMEText
from email.header import Header
from typing import Any, Dict, List

import httpx


def build_daily_digest_markdown(
    trade_date: str,
    temp: Dict[str, Any],
    watch_eval: Dict[str, Any],
    clauses: Dict[str, Any],
    hot_themes: List[Dict[str, Any]],
    rally_news: List[Dict[str, Any]],
) -> str:
    lines = [
        f"## 可转债每日情报（{trade_date}）",
        "",
        f"**市场温度**：{temp.get('temperature_label', '-')} | "
        f"中位价 **{temp.get('median_price', '-')}** | "
        f"中位溢价 **{temp.get('median_premium', '-')}%** | "
        f"折价(q<0) **{temp.get('discount_count', 0)}** 只 | "
        f"涨/跌 **{temp.get('up_count', 0)}/{temp.get('down_count', 0)}**",
        "",
    ]

    triggered = watch_eval.get("triggered") or []
    lines.append(f"### 1. 个人关注池触发（{len(triggered)} 只）")
    if triggered:
        for item in triggered[:10]:
            b = item.get("bond") or {}
            reasons = "；".join(item.get("hit_reasons") or [])
            lines.append(
                f"- **{item['bond_nm']}({item['bond_id']})**：现价 {b.get('price')} / 溢价 {b.get('premium_rt')}% — {reasons}"
            )
    else:
        lines.append("- 今日暂无量化条件触发。")
    lines.append("")

    high_risk = [c for c in (clauses.get("kill_premium_alerts") or []) if c.get("risk_level") == "high"]
    lines.append(f"### 2. 强赎杀溢价高危预警（{len(high_risk)} 只）")
    if high_risk:
        for c in high_risk[:6]:
            lines.append(f"- **{c['bond_nm']}({c['bond_id']})**：现价 {c.get('price')} / 溢价 {c.get('premium_rt')}% — {c.get('risk_note')}")
    else:
        lines.append("- 今日无高溢价强赎高危预警。")
    lines.append("")

    lines.append(f"### 3. A股领涨热点 & 关联转债（Top 5）")
    if hot_themes:
        for th in hot_themes[:5]:
            mb = th.get("matched_bonds") or []
            top_b = "、".join([f"{x['bond_nm']}({x.get('premium_rt')}%)" for x in mb[:3]]) if mb else "暂无匹配转债"
            lines.append(f"- **{th['theme_name']}**（{th.get('change_pct', 0):+.2f}%）：{top_b}")
    else:
        lines.append("- 暂无热点数据。")
    lines.append("")

    lines.append(f"### 4. 正股大涨(>5%)归因（{len(rally_news)} 只）")
    if rally_news:
        for r in rally_news[:6]:
            lines.append(
                f"- **{r['bond_nm']} / {r['stock_nm']}**（正股 {r.get('stock_pct', 0):+.2f}%）：{r.get('title')}"
            )
    else:
        lines.append("- 今日无正股大涨 >5% 转债。")

    lines.append("")
    lines.append("> 以上数据自动采集自公开市场接口，仅供研究参考，不构成投资建议。")
    return "\n".join(lines)


def send_notifications(settings: Dict[str, Any], title: str, markdown_body: str, channel: str = "all") -> Dict[str, Any]:
    results: Dict[str, Any] = {}

    with httpx.Client(timeout=12.0) as client:
        # 1. 飞书机器人
        feishu_url = (settings.get("notify_feishu_webhook") or "").strip()
        if feishu_url and channel in ("all", "feishu"):
            try:
                r = client.post(
                    feishu_url,
                    json={
                        "msg_type": "interactive",
                        "card": {
                            "header": {"title": {"tag": "plain_text", "content": title}, "template": "blue"},
                            "elements": [{"tag": "markdown", "content": markdown_body}],
                        },
                    },
                )
                results["feishu"] = {"ok": r.status_code == 200, "status": r.status_code}
            except Exception as e:
                results["feishu"] = {"ok": False, "error": str(e)}

        # 2. 企业微信机器人
        wecom_url = (settings.get("notify_wecom_webhook") or "").strip()
        if wecom_url and channel in ("all", "wecom"):
            try:
                r = client.post(wecom_url, json={"msgtype": "markdown", "markdown": {"content": markdown_body[:3800]}})
                results["wecom"] = {"ok": r.status_code == 200, "status": r.status_code}
            except Exception as e:
                results["wecom"] = {"ok": False, "error": str(e)}

        # 3. 钉钉机器人
        ding_url = (settings.get("notify_dingtalk_webhook") or "").strip()
        if ding_url and channel in ("all", "dingtalk"):
            try:
                r = client.post(
                    ding_url,
                    json={"msgtype": "markdown", "markdown": {"title": title, "text": markdown_body}},
                )
                results["dingtalk"] = {"ok": r.status_code == 200, "status": r.status_code}
            except Exception as e:
                results["dingtalk"] = {"ok": False, "error": str(e)}

        # 4. PushPlus（个人微信推送）
        pp_token = (settings.get("notify_pushplus_token") or "").strip()
        if pp_token and channel in ("all", "pushplus"):
            try:
                r = client.post(
                    "https://www.pushplus.plus/send",
                    json={"token": pp_token, "title": title, "content": markdown_body, "template": "markdown"},
                )
                results["pushplus"] = {"ok": r.status_code == 200, "status": r.status_code}
            except Exception as e:
                results["pushplus"] = {"ok": False, "error": str(e)}

        # 5. Server酱（个人微信推送）
        sc_key = (settings.get("notify_serverchan_key") or "").strip()
        if sc_key and channel in ("all", "serverchan"):
            try:
                r = client.post(
                    f"https://sctapi.ftqq.com/{sc_key}.send",
                    data={"title": title, "desp": markdown_body},
                )
                results["serverchan"] = {"ok": r.status_code == 200, "status": r.status_code}
            except Exception as e:
                results["serverchan"] = {"ok": False, "error": str(e)}

        # 6. 自定义 Webhook
        custom_url = (settings.get("notify_custom_webhook") or "").strip()
        if custom_url and channel in ("all", "custom"):
            try:
                r = client.post(custom_url, json={"title": title, "content": markdown_body})
                results["custom"] = {"ok": r.status_code < 300, "status": r.status_code}
            except Exception as e:
                results["custom"] = {"ok": False, "error": str(e)}

    # 7. SMTP 邮件
    smtp_host = (settings.get("notify_smtp_host") or "").strip()
    smtp_user = (settings.get("notify_smtp_user") or "").strip()
    smtp_pass = (settings.get("notify_smtp_pass") or "").strip()
    smtp_to = (settings.get("notify_smtp_to") or "").strip()
    if smtp_host and smtp_user and smtp_pass and smtp_to and channel in ("all", "smtp"):
        try:
            port = int(settings.get("notify_smtp_port") or 465)
            msg = MIMEText(markdown_body, "plain", "utf-8")
            msg["Subject"] = Header(title, "utf-8")
            msg["From"] = smtp_user
            msg["To"] = smtp_to
            if port == 465:
                with smtplib.SMTP_SSL(smtp_host, port, timeout=12) as server:
                    server.login(smtp_user, smtp_pass)
                    server.sendmail(smtp_user, [x.strip() for x in smtp_to.split(",") if x.strip()], msg.as_string())
            else:
                with smtplib.SMTP(smtp_host, port, timeout=12) as server:
                    server.starttls()
                    server.login(smtp_user, smtp_pass)
                    server.sendmail(smtp_user, [x.strip() for x in smtp_to.split(",") if x.strip()], msg.as_string())
            results["smtp"] = {"ok": True}
        except Exception as e:
            results["smtp"] = {"ok": False, "error": str(e)}

    if not results:
        return {"sent": False, "message": "未配置任何启用的推送渠道", "channels": {}}
    return {"sent": True, "channels": results}
