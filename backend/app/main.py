import json
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.database import db_session, get_all_settings, init_db, update_settings
from app.schemas import (
    MarkdownImportRequest,
    SettingsUpdateRequest,
    TestNotifyRequest,
    WatchlistItemCreate,
    WatchlistItemUpdate,
)
from app.services.analyzer import (
    analyze_clauses_and_calendar,
    compute_market_temperature,
    evaluate_watchlist,
    screen_stratified_bonds,
)
from app.services.md_importer import parse_markdown_watchlist
from app.services.notifier import send_notifications
from app.services.pipeline import is_pipeline_running, run_daily_collection

scheduler = BackgroundScheduler(timezone="Asia/Shanghai")


def _refresh_scheduler() -> None:
    settings = get_all_settings()
    if scheduler.get_job("daily_cb_collect"):
        scheduler.remove_job("daily_cb_collect")
    if settings.get("schedule_enabled", True):
        cron_expr = str(settings.get("schedule_cron") or "15 15 * * 1-5").strip()
        try:
            trigger = CronTrigger.from_crontab(cron_expr, timezone="Asia/Shanghai")
            scheduler.add_job(
                run_daily_collection,
                trigger=trigger,
                kwargs={"trigger_type": "scheduled", "send_notify": True},
                id="daily_cb_collect",
                replace_existing=True,
            )
        except Exception:
            pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    scheduler.start()
    _refresh_scheduler()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="CB Radar API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_snapshot_and_bonds(snapshot_id: Optional[int] = None):
    with db_session() as conn:
        if snapshot_id is not None:
            snap = conn.execute("SELECT * FROM snapshots WHERE id = ?", (snapshot_id,)).fetchone()
        else:
            snap = conn.execute("SELECT * FROM snapshots ORDER BY id DESC LIMIT 1").fetchone()
        if not snap:
            return None, []
        bonds = [
            dict(r)
            for r in conn.execute("SELECT * FROM bonds WHERE snapshot_id = ?", (snap["id"],)).fetchall()
        ]
        snap_dict = dict(snap)
        snap_dict["summary"] = json.loads(snap_dict.get("summary_json") or "{}")
        return snap_dict, bonds


@app.get("/api/health")
def health():
    job = scheduler.get_job("daily_cb_collect")
    return {
        "status": "ok",
        "pipeline_running": is_pipeline_running(),
        "next_run_time": job.next_run_time.isoformat() if (job and job.next_run_time) else None,
    }


@app.get("/api/snapshots")
def list_snapshots(limit: int = Query(default=30, ge=1, le=100)):
    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, trade_date, captured_at, source, is_complete, total_bonds, summary_json "
            "FROM snapshots ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["summary"] = json.loads(d.pop("summary_json") or "{}")
        result.append(d)
    return {"snapshots": result}


@app.post("/api/collect/run")
def trigger_collect(background_tasks: BackgroundTasks, sync: bool = False, notify: bool = False):
    if is_pipeline_running():
        return {"ok": False, "message": "采集任务正在运行中，请稍候。"}
    if sync:
        return run_daily_collection(trigger_type="manual", send_notify=notify)
    background_tasks.add_task(run_daily_collection, "manual", notify)
    return {"ok": True, "message": "已启动后台采集任务，约 10~25 秒完成，可稍后刷新查看。"}


@app.get("/api/dashboard")
def get_dashboard(snapshot_id: Optional[int] = None):
    snap, bonds = _get_snapshot_and_bonds(snapshot_id)
    with db_session() as conn:
        wl_rows = [dict(r) for r in conn.execute("SELECT * FROM watchlist ORDER BY id ASC").fetchall()]
        hot_rows = []
        rally_rows = []
        if snap:
            hot_rows = [
                {
                    **dict(r),
                    "matched_bonds": json.loads(r["matched_bonds_json"] or "[]"),
                }
                for r in conn.execute(
                    "SELECT * FROM hot_themes WHERE snapshot_id = ? ORDER BY rank_no ASC", (snap["id"],)
                ).fetchall()
            ]
            rally_rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM rally_news WHERE snapshot_id = ? ORDER BY stock_pct DESC", (snap["id"],)
                ).fetchall()
            ]

    if not snap:
        return {
            "has_data": False,
            "snapshot": None,
            "temperature": None,
            "watchlist": {"triggered": [], "watching": wl_rows, "missing": [], "counts": {"triggered": 0, "watching": len(wl_rows), "missing": 0}},
            "clauses": {"kill_premium_alerts": [], "adjust_watches": [], "calendar_notes": []},
            "hot_themes": [],
            "rally_news": [],
            "pipeline_running": is_pipeline_running(),
        }

    temp = snap["summary"] or compute_market_temperature(bonds)
    watch_eval = evaluate_watchlist(wl_rows, bonds)
    clauses = analyze_clauses_and_calendar(bonds)
    return {
        "has_data": True,
        "snapshot": {k: v for k, v in snap.items() if k != "summary_json"},
        "temperature": temp,
        "watchlist": watch_eval,
        "clauses": clauses,
        "hot_themes": hot_rows,
        "rally_news": rally_rows,
        "all_bonds": [{k: v for k, v in b.items() if k != "raw_json"} for b in bonds],
        "pipeline_running": is_pipeline_running(),
    }


