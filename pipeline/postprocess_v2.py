# -*- coding: utf-8 -*-
"""DREAM-20260820-0002 后期：竖屏裁剪拼接 + 分层环境音效 + 690 HUD + AI角标。"""
import os, shutil, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.signal import butter, lfilter
from scipy.io import wavfile

BASE = r"C:/Users/Administrator/WorkBuddy/2026-08-19-00-39-50/dream-ai-os/output/DREAM-20260820-0002"
SEG = os.path.join(BASE, "video_segments")
SRC = os.path.join(SEG, "segC_S3")
FF = r"C:/Users/Administrator/.workbuddy/binaries/python/envs/default/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe"

# 三段源文件（按 prompt 内容区分，工具统一落盘到 segC_S3）
S1 = os.path.join(SRC, "a_young_woman_sits_on_top_of_a_2026-08-20T13-13-50.mp4")   # 末日孤杆
S2 = os.path.join(SRC, "a_run_down_school_dormitory_wi_2026-08-20T13-13-40.mp4")   # 破败宿舍
S3 = os.path.join(SRC, "a_young_woman_sits_on_a_bottom_2026-08-20T13-13-39.mp4")   # 手机查分

# 复制到规范文件名
shutil.copy(S1, os.path.join(SEG, "S1_pole.mp4"))
shutil.copy(S2, os.path.join(SEG, "S2_dorm.mp4"))
shutil.copy(S3, os.path.join(SEG, "S3_phone.mp4"))
S1p, S2p, S3p = (os.path.join(SEG, "S1_pole.mp4"),
                  os.path.join(SEG, "S2_dorm.mp4"),
                  os.path.join(SEG, "S3_phone.mp4"))

# ---------------- 1) 生成叠加层 PNG ----------------
def load_font(size):
    for p in [r"C:/Windows/Fonts/msyh.ttc", r"C:/Windows/Fonts/msyh.ttf",
              r"C:/Windows/Fonts/simhei.ttf", r"C:/Windows/Fonts/arial.ttf"]:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

W, H = 1080, 1920
# 690 分数 HUD（底部信息条，最后5秒出现）
img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
x0, y0, x1, y1 = 80, 1460, 1000, 1820
d.rounded_rectangle([x0, y0, x1, y1], radius=28, fill=(8, 10, 16, 185),
                    outline=(120, 200, 230, 160), width=3)
cx = (x0 + x1) // 2
d.text((cx, 1510), "大学英语六级考试  CET-6", font=load_font(46),
       fill=(235, 240, 245, 255), anchor="mm")
d.text((cx, 1640), "690", font=load_font(170),
       fill=(255, 170, 60, 255), anchor="mm")   # 橙色调呼应闪电
d.text((cx, 1760), "总分 690 分 · 成绩查询", font=load_font(40),
       fill=(200, 210, 220, 235), anchor="mm")
score_png = os.path.join(SEG, "overlay_score.png")
img.save(score_png)

