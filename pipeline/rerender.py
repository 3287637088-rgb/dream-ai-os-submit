#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
rerender.py — 重新封装梦境视频（不重新生成 AI 画面）。

做法：把已有的两段成片 seg1_pole_house.mp4 + seg2_house_dawn.mp4 重新拼接为
dream_30s.mp4，再把已合成的环境配乐 dream_30s_score.wav 混音进去得到
dream_30s_music.mp4。全程无损/重封装，不消耗任何 VideoGen 额度。
"""
import os
import subprocess
import imageio_ffmpeg

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "output", "DREAM-20260820-0001")
SEG = os.path.join(OUT, "video_segments")
FF = imageio_ffmpeg.get_ffmpeg_exe()

seg1 = os.path.join(SEG, "seg1_pole_house.mp4")
seg2 = os.path.join(SEG, "seg2_house_dawn.mp4")
final = os.path.join(OUT, "dream_30s.mp4")
score = os.path.join(OUT, "dream_30s_score.wav")
final_music = os.path.join(OUT, "dream_30s_music.mp4")

assert os.path.exists(seg1), f"missing {seg1}"
assert os.path.exists(seg2), f"missing {seg2}"
assert os.path.exists(score), f"missing {score}"

# 1) concat (copy, 无损)
list_txt = os.path.join(SEG, "list.txt")
with open(list_txt, "w", encoding="utf-8") as f:
    f.write("file '%s'\n" % os.path.abspath(seg1).replace("\\", "/"))
    f.write("file '%s'\n" % os.path.abspath(seg2).replace("\\", "/"))

print("[1/2] concatenating segments -> dream_30s.mp4")
r = subprocess.run(
    [FF, "-y", "-hide_banner", "-loglevel", "error",
     "-f", "concat", "-safe", "0", "-i", list_txt,
     "-c", "copy", final],
    check=True,
)
print("    concat ok:", os.path.getsize(final), "bytes")

# 2) mux score -> dream_30s_music.mp4
print("[2/2] muxing score -> dream_30s_music.mp4")
subprocess.run(
    [FF, "-y", "-hide_banner", "-loglevel", "error",
     "-i", final, "-i", score,
     "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
     "-movflags", "+faststart", final_music],
    check=True,
)
print("    mux ok:", os.path.getsize(final_music), "bytes")
print("DONE")
