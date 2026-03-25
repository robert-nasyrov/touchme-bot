import logging
from datetime import datetime, date

import psycopg

from config.settings import settings

logger = logging.getLogger(__name__)

# Raw SQL — no ORM overhead. Clean and fast.

INIT_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id BIGINT PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    language TEXT DEFAULT 'en',
    persona TEXT DEFAULT 'luna',
    is_premium BOOLEAN DEFAULT FALSE,
    messages_today INT DEFAULT 0,
    last_message_date DATE,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS messages (
    id SERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(user_id),
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_messages_user ON messages(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS user_facts (
    id SERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(user_id),
    fact TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_facts_user ON user_facts(user_id);
"""


def get_conn():
    return psycopg.connect(settings.DATABASE_URL)


def init_db():
    with get_conn() as conn:
        conn.execute(INIT_SQL)
        conn.commit()
    logger.info("Database initialized")


def get_or_create_user(user_id: int, username: str = None, first_name: str = None) -> dict:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE user_id = %s", (user_id,)
        ).fetchone()

        if row is None:
            conn.execute(
                "INSERT INTO users (user_id, username, first_name) VALUES (%s, %s, %s)",
                (user_id, username, first_name),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM users WHERE user_id = %s", (user_id,)
            ).fetchone()

        cols = [
            "user_id", "username", "first_name", "language", "persona",
            "is_premium", "messages_today", "last_message_date", "created_at",
        ]
        return dict(zip(cols, row))


def check_and_increment_usage(user_id: int) -> dict:
    """Returns {'allowed': bool, 'remaining': int, 'is_premium': bool}"""
    with get_conn() as conn:
        user = conn.execute(
            "SELECT is_premium, messages_today, last_message_date FROM users WHERE user_id = %s",
            (user_id,),
        ).fetchone()

        if user is None:
            return {"allowed": False, "remaining": 0, "is_premium": False}

        is_premium, messages_today, last_date = user

        if is_premium:
            return {"allowed": True, "remaining": 999, "is_premium": True}

        today = date.today()
        if last_date != today:
            messages_today = 0

        if messages_today >= settings.FREE_MESSAGES_PER_DAY:
            return {"allowed": False, "remaining": 0, "is_premium": False}

        conn.execute(
            "UPDATE users SET messages_today = %s, last_message_date = %s WHERE user_id = %s",
            (messages_today + 1, today, user_id),
        )
        conn.commit()

        remaining = settings.FREE_MESSAGES_PER_DAY - messages_today - 1
        return {"allowed": True, "remaining": remaining, "is_premium": False}


def save_message(user_id: int, role: str, content: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO messages (user_id, role, content) VALUES (%s, %s, %s)",
            (user_id, role, content),
        )
        conn.commit()


def get_history(user_id: int, limit: int = None) -> list[dict]:
    limit = limit or settings.MAX_CONTEXT_MESSAGES
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE user_id = %s ORDER BY created_at DESC LIMIT %s",
            (user_id, limit),
        ).fetchall()
    return [{"role": r[0], "content": r[1]} for r in reversed(rows)]


def clear_history(user_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM messages WHERE user_id = %s", (user_id,))
        conn.commit()


def save_fact(user_id: int, fact: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO user_facts (user_id, fact) VALUES (%s, %s)",
            (user_id, fact),
        )
        conn.commit()


def get_facts(user_id: int) -> list[str]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT fact FROM user_facts WHERE user_id = %s ORDER BY created_at",
            (user_id,),
        ).fetchall()
    return [r[0] for r in rows]


def update_user_language(user_id: int, language: str):
    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET language = %s WHERE user_id = %s",
            (language, user_id),
        )
        conn.commit()


def update_user_persona(user_id: int, persona: str):
    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET persona = %s WHERE user_id = %s",
            (persona, user_id),
        )
        conn.commit()


def get_stats() -> dict:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        active = conn.execute(
            "SELECT COUNT(*) FROM users WHERE last_message_date = %s",
            (date.today(),),
        ).fetchone()[0]
        premium = conn.execute(
            "SELECT COUNT(*) FROM users WHERE is_premium = TRUE"
        ).fetchone()[0]
        messages = conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    return {
        "total_users": total,
        "active_today": active,
        "premium_users": premium,
        "total_messages": messages,
    }
