import sqlite3
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).parent / "bot_data.db"


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Initialize SQLite3 database tables."""
    with _get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                credits INTEGER NOT NULL DEFAULT 3,
                referred_by INTEGER,
                referral_count INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL,
                title TEXT NOT NULL,
                invite_link TEXT NOT NULL,
                reward INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS channel_claims (
                user_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                claimed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, channel_id)
            )
            """
        )
        conn.commit()


def register_user(
    user_id: int,
    username: Optional[str],
    full_name: str,
    referred_by: Optional[int] = None,
) -> tuple[bool, Optional[int]]:
    """
    Register a new user with 3 initial credits.
    Returns (is_new_user, rewarded_referrer_id_if_any).
    Every 2 referrals award +1 credit to the referrer.
    """
    with _get_conn() as conn:
        existing = conn.execute(
            "SELECT user_id FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE users SET username = ?, full_name = ? WHERE user_id = ?",
                (username, full_name, user_id),
            )
            conn.commit()
            return False, None

        valid_referrer = None
        if referred_by and referred_by != user_id:
            ref_row = conn.execute(
                "SELECT user_id FROM users WHERE user_id = ?", (referred_by,)
            ).fetchone()
            if ref_row:
                valid_referrer = referred_by

        conn.execute(
            """
            INSERT INTO users (user_id, username, full_name, credits, referred_by)
            VALUES (?, ?, ?, 3, ?)
            """,
            (user_id, username, full_name, valid_referrer),
        )

        rewarded_referrer = None
        if valid_referrer:
            conn.execute(
                "UPDATE users SET referral_count = referral_count + 1 WHERE user_id = ?",
                (valid_referrer,),
            )
            ref_data = conn.execute(
                "SELECT referral_count FROM users WHERE user_id = ?",
                (valid_referrer,),
            ).fetchone()
            if ref_data and ref_data["referral_count"] % 2 == 0:
                conn.execute(
                    "UPDATE users SET credits = credits + 1 WHERE user_id = ?",
                    (valid_referrer,),
                )
                rewarded_referrer = valid_referrer

        conn.commit()
        return True, rewarded_referrer


def get_user(user_id: int) -> Optional[sqlite3.Row]:
    with _get_conn() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()


def add_credits(user_id: int, amount: int) -> bool:
    """Add credits to a user. Returns True if user exists."""
    with _get_conn() as conn:
        cur = conn.execute(
            "UPDATE users SET credits = credits + ? WHERE user_id = ?",
            (amount, user_id),
        )
        conn.commit()
        return cur.rowcount > 0


def use_credit(user_id: int) -> bool:
    """Atomically deduct 1 credit if available. Returns True on success."""
    with _get_conn() as conn:
        cur = conn.execute(
            "UPDATE users SET credits = credits - 1 WHERE user_id = ? AND credits > 0",
            (user_id,),
        )
        conn.commit()
        return cur.rowcount > 0


def get_all_user_ids() -> list[int]:
    with _get_conn() as conn:
        rows = conn.execute("SELECT user_id FROM users").fetchall()
        return [r["user_id"] for r in rows]


def add_channel(chat_id: str, title: str, invite_link: str, reward: int) -> int:
    with _get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO channels (chat_id, title, invite_link, reward) VALUES (?, ?, ?, ?)",
            (chat_id, title, invite_link, reward),
        )
        conn.commit()
        return cur.lastrowid


def list_channels() -> list[sqlite3.Row]:
    with _get_conn() as conn:
        return conn.execute("SELECT * FROM channels ORDER BY id DESC").fetchall()


def delete_channel(channel_id: int) -> bool:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM channels WHERE id = ?", (channel_id,))
        conn.execute("DELETE FROM channel_claims WHERE channel_id = ?", (channel_id,))
        conn.commit()
        return cur.rowcount > 0


def claim_channel(user_id: int, channel_id: int, reward: int) -> bool:
    """Record channel claim and add credits if not already claimed."""
    with _get_conn() as conn:
        existing = conn.execute(
            "SELECT 1 FROM channel_claims WHERE user_id = ? AND channel_id = ?",
            (user_id, channel_id),
        ).fetchone()
        if existing:
            return False
        conn.execute(
            "INSERT INTO channel_claims (user_id, channel_id) VALUES (?, ?)",
            (user_id, channel_id),
        )
        conn.execute(
            "UPDATE users SET credits = credits + ? WHERE user_id = ?",
            (reward, user_id),
        )
        conn.commit()
        return True


def get_stats() -> dict[str, int]:
    with _get_conn() as conn:
        users_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        channels_count = conn.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
        return {"users": users_count, "channels": channels_count}