@app.get("/api/screener")
def get_screener(
    snapshot_id: Optional[int] = None,
    tab: str = Query(default="offensive"),
    q: str = Query(default=""),
    max_price: Optional[float] = None,
    max_premium: Optional[float] = None,
    min_turnover: Optional[float] = None,
):
    snap, bonds = _get_snapshot_and_bonds(snapshot_id)
    if not snap:
        return {"has_data": False, "snapshot": None, "groups": {}, "all_bonds": []}

    groups = screen_stratified_bonds(bonds)
    filtered = bonds
    if q.strip():
        kw = q.strip().lower()
        filtered = [
            b
            for b in filtered
            if kw in (b.get("bond_id") or "").lower()
            or kw in (b.get("bond_nm") or "").lower()
            or kw in (b.get("stock_nm") or "").lower()
            or kw in (b.get("industry") or "").lower()
            or kw in (b.get("concepts") or "").lower()
        ]
    if max_price is not None:
        filtered = [b for b in filtered if b.get("price") is not None and b["price"] <= max_price]
    if max_premium is not None:
        filtered = [b for b in filtered if b.get("premium_rt") is not None and b["premium_rt"] <= max_premium]
    if min_turnover is not None:
        filtered = [b for b in filtered if b.get("turnover_rt") is not None and b["turnover_rt"] >= min_turnover]

    filtered.sort(key=lambda x: x.get("double_low") if x.get("double_low") is not None else 999)

    return {
        "has_data": True,
        "snapshot": {k: v for k, v in snap.items() if k != "summary_json"},
        "groups": groups,
        "all_bonds": filtered[:200],
    }


@app.get("/api/clauses")
def get_clauses(snapshot_id: Optional[int] = None):
    snap, bonds = _get_snapshot_and_bonds(snapshot_id)
    if not snap:
        return {"has_data": False, "kill_premium_alerts": [], "adjust_watches": [], "calendar_notes": []}
    return {"has_data": True, "snapshot": {k: v for k, v in snap.items() if k != "summary_json"}, **analyze_clauses_and_calendar(bonds)}


@app.get("/api/hotspots")
def get_hotspots(snapshot_id: Optional[int] = None):
    snap, _ = _get_snapshot_and_bonds(snapshot_id)
    if not snap:
        return {"has_data": False, "hot_themes": []}
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM hot_themes WHERE snapshot_id = ? ORDER BY rank_no ASC", (snap["id"],)
        ).fetchall()
    themes = [{**dict(r), "matched_bonds": json.loads(r["matched_bonds_json"] or "[]")} for r in rows]
    return {"has_data": True, "snapshot": {k: v for k, v in snap.items() if k != "summary_json"}, "hot_themes": themes}


@app.get("/api/rally")
def get_rally(snapshot_id: Optional[int] = None):
    snap, _ = _get_snapshot_and_bonds(snapshot_id)
    if not snap:
        return {"has_data": False, "rally_news": []}
    with db_session() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM rally_news WHERE snapshot_id = ? ORDER BY stock_pct DESC", (snap["id"],)
            ).fetchall()
        ]
    return {"has_data": True, "snapshot": {k: v for k, v in snap.items() if k != "summary_json"}, "rally_news": rows}


@app.get("/api/watchlist")
def get_watchlist(snapshot_id: Optional[int] = None):
    snap, bonds = _get_snapshot_and_bonds(snapshot_id)
    with db_session() as conn:
        wl_rows = [dict(r) for r in conn.execute("SELECT * FROM watchlist ORDER BY id ASC").fetchall()]
    evaluated = evaluate_watchlist(wl_rows, bonds) if snap else {
        "triggered": [],
        "watching": [{**w, "status": "watching", "hit_reasons": [], "cautions": [], "distance_pct": None, "bond": None} for w in wl_rows],
        "missing": [],
        "counts": {"triggered": 0, "watching": len(wl_rows), "missing": 0},
    }
    return {
        "has_data": bool(snap),
        "snapshot": {k: v for k, v in snap.items() if k != "summary_json"} if snap else None,
        "items": wl_rows,
        **evaluated,
    }


