import os
import sqlite3
import json
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, Optional

DATA_DIR = os.environ.get("CB_DATA_DIR", "/app/data")
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "cb_radar.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def db_session():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


DEFAULT_SETTINGS: Dict[str, Any] = {
    "jisilu_cookie": os.environ.get("JISILU_COOKIE", ""),
    "schedule_enabled": True,
    "schedule_cron": "0 16 * * 1-5",  # 每个交易日 16:00 主收盘采集与大涨归因
    "rally_threshold_pct": 5.0,
    "notify_feishu_webhook": os.environ.get("NOTIFY_FEISHU_WEBHOOK", ""),
    "notify_wecom_webhook": os.environ.get("NOTIFY_WECOM_WEBHOOK", ""),
    "notify_dingtalk_webhook": os.environ.get("NOTIFY_DINGTALK_WEBHOOK", ""),
    "notify_pushplus_token": os.environ.get("NOTIFY_PUSHPLUS_TOKEN", ""),
    "notify_serverchan_key": os.environ.get("NOTIFY_SERVERCHAN_KEY", ""),
    "notify_custom_webhook": os.environ.get("NOTIFY_CUSTOM_WEBHOOK", ""),
    "notify_smtp_host": os.environ.get("NOTIFY_SMTP_HOST", ""),
    "notify_smtp_port": int(os.environ.get("NOTIFY_SMTP_PORT", "465")),
    "notify_smtp_user": os.environ.get("NOTIFY_SMTP_USER", ""),
    "notify_smtp_pass": os.environ.get("NOTIFY_SMTP_PASS", ""),
    "notify_smtp_to": os.environ.get("NOTIFY_SMTP_TO", ""),
    "notify_on_daily_run": True,
}


def init_db() -> None:
    with db_session() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_date TEXT NOT NULL,
                captured_at TEXT NOT NULL,
                source TEXT NOT NULL,
                is_complete INTEGER NOT NULL DEFAULT 1,
                total_bonds INTEGER NOT NULL DEFAULT 0,
                summary_json TEXT NOT NULL DEFAULT '{}'
            );

            CREATE INDEX IF NOT EXISTS idx_snapshots_date ON snapshots(trade_date DESC, id DESC);

            CREATE TABLE IF NOT EXISTS bonds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_id INTEGER NOT NULL,
                bond_id TEXT NOT NULL,
                bond_nm TEXT NOT NULL,
                stock_id TEXT,
                stock_nm TEXT,
                price REAL,
                increase_rt REAL,
                sprice REAL,
                sincrease_rt REAL,
                convert_price REAL,
                convert_value REAL,
                premium_rt REAL,
                bond_value REAL,
                bond_premium_rt REAL,
                double_low REAL,
                curr_iss_amt REAL,
                volume REAL,
                turnover_rt REAL,
                year_left REAL,
                ytm_rt REAL,
                rating_cd TEXT,
                force_redeem_price REAL,
                put_convert_price REAL,
                redeem_icon TEXT,
                redeem_dt TEXT,
                redeem_flag TEXT,
                redeem_status TEXT,
                adjust_status TEXT,
                maturity_dt TEXT,
                last_trade_dt TEXT,
                last_convert_dt TEXT,
                industry TEXT,
                concepts TEXT,
                stock_float_mv REAL,
                raw_json TEXT,
                FOREIGN KEY(snapshot_id) REFERENCES snapshots(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_bonds_snapshot ON bonds(snapshot_id);
            CREATE INDEX IF NOT EXISTS idx_bonds_code ON bonds(snapshot_id, bond_id);

            CREATE TABLE IF NOT EXISTS watchlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bond_id TEXT NOT NULL UNIQUE,
                bond_nm TEXT NOT NULL,
                price_op TEXT DEFAULT '',       -- '<=' | '<' | ''
                price_target REAL,
                premium_op TEXT DEFAULT '',     -- '<' | '<=' | ''
                premium_target REAL,            -- 百分比数值，如 0 表示 0%，2 表示 2%
                change_op TEXT DEFAULT '',      -- '<' | '<=' | '>' | ''
                change_target REAL,             -- 涨跌幅百分比，如 -5
                watch_type TEXT DEFAULT 'price', -- price | premium | clause | theme | support
                tags TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS hot_themes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_id INTEGER NOT NULL,
                rank_no INTEGER NOT NULL,
                theme_code TEXT,
                theme_name TEXT NOT NULL,
                change_pct REAL,
                turnover_yi REAL,
                up_count INTEGER,
                down_count INTEGER,
                lead_stock_nm TEXT,
                lead_stock_pct REAL,
                summary TEXT,
                matched_bonds_json TEXT NOT NULL DEFAULT '[]',
                source_url TEXT,
                FOREIGN KEY(snapshot_id) REFERENCES snapshots(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_hot_themes_snapshot ON hot_themes(snapshot_id);

            CREATE TABLE IF NOT EXISTS rally_news (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_id INTEGER NOT NULL,
                bond_id TEXT NOT NULL,
                bond_nm TEXT NOT NULL,
                stock_id TEXT,
                stock_nm TEXT,
                stock_pct REAL,
                bond_pct REAL,
                price REAL,
                premium_rt REAL,
                source_category TEXT NOT NULL,  -- '1_intraday' | '2_sector' | '3_old_clue' | '4_unverified'
                source_name TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT,
                url TEXT,
                published_at TEXT,
                FOREIGN KEY(snapshot_id) REFERENCES snapshots(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_rally_news_snapshot ON rally_news(snapshot_id);

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS task_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                trigger_type TEXT NOT NULL,     -- 'scheduled' | 'manual'
                status TEXT NOT NULL,           -- 'running' | 'success' | 'partial' | 'failed'
                message TEXT,
                snapshot_id INTEGER
            );
            """
        )
        now = datetime.now().isoformat(timespec="seconds")
        for k, v in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                (k, json.dumps(v, ensure_ascii=False), now),
            )


def get_all_settings() -> Dict[str, Any]:
    with db_session() as conn:
        rows = conn.execute("SELECT key, value_json FROM settings").fetchall()
    result = dict(DEFAULT_SETTINGS)
    for row in rows:
        try:
            result[row["key"]] = json.loads(row["value_json"])
        except Exception:
            result[row["key"]] = row["value_json"]
    return result


def get_setting(key: str, default: Any = None) -> Any:
    settings = get_all_settings()
    return settings.get(key, default)


def update_settings(patch: Dict[str, Any]) -> Dict[str, Any]:
    now = datetime.now().isoformat(timespec="seconds")
    with db_session() as conn:
        for k, v in patch.items():
            if k in DEFAULT_SETTINGS:
                conn.execute(
                    """
                    INSERT INTO settings(key, value_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=excluded.updated_at
                    """,
                    (k, json.dumps(v, ensure_ascii=False), now),
                )
    return get_all_settings()
