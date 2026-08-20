# Dream AI OS — 本地可运行 MVP（跑通版）

把 `dream-ai-os-v1.0`（平台无关的 Agent OS 蓝图）实例化到本地的可运行系统。
品牌「人，你梦」：把用户真实梦境，在明确授权与人工审核下，自动编排为 30–60 秒 AI 影视短片。

## 目录结构
```
dream-ai-os/
├── README_RUN.md            # 本文件：运行指南
├── README.md                # 原始蓝图说明
├── config/                  # 品牌/内容/安全/项目规则（全局约束）
├── agents/                  # 8 个 Agent 完整可执行定义（01_intake ~ 08_growth）
├── schemas/                 # 数据契约（dream / storyboard / video）
├── workflows/               # 工作流（dream_to_video / human_review / publish）
├── db/
│   ├── supabase.sql         # 原始 Postgres schema
│   ├── init_db.py           # 等价本地 SQLite 初始化
│   └── dream_os.db          # 实际数据库（已含一条示例跑通数据）
├── pipeline/
│   ├── db.py                # 运行时 DB helper
│   ├── llm_client.py        # LLM 接口预留（online 模式用）
│   └── orchestrator.py      # 流水线编排器
├── samples/
│   └── dream_sample_01.json # 示例投稿
└── output/
    └── DREAM-20260819-0001/ # 一条示例跑通的全部产物
```

## 8 个 Agent 职责
| # | Agent | 职责 | 关键产出 |
|---|-------|------|----------|
| 01 | Intake | 标准化投稿、校验授权 | dream_id / 授权校验 |
| 02 | Safety | 安全/隐私自动初筛 | risk_level / 推荐动作 |
| 03 | Writer | 梦境→30–60s 影视故事 | 故事脚本 |
| 04 | Director | 故事→6–12 镜头分镜 | storyboard.json |
| 05 | Video | 分镜→关键帧/视频指令 | video_gen_spec.md |
| 06 | Social | 终审视频→各平台文案 | 抖音/小红书/B站文案 |
| 07 | Analytics | 播放/互动数据分析 | 主题/钩子/漏斗 |
| 08 | Growth | 下周内容实验 | 假设/度量 |

## 快速开始
```bash
# 1) 初始化本地数据库（首次或重置时）
python db/init_db.py --db db/dream_os.db

# 2) 离线跑通：加载预生成产物并落库（无需外部 API key）
python pipeline/orchestrator.py --mode offline \
    --sample samples/dream_sample_01.json \
    --artifacts output/DREAM-20260819-0001 \
    --db db/dream_os.db
```

## 接入真实 LLM（online 模式）
`pipeline/orchestrator.py --mode online` 会让每个 Agent 实时生成产物。
需设置环境变量后运行：
```bash
export LLM_API_KEY=sk-xxxx
export LLM_BASE_URL=https://your-endpoint/v1   # 可选，OpenAI 兼容
export LLM_MODEL=gpt-4o-mini                  # 可选
python pipeline/orchestrator.py --mode online --sample samples/dream_sample_01.json
```
（当前演示已用 offline 模式完整跑通，online 为可扩展骨架。）

## 接入视频生成 API
`output/DREAM-20260819-0001/video_gen_spec.md` 已给出逐镜头生成指令（prompt/时长/镜头/声音/AI标识）。
按该文档把分镜送入 Runway / 可灵 / Pika / Sora 等合成 30–60s 短片，
再把 `video.json` 的 `status` 由 `PLAN_READY` 改为 `GENERATED`、填入 `asset_urls`、置 `final_approval=true` 后发布。

## 安全与合规（必须遵守）
- 不做 AI 解梦、心理/医学诊断、现实事件预测、无人工审核的公开发布。
- 发布前完成适用的 AI 生成合成内容标识。
- HIGH 风险不得自动进入视频生成；隐私默认脱敏。
- Growth Agent 不得改动安全/授权/发布规则。