@app.post("/api/watchlist")
def create_watchlist_item(item: WatchlistItemCreate):
    now = datetime.now().isoformat(timespec="seconds")
    bond_nm = "澳弘转债" if item.bond_id.strip() == "111024" else item.bond_nm.strip()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO watchlist(
                bond_id, bond_nm, price_op, price_target, premium_op, premium_target,
                change_op, change_target, watch_type, tags, notes, enabled, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(bond_id) DO UPDATE SET
                bond_nm=excluded.bond_nm,
                price_op=excluded.price_op,
                price_target=excluded.price_target,
                premium_op=excluded.premium_op,
                premium_target=excluded.premium_target,
                change_op=excluded.change_op,
                change_target=excluded.change_target,
                watch_type=excluded.watch_type,
                tags=excluded.tags,
                notes=excluded.notes,
                enabled=excluded.enabled,
                updated_at=excluded.updated_at
            """,
            (
                item.bond_id.strip(),
                bond_nm,
                item.price_op,
                item.price_target,
                item.premium_op,
                item.premium_target,
                item.change_op,
                item.change_target,
                item.watch_type,
                item.tags.strip(),
                item.notes.strip(),
                1 if item.enabled else 0,
                now,
                now,
            ),
        )
    return {"ok": True}


@app.put("/api/watchlist/{bond_id}")
def update_watchlist_item(bond_id: str, patch: WatchlistItemUpdate):
    data = patch.model_dump(exclude_unset=True)
    if not data:
        return {"ok": True}
    if "enabled" in data:
        data["enabled"] = 1 if data["enabled"] else 0
    data["updated_at"] = datetime.now().isoformat(timespec="seconds")
    cols = ", ".join([f"{k}=?" for k in data.keys()])
    vals = list(data.values()) + [bond_id]
    with db_session() as conn:
        cur = conn.execute(f"UPDATE watchlist SET {cols} WHERE bond_id=?", vals)
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="关注标的未找到")
    return {"ok": True}


@app.delete("/api/watchlist/{bond_id}")
def delete_watchlist_item(bond_id: str):
    with db_session() as conn:
        conn.execute("DELETE FROM watchlist WHERE bond_id=?", (bond_id,))
    return {"ok": True}


@app.post("/api/watchlist/import-markdown")
def import_watchlist_markdown(req: MarkdownImportRequest):
    parsed = parse_markdown_watchlist(req.markdown)
    if not parsed:
        raise HTTPException(status_code=400, detail="未在 Markdown 中解析到有效的可转债规则表格行（需包含 6 位债券代码）")
    now = datetime.now().isoformat(timespec="seconds")
    imported = 0
    with db_session() as conn:
        for item in parsed:
            sql = (
                """
                INSERT INTO watchlist(
                    bond_id, bond_nm, price_op, price_target, premium_op, premium_target,
                    change_op, change_target, watch_type, tags, notes, enabled, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT(bond_id) DO UPDATE SET
                    bond_nm=excluded.bond_nm,
                    price_op=excluded.price_op,
                    price_target=excluded.price_target,
                    premium_op=excluded.premium_op,
                    premium_target=excluded.premium_target,
                    change_op=excluded.change_op,
                    change_target=excluded.change_target,
                    watch_type=excluded.watch_type,
                    tags=excluded.tags,
                    notes=excluded.notes,
                    updated_at=excluded.updated_at
                """
                if req.overwrite_existing
                else """
                INSERT OR IGNORE INTO watchlist(
                    bond_id, bond_nm, price_op, price_target, premium_op, premium_target,
                    change_op, change_target, watch_type, tags, notes, enabled, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """
            )
            conn.execute(
                sql,
                (
                    item["bond_id"],
                    item["bond_nm"],
                    item["price_op"],
                    item["price_target"],
                    item["premium_op"],
                    item["premium_target"],
                    item["change_op"],
                    item["change_target"],
                    item["watch_type"],
                    item["tags"],
                    item["notes"],
                    now,
                    now,
                ),
            )
            imported += 1
    return {"ok": True, "imported": imported, "items": parsed}


@app.get("/api/settings")
def get_settings_api():
    s = get_all_settings()
    job = scheduler.get_job("daily_cb_collect")
    return {
        "settings": s,
        "next_run_time": job.next_run_time.isoformat() if (job and job.next_run_time) else None,
    }


@app.put("/api/settings")
def update_settings_api(req: SettingsUpdateRequest):
    updated = update_settings(req.settings)
    _refresh_scheduler()
    job = scheduler.get_job("daily_cb_collect")
    return {
        "ok": True,
        "settings": updated,
        "next_run_time": job.next_run_time.isoformat() if (job and job.next_run_time) else None,
    }


@app.post("/api/settings/test-notify")
def test_notify_api(req: TestNotifyRequest):
    settings = get_all_settings()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    body = f"### CB Radar 推送连通性测试\n\n- 时间：{now_str}\n- 状态：配置生效，每日收盘后将自动发送可转债关注池触发、强赎预警与 A 股热点映射摘要。"
    return send_notifications(settings, "CB Radar 推送测试", body, channel=req.channel)


@app.get("/api/logs")
def get_task_logs(limit: int = Query(default=20, ge=1, le=100)):
    with db_session() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM task_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
    return {"logs": rows}
