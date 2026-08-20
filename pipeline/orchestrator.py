"""
orchestrator.py — 串联 8 个 Agent 的流水线编排器

两种运行模式：
  offline : 从预生成的产物目录加载各 Agent 输出(JSON)，校验后落入 SQLite，并记录 workflow_logs。
            （当前演示使用此模式——产物由 WorkBuddy 作为运行时生成，无需外部 API key。）
  online  : 读取投稿样本，依次调用 LLMClient 让每个 Agent 实时生成产物并落库。
            （需设置 LLM_API_KEY 等环境变量。）

用法示例：
  python pipeline/orchestrator.py --mode offline \
      --sample samples/dream_sample_01.json \
      --artifacts output/DREAM-20260819-0001 \
      --db db/dream_os.db

  python pipeline/orchestrator.py --mode online \
      --sample samples/dream_sample_01.json --db db/dream_os.db
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import db as dbm
from llm_client import LLMClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB = os.path.join(ROOT, "db", "dream_os.db")


def _load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _req(obj, keys, label):
    miss = [k for k in keys if k not in obj or obj[k] in (None, "")]
    if miss:
        raise ValueError(f"[{label}] 缺少必填字段: {miss}")


# ---------------------------------------------------------------------------
# OFFLINE MODE
# ---------------------------------------------------------------------------
def run_offline(sample_path, artifacts_dir, db_path):
    conn = dbm.get_conn(db_path)
    report = {"mode": "offline", "steps": [], "errors": []}
    artifacts = {}

    # 读全部产物
    files = {
        "intake": "intake.json",
        "safety": "safety.json",
        "human_review": "human_review.json",
        "story": "story.json",
        "storyboard": "storyboard.json",
        "video": "video.json",
        "social": "social_posts.json",
        "analytics": "analytics.json",
        "growth": "growth.json",
    }
    for step, fname in files.items():
        p = os.path.join(artifacts_dir, fname)
        if os.path.exists(p):
            artifacts[step] = _load(p)

    sample = _load(sample_path)

    # 1) Intake -> dreams + consents
    intake = artifacts.get("intake", {})
    dream_code = intake.get("dream_id") or "DREAM-UNKNOWN"
    dream_uuid = dbm.insert_dream(
        conn, dream_code,
        sample.get("user_id"),
        sample.get("dream_text"),
        status=intake.get("status", "SUBMITTED"),
    )
    dbm.insert_consent(
        conn, dream_uuid,
        bool(intake.get("consent_public", sample.get("consent_public"))),
        bool(intake.get("consent_ai", sample.get("consent_ai"))),
        bool(intake.get("consent_commercial", sample.get("consent_commercial", False))),
    )
    dbm.log_step(conn, dream_uuid, "intake", "DONE", output_version="v1")

    # 2) Safety -> moderation_reviews (AI)
    safety = artifacts.get("safety", {})
    review_pk = None
    if safety:
        _req(safety, ["risk_level", "recommended_action"], "safety")
        dbm.update_dream_risk(conn, dream_uuid, safety["risk_level"])
        review_pk = dbm.insert_moderation_ai(
            conn, dream_uuid,
            safety["risk_level"],
            safety.get("categories", []),
            safety.get("privacy_flags", []),
            safety.get("recommended_action"),
            safety.get("reason", ""),
        )
        dbm.log_step(conn, dream_uuid, "safety", "DONE",
                     output_version=safety["risk_level"])

    # 3) Human review -> moderation_reviews (human)
    hr = artifacts.get("human_review", {})
    if hr and review_pk:
        dbm.update_moderation_human(conn, review_pk,
                                    hr.get("human_decision", "APPROVE"),
                                    hr.get("reason"))
        dbm.log_step(conn, dream_uuid, "human_review", "DONE",
                     output_version=hr.get("human_decision"))

    # 4) Writer -> stories
    story = artifacts.get("story", {})
    if story:
        _req(story, ["title", "story", "visual_style"], "story")
        dbm.insert_story(
            conn, dream_uuid,
            story.get("title"), story.get("logline"), story.get("story"),
            story.get("mood"), story.get("visual_style"),
        )
        dbm.log_step(conn, dream_uuid, "writer", "DONE", output_version="v1")

    # 5) Director -> storyboards
    sb = artifacts.get("storyboard", {})
    if sb:
        _req(sb, ["title", "scenes"], "storyboard")
        dbm.insert_storyboard(conn, dream_uuid, sb)
        dbm.log_step(conn, dream_uuid, "director", "DONE",
                     output_version=f"scenes={len(sb['scenes'])}")

    # 6) Video -> videos
    vid = artifacts.get("video", {})
    video_uuid = None
    if vid:
        _req(vid, ["status", "qa_result"], "video")
        video_uuid = dbm.insert_video(
            conn, dream_uuid,
            vid.get("status"),
            vid.get("asset_urls", []),
            float(vid.get("generation_cost", 0.0)),
            vid.get("ai_model_records", []),
            vid.get("qa_result"),
            final_approval=bool(vid.get("final_approval", False)),
        )
        dbm.log_step(conn, dream_uuid, "video", "DONE",
                     output_version=vid.get("status"))

    # 7) Social -> social_posts
    soc = artifacts.get("social", {})
    if soc and video_uuid:
        posts = soc.get("posts", [])
        dbm.insert_social_posts(conn, video_uuid, posts)
        dbm.log_step(conn, dream_uuid, "social", "DONE",
                     output_version=f"posts={len(posts)}")

    # 8) Analytics / Growth -> 仅记录步骤（无专用表，产物已落盘）
    if artifacts.get("analytics"):
        dbm.log_step(conn, dream_uuid, "analytics", "DONE", output_version="v1")
    if artifacts.get("growth"):
        dbm.log_step(conn, dream_uuid, "growth", "DONE", output_version="v1")

    # 汇总
    cur = conn.execute(
        "SELECT step, status FROM workflow_logs WHERE dream_id=? ORDER BY created_at",
        (dream_uuid,),
    )
    report["steps"] = [{"step": r["step"], "status": r["status"]} for r in cur.fetchall()]
    report["dream_code"] = dream_code
    report["artifacts_present"] = list(artifacts.keys())
    conn.close()
    return report


# ---------------------------------------------------------------------------
# ONLINE MODE
# ---------------------------------------------------------------------------
def run_online(sample_path, db_path):
    client = LLMClient()
    if not client.available():
        raise RuntimeError("在线模式需要 LLM_API_KEY 环境变量。")
    sample = _load(sample_path)
    # 在线模式：依次调用各 Agent（system prompt 取自 agents/*.md）。
    # 此处给出骨架；每个 Agent 的输出解析与落库逻辑与 offline 类似，
    # 把 call_json 的结果替换 artifacts 即可复用 run_offline 的落库段。
    raise NotImplementedError(
        "在线模式需接入具体 LLM 并实现各 Agent 的 JSON 解析；"
        "本演示已用 offline 模式完整跑通。设置 LLM_API_KEY 后可在此扩展。"
    )


def main():
    ap = argparse.ArgumentParser(description="Dream AI OS 编排器")
    ap.add_argument("--mode", choices=["offline", "online"], default="offline")
    ap.add_argument("--sample", default=os.path.join(ROOT, "samples", "dream_sample_01.json"))
    ap.add_argument("--artifacts", default=os.path.join(ROOT, "output", "DREAM-20260819-0001"))
    ap.add_argument("--db", default=DEFAULT_DB)
    args = ap.parse_args()

    if args.mode == "offline":
        report = run_offline(args.sample, args.artifacts, args.db)
    else:
        report = run_online(args.sample, args.db)

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
