#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
rerender_15s.py — 把 30s 梦境短片压缩成 15s 三幕短片（不重新生成 AI 画面）。

视频：从已有两段 15s 素材各截一段，拼成 15s 三幕：
  0-5s   风暴   seg1[0:5]    (S1 孤杆)
  5-10s  破屋   seg1[10:15]  (S2 破屋抱团/关窗)
  10-15s 天光   seg2[10:15]  (S3 白天查分微笑)
配乐：重新合成一段 15s 原创环境配乐（风暴->破屋->天光情绪曲线），再混流入成片。
全程不消耗 VideoGen 额度。
"""
import os
import subprocess
import numpy as np
from scipy.io import wavfile
import imageio_ffmpeg

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "output", "DREAM-20260820-0001")
SEG = os.path.join(OUT, "video_segments")
TMP = os.path.join(SEG, "tmp15")
FF = imageio_ffmpeg.get_ffmpeg_exe()
os.makedirs(TMP, exist_ok=True)

seg1 = os.path.join(SEG, "seg1_pole_house.mp4")
seg2 = os.path.join(SEG, "seg2_house_dawn.mp4")
final = os.path.join(OUT, "dream_15s.mp4")
score = os.path.join(OUT, "dream_15s_score.wav")
final_music = os.path.join(OUT, "dream_15s_music.mp4")

assert os.path.exists(seg1) and os.path.exists(seg2)

# ---- 1) 截取三段 5s（重编码保证精确剪切与参数一致）----
clips = [
    (seg1, 0, 5, os.path.join(TMP, "p1.mp4")),   # 风暴
    (seg1, 10, 5, os.path.join(TMP, "p2.mp4")),  # 破屋
    (seg2, 10, 5, os.path.join(TMP, "p3.mp4")),  # 天光
]
for src, ss, dur, dst in clips:
    print("trim", os.path.basename(src), ss, "->", os.path.basename(dst))
    subprocess.run(
        [FF, "-y", "-hide_banner", "-loglevel", "error",
         "-ss", str(ss), "-t", str(dur), "-i", src,
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24",
         "-crf", "18", "-preset", "medium", dst],
        check=True,
    )

# ---- 2) 拼接三段 -> dream_15s.mp4 ----
list_txt = os.path.join(TMP, "list.txt")
with open(list_txt, "w", encoding="utf-8") as f:
    for _, _, _, dst in clips:
        f.write("file '%s'\n" % os.path.abspath(dst).replace("\\", "/"))
print("concat -> dream_15s.mp4")
subprocess.run(
    [FF, "-y", "-hide_banner", "-loglevel", "error",
     "-f", "concat", "-safe", "0", "-i", list_txt,
     "-c", "copy", final],
    check=True,
)
print("  ok:", os.path.getsize(final), "bytes")

# ---- 3) 合成 15s 原创配乐（三幕情绪曲线，按 30s 版等比压缩）----
SR = 44100
DUR = 15.0
N = int(SR * DUR)
t = np.linspace(0, DUR, N, endpoint=False)


def tone(freq, amp, start, end, attack=0.6, release=1.5):
    sig = np.zeros(N)
    mask = (t >= start) & (t <= end)
    seg = t[mask]
    if len(seg) == 0:
        return sig
    idx = np.arange(len(seg))
    att_n = max(int(attack * SR), 1)
    rel_n = max(int(release * SR), 1)
    env = np.minimum(np.clip(idx / att_n, 0, 1),
                     np.clip((len(seg) - idx) / rel_n, 0, 1))
    sig[mask] = amp * np.sin(2 * np.pi * freq * seg) * env
    return sig


mix = np.zeros(N)
# 第一幕 风暴/孤杆（紧张小调，0-5s）
mix += tone(110.00, 0.16, 0, 10, 1.0, 3.0)      # A2
mix += tone(130.81, 0.12, 0, 8, 1.0, 3.0)       # C3
mix += tone(164.81, 0.09, 1, 7.5, 1.0, 3.0)     # E3
# 第二幕 破屋抱团（温暖过渡，5-10s）
mix += tone(196.00, 0.10, 4, 15, 2.0, 4.0)       # G3
mix += tone(261.63, 0.09, 6, 15, 2.0, 4.0)      # C4
# 第三幕 天光查分（明亮大调，10-15s）
mix += tone(329.63, 0.11, 10, 15, 0.8, 2.0)     # E4
mix += tone(392.00, 0.09, 11, 15, 0.8, 2.0)     # G4
mix += tone(523.25, 0.07, 12, 15, 0.8, 2.0)     # C5
# 风声/雨声：布朗噪声，风暴段最强，9s 前淡出
white = np.random.randn(N)
prev = 0.0
brown = np.zeros(N)
b = 0.98
for i in range(N):
    prev = b * prev + (1 - b) * white[i]
    brown[i] = prev
brown /= (np.max(np.abs(brown)) + 1e-9)
wind_env = np.clip(1 - t / 9.0, 0, 1)
mix += 0.10 * brown * wind_env
# 天光段轻柔铃音动机
for tt, f in [(10.5, 523.25), (11.75, 659.25), (13.0, 783.99), (14.25, 659.25)]:
    mix += tone(f, 0.06, tt, tt + 0.6, 0.05, 1.0)
# 全局淡入淡出
fade = np.minimum(np.clip(t / 1.0, 0, 1), np.clip((DUR - t) / 1.5, 0, 1))
mix *= fade
mix /= (np.max(np.abs(mix)) + 1e-9)
mix *= 0.72
stereo = np.column_stack([mix, mix]).astype(np.float32)
wavfile.write(score, SR, (stereo * 32767).astype(np.int16))
print("score ok:", os.path.getsize(score), "bytes")

# ---- 4) 混音 -> dream_15s_music.mp4 ----
print("mux -> dream_15s_music.mp4")
subprocess.run(
    [FF, "-y", "-hide_banner", "-loglevel", "error",
     "-i", final, "-i", score,
     "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
     "-movflags", "+faststart", final_music],
    check=True,
)
print("  ok:", os.path.getsize(final_music), "bytes")
print("DONE")
