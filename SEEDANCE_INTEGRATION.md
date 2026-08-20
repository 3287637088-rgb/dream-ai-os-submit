# Seedance 接入指南（对接 dream-ai-os 视频生成环节）

> 目标：把「AI 导演分镜 → 视频生成」这一步，从「内置 VideoGen 工具」升级为  
> **字节 Seedance（火山引擎方舟）** 作为可量产、可复现的视频后端。  
> Seedance 2.5 单次即可生成 **4~30 秒**视频，正好覆盖本系统 30s 短片的诉求。

---

## 1. 开通与取 Key（一次性）

1. 注册/登录 **火山引擎** → 进入 **火山方舟 (Ark)** 控制台。
2. 在「模型」里**开通 Seedance** 系列（推荐 `doubao-seedance-2-5-260628`）。
3. 进入 **API Key 管理** → 创建**长效 API Key**。
4. 把 Key 设为环境变量（不要写进代码/提交到仓库）：
   ```bash
   # Linux / macOS
   export ARK_API_KEY="你的长效Key"

   # Windows (PowerShell)
   $env:ARK_API_KEY="你的长效Key"
   # 或 cmd:
   set ARK_API_KEY=你的长效Key
   ```

> 计费按方舟视频模型时长/分辨率扣费，详见火山方舟「大模型调用计费」。

---

## 2. 依赖

```bash
pip install requests          # 本项目封装用纯 REST，无需 SDK
# 若想用官方 SDK 也可：pip install 'volcenginesdkarkruntime[ark]'
```

---

## 3. 快速自测（先小测再上量）

```bash
cd dream-ai-os
python pipeline/video_gen_seedance.py "星空下发光书漂浮, 缓慢推进, 电影感" seedance_test.mp4
# 默认 duration=10, ratio=9:16, resolution=720p —— 先验证连通与额度
# 确认 OK 后，把 duration 改 30 即可出满 30 秒成片
```

在 `pipeline/video_gen_seedance.py` 里直接改 `generate(..., duration=30)` 即可。

---

## 4. 接入 dream-ai-os 流水线

### 4.1 替换 orchestrator 的视频步骤

在 `pipeline/orchestrator.py` 的「视频生成」节点，把原先调用内置 VideoGen 的位置，  
替换为：

```python
from pipeline.video_gen_seedance import generate as seedance_generate

def step_video(dream_dir, storyboard, dream):
    vdir = os.path.join(dream_dir, "videos")
    os.makedirs(vdir, exist_ok=True)

    # 策略 A：整体 30s 成片（叙事连贯，细节控制弱）
    full_prompt = build_narrative_prompt(storyboard)   # 见 4.3
    mp4 = seedance_generate(
        full_prompt,
        os.path.join(vdir, "final_30s.mp4"),
        duration=30, ratio="9:16", resolution="720p",
        watermark=False, generate_audio=True,
    )

    # 策略 B：分镜拼接（每镜头 4~5s，多段生成后用 ffmpeg 拼接，可控性更强）
    # for i, shot in enumerate(storyboard["shots"]):
    #     seedance_generate(shot["visual_prompt"], f"{vdir}/shot_{i+1:02d}.mp4",
    #                       duration=5, ratio="9:16", resolution="720p")
    return {"final_video": mp4, "backend": "seedance-2.5"}
```

### 4.2 从分镜 JSON 取 prompt

导演产出的 `storyboard.json` 每个 `shot` 带 `visual_prompt`（英文画面描述）。  
直接喂给 Seedance 即是图生/文生视频输入。若想用「首帧图生视频」，可先把该镜头的  
关键帧用 ImageGen 生成 PNG，再传 `image_url`。

### 4.3 30 秒整体 prompt 拼法（策略 A 推荐）

Seedance 2.5 单请求 30s 对长 prompt 友好，把分镜要点串成一段连续叙事：

```
Opening: <shot1 画面+运镜>; then <shot2 ...>; climax <shotN ...>;
ending <尾镜 ...>; cinematic, dreamy, consistent subject & style,
slow camera moves, violet rim light, 24fps.
```

---

## 5. 关键参数建议

| 参数               | 推荐值                          | 说明                            |
| ---------------- | ---------------------------- | ----------------------------- |
| `model`          | `doubao-seedance-2-5-260628` | 2.5 支持 30s / 1080p / 首尾帧 / 音频 |
| `duration`       | `30`                         | 2.5 上限；2.0 仅 4~15s            |
| `ratio`          | `"9:16"`                     | 竖屏，适配抖音/小红书/B站竖屏              |
| `resolution`     | `"720p"` 或 `"1080p"`         | 720p 出片更快更省；1080p 更清          |
| `generate_audio` | `True`                       | 生成同步氛围音，省去配乐                  |
| `watermark`      | `False`                      | 自行在成片叠加「AI 生成」标识（合规）          |
| `seed`           | 固定整数                         | 同参数可复现，便于重跑同一梦境               |

---

## 6. 合规与限制（务必遵守）

1. **AI 标识**：按 `CONTENT_RULES.md`，成片/发布须标注「AI 生成」。把 `watermark`  
   设 False 后，用剪辑在片尾叠加文字标识。
2. **真人人脸**：Seedance 2.5/2.0 **不支持**直接上传含真人人脸的参考图/视频。  
   梦境短片通常用虚构形象，OK；若用真人照片做首帧，须改用不含人脸的素材或取得授权。
3. **异步耗时**：30s 视频生成通常 3~8 分钟，`wait_for_task` 已做指数退避与 15 分钟超时。
4. **额度**：走你自己的火山方舟账户计费，与本项目内置 VideoGen 的独立额度无关。

---

## 7. 与内置 VideoGen 的取舍

| 维度         | 内置 VideoGen 工具   | Seedance (本封装)      |
| ---------- | ---------------- | ------------------- |
| 是否需要自有 Key | 否（走平台额度）         | 是（火山方舟 ARK_API_KEY） |
| 单次最长       | 默认 5s（可设更久但连贯性弱） | **30s 单请求**         |
| 分辨率        | 720p / 1080p     | 480p / 720p / 1080p |
| 同步声音       | 视工具              | `generate_audio` 支持 |
| 量产/复现      | 弱                | 强（seed 可复现、可脚本化）    |



> 结论：想**真·量产 30s 短片**并对画质/复现可控，用 Seedance；想快速试手、不绑账号，  
> 用内置 VideoGen。两条后端在 `orchestrator` 里通过参数切换即可并存。