# AI 生成角标（右上角，全程）
img2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d2 = ImageDraw.Draw(img2)
bx0, by0, bx1, by1 = 760, 70, 1040, 160
d2.rounded_rectangle([bx0, by0, bx1, by1], radius=16, fill=(0, 0, 0, 150))
d2.text(((bx0 + bx1) // 2, (by0 + by1) // 2), "AI 生成", font=load_font(40),
        fill=(255, 255, 255, 235), anchor="mm")
ai_png = os.path.join(SEG, "overlay_ai.png")
img2.save(ai_png)

# ---------------- 2) 合成 15s 分层环境音效 ----------------
sr = 44100
dur = 15.0
n = int(sr * dur)
t = np.arange(n) / sr

def white(n): return np.random.randn(n)

def lowpass(x, fc):
    b, a = butter(2, fc / (sr / 2), "low")
    return lfilter(b, a, x)

def highpass(x, fc):
    b, a = butter(2, fc / (sr / 2), "high")
    return lfilter(b, a, x)

def bandpass(x, lo, hi):
    b, a = butter(2, [lo / (sr / 2), hi / (sr / 2)], "band")
    return lfilter(b, a, x)

def add_burst(sig, at, dur_b, kind):
    """在 at 秒加入一段爆发音。kind: 'lightning' 高频炸裂+尾随雷; 'thunder' 低频隆隆; 'wood' 木窗砰; 'latch' 插销咔哒。"""
    i0 = int(at * sr)
    nb = int(dur_b * sr)
    if i0 + nb >= n:
        nb = n - i0 - 1
    if nb <= 0:
        return
    seg = np.zeros(nb)
    if kind == "lightning":
        seg = highpass(white(nb), 2500) * np.exp(-np.arange(nb) / (sr * 0.02))  # 极快衰减炸裂
        # 尾随低频雷声
        rum = lowpass(white(nb * 3), 90)[:nb] * np.exp(-np.arange(nb) / (sr * 0.5))
        seg = seg + rum * 0.7
    elif kind == "thunder":
        seg = lowpass(white(nb), 80) * np.exp(-np.arange(nb) / (sr * 0.6))
    elif kind == "wood":
        body = lowpass(white(nb), 350) * np.exp(-np.arange(nb) / (sr * 0.08))
        seg = body * 1.4
    elif kind == "latch":
        c = highpass(white(nb), 3500) * np.exp(-np.arange(nb) / (sr * 0.01))
        seg = c * 1.2
    sig[i0:i0 + nb] += seg

sig = np.zeros(n)

# —— S1 (0-5s) 末日风暴：大风+暴雨+洪水轰鸣+闪电炸裂+雷 ——
wind = lowpass(white(n), 500) * 0.30
wind *= (0.6 + 0.4 * np.sin(2 * np.pi * 0.12 * t))          # 缓慢起伏
rain = bandpass(white(n), 1200, 9000) * 0.16
flood = lowpass(white(n), 70) * 0.14 + 0.10 * np.sin(2 * np.pi * 48 * t)
# S1 段风暴强，之后衰减
env_storm = np.clip(1.0 - (t - 5.0) / 2.5, 0.0, 1.0)        # 5s 后 2.5s 内淡出
sig += (wind + rain + flood) * env_storm
# 闪电炸裂（用户明确要求）+ 雷：密集安排几次
for at in [0.6, 2.4, 3.9, 4.6]:
    add_burst(sig, at, 0.9, "lightning")
add_burst(sig, 1.3, 1.2, "thunder")

# —— S2 (5-10s) 宿舍：风暴闷响退去 + 木窗砰 + 插销咔哒 + 低语 + 远处闷雷 ——
# 闷响（storm 经低通且进一步淡出，已在 env_storm 处理）；这里加群体低语
whisper = bandpass(white(n), 300, 1800) * 0.05
whisper_env = np.clip(1.0 - np.abs(t - 7.0) / 2.0, 0.0, 1.0)  # 7s 附近
sig += whisper * whisper_env
add_burst(sig, 7.0, 0.18, "wood")     # 木窗板"砰"
add_burst(sig, 7.35, 0.06, "latch")   # 插销"咔哒"
add_burst(sig, 7.55, 0.06, "latch")   # 第二声咔哒
add_burst(sig, 8.6, 1.0, "thunder")   # 远处闷雷

# —— S3 (10-15s) 风暴退去：晨风渐弱 + UI 提示音 + 释然轻响 ——
dawn = highpass(white(n), 1500) * 0.04
dawn_env = np.clip(1.0 - (t - 10.0) / 3.0, 0.0, 1.0)
sig += dawn * dawn_env
# UI 提示音（柔和双音）
for k, (f0, at) in enumerate([(880, 12.0), (1320, 12.18)]):
    i0 = int(at * sr); nb = int(0.18 * sr)
    tt = np.arange(nb) / sr
    tone = np.sin(2 * np.pi * f0 * tt) * np.exp(-tt / 0.06)
    sig[i0:i0 + nb] += tone * 0.25
# 释然上行小琶音
for k, (f0, at) in enumerate([(523, 12.5), (659, 12.66), (784, 12.82)]):
    i0 = int(at * sr); nb = int(0.22 * sr)
    tt = np.arange(nb) / sr
    tone = np.sin(2 * np.pi * f0 * tt) * np.exp(-tt / 0.12)
    sig[i0:i0 + nb] += tone * 0.18

# 整体淡出尾段
fade = np.ones(n)
fade[int(14.0 * sr):] = np.linspace(1, 0, n - int(14.0 * sr))
sig *= fade
sig = sig / (np.max(np.abs(sig)) + 1e-9) * 0.92
stereo = np.stack([sig, sig * 0.96], axis=1).astype(np.float32)
wav_path = os.path.join(BASE, "dream_15s_v2_score.wav")
wavfile.write(wav_path, sr, (stereo * 32767).astype(np.int16))

# ---------------- 3) ffmpeg：竖屏裁剪拼接 + 叠加 + 混流 ----------------
music_out = os.path.join(BASE, "dream_15s_v2_music.mp4")
filter_complex = (
    "[0:v]scale=-2:1920,crop=1080:1920,setsar=1,format=yuv420p[vc0];"
    "[1:v]scale=-2:1920,crop=1080:1920,setsar=1,format=yuv420p[vc1];"
    "[2:v]scale=-2:1920,crop=1080:1920,setsar=1,format=yuv420p[vc2];"
    "[vc0][vc1][vc2]concat=n=3:v=1:a=0[vcat];"
    "[vcat]trim=end=15,setpts=PTS-STARTPTS[vtrim];"
    "[vtrim][3:v]overlay=0:0:enable='between(t,10,15)'[v1];"
    "[v1][4:v]overlay=0:0[vout]"
)
cmd = [
    FF, "-y", "-hide_banner", "-loglevel", "error",
    "-i", S1p, "-i", S2p, "-i", S3p, "-i", score_png, "-i", ai_png, "-i", wav_path,
    "-filter_complex", filter_complex,
    "-map", "[vout]", "-map", "5:a",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24",
    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
    music_out,
]
r = subprocess.run(cmd, capture_output=True, text=True)
if r.returncode != 0:
    print("FFMPEG_ERR", r.stderr[-2000:])
    raise SystemExit(1)

# 无声版
silent_out = os.path.join(BASE, "dream_15s_v2.mp4")
cmd2 = [FF, "-y", "-hide_banner", "-loglevel", "error",
        "-i", music_out, "-an", "-c:v", "copy", "-movflags", "+faststart", silent_out]
subprocess.run(cmd2, check=True)
print("DONE", music_out, silent_out)
