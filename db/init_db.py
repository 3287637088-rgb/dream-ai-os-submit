"""
init_db.py — 本地 SQLite 初始化（等价于 db/supabase.sql 的 Postgres 结构）

把原 Supabase/Postgres 的 schema 映射到本地 SQLite：
- uuid 主键 -> TEXT（由 Python 端生成 uuid4 字符串）
- jsonb     -> TEXT（存 JSON 字符串）
- timestamptz -> TEXT（ISO8601，默认 CURRENT_TIMESTAMP 的本地时间）

用法：
    python db/init_db.py [--db db/dream_os.db]
"""
import argparse
import os
import sqlite3

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS dreams (
    id            TEXT PRIMARY KEY,
    dream_code    TEXT UNIQUE NOT NULL,
    user_id       TEXT,
    dream_text    TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'SUBMITTED',
    risk_level    TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    deleted_at    TEXT
);

CREATE TABLE IF NOT EXISTS consents (
    id                TEXT PRIMARY KEY,
    dream_id          TEXT NOT NULL REFERENCES dreams(id) ON DELETE CASCADE,
    public_consent    INTEGER NOT NULL DEFAULT 0,
    ai_consent        INTEGER NOT NULL DEFAULT 0,
    commercial_consent INTEGER NOT NULL DEFAULT 0,
    consent_version   TEXT NOT NULL,
    consented_at      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS moderation_reviews (
    id                TEXT PRIMARY KEY,
    dream_id          TEXT NOT NULL REFERENCES dreams(id) ON DELETE CASCADE,
    risk_level        TEXT NOT NULL,
    categories        TEXT NOT NULL DEFAULT '[]',
    privacy_flags     TEXT NOT NULL DEFAULT '[]',
    ai_recommendation TEXT,
    human_decision    TEXT,
    reason            TEXT,
    reviewed_at       TEXT,
    created_at        TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS stories (
    id            TEXT PRIMARY KEY,
    dream_id      TEXT NOT NULL REFERENCES dreams(id) ON DELETE CASCADE,
    version       INTEGER NOT NULL DEFAULT 1,
    title         TEXT,
    logline       TEXT,
    story         TEXT,
    mood          TEXT,
    visual_style  TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS storyboards (
    id            TEXT PRIMARY KEY,
    dream_id      TEXT NOT NULL REFERENCES dreams(id) ON DELETE CASCADE,
    version       INTEGER NOT NULL DEFAULT 1,
    payload       TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS videos (
    id                TEXT PRIMARY KEY,
    dream_id          TEXT NOT NULL REFERENCES dreams(id) ON DELETE CASCADE,
    status            TEXT NOT NULL DEFAULT 'GENERATING',
    video_url         TEXT,
    thumbnail_url     TEXT,
    generation_cost   REAL DEFAULT 0,
    model_records     TEXT NOT NULL DEFAULT '[]',
    qa_result         TEXT,
    final_approval    INTEGER NOT NULL DEFAULT 0,
    created_at        TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at        TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS social_posts (
    id            TEXT PRIMARY KEY,
    video_id      TEXT NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
    platform      TEXT NOT NULL,
    post_id       TEXT,
    title         TEXT,
    caption       TEXT,
    status        TEXT NOT NULL DEFAULT 'DRAFT',
    published_at  TEXT,
    metrics       TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS workflow_logs (
    id            TEXT PRIMARY KEY,
    dream_id      TEXT REFERENCES dreams(id) ON DELETE CASCADE,
    step          TEXT NOT NULL,
    status        TEXT NOT NULL,
    input_version TEXT,
    output_version TEXT,
    error_message TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_dreams_code ON dreams(dream_code);
CREATE INDEX IF NOT EXISTS idx_workflow_dream ON workflow_logs(dream_id);
"""


def init_db(db_path: str) -> sqlite3.Connection:
    """创建（如不存在）并初始化数据库，返回连接。"""
    parent = os.path.dirname(db_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="初始化 Dream AI OS 本地数据库")
    default_db = os.path.join(os.path.dirname(__file__), "dream_os.db")
    parser.add_argument("--db", default=default_db, help="数据库文件路径")
    args = parser.parse_args()
    conn = init_db(args.db)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
    tables = [r[0] for r in cur.fetchall()]
    conn.close()
    print(f"[ok] 数据库已初始化: {args.db}")
    print(f"[ok] 数据表: {', '.join(tables)}")
