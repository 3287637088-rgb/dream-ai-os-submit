"""
db.py — 运行时数据库连接与 CRUD helper（供 orchestrator / persist 调用）

所有写入都遵循 db/init_db.py 的 schema。uuid 主键在 Python 端生成。
"""
import sqlite3
import uuid


def new_id() -> str:
    return str(uuid.uuid4())


def get_conn(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def log_step(conn, dream_id, step, status,
             input_version=None, output_version=None, error_message=None):
    conn.execute(
        """INSERT INTO workflow_logs(id, dream_id, step, status, input_version, output_version, error_message)
           VALUES(?,?,?,?,?,?,?)""",
        (new_id(), dream_id, step, status, input_version, output_version, error_message),
    )
    conn.commit()


def insert_dream(conn, dream_code, user_id, dream_text, status="SUBMITTED", risk_level=None):
    pk = new_id()
    conn.execute(
        "INSERT INTO dreams(id, dream_code, user_id, dream_text, status, risk_level) VALUES(?,?,?,?,?,?)",
        (pk, dream_code, user_id, dream_text, status, risk_level),
    )
    conn.commit()
    return pk


def insert_consent(conn, dream_uuid, public, ai, commercial, version="v1"):
    conn.execute(
        """INSERT INTO consents(id, dream_id, public_consent, ai_consent, commercial_consent, consent_version)
           VALUES(?,?,?,?,?,?)""",
        (new_id(), dream_uuid, int(public), int(ai), int(commercial), version),
    )
    conn.commit()


def insert_moderation_ai(conn, dream_uuid, risk_level, categories, privacy_flags,
                         ai_recommendation, reason):
    pk = new_id()
    conn.execute(
        """INSERT INTO moderation_reviews(id, dream_id, risk_level, categories, privacy_flags,
           ai_recommendation, human_decision, reason)
           VALUES(?,?,?,?,?,?,?,?)""",
        (pk, dream_uuid, risk_level, _j(categories), _j(privacy_flags),
         ai_recommendation, None, reason),
    )
    conn.commit()
    return pk


def update_moderation_human(conn, review_id, human_decision, reason=None):
    conn.execute(
        "UPDATE moderation_reviews SET human_decision=?, reason=COALESCE(?, reason), reviewed_at=(datetime('now','localtime')) WHERE id=?",
        (human_decision, reason, review_id),
    )
    conn.commit()


def update_dream_risk(conn, dream_uuid, risk_level, status=None):
    if status:
        conn.execute("UPDATE dreams SET risk_level=?, status=?, updated_at=(datetime('now','localtime')) WHERE id=?",
                     (risk_level, status, dream_uuid))
    else:
        conn.execute("UPDATE dreams SET risk_level=?, updated_at=(datetime('now','localtime')) WHERE id=?",
                     (risk_level, dream_uuid))
    conn.commit()


def insert_story(conn, dream_uuid, title, logline, story, mood, visual_style, version=1):
    pk = new_id()
    conn.execute(
        "INSERT INTO stories(id, dream_id, version, title, logline, story, mood, visual_style) VALUES(?,?,?,?,?,?,?,?)",
        (pk, dream_uuid, version, title, logline, story, mood, visual_style),
    )
    conn.commit()
    return pk


def insert_storyboard(conn, dream_uuid, payload, version=1):
    pk = new_id()
    conn.execute(
        "INSERT INTO storyboards(id, dream_id, version, payload) VALUES(?,?,?,?)",
        (pk, dream_uuid, version, _j(payload)),
    )
    conn.commit()
    return pk


def insert_video(conn, dream_uuid, status, asset_urls, generation_cost, model_records,
                 qa_result, final_approval=False):
    pk = new_id()
    conn.execute(
        """INSERT INTO videos(id, dream_id, status, video_url, thumbnail_url, generation_cost,
           model_records, qa_result, final_approval)
           VALUES(?,?,?,?,?,?,?,?,?)""",
        (pk, dream_uuid, status, None, None, generation_cost, _j(model_records),
         qa_result, int(final_approval)),
    )
    conn.commit()
    return pk


def insert_social_posts(conn, video_uuid, posts):
    for p in posts:
        conn.execute(
            """INSERT INTO social_posts(id, video_id, platform, post_id, title, caption, status, metrics)
               VALUES(?,?,?,?,?,?,?,?)""",
            (new_id(), video_uuid, p.get("platform"), None,
             p.get("title"), p.get("caption"), p.get("status", "DRAFT"), _j(p.get("metrics", {}))),
        )
    conn.commit()


def get_dream_by_code(conn, dream_code):
    cur = conn.execute("SELECT id FROM dreams WHERE dream_code=?", (dream_code,))
    row = cur.fetchone()
    return row["id"] if row else None


def _j(v):
    import json
    return json.dumps(v, ensure_ascii=False)
