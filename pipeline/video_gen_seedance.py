"""
Seedance 视频生成接入封装 (火山引擎方舟 Ark)
============================================
适用模型: doubao-seedance-2-5-260628
  - 单次时长 4~30 秒 (正好覆盖 30s 需求, 无需拼接)
  - 分辨率 480p / 720p / 1080p, 24fps
  - 文生视频 (text) / 图生视频 (image_url 首帧) / 首尾帧 / 音频参考
  - 支持生成同步声音 (generate_audio)

调用流程 (异步):
  1. POST 提交任务  -> 拿到 task_id
  2. GET  轮询状态  -> queued -> running -> succeeded / failed / expired / cancelled
  3. 下载 video_url -> 保存本地 mp4

鉴权:
  环境变量 ARK_API_KEY (火山方舟 "API Key 管理" 页获取长效 Key)
  文档: https://volcengine.com/docs/6390/1393047

依赖:
  pip install requests        # 纯 REST 实现, 无需 SDK
  # 也可用官方 SDK: pip install 'volcenginesdkarkruntime[ark]'
"""

import os
import sys
import time
import json
import requests

ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
DEFAULT_MODEL = "doubao-seedance-2-5-260628"


def _headers():
    api_key = os.environ.get("ARK_API_KEY")
    if not api_key:
        raise RuntimeError(
            "缺少环境变量 ARK_API_KEY。\n"
            "请到火山方舟控制台 -> API Key 管理 -> 创建长效 Key，然后：\n"
            "  export ARK_API_KEY=\"your-key\"   (Windows: set ARK_API_KEY=your-key)"
        )
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def create_task(
    prompt,
    duration=30,
    ratio="9:16",
    resolution="720p",
    seed=None,
    camera_fixed=False,
    watermark=False,
    generate_audio=True,
    model=DEFAULT_MODEL,
    image_url=None,
    last_image_url=None,
):
    """提交一个视频生成任务，返回 task_id。

    Args:
        prompt:        视频画面/运镜描述 (英文效果更好)
        duration:      秒, Seedance 2.5 支持 4~30
        ratio:         宽高比, 竖屏短视频用 "9:16"
        resolution:    "480p" / "720p" / "1080p"
        seed:          随机种子 (同种子+同参数 结果可复现), 留 None 则随机
        camera_fixed:  True=固定镜头, False=允许运镜
        watermark:     官方水印; 建议 False, 由我们在成片自行叠加 "AI 生成" 标识
        generate_audio:True=生成与画面同步的声音 (适合梦境氛围)
        image_url:     首帧图 (图生视频); 支持公网 URL / Base64 / asset://
        last_image_url:尾帧图 (首尾帧模式, 控制起止画面)
    """
    content = []
    if image_url:
        content.append({"type": "image_url", "image_url": {"url": image_url}})
    if last_image_url:
        content.append(
            {"type": "image_url", "image_url": {"url": last_image_url}, "role": "last_frame"}
        )
    content.append({"type": "text", "text": prompt})

    body = {
        "model": model,
        "content": content,
        "resolution": resolution,
        "ratio": ratio,
        "duration": duration,
        "camera_fixed": camera_fixed,
        "watermark": watermark,
        "generate_audio": generate_audio,
    }
    if seed is not None:
        body["seed"] = seed

    r = requests.post(
        f"{ARK_BASE_URL}/contents/generations/tasks",
        headers=_headers(),
        json=body,
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    # 兼容不同返回结构
    task_id = (
        data.get("id")
        or data.get("data", {}).get("task_id")
        or data.get("task_id")
    )
    if not task_id:
        raise RuntimeError(f"提交任务未返回 task_id，返回内容: {data}")
    return task_id


def get_task(task_id):
    """查询任务状态与结果。"""
    r = requests.get(
        f"{ARK_BASE_URL}/contents/generations/tasks/{task_id}",
        headers=_headers(),
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def wait_for_task(task_id, timeout=900, poll_interval=15):
    """轮询直到终态，返回成功的 task 对象。

    30s 视频生成通常 3~8 分钟，timeout 默认 15 分钟，poll 指数退避。
    """
    waited = 0
    interval = poll_interval
    while waited < timeout:
        data = get_task(task_id)
        status = data.get("status")
        if status == "succeeded":
            return data
        if status in ("failed", "expired", "cancelled"):
            raise RuntimeError(f"任务终止，状态={status}，返回={json.dumps(data, ensure_ascii=False)}")
        time.sleep(interval)
        waited += interval
        interval = min(interval * 2, 60)  # 指数退避, 封顶 60s
    raise TimeoutError(f"任务在 {timeout}s 内未完成 (task_id={task_id})")


def download_video(video_url, save_path):
    """下载视频到本地。"""
    r = requests.get(video_url, stream=True, timeout=180)
    r.raise_for_status()
    os.makedirs(os.path.dirname(save_path) or ".", exist_ok=True)
    with open(save_path, "wb") as f:
        for chunk in r.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
    return save_path


def extract_video_url(task_result):
    """从成功结果里取视频地址，兼容多种返回结构。"""
    content = task_result.get("content", {}) or {}
    return content.get("video_url") or content.get("url")


def generate(prompt, save_path, **kwargs):
    """一站式：提交 -> 等待 -> 下载，返回本地文件路径。"""
    task_id = create_task(prompt, **kwargs)
    print(f"[Seedance] 任务已提交: {task_id}，开始轮询 (可能需数分钟) ...")
    result = wait_for_task(task_id)
    video_url = extract_video_url(result)
    if not video_url:
        raise RuntimeError(f"任务成功但未返回 video_url: {json.dumps(result, ensure_ascii=False)}")
    download_video(video_url, save_path)
    print(f"[Seedance] 视频已保存: {save_path}")
    return save_path


if __name__ == "__main__":
    # 命令行自测: python video_gen_seedance.py "prompt" out.mp4
    default_prompt = (
        "Under a starry sky, a glowing book floats above a sea of clouds, "
        "camera slowly pushes in, cinematic, dreamy, violet light."
    )
    p = sys.argv[1] if len(sys.argv) > 1 else default_prompt
    out = sys.argv[2] if len(sys.argv) > 2 else "seedance_test.mp4"
    # 先小测 10s 验证连通性, 确认 OK 后再上 30s
    generate(p, out, duration=10, ratio="9:16", resolution="720p")
