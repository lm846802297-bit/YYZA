# -*- coding: utf-8 -*-
"""
《有翼之暗》程序化音频合成器 v1.0（2026-09-14 · 音频系统 v1.0 资产补齐）
=====================================================================
为 Wikimedia 覆盖不到的戏剧类 SFX / UI 音 / 环境层生成 wav。
零版权（自产资产），44.1kHz 16-bit mono，纯标准库（wave + math + random）。

用法：
  python tools/synth_audio.py            # 生成全部（缺的才生成，已存在跳过）
  python tools/synth_audio.py --force    # 强制覆盖

合成清单（对应 audio_map.rpy 映射）：
  UI 音：       sfx_click / sfx_hover / sfx_chapter_start / sfx_ending_reveal
  戏剧 SFX：    sfx_slash / sfx_blood / sfx_blood_drop / sfx_blood_splash /
                sfx_chain / sfx_candle / sfx_lock / sfx_footsteps_stone / sfx_doorbell
  环境层：      ambience_wind / ambience_rain / ambience_heartbeat / ambience_footsteps
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import wave
import struct
import math
import random

SR = 44100
AMP = 0.78  # 总输出幅度（峰值留余量，避免混音削波）

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "YYZA", "game", "audio", "sfx")


# ----------------------------------------------------------------------
# 基础工具
# ----------------------------------------------------------------------
def write_wav(path, samples):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        frames = b"".join(
            struct.pack("<h", int(max(-1.0, min(1.0, s)) * AMP * 32767))
            for s in samples
        )
        w.writeframes(frames)


def silence(sec):
    return [0.0] * int(SR * sec)


def noise(n, seed=None):
    rng = random.Random(seed)
    return [rng.uniform(-1.0, 1.0) for _ in range(n)]


def lowpass(x, alpha):
    """一阶 IIR 低通：alpha∈(0,1]，越小越暗。"""
    y = [0.0] * len(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc += alpha * (v - acc)
        y[i] = acc
    return y


def env_adsr(n, a=0.005, d=0.1, s=0.7, r=0.3, sustain_until=0.7):
    """ADSR 包络（时间比例 0-1 内）。"""
    out = [0.0] * n
    ai = max(1, int(a * n))
    di = max(1, int(d * n))
    ri = max(1, int(r * n))
    si = max(1, int(sustain_until * n))
    for i in range(n):
        if i < ai:
            out[i] = i / ai
        elif i < ai + di:
            out[i] = 1.0 - (i - ai) / di * (1.0 - s)
        elif i < si:
            out[i] = s
        elif i < si + ri:
            t = (i - si) / ri
            out[i] = s * (1.0 - t) * (1.0 - t)
        # else 0
    return out


def damped_sine(freq, sec, decay=8.0, phase=0.0):
    """阻尼正弦：freq 可随时间下滑时传入 (f0,f1) 线性扫频。"""
    n = int(SR * sec)
    out = [0.0] * n
    if isinstance(freq, tuple):
        f0, f1 = freq
        for i in range(n):
            t = i / SR
            f = f0 + (f1 - f0) * (i / n)
            out[i] = math.sin(2 * math.pi * f * t + phase) * math.exp(-decay * t)
    else:
        for i in range(n):
            t = i / SR
            out[i] = math.sin(2 * math.pi * freq * t + phase) * math.exp(-decay * t)
    return out


def mix(*tracks, gain=1.0):
    """多轨混音（等长或补零）。"""
    n = max(len(t) for t in tracks)
    out = [0.0] * n
    for t in tracks:
        for i, v in enumerate(t):
            out[i] += v
    return [v * gain for v in out]


# ----------------------------------------------------------------------
# UI 音（短促、点击感）
# ----------------------------------------------------------------------
def synth_click(sec=0.09):
    """按钮点击：1800Hz 短正弦 + 噪声起头。"""
    n = int(SR * sec)
    tone = damped_sine(1800.0, sec, decay=45.0)
    tick = [v * 0.5 for v in noise(n, 1)]
    tick = lowpass(tick, 0.25)
    return mix(tone, tick, gain=0.85)


def synth_hover(sec=0.05):
    """悬停：更轻更短，2400Hz。"""
    n = int(SR * sec)
    tone = damped_sine(2400.0, sec, decay=60.0)
    tick = lowpass(noise(n, 2), 0.2)
    return mix(tone, [v * 0.35 for v in tick], gain=0.5)


def synth_chapter_start(sec=0.7):
    """章节开始：上行两音（A5→E6 钟磬感）。"""
    a = damped_sine(880.0, 0.45, decay=7.0)
    b = damped_sine(1318.5, 0.55, decay=6.0)
    a = [v * 0.8 for v in a]
    out = a + b
    # 整体 ADSR 收尾
    e = env_adsr(len(out), a=0.01, d=0.1, s=0.9, r=0.45, sustain_until=0.55)
    return [v * e[i] for i, v in enumerate(out)]


def synth_ending_reveal(sec=2.2):
    """结局揭示：钟声（基频 440 + 2x/3x 泛音，长衰减，轻微失谐）。"""
    base = damped_sine(440.0, sec, decay=1.6)
    h2 = damped_sine(881.0, sec, decay=1.9, phase=0.3)
    h3 = damped_sine(1323.0, sec, decay=2.2, phase=0.7)
    h2 = [v * 0.45 for v in h2]
    h3 = [v * 0.22 for v in h3]
    sub = damped_sine((108.0, 82.0), 1.2, decay=2.6)  # 低频下坠（揭示感）
    sub = [v * 0.4 for v in sub]
    return mix(base, h2, h3, sub, gain=0.9)


# ----------------------------------------------------------------------
# 戏剧类 SFX（Wikimedia 覆盖不到的）
# ----------------------------------------------------------------------
def synth_slash(sec=0.5):
    """斬撃：金属扫掠 = 白噪声 × 扫频强调 + 快攻慢落包络。"""
    n = int(SR * sec)
    x = noise(n, 10)
    # 一阶低通随模拟扫频：alpha 从亮(0.9)滑到暗(0.12)
    y = [0.0] * n
    acc = 0.0
    for i in range(n):
        a = 0.9 - 0.78 * (i / n)
        acc += a * (x[i] - acc)
        y[i] = acc
    e = env_adsr(n, a=0.06, d=0.25, s=0.55, r=0.65, sustain_until=0.35)
    out = [y[i] * e[i] for i in range(n)]
    # 末尾轻斩低频脉冲
    thud = damped_sine((150.0, 90.0), 0.18, decay=14.0)
    out = mix(out, [v * 0.3 for v in thud], gain=0.9)
    return out


def synth_blood(sec=0.55):
    """血液：湿软低频咕嘟（60-90Hz 颤音 + 暗噪声底）。"""
    n = int(SR * sec)
    wob = [0.0] * n
    for i in range(n):
        t = i / SR
        f = 62.0 + 22.0 * math.sin(2 * math.pi * 4.5 * t)
        wob[i] = math.sin(2 * math.pi * f * t) * math.exp(-3.0 * t)
    bed = lowpass(noise(n, 11), 0.08)
    e = env_adsr(n, a=0.02, d=0.1, s=0.8, r=0.5, sustain_until=0.5)
    return mix([w * 0.9 for w in wob], [b * 0.5 for b in bed],
               gain=0.85) if False else [ (wob[i] * 0.9 + bed[i] * 0.5) * e[i] for i in range(n) ]


def synth_blood_drop(sec=0.35):
    """血滴：水滴物理（阻尼正弦频率下滑 1400→700Hz）。"""
    drop = damped_sine((1400.0, 700.0), sec, decay=18.0)
    e = env_adsr(len(drop), a=0.002, d=0.05, s=0.6, r=0.8, sustain_until=0.2)
    return [v * e[i] for i, v in enumerate(drop)]


def synth_blood_splash(sec=0.6):
    """血溅：噪声爆发（中高频） + 低频冲击打底。"""
    n = int(SR * sec)
    burst = lowpass(noise(n, 12), 0.5)
    e = env_adsr(n, a=0.003, d=0.12, s=0.4, r=0.8, sustain_until=0.2)
    thump = damped_sine((120.0, 60.0), 0.25, decay=10.0)
    out = [burst[i] * e[i] * 1.0 for i in range(n)]
    return mix(out, [v * 0.45 for v in thump], gain=0.9)


def synth_chain(sec=1.0):
    """铁链：随机时刻的金属碰撞（随机共振频率阻尼正弦）。"""
    rng = random.Random(13)
    n = int(SR * sec)
    out = [0.0] * n
    t = 0.05
    while t < sec - 0.05:
        f = rng.uniform(1700.0, 3600.0)
        hit = damped_sine(f, 0.09, decay=38.0)
        hit = [v * rng.uniform(0.4, 1.0) for v in hit]
        i0 = int(t * SR)
        for j, v in enumerate(hit):
            if i0 + j < n:
                out[i0 + j] += v
        t += rng.uniform(0.06, 0.16)
    # 金属泛音底噪
    spark = lowpass([v * 0.15 for v in noise(n, 14)], 0.7)
    return mix(out, spark, gain=0.8)


def synth_candle(sec=2.2):
    """蜡烛火苗：暗噪声 + 0.4-0.9Hz 火焰闪烁（慢幅调制）。"""
    n = int(SR * sec)
    bed = lowpass(noise(n, 15), 0.1)
    mod = [0.0] * n
    for i in range(n):
        t = i / SR
        flick = 0.75 + 0.2 * math.sin(2 * math.pi * 0.9 * t + math.sin(2 * math.pi * 0.31 * t))
        mod[i] = flick
    out = [bed[i] * mod[i] for i in range(n)]
    # 轻微噼啪（随机短脉冲）
    rng = random.Random(16)
    t = 0.3
    while t < sec - 0.2:
        pop = damped_sine(rng.uniform(2500.0, 4200.0), 0.03, decay=80.0)
        i0 = int(t * SR)
        for j, v in enumerate(pop):
            if i0 + j < n:
                out[i0 + j] += v * 0.5
        t += rng.uniform(0.25, 0.7)
    return [v * 0.6 for v in out]


def synth_lock(sec=0.16):
    """上锁：双金属脉冲（插销 2500Hz + 锁体 1400Hz，相隔 60ms）。"""
    p1 = damped_sine(2500.0, 0.06, decay=60.0)
    p2 = damped_sine(1400.0, 0.08, decay=45.0)
    gap = silence(0.06)
    out = p1 + gap + p2
    return [v * 0.85 for v in out]


def synth_footsteps_stone(sec=0.28):
    """石阶脚步：脆响噪声脉冲 + 低频冲击（比木地板更硬更亮）。"""
    n = int(SR * sec)
    hit = lowpass(noise(n, 17), 0.55)
    e = env_adsr(n, a=0.002, d=0.08, s=0.3, r=0.85, sustain_until=0.1)
    thud = damped_sine((90.0, 55.0), 0.16, decay=16.0)
    out = [hit[i] * e[i] for i in range(n)]
    return mix(out, [v * 0.5 for v in thud], gain=0.9)


def synth_doorbell(sec=0.9):
    """门铃：双音 ding-dong（E6→C6 钟磬，长衰减）。"""
    a = damped_sine(1318.5, 0.5, decay=5.5)
    b = damped_sine(1046.5, 0.6, decay=5.0)
    a = [v * 0.8 for v in a]
    out = a + b
    e = env_adsr(len(out), a=0.005, d=0.05, s=1.0, r=0.55, sustain_until=0.5)
    return [v * e[i] for i, v in enumerate(out)]


# ----------------------------------------------------------------------
# 环境层（长循环；首尾静音或波形连续保证无缝）
# ----------------------------------------------------------------------
def synth_ambience_wind(sec=30.0):
    """风声：深低通噪声 + 慢速风声起伏（0.08-0.2Hz 随机包络）。"""
    n = int(SR * sec)
    bed = lowpass(noise(n, 20), 0.05)
    # 无缝：用正弦和的包络，首尾同相
    mod = [0.0] * n
    for i in range(n):
        t = i / SR
        w = (0.55 + 0.28 * math.sin(2 * math.pi * 0.11 * t)
             + 0.15 * math.sin(2 * math.pi * 0.043 * t + 1.7)
             + 0.08 * math.sin(2 * math.pi * 0.021 * t + 4.2))
        mod[i] = max(0.1, w)
    out = [bed[i] * mod[i] for i in range(n)]
    # 首尾各 1s 淡入淡出（包络正弦窗，接缝处≈0）
    fade = int(SR * 1.0)
    for i in range(fade):
        k = math.sin(math.pi * i / (2 * fade)) ** 2
        out[i] *= k
        out[n - 1 - i] *= k
    return out


def synth_ambience_rain(sec=30.0):
    """雨声：宽带噪声 + 高频增强 + 细微随机起伏（首尾无缝窗）。
    [v1.1 修复] ①基底幅值 0.7→0.34（对齐环境层响度带 -20 LUFS 左右）
    ②无缝窗 1s 正弦 → 2s 线性斜坡（正弦窗在前 0.5s 已达 50% 幅值，
    噪声底压不住，循环接缝可闻；线性斜坡 0.5s 处仅 25%）。"""
    n = int(SR * sec)
    base = noise(n, 21)
    # 高通近似：原噪声 - 深低通 = 高频成分
    dark = lowpass(base, 0.06)
    bright = [b - d * 0.85 for b, d in zip(base, dark)]
    mod = [0.0] * n
    for i in range(n):
        t = i / SR
        mod[i] = 0.85 + 0.12 * math.sin(2 * math.pi * 0.073 * t + 0.9) \
                     + 0.06 * math.sin(2 * math.pi * 0.031 * t + 2.6)
    out = [bright[i] * mod[i] * 0.34 for i in range(n)]
    fade = int(SR * 2.0)  # 线性斜坡，首尾 2s
    for i in range(fade):
        k = i / fade
        out[i] *= k
        out[n - 1 - i] *= k
    return out


def synth_ambience_heartbeat(sec=5.0):
    """心跳循环层：lub-dub 双脉冲（低频阻尼正弦），1s 拍距 × 4 拍。
    [v1.1 修复] 首尾各留 0.5s 静默（旧版第一拍在 t=0，头部 -14.3 dBFS，
    循环时从静默突跳强脉冲 → 节奏错拍）。拍距保持 1.0s 不变。"""
    n = int(SR * sec)
    out = [0.0] * n
    # lub: 55Hz → dub: 42Hz，间隔 0.32s
    for beat_start in (0.5, 1.5, 2.5, 3.5):
        lub = damped_sine(55.0, 0.16, decay=9.0)
        dub = damped_sine(42.0, 0.14, decay=10.0)
        i0 = int((beat_start + 0.0) * SR)
        i1 = int((beat_start + 0.32) * SR)
        for j, v in enumerate(lub):
            if i0 + j < n:
                out[i0 + j] += v * 1.0
        for j, v in enumerate(dub):
            if i1 + j < n:
                out[i1 + j] += v * 0.7
    return [v * 0.9 for v in out]


def synth_ambience_footsteps(sec=24.0):
    """脚步环境层：稀疏脚步序列（随机间隔 0.7-1.2s），首尾静音无缝。"""
    rng = random.Random(22)
    n = int(SR * sec)
    out = [0.0] * n
    t = 0.0
    while t < sec - 1.0:
        hit = lowpass(noise(int(0.28 * SR), rng.randrange(1000, 9999)), 0.5)
        e = env_adsr(len(hit), a=0.002, d=0.08, s=0.3, r=0.85, sustain_until=0.1)
        thud = damped_sine((85.0, 55.0), 0.15, decay=15.0)
        i0 = int(t * SR)
        for j in range(len(hit)):
            if i0 + j < n:
                th = thud[j] if j < len(thud) else 0.0
                out[i0 + j] += hit[j] * e[j] * 0.9 + th * 0.45
        t += rng.uniform(0.7, 1.25)
    fade = int(SR * 0.4)
    for i in range(fade):
        k = math.sin(math.pi * i / (2 * fade)) ** 2
        out[i] *= k
        out[n - 1 - i] *= k
    return out


# ----------------------------------------------------------------------
# 注册表
# ----------------------------------------------------------------------
JOBS = [
    ("sfx_click.wav",            synth_click),
    ("sfx_hover.wav",            synth_hover),
    ("sfx_chapter_start.wav",    synth_chapter_start),
    ("sfx_ending_reveal.wav",    synth_ending_reveal),
    ("sfx_slash.wav",            synth_slash),
    ("sfx_blood.wav",            synth_blood),
    ("sfx_blood_drop.wav",       synth_blood_drop),
    ("sfx_blood_splash.wav",     synth_blood_splash),
    ("sfx_chain.wav",            synth_chain),
    ("sfx_candle.wav",           synth_candle),
    ("sfx_lock.wav",             synth_lock),
    ("sfx_footsteps_stone.wav",  synth_footsteps_stone),
    ("sfx_doorbell.wav",         synth_doorbell),
    ("ambience_wind.wav",        synth_ambience_wind),
    ("ambience_rain.wav",        synth_ambience_rain),
    ("ambience_heartbeat.wav",   synth_ambience_heartbeat),
    ("ambience_footsteps.wav",   synth_ambience_footsteps),
]


def main():
    force = "--force" in os.sys.argv
    os.makedirs(OUT, exist_ok=True)
    made, skipped, failed = 0, 0, 0
    for fname, fn in JOBS:
        dst = os.path.join(OUT, fname)
        if os.path.exists(dst) and not force:
            print("  [跳过] %s（已存在）" % fname)
            skipped += 1
            continue
        try:
            samples = fn()
            write_wav(dst, samples)
            sz = os.path.getsize(dst)
            dur = len(samples) / SR
            print("  [生成] %s  %.1fs  %d B" % (fname, dur, sz))
            made += 1
        except Exception as exc:  # noqa: BLE001
            print("  [失败] %s  %s" % (fname, exc))
            failed += 1
    print("=== 合成完成: 生成=%d 跳过=%d 失败=%d → %s ===" % (made, skipped, failed, OUT))


if __name__ == "__main__":
    main()
