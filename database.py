"""
database.py — SQLite database schema & CRUD helpers.
Creates and manages all tables for the Affiliate Marketing Bot.
"""

import sqlite3
from datetime import datetime, date
from contextlib import contextmanager
from config import DB_PATH, logger


# ── Connection helper ────────────────────────────────────────
@contextmanager
def get_db():
    """Yield a sqlite3 connection with row_factory set."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ── Schema initialisation ───────────────────────────────────
def init_db():
    """Create all tables if they don't exist."""
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS posted_products (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name    TEXT    NOT NULL,
                category        TEXT,
                price           REAL,
                affiliate_link  TEXT,
                pinterest_title TEXT,
                description     TEXT,
                instagram_caption TEXT,
                twitter_caption TEXT,
                image_path      TEXT,
                created_at      TEXT    DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS daily_logs (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id  INTEGER,
                platform    TEXT    NOT NULL,  -- pinterest / instagram / twitter
                status      TEXT    NOT NULL,  -- success / failed
                error_msg   TEXT,
                posted_at   TEXT    DEFAULT (datetime('now')),
                FOREIGN KEY (product_id) REFERENCES posted_products(id)
            );

            CREATE TABLE IF NOT EXISTS api_costs (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                provider    TEXT    NOT NULL,  -- openai / gemini / dalle
                endpoint    TEXT    NOT NULL,  -- chat / image
                model       TEXT,
                tokens_used INTEGER DEFAULT 0,
                images_gen  INTEGER DEFAULT 0,
                cost_usd    REAL    NOT NULL,
                logged_at   TEXT    DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS analytics_data (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id      INTEGER,
                pin_id          TEXT,
                impressions     INTEGER DEFAULT 0,
                saves           INTEGER DEFAULT 0,
                outbound_clicks INTEGER DEFAULT 0,
                fetched_at      TEXT    DEFAULT (datetime('now')),
                FOREIGN KEY (product_id) REFERENCES posted_products(id)
            );
        """)
    logger.info("Database initialised at %s", DB_PATH)


# ── CRUD: posted_products ────────────────────────────────────
def insert_posted_product(data: dict) -> int:
    """Insert a posted product and return its row id."""
    with get_db() as conn:
        cur = conn.execute("""
            INSERT INTO posted_products
                (product_name, category, price, affiliate_link,
                 pinterest_title, description, instagram_caption,
                 twitter_caption, image_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get("product_name"),
            data.get("category"),
            data.get("price"),
            data.get("affiliate_link"),
            data.get("pinterest_title"),
            data.get("description"),
            data.get("instagram_caption"),
            data.get("twitter_caption"),
            data.get("image_path"),
        ))
        return cur.lastrowid


def get_recent_products(limit: int = 10) -> list[dict]:
    """Fetch the most recent posted products."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM posted_products ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


# ── CRUD: daily_logs ─────────────────────────────────────────
def insert_daily_log(product_id: int, platform: str, status: str, error_msg: str = None):
    """Log a posting attempt."""
    with get_db() as conn:
        conn.execute("""
            INSERT INTO daily_logs (product_id, platform, status, error_msg)
            VALUES (?, ?, ?, ?)
        """, (product_id, platform, status, error_msg))


def get_todays_logs() -> list[dict]:
    """Return all log rows from today."""
    today = date.today().isoformat()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM daily_logs WHERE DATE(posted_at) = ? ORDER BY posted_at DESC",
            (today,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_recent_logs(limit: int = 50) -> list[dict]:
    """Return recent logs across all days."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM daily_logs ORDER BY posted_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


# ── CRUD: api_costs ──────────────────────────────────────────
def insert_api_cost(provider: str, endpoint: str, model: str,
                    tokens_used: int, images_gen: int, cost_usd: float):
    """Log an API cost entry."""
    with get_db() as conn:
        conn.execute("""
            INSERT INTO api_costs
                (provider, endpoint, model, tokens_used, images_gen, cost_usd)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (provider, endpoint, model, tokens_used, images_gen, cost_usd))


def get_daily_costs() -> float:
    """Sum of API costs for today."""
    today = date.today().isoformat()
    with get_db() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(cost_usd), 0) as total FROM api_costs WHERE DATE(logged_at) = ?",
            (today,),
        ).fetchone()
        return row["total"]


def get_monthly_costs() -> float:
    """Sum of API costs for the current month."""
    month_prefix = date.today().strftime("%Y-%m")
    with get_db() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(cost_usd), 0) as total FROM api_costs WHERE strftime('%Y-%m', logged_at) = ?",
            (month_prefix,),
        ).fetchone()
        return row["total"]


def get_cost_breakdown() -> list[dict]:
    """Daily cost breakdown for the current month."""
    month_prefix = date.today().strftime("%Y-%m")
    with get_db() as conn:
        rows = conn.execute("""
            SELECT DATE(logged_at) as day, provider, SUM(cost_usd) as total
            FROM api_costs
            WHERE strftime('%Y-%m', logged_at) = ?
            GROUP BY day, provider
            ORDER BY day DESC
        """, (month_prefix,)).fetchall()
        return [dict(r) for r in rows]


# ── CRUD: analytics_data ────────────────────────────────────
def insert_analytics(product_id: int, pin_id: str,
                     impressions: int, saves: int, outbound_clicks: int):
    """Insert a Pinterest analytics snapshot."""
    with get_db() as conn:
        conn.execute("""
            INSERT INTO analytics_data
                (product_id, pin_id, impressions, saves, outbound_clicks)
            VALUES (?, ?, ?, ?, ?)
        """, (product_id, pin_id, impressions, saves, outbound_clicks))


def get_top_pins(limit: int = 5) -> list[dict]:
    """Return top-performing pins by outbound clicks + saves."""
    with get_db() as conn:
        rows = conn.execute("""
            SELECT a.*, p.product_name, p.image_path, p.affiliate_link
            FROM analytics_data a
            JOIN posted_products p ON a.product_id = p.id
            ORDER BY (a.outbound_clicks + a.saves) DESC
            LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows]


def get_total_analytics() -> dict:
    """Aggregate totals across all analytics snapshots."""
    with get_db() as conn:
        row = conn.execute("""
            SELECT
                COALESCE(SUM(impressions), 0) as total_impressions,
                COALESCE(SUM(saves), 0) as total_saves,
                COALESCE(SUM(outbound_clicks), 0) as total_clicks
            FROM analytics_data
        """).fetchone()
        return dict(row)


# Auto-initialise on import
init_db()
