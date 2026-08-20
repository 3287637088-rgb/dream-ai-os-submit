# 投稿网站 · 使用与部署说明

Dream AI OS 流水线的**第一环「用户投稿」**已做成可运行网站，零依赖（仅 Python 标准库），投稿直接落入项目 SQLite 库，与后续 AI 编剧/导演/视频生成流水线共用同一份数据。

## 一、本地启动（已默认启动）

```bash
# 使用项目 venv 的 python（或任意 Python 3.8+）
"项目路径/.workbuddy/.../python.exe" submission_site.py
# 或
python submission_site.py
```

启动后监听 `0.0.0.0:8777`。

## 二、访问地址

| 页面 | 地址 | 说明 |
|------|------|------|
| 投稿首页 | http://localhost:8777/ | 梦境投稿表单（标题/内容/昵称/授权勾选） |
| 投稿看板 | http://localhost:8777/admin | 投稿列表卡片，含编号、状态、授权标签 |

## 三、投稿字段

| 字段 | 必填 | 说明 |
|------|------|------|
| `content` | ✅ | 梦境内容正文 |
| `title` | ❌ | 梦境标题，留空则显示「（无标题）」 |
| `nickname` | ❌ | 昵称，留空记 `anonymous` |
| `consent_public` | ❌ | 允许公开展示（默认勾选） |
| `consent_ai` | ❌ | 允许 AI 二次创作/生成视频（默认勾选） |
| `consent_commercial` | ❌ | 允许商业使用（默认不勾选） |

## 四、数据落库

写入文件：`db/dream_os.db`（与流水线共用）
- `dreams` 表：`status = 'SUBMITTED'`，自动生成 `dream_code`（如 `DREAM-20260820-224017-3333`），扩展了 `title` 列
- `consents` 表：同步写入三项授权与 `consent_version`

API：
- `POST /api/submit`：JSON `{"content": "...", "title": "...", ...}` → `{"ok":true,"dream_code":"..."}`
- `GET  /api/list`：返回投稿列表 JSON（供看板/后续流水线读取）

## 五、接入后续流水线

投稿落库后，`status=SUBMITTED` 即流水线入口。可用 `pipeline/orchestrator.py` 读取 `dreams` 表，按 `dream_code` 跑：安全初筛 → 人工审核 → AI 编剧 → AI 导演 → 视频生成 → QA → 发布 → 数据分析。

## 六、部署到公网（CloudStudio）

本地 `localhost` 仅本机可访问。要对外公开投稿，可把整个 `dream-ai-os/` 目录部署到 CloudStudio 静态/容器空间，或用其「部署静态站点」能力发布（后端为 Python，需容器模式运行 `submission_site.py`）。部署后把地址换成公网域名即可。

## 七、停止服务

后台运行的进程直接结束 shell / 关闭终端即可；若需精确停止：
```bash
# Windows
netstat -ano | findstr :8777   # 找到 PID
taskkill /PID <PID> /F
```
