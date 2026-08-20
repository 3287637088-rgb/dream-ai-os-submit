"""
为梦境短片合成一段原创环境配乐（免版权），匹配三幕情绪曲线：
  0-10s  孤杆风暴  -> 紧张小调 + 风声/雨声
  10-20s 破屋抱团  -> 温暖过渡（小调转向大调）
  20-30s 天光查分  -> 明亮大调 + 轻柔铃音
输出 30s 立体声 WAV，再由 ffmpeg 混流入成片。
"""
import sys
import numpy as np
from scipy.io import wavfile

SR = 44100
DUR = 30.0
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

# 第一幕：风暴/孤杆（紧张小调 A minor）
mix += tone(110.00, 0.16, 0, 20, 1.0, 3.0)   # A2
mix += tone(130.81, 0.12, 0, 16, 1.0, 3.0)   # C3（小三度）
mix += tone(164.81, 0.09, 2, 15, 1.0, 3.0)   # E3

# 第二幕：破屋抱团（温暖过渡）
mix += tone(196.00, 0.10, 8, 30, 2.0, 4.0)   # G3
mix += tone(261.63, 0.09, 12, 30, 2.0, 4.0)  # C4

# 第三幕：天光查分（明亮大调 C major）
mix += tone(329.63, 0.11, 20, 30, 0.8, 2.0)  # E4
mix += tone(392.00, 0.09, 22, 30, 0.8, 2.0)  # G4
mix += tone(523.25, 0.07, 24, 30, 0.8, 2.0)  # C5

# 风声/雨声：布朗噪声，风暴段最强，18s 前淡出
white = np.random.randn(N)
b = 0.98
prev = 0.0
brown = np.zeros(N)
for i in range(N):
    prev = b * prev + (1 - b) * white[i]
    brown[i] = prev
brown /= (np.max(np.abs(brown)) + 1e-9)
wind_env = np.clip(1 - t / 18.0, 0, 1)
mix += 0.10 * brown * wind_env

# 天光段轻柔铃音动机
for tt, f in [(21.0, 523.25), (23.5, 659.25), (26.0, 783.99), (28.5, 659.25)]:
    mix += tone(f, 0.06, tt, tt + 1.2, 0.05, 1.0)

# 全局淡入淡出，避免爆音
fade = np.minimum(np.clip(t / 1.0, 0, 1), np.clip((DUR - t) / 1.5, 0, 1))
mix *= fade
mix /= (np.max(np.abs(mix)) + 1e-9)
mix *= 0.72  # 留余量，避免削波

stereo = np.column_stack([mix, mix]).astype(np.float32)
out = sys.argv[1] if len(sys.argv) > 1 else "dream_30s_score.wav"
wavfile.write(out, SR, (stereo * 32767).astype(np.int16))
print("wrote", out, "duration=%.2fs" % DUR)
