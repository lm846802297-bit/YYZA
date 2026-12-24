# -*- coding: utf-8 -*-
"""
《鸦》DLC 配乐合成器（2026-10-25）
=====================================================================
为鸦 DLC 全篇 27 章生成专属 BGM / SFX / 环境音。零版权（自产资产）。

为什么自己合成而不全靠下载：
  鸦的调性是「日式村落 · 祭仪 · 湿气 · 人偶」，而项目现有 42 首 BGM 全是
  西洋哥特/华尔兹/圣咏（bgm_hall_gothic / bgm_valse_gymnopedie / bgm_schubert_tod）
  ⇒ 直接复用会让鸦听起来像有翼之暗的主线。合成本地音阶曲目是唯一不撞调的办法。

音乐语法（日本传统）：
  · 都节音阶（miyako-bushi）：D  E♭  G  A  B♭   —— 阴郁、物哀
  · 平调子（hirajoshi）：      D  E   F  A  B♭   —— 更空、更远
  · 琉球音阶：                D  E   F  G   B    —— 明亮（祭典用）

乐器模型（纯 numpy 数学生成，无采样）：
  koto      拨弦：快速起振 + 指数衰减 + 泛音列 + 微弱失谐
  shakuhachi 尺八：气噪声 + 基音 + 滑音 + 慢颤音
  taiko     太鼓：低频正弦下滑 + 噪声冲击包络
  bell      钟/铃：非谐泛音（1, 2.76, 5.4, 8.9）+ 长衰减
  musicbox  音乐盒：高音正弦 + 快衰减 + 每音随机失谐（走音感）
  drone     持续低音：两个微失谐正弦 + 缓慢 LFO

用法：
  python tools/synth_nohu_audio.py                 # 生成全部（已存在则跳过）
  python tools/synth_nohu_audio.py --force         # 强制覆盖
  python tools/synth_nohu_audio.py --only bgm      # 只做 bgm / sfx / amb
  python tools/synth_nohu_audio.py --list          # 列清单不生成

输出落点：YYZA/game/audio/{bgm,sfx}/  44.1kHz 16-bit mono

⚠️ 2026-12-23 QA231 注：实际入库的 bgm_nohu_kagura / bgm_nohu_truth 是 OGA 下载曲
（时长与波形同本脚本 builder 不同），bgm_nohu_fire 另有 loudnorm dynamic 后处理
（提交 de4a3624）；⛔ 勿用本脚本 --force 覆盖这三项。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import math
import wave
import random
import argparse

import numpy as np

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BGM_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "bgm")
SFX_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "sfx")

# ---- 音阶（半音数，相对主音）----
SCALE_MIYAKO = [0, 1, 5, 7, 8]          # 都节：D E♭ G A B♭
SCALE_HIRAJO = [0, 2, 3, 7, 8]          # 平调子：D E F A B♭
SCALE_RYUKYU = [0, 2, 5, 7, 11]         # 琉球：D E F G B

BASE_HZ = 146.83                         # D3


def note_hz(step, scale, base=BASE_HZ, octave=0):
    """音阶级数 → 频率。step 可跨八度（负数亦可）。"""
    n = len(scale)
    oct_i = step // n
    idx = step % n
    semi = scale[idx] + 12 * (oct_i + octave)
    return base * (2.0 ** (semi / 12.0))


def env_adsr(n, a=0.01, d=0.1, s=0.7, r=0.3, hold=0.6):
    """ADSR 包络，长度 n。hold 为 sustain 占比（0-1）。"""
    a_n = max(1, int(n * a))
    d_n = max(1, int(n * d))
    r_n = max(1, int(n * r))
    s_n = max(0, int(n * hold) - a_n - d_n)
    total = a_n + d_n + s_n + r_n
    if total > n:
        scale = n / total
        a_n, d_n, s_n, r_n = (max(1, int(x * scale)) for x in (a_n, d_n, s_n, r_n))
    parts = [
        np.linspace(0, 1, a_n, endpoint=False),
        np.linspace(1, s, d_n, endpoint=False),
        np.full(s_n, s),
        np.linspace(s, 0, r_n),
    ]
    e = np.concatenate(parts)
    if len(e) < n:
        e = np.concatenate([e, np.zeros(n - len(e))])
    return e[:n]


def exp_decay(n, tau):
    """指数衰减包络（tau 秒）。"""
    t = np.arange(n) / SR
    return np.exp(-t / max(1e-4, tau))


def norm(x, peak=0.85):
    m = np.max(np.abs(x))
    if m < 1e-9:
        return x
    return x * (peak / m)


def fade_loop(x, ms=40):
    """首尾微淡入淡出，消除 loop 接缝的爆音。"""
    n = int(SR * ms / 1000.0)
    if n * 2 >= len(x):
        return x
    ramp = np.linspace(0, 1, n)
    y = x.copy()
    y[:n] *= ramp
    y[-n:] *= ramp[::-1]
    return y


def rng(seed):
    return np.random.default_rng(seed)


# ---------------------------------------------------------------------
# 母带处理（2026-10-25 加 · 频谱体检后补）
# ---------------------------------------------------------------------
# 为什么需要：首轮 29 曲实测频谱后，death／shrine_far／ruin／confront_low 的
# <80Hz 占比达 30~44%（重心 298~374Hz）——次低频在笔记本扬声器上根本不发声，
# 只白占动态余量，听感变成「闷+糊」。kagura 峰值更是 +0.6 dBFS（数字域削波）。
# 对策＝三段：① 40Hz 高通砍掉不可闻次低频；② 低频过量者做 200Hz 温和搁架衰减；
#            ③ 软限幅保证峰值 ≤ -1 dBFS（对齐 audio_levels.py 的 PEAK_CEILING）。
def _biquad_hp(x, fc, sr=SR, q=0.707):
    """二阶 Butterworth 高通（RBJ 公式）。"""
    w0 = 2 * math.pi * fc / sr
    alpha = math.sin(w0) / (2 * q)
    b0, b1, b2 = (1 + math.cos(w0)) / 2, -(1 + math.cos(w0)), (1 + math.cos(w0)) / 2
    a0, a1, a2 = 1 + alpha, -2 * math.cos(w0), 1 - alpha
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    for i in range(len(x)):
        xn = x[i]
        yn = (b0 * xn + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0
        x2, x1 = x1, xn
        y2, y1 = y1, yn
        y[i] = yn
    return y


def _hp_fast(x, fc, sr=SR, q=0.707):
    """高通：二阶 Butterworth IIR（逐样本递推）。

    ⚠️ 2026-10-25 教训：首版用频域（rfft→乘幅频→irfft）实现，实测**反而把
    <80Hz 占比从 30% 抬到 70~90%**——因为零相位频域滤波去掉了相位关系后，
    irfft 的结果在低频处重新堆积，且随后 peak 归一把它整体抬起来。
    ⇒ 必须用真 IIR（有相位、有真实衰减斜率）。
    """
    n = len(x)
    if n == 0:
        return x
    w0 = 2 * math.pi * fc / sr
    alpha = math.sin(w0) / (2 * q)
    cw = math.cos(w0)
    b0 = (1 + cw) / 2
    b1 = -(1 + cw)
    b2 = (1 + cw) / 2
    a0 = 1 + alpha
    a1 = -2 * cw
    a2 = 1 - alpha
    # 归一化
    b0 /= a0; b1 /= a0; b2 /= a0; a1 /= a0; a2 /= a0
    y = np.empty(n, dtype=np.float64)
    x1 = x2 = y1 = y2 = 0.0
    xa = x.tolist()
    for i in range(n):
        xn = xa[i]
        yn = b0 * xn + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2 = x1; x1 = xn
        y2 = y1; y1 = yn
        y[i] = yn
    return y


def _lp_iir(x, fc, sr=SR, q=0.707):
    """低通 IIR（二阶 Butterworth），用于给「亮」的曲目压高频毛刺。"""
    n = len(x)
    if n == 0:
        return x
    w0 = 2 * math.pi * fc / sr
    alpha = math.sin(w0) / (2 * q)
    cw = math.cos(w0)
    b0 = (1 - cw) / 2
    b1 = 1 - cw
    b2 = (1 - cw) / 2
    a0 = 1 + alpha
    a1 = -2 * cw
    a2 = 1 - alpha
    b0 /= a0; b1 /= a0; b2 /= a0; a1 /= a0; a2 /= a0
    y = np.empty(n, dtype=np.float64)
    x1 = x2 = y1 = y2 = 0.0
    xa = x.tolist()
    for i in range(n):
        xn = xa[i]
        yn = b0 * xn + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2 = x1; x1 = xn
        y2 = y1; y1 = yn
        y[i] = yn
    return y


def _shelf_cut(x, fc, gain_db, sr=SR):
    """低频搁架衰减（频域，仅用于整形、不承担主高通职责）。"""
    n = len(x)
    if n == 0 or not gain_db:
        return x
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / sr)
    g = 10 ** (gain_db / 20.0)
    t = np.clip(f / max(fc, 1e-9), 0, None)
    curve = g + (1 - g) * np.clip((t - 1.0) / 2.0, 0, 1)
    curve = np.where(f <= fc, g, curve)
    return np.fft.irfft(X * curve, n=n)


def master(x, sr=SR, peak_db=-1.0, hp=70.0, low_cut_db=None, low_fc=250.0):
    """统一母带：IIR 高通 → 可选低频搁架 → 软限幅 → 峰值归一到 peak_db。

    hp 默认 70Hz：砍掉笔记本扬声器发不出的次低频（实测原 40Hz 不够，
    sub 20–80Hz 仍占 30~44%）。
    """
    y = np.asarray(x, dtype=np.float64)
    if hp:
        y = _hp_fast(y, hp, sr)
    if low_cut_db:
        y = _shelf_cut(y, low_fc, -abs(low_cut_db), sr)
    m = np.max(np.abs(y))
    if m > 1e-9:
        y = y / m
    knee = 0.72
    a = np.abs(y)
    over = a > knee
    y[over] = np.sign(y[over]) * (knee + (1 - knee) * np.tanh((a[over] - knee) / (1 - knee)))
    m2 = np.max(np.abs(y))
    target = 10 ** (peak_db / 20.0)
    if m2 > 1e-9:
        y = y * (target / m2)
    return y


# ---------------------------------------------------------------------
# 乐器模型
# ---------------------------------------------------------------------
def inst_koto(freq, dur, vel=0.8, bright=1.0, seed=0):
    """筝：拨弦。快速起振 + 指数衰减 + 泛音列（含筝特有的按音失谐）。"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    # 泛音：基音 + 2 + 3 + 4.2（筝的非整数泛音，产生金属感）
    partials = [(1.0, 1.00), (2.0, 0.42 * bright), (3.0, 0.20 * bright),
                (4.2, 0.10 * bright), (5.4, 0.05 * bright)]
    y = np.zeros(n)
    for mult, amp in partials:
        detune = 1.0 + g.uniform(-0.0018, 0.0018)   # 每弦微失谐
        y += amp * np.sin(2 * np.pi * freq * mult * detune * t)
    # 拨弦瞬态：极短的噪声burst
    att = int(0.004 * SR)
    y[:att] += g.normal(0, 0.25, att) * np.linspace(1, 0, att)
    # 双段衰减：先快后慢（弦振动的典型行为）
    y *= (0.55 * exp_decay(n, dur * 0.12) + 0.45 * exp_decay(n, dur * 0.55))
    y *= env_adsr(n, a=0.002, d=0.05, s=0.85, r=0.35, hold=0.7)
    return y * vel


def inst_shakuhachi(freq, dur, vel=0.7, seed=0, slide=None):
    """尺八：气声 + 基音 + 滑音 + 慢颤音（吹奏的呼吸感）。"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    # 滑音：从 slide 频率滑到目标（或反）
    if slide:
        ratio = slide / freq
        glide = ratio + (1 - ratio) * np.clip(t / min(0.35, dur * 0.4), 0, 1)
    else:
        glide = 1.0
    vib_rate = 4.6 + g.uniform(-0.5, 0.5)
    vib = 1.0 + 0.008 * np.sin(2 * np.pi * vib_rate * t)
    phase = 2 * np.pi * freq * np.cumsum(glide * vib) / SR
    tone = np.sin(phase) + 0.28 * np.sin(2 * phase) + 0.10 * np.sin(3 * phase)
    # 气噪声：带通近似（对白噪声做一阶差分再低通）
    breath = g.normal(0, 1, n)
    breath = np.convolve(breath, np.ones(9) / 9, mode="same")
    breath = np.diff(breath, prepend=0.0)
    breath *= 0.055
    y = tone * 0.85 + breath
    y *= env_adsr(n, a=0.10, d=0.14, s=0.72, r=0.30, hold=0.6)
    return y * vel


def inst_taiko(dur=0.9, vel=1.0, low=68.0, seed=0):
    """太鼓：低频正弦下滑 + 噪声冲击（鼓皮与槌击分离）。"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    # 鼓身：频率从 low*1.9 快速下滑到 low
    f = low * (1.0 + 0.9 * np.exp(-t / 0.035))
    body = np.sin(2 * np.pi * np.cumsum(f) / SR)
    body *= exp_decay(n, dur * 0.30)
    # 槌击：短噪声
    hit_n = int(0.02 * SR)
    hit = g.normal(0, 1, hit_n) * exp_decay(hit_n, 0.006)
    y = body * 0.9
    y[:hit_n] += hit * 0.5
    # 低频隆隆（皮膜余振）
    y += 0.18 * np.sin(2 * np.pi * low * 0.5 * t) * exp_decay(n, dur * 0.5)
    return y * vel


def inst_bell(freq, dur, vel=0.8, seed=0, bright=1.0, body=1.0):
    """钟/铃：非谐泛音 + 长衰减（寺院梵钟的金属非谐性）。

    bright/body（2026-12-25 QA243）：按比例调泛音/基频，只有 bgm_death 显式传；
    默认 1.0，其余曲目输出保持不变。
    """
    n = int(dur * SR)
    t = np.arange(n) / SR
    partials = [(1.0, 1.00 * body), (2.76, 0.50 * bright), (5.40, 0.28 * bright),
                (8.93, 0.14 * bright), (13.3, 0.07 * bright)]
    y = np.zeros(n)
    for mult, amp in partials:
        y += amp * np.sin(2 * np.pi * freq * mult * t) * exp_decay(n, dur * (0.45 / mult ** 0.4))
    y *= env_adsr(n, a=0.001, d=0.08, s=0.75, r=0.30, hold=0.75)
    return y * vel


def inst_musicbox(freq, dur, vel=0.7, seed=0, out_of_tune=0.008):
    """音乐盒：高音正弦 + 快衰减 + 每音随机失谐（走音的机械感）。"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    detune = 1.0 + g.uniform(-out_of_tune, out_of_tune)
    f = freq * detune
    y = (np.sin(2 * np.pi * f * t) + 0.30 * np.sin(2 * np.pi * 2 * f * t)
         + 0.12 * np.sin(2 * np.pi * 3.01 * f * t))
    y *= exp_decay(n, dur * 0.22)
    y *= env_adsr(n, a=0.001, d=0.03, s=0.6, r=0.4, hold=0.5)
    return y * vel


def inst_drone(freq, dur, vel=0.5, seed=0, beats=0.35):
    """持续低音：两个微失谐正弦产生缓慢拍频 + 极慢 LFO。

    ⚠️ 2026-12-23 QA231：旧版套 env_adsr(hold=0.72, r=0.25) ⇒ 48s 曲最后 1.4s
    是纯静音、且低音从 72% 处开始衰减 12s ⇒ 循环回跳时低音整层消失（audit 报
    「loop差」19 首＋6 首长静音）。循环曲要求底噪型持续音首尾无断层 ⇒ 把基频、
    拍频、二次谐波与 LFO 全部量化到整数周期/曲长，相位在 dur 处严格闭合；
    不再套长释放包络（首尾 15ms 防爆音由 emit() 的总线边缘淡化负责）。
    """
    n = int(dur * SR)
    if n <= 0:
        return np.zeros(0)
    t = np.arange(n) / SR
    def _q(f):
        return max(1, round(f * dur)) / dur
    f1 = _q(freq)
    f2 = _q(freq + beats)
    f3 = _q(freq * 2)
    fl = _q(0.06)
    a = np.sin(2 * np.pi * f1 * t)
    b = np.sin(2 * np.pi * f2 * t)
    lfo = 0.85 + 0.15 * np.sin(2 * np.pi * fl * t)
    y = (a + b) * 0.5 * lfo
    y += 0.16 * np.sin(2 * np.pi * f3 * t)
    return y * vel


def noise_wind(dur, vel=0.5, seed=0, cutoff_hi=0.06):
    """风：低通白噪声 + 缓慢起伏。"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = g.normal(0, 1, n)
    # 简易单极点低通（cutoff_hi 越小越闷）
    y = np.zeros(n)
    prev = 0.0
    for i in range(0, n, 1):
        prev = prev + cutoff_hi * (x[i] - prev)
        y[i] = prev
    # 阵风起伏
    gust = 0.55 + 0.45 * np.sin(2 * np.pi * 0.07 * t + g.uniform(0, 6))
    gust *= 0.7 + 0.3 * np.sin(2 * np.pi * 0.021 * t)
    y *= gust
    return norm(y, 1.0) * vel


def noise_rain(dur, vel=0.5, seed=0):
    """雨：高频噪声 + 稀疏水滴。"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    y = g.normal(0, 1, n)
    # 高频加重（雨声偏高频）
    y = np.diff(y, prepend=0.0) * 0.6 + y * 0.4
    # 缓慢起伏
    t = np.arange(n) / SR
    y *= 0.8 + 0.2 * np.sin(2 * np.pi * 0.05 * t)
    y = norm(y, 1.0) * vel
    return y


def noise_cicada(dur, vel=0.45, seed=0):
    """蝉鸣：调幅噪声（夏末的主基调）。用 4~6kHz 带的 AM 模拟「知了」的颤。"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    base = g.normal(0, 1, n)
    # 一阶差分 → 抬高频
    hi = np.diff(base, prepend=0.0)
    hi = np.diff(hi, prepend=0.0)
    # AM：蝉的「唧——」颤动
    am = 0.5 + 0.5 * np.sin(2 * np.pi * 42.0 * t)
    am *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.31 * t)
    y = hi * am
    # 多只蝉：不同相位的第二层
    am2 = 0.5 + 0.5 * np.sin(2 * np.pi * 37.0 * t + 1.7)
    y += hi * am2 * 0.45
    return norm(y, 1.0) * vel


def noise_crows(dur, vel=0.6, seed=0, density=0.55):
    """鸦群：多声部「嘎」——带通噪声 + 快速下滑的基频。"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    y = np.zeros(n)
    count = int(dur * density * 3)
    for k in range(count):
        start = int(g.uniform(0, max(0.01, dur - 0.4)) * SR)
        ln = int(g.uniform(0.16, 0.34) * SR)
        if start + ln > n:
            continue
        lt = np.arange(ln) / SR
        f0 = g.uniform(380, 620)
        # 鸦叫：频率下滑 + 强烈谐波 + 噪声
        f = f0 * (1.0 - 0.28 * lt / (ln / SR))
        ph = 2 * np.pi * np.cumsum(f) / SR
        tone = np.sin(ph) + 0.6 * np.sin(2 * ph) + 0.35 * np.sin(3 * ph)
        rasp = g.normal(0, 1, ln)
        env = env_adsr(ln, a=0.02, d=0.12, s=0.55, r=0.35, hold=0.5)
        y[start:start + ln] += (tone * 0.6 + rasp * 0.4) * env * g.uniform(0.35, 0.9)
    return norm(y, 1.0) * vel


# ---------------------------------------------------------------------
# 编排工具
# ---------------------------------------------------------------------
def place(buf, sig, at_sec, gain=1.0):
    """把 sig 叠加到 buf 的 at_sec 位置（越界自动裁剪）。"""
    i = int(at_sec * SR)
    if i < 0 or i >= len(buf):
        return
    m = min(len(sig), len(buf) - i)
    if m <= 0:
        return
    buf[i:i + m] += sig[:m] * gain


def loopfit(buf, dur):
    """把 buf 裁/补到精确 dur 秒。"""
    n = int(dur * SR)
    if len(buf) >= n:
        return buf[:n]
    return np.concatenate([buf, np.zeros(n - len(buf))])


def edge_fade(x, ms=15):
    """总线首尾极短等增益淡化，消掉母带 IIR/FFT 在端点留下的接缝跳变。

    2026-12-23 QA231：15ms 对听感无影响；母带之后再施加（调用点见 emit），
    否则 master() 的高通/搁架会重新引入首尾非零。
    """
    y = np.asarray(x, dtype=np.float64).copy()
    n = int(SR * ms / 1000.0)
    if n * 2 >= len(y) or n <= 0:
        return y
    ramp = np.linspace(0.0, 1.0, n)
    y[:n] *= ramp
    y[-n:] *= ramp[::-1]
    return y


def melody(buf, notes, scale, base=BASE_HZ, octave=0, gain=1.0, seed=0, inst="koto", **kw):
    """notes = [(step, start_sec, dur_sec, vel), ...]"""
    for k, item in enumerate(notes):
        step, st, du, vel = item
        f = note_hz(step, scale, base=base, octave=octave)
        if inst == "koto":
            sig = inst_koto(f, du, vel=vel, seed=seed + k, **kw)
        elif inst == "shaku":
            sig = inst_shakuhachi(f, du, vel=vel, seed=seed + k, **kw)
        elif inst == "bell":
            sig = inst_bell(f, du, vel=vel, seed=seed + k)
        elif inst == "box":
            sig = inst_musicbox(f, du, vel=vel, seed=seed + k, **kw)
        else:
            sig = inst_koto(f, du, vel=vel, seed=seed + k)
        place(buf, sig, st, gain)


def taiko_pattern(buf, times, gain=1.0, low=68.0, accented=()):
    for k, st in enumerate(times):
        v = 1.0 if k in accented else 0.62
        place(buf, inst_taiko(0.9, vel=v, low=low, seed=1000 + k), st, gain)


def drone_bed(buf, freq, dur, gain=0.35, seed=0, beats=0.35):
    place(buf, inst_drone(freq, dur, vel=1.0, seed=seed, beats=beats), 0.0, gain)


# ---------------------------------------------------------------------
# BGM 曲目定义（返回 (dur_sec, builder)）
# ---------------------------------------------------------------------
S = SCALE_MIYAKO
H = SCALE_HIRAJO
R = SCALE_RYUKYU


def bgm_village_calm():
    """A 日常·夏末：筝的平缓分解 + 蝉鸣 + 极轻低音。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 低音铺底：D 与 A（属音）
    drone_bed(b, note_hz(0, S), dur, gain=0.14, beats=0.22)
    drone_bed(b, note_hz(3, S), dur, gain=0.09, beats=0.31)
    # 筝：五声音阶上下行，4 小节一句
    seq = [0, 2, 3, 4, 3, 2, 0, 2]
    times = [0.0, 0.9, 1.8, 2.7, 3.6, 4.5, 5.4, 6.3]
    for rep in range(6):
        off = rep * 7.4
        for k, (st, tm) in enumerate(zip(seq, times)):
            # 2026-10-25 校正：首版 mid+hi 仅 26.4%（重心 7622 全靠蝉的 air）
            # ⇒ 筝上移一个八度并提亮，日常曲要「听得见旋律」
            place(b, inst_koto(note_hz(st, S, octave=1), 3.2, vel=0.55 if k % 2 else 0.72,
                               bright=1.6, seed=rep * 10 + k), off + tm, 0.34)
        # 每句末加一个高八度泛音
        place(b, inst_koto(note_hz(4, S, octave=1), 2.4, vel=0.35, seed=200 + rep),
              off + 6.3, 0.16)
    # 蝉鸣环境（很轻，作为「夏末」的签名）
    place(b, noise_cicada(dur, vel=1.0, seed=7), 0.0, 0.055)
    return loopfit(b, dur)


def bgm_unease():
    """B 违和·被凝视：不协和二度 + 低频持续 + 稀疏筝点。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    drone_bed(b, note_hz(0, S) / 2, dur, gain=0.22, beats=0.18)
    # 小二度摩擦（D 与 E♭ 同响）—— 违和的核心
    drone_bed(b, note_hz(1, S) / 2, dur, gain=0.13, beats=0.27)
    # 稀疏的筝单音，像有人在暗处拨弦
    for k, (st, tm) in enumerate([(4, 1.2), (2, 8.5), (3, 15.0), (0, 22.4),
                                  (4, 29.8), (1, 36.2), (2, 42.1)]):
        place(b, inst_koto(note_hz(st, S, octave=1), 4.0, vel=0.5, seed=300 + k), tm, 0.22)
    # 极轻的高频颤音（被注视的生理感）
    t = np.arange(int(dur * SR)) / SR
    trem = 0.012 * np.sin(2 * np.pi * 5200 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.13 * t))
    b += trem
    return loopfit(b, dur)


def bgm_memory():
    """回忆：钢琴式衰减音型 + 筝的应答（暖中带涩）。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 用筝模拟的分解和弦（都节的 I-IV 感）
    arp = [0, 2, 3, 4, 3, 2, 3, 0]
    for rep in range(8):
        off = rep * 5.9
        for k, st in enumerate(arp):
            place(b, inst_koto(note_hz(st, S, octave=1), 2.8,
                               vel=0.42 + 0.12 * (k == 0), seed=400 + rep * 8 + k),
                  off + k * 0.62, 0.26)
    # 长音旋律（尺八，代表「记忆里的人声」）
    for k, (st, tm, du) in enumerate([(3, 4.2, 3.0), (2, 11.0, 2.6), (4, 18.5, 3.4),
                                      (3, 26.0, 3.0), (2, 33.5, 2.8), (0, 40.0, 4.0)]):
        place(b, inst_shakuhachi(note_hz(st, S), du, vel=0.42, seed=500 + k), tm, 0.30)
    drone_bed(b, note_hz(0, S) / 2, dur, gain=0.10, beats=0.15)
    return loopfit(b, dur)


def bgm_sakura():
    """少年（樱花/橘花）：筝独奏，轻盈但有阴影。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 快一点的筝型（少年跑动）
    fig = [0, 2, 3, 4, 3, 2, 0]
    for rep in range(12):
        # 2026-12-23 QA231：原 3.9s×12=46.8s，末音 46.3s 就衰减完 ⇒ 尾部 0.5s 纯静音、
        # 循环接缝掉能量。改成 4.0s×12=48.0s，让末音持续跨过循环点。
        off = rep * 4.0
        for k, st in enumerate(fig):
            place(b, inst_koto(note_hz(st, S, octave=1), 2.2, vel=0.5, seed=600 + rep * 7 + k),
                  off + k * 0.42, 0.25)
    # 低音偶尔一个长音，暗示阴影
    for k, tm in enumerate([0.0, 8.0, 16.0, 24.0, 32.0, 40.0]):
        place(b, inst_koto(note_hz(0, S) / 2, 5.0, vel=0.42, seed=700 + k), tm, 0.22)
    return loopfit(b, dur)


def bgm_ruin():
    """废屋：低频嗡鸣 + 木腐的吱呀。平调子。

    ⚠️ 2026-10-25 校正：首版 drone 用 note_hz(0,H)/2 ＝ 73Hz（正落 sub 区），
    实测 <250Hz 占 88%、中频只有 8.8% ⇒ 听起来是一团嗡嗡。
    改为 drone 落在 147Hz（D3）与 220Hz，并加大筝的分量与亮度。
    """
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # drone 上移一个八度到 D3（147Hz），避开 sub 区
    drone_bed(b, note_hz(0, H), dur, gain=0.24, beats=0.11)
    drone_bed(b, note_hz(2, H), dur, gain=0.13, beats=0.23)
    # 木梁的吱呀（中频，不再是纯低频）
    g = np.random.default_rng(810)
    for k in range(7):
        tm = g.uniform(0, dur - 2.0)
        ln = int(1.6 * SR)
        lt = np.arange(ln) / SR
        f = 220 * (1.0 + 0.05 * np.sin(2 * np.pi * 0.7 * lt))
        creak = np.sin(2 * np.pi * np.cumsum(f) / SR) * exp_decay(ln, 0.8)
        place(b, creak, tm, 0.13)
    # 筝：中频主体，比首版更亮更密
    for k, (st, tm) in enumerate([(0, 4.0), (3, 11.0), (2, 18.0), (4, 25.0),
                                  (1, 32.0), (3, 39.0)]):
        place(b, inst_koto(note_hz(st, H), 5.0, vel=0.50, bright=1.3, seed=820 + k), tm, 0.30)
    return loopfit(b, dur)


def bgm_death():
    """死亡：钟 + 静。不做煽情。

    2026-12-25 QA243：原曲重心 334（<80Hz 占 29.3%，audit 报「过闷」）。
    保留原钟低音音高（D2）与段落结构，只降基频 body=0.52、提泛音 bright=1.8，
    筝 0.16→0.22（vel .30→.34、bright 1.4）、drone .14→.10
    ⇒ 重心 422、<80Hz 12.0%，过闷提示消除。
    """
    dur = 40.0
    b = np.zeros(int(dur * SR))
    for k, tm in enumerate([0.0, 13.0, 26.0]):
        place(b, inst_bell(note_hz(0, S) / 2, 12.0, vel=0.62, seed=900 + k,
                           bright=1.8, body=0.52), tm, 0.55)
    drone_bed(b, note_hz(0, S) / 4, dur, gain=0.10, beats=0.09)
    # 极轻的筝点
    for k, (st, tm) in enumerate([(2, 6.0), (0, 19.0), (1, 32.0)]):
        place(b, inst_koto(note_hz(st, S), 4.5, vel=0.34, bright=1.4, seed=920 + k), tm, 0.22)
    return loopfit(b, dur)


def bgm_dread():
    """恐怖·逼近：低频心跳 + 高频颤音 + 不协和。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    drone_bed(b, note_hz(0, H) / 2, dur, gain=0.30, beats=0.19)
    drone_bed(b, note_hz(1, S) / 2, dur, gain=0.16, beats=0.33)
    # 心跳（低沉双拍）
    t0 = 0.0
    while t0 < dur - 1.0:
        place(b, inst_taiko(0.32, vel=0.55, low=44.0, seed=950), t0, 0.30)
        place(b, inst_taiko(0.30, vel=0.34, low=44.0, seed=951), t0 + 0.28, 0.22)
        t0 += 1.55
    # 高频颤音（神经质）
    t = np.arange(int(dur * SR)) / SR
    tr = 0.014 * np.sin(2 * np.pi * 3700 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.37 * t))
    b += tr
    # 偶尔一记不协和筝
    for k, (st, tm) in enumerate([(1, 9.0), (4, 21.0), (1, 33.0), (0, 44.0)]):
        place(b, inst_koto(note_hz(st, S, octave=1), 3.0, vel=0.40, seed=970 + k), tm, 0.18)
    return loopfit(b, dur)


def bgm_doll():
    """人偶：走音的音乐盒 + 极轻的低音阴影。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 音乐盒旋律（都节，但故意失谐、有停顿）
    mel = [(4, 0.0), (3, 1.05), (2, 2.1), (0, 3.15), (2, 4.6), (3, 5.65), (4, 6.7)]
    for rep in range(6):
        off = rep * 7.9
        for k, (st, tm) in enumerate(mel):
            place(b, inst_musicbox(note_hz(st, S, octave=2), 2.6, vel=0.5,
                                   seed=1100 + rep * 7 + k, out_of_tune=0.011),
                  off + tm, 0.24)
    # 低音阴影
    drone_bed(b, note_hz(0, S) / 2, dur, gain=0.13, beats=0.26)
    drone_bed(b, note_hz(1, S) / 2, dur, gain=0.08, beats=0.35)
    return loopfit(b, dur)


def bgm_kagura():
    """薪能·祭仪：太鼓 + 笛（能管的不规则音）。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 太鼓：基本 8 拍循环
    beat = 1.15
    # 2026-12-23 QA231：旧 grid 1.15s×41=47.15 不到 48s（第 42 拍越界）⇒ 尾部只剩低音、
    # 鼓点在循环点断拍。把拍长量化到整曲可整除，保证拍网格跨循环连续。
    beat = dur / round(dur / beat)
    times = [i * beat for i in range(int(round(dur / beat)))]
    taiko_pattern(b, times, gain=0.42, low=66.0, accented=(0, 4))
    # 第二层：更慢的大鼓（每 4 拍）
    for k in range(int(dur / (beat * 4))):
        place(b, inst_taiko(1.4, vel=0.85, low=46.0, seed=1200 + k), k * beat * 4, 0.30)
    # 能管：不规则的长音（模拟能乐的「アシライ」）
    for k, (st, tm, du) in enumerate([(3, 2.0, 2.2), (4, 6.5, 1.8), (2, 11.0, 2.6),
                                      (3, 16.0, 2.0), (0, 20.5, 2.8), (4, 26.0, 2.2),
                                      (3, 31.0, 2.4), (2, 36.0, 2.0), (4, 41.0, 2.6)]):
        place(b, inst_shakuhachi(note_hz(st, R, octave=1), du, vel=0.40, seed=1220 + k), tm, 0.26)
    # 人声远景（低频嗡鸣模拟）
    drone_bed(b, note_hz(0, R) / 2, dur, gain=0.10, beats=0.14)
    return loopfit(b, dur)


def bgm_matsuri():
    """祭典（空无一人的街道）：太鼓 + 呼声远景，但空。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    beat = 0.92
    # 2026-12-23 QA231：旧 grid 0.92s×52 最后一拍在 46.92s，47.82s 后到循环点前
    # 只剩人群底噪 ⇒ loop 比 0.05。量化拍长到整曲可整除，让末拍延续到循环点。
    beat = dur / round(dur / beat)
    times = [i * beat for i in range(int(round(dur / beat)))]
    taiko_pattern(b, times, gain=0.38, low=72.0, accented=(0, 3, 6))
    # 笛：琉球音阶，短促反复（祭典的欢快，但因为「空」而显得诡异）
    for rep in range(12):
        off = rep * 3.85
        for k, (st, tm) in enumerate([(0, 0.0), (2, 0.45), (3, 0.9), (4, 1.35)]):
            place(b, inst_shakuhachi(note_hz(st, R, octave=1), 1.0, vel=0.34,
                                     seed=1300 + rep * 4 + k), off + tm, 0.22)
    # 远处的人声嗡鸣（模糊，不是可辨识的说话）
    g = np.random.default_rng(1350)
    crowd = g.normal(0, 1, int(dur * SR))
    crowd = np.convolve(crowd, np.ones(400) / 400, mode="same")
    b += norm(crowd, 1.0) * 0.055
    return loopfit(b, dur)


def bgm_ritual_build():
    """祭仪前兆：渐强太鼓（60s 单次，不 loop）。"""
    dur = 60.0
    b = np.zeros(int(dur * SR))
    # 鼓点密度递增
    t0 = 0.0
    interval = 2.2
    while t0 < dur - 1.0:
        prog = t0 / dur
        place(b, inst_taiko(0.9, vel=0.30 + 0.6 * prog, low=64.0, seed=int(1400 + t0 * 10)), t0, 0.34)
        if prog > 0.45:
            place(b, inst_taiko(0.6, vel=0.25 + 0.4 * prog, low=88.0, seed=int(1500 + t0 * 10)),
                  t0 + interval * 0.5, 0.20)
        interval = max(0.34, 2.2 - 1.9 * prog)
        t0 += interval
    # 渐起的低音（2026-10-25 校正：上移到 D3，避开 sub 区）
    drone_bed(b, note_hz(0, S), dur, gain=0.16, beats=0.17)
    # 筝的渐强长音（撑中频；首版 mid 仅 5.6%，全靠鼓的 air）
    t0 = 0.0
    k = 0
    while t0 < dur - 3.0:
        prog = t0 / dur
        st = [0, 2, 3, 4][k % 4]
        place(b, inst_koto(note_hz(st, S, octave=1), 4.0,
                           vel=0.22 + 0.38 * prog, seed=1450 + k), t0, 0.22)
        t0 += 3.2 - 1.4 * prog
        k += 1
    return loopfit(b, dur)


def bgm_mirror():
    """大镜·神圣威压：钟 + 圣咏式和声（纯五度/八度）。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 钟声序列
    for k, tm in enumerate([0.0, 6.0, 12.0, 18.0, 24.0, 30.0, 36.0, 42.0]):
        place(b, inst_bell(note_hz(0, S, octave=1), 8.0, vel=0.42, seed=1600 + k), tm, 0.38)
    # 和声持续：纯五度（D + A）—— 宗教感的空
    drone_bed(b, note_hz(0, S) / 2, dur, gain=0.22, beats=0.13)
    drone_bed(b, note_hz(3, S) / 2, dur, gain=0.18, beats=0.17)
    drone_bed(b, note_hz(0, S), dur, gain=0.10, beats=0.21)
    # 缓慢的筝泛音点
    for k, (st, tm) in enumerate([(3, 4.0), (4, 16.0), (3, 28.0), (2, 40.0)]):
        place(b, inst_koto(note_hz(st, S, octave=1), 5.0, vel=0.28, seed=1620 + k), tm, 0.16)
    return loopfit(b, dur)


def bgm_noh_mask():
    """能面：能管的不规则单音 + 静（60s 单次）。"""
    dur = 60.0
    b = np.zeros(int(dur * SR))
    drone_bed(b, note_hz(0, H) / 2, dur, gain=0.20, beats=0.12)
    for k, (st, tm, du) in enumerate([(0, 2.0, 3.0), (2, 9.0, 2.4), (1, 15.0, 3.6),
                                      (3, 23.0, 2.8), (0, 30.0, 3.2), (4, 37.0, 2.6),
                                      (2, 44.0, 3.4), (1, 52.0, 2.8)]):
        place(b, inst_shakuhachi(note_hz(st, H), du, vel=0.46, seed=1700 + k), tm, 0.32)
    # 太鼓的极远一击
    for k, tm in enumerate([6.0, 20.0, 34.0, 48.0]):
        place(b, inst_taiko(1.2, vel=0.45, low=52.0, seed=1720 + k), tm, 0.20)
    return loopfit(b, dur)


def bgm_crows_swarm():
    """鸦群袭来（60s 单次，不 loop）：鸦叫 + 急促鼓。"""
    dur = 60.0
    b = np.zeros(int(dur * SR))
    # 鸦群：密度渐增
    place(b, noise_crows(dur, vel=1.0, seed=1800, density=0.25), 0.0, 0.30)
    place(b, noise_crows(dur, vel=1.0, seed=1801, density=0.45), 0.0, 0.26)
    place(b, noise_crows(dur, vel=1.0, seed=1802, density=0.65), 0.0, 0.22)
    # 鼓：急促，渐强
    t0 = 0.0
    while t0 < dur - 0.8:
        prog = t0 / dur
        place(b, inst_taiko(0.7, vel=0.28 + 0.65 * prog, low=58.0, seed=int(1900 + t0 * 10)), t0, 0.34)
        t0 += max(0.28, 1.1 - 0.75 * prog)
    # 低频恐慌
    t = np.arange(int(dur * SR)) / SR
    b += 0.05 * np.sin(2 * np.pi * 41 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.9 * t))
    return loopfit(b, dur)


def bgm_confront_low():
    """压迫·对峙：低音弦的持续与推进。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    drone_bed(b, note_hz(0, S) / 2, dur, gain=0.28, beats=0.16)
    drone_bed(b, note_hz(1, S) / 2, dur, gain=0.14, beats=0.24)
    # 推进感：规律的低音拨弦（四分音符）
    for k in range(int(dur / 0.72)):
        tm = k * 0.72
        st = 0 if k % 4 else 2
        place(b, inst_koto(note_hz(st, S) / 2, 1.6, vel=0.55 if k % 2 == 0 else 0.36,
                           seed=2000 + k), tm, 0.26)
    # 上方偶尔的尖锐音（威胁）
    for k, tm in enumerate([5.0, 17.0, 29.0, 41.0]):
        place(b, inst_koto(note_hz(1, S, octave=1), 2.4, vel=0.34, seed=2050 + k), tm, 0.15)
    return loopfit(b, dur)


def bgm_deduction():
    """推理：筝的循环音型 + 轻节奏（思考的推进）。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 音型：类似「思考的踱步」
    pat = [(0, 0.0), (2, 0.55), (3, 1.1), (2, 1.65), (4, 2.2), (3, 2.75)]
    for rep in range(16):
        off = rep * 3.0
        for k, (st, tm) in enumerate(pat):
            place(b, inst_koto(note_hz(st, S), 2.0, vel=0.48, seed=2100 + rep * 6 + k),
                  off + tm, 0.24)
    drone_bed(b, note_hz(0, S) / 2, dur, gain=0.16, beats=0.14)
    # 极轻的木鱼/拍板节奏
    for k in range(int(dur / 1.5)):
        place(b, inst_taiko(0.18, vel=0.20, low=210.0, seed=2200 + k), k * 1.5, 0.10)
    return loopfit(b, dur)


def bgm_mercator():
    """麦卡托：大键琴式的异质音色（他不是这个世界的人）。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 用筝的泛音列模拟大键琴的金属感（bright 拉高）
    pat = [0, 3, 2, 4, 3, 0, 2, 3]
    for rep in range(12):
        # 2026-12-23 QA231：原 3.95s×12=47.4s，句末空 0.6s 且末音 46.8s 起衰减完 ⇒
        # 循环接缝只剩低音（loop 比 0.19）。改成 4.0s×12=48.0s 对齐整曲。
        off = rep * 4.0
        for k, st in enumerate(pat):
            place(b, inst_koto(note_hz(st, S, octave=1), 1.6, vel=0.46, bright=1.8,
                               seed=2300 + rep * 8 + k), off + k * 0.48, 0.24)
    # 低音：规整的每两拍一音（机械感）
    for k in range(int(dur / 1.6)):
        st = 0 if k % 2 == 0 else 3
        place(b, inst_koto(note_hz(st, S) / 2, 2.0, vel=0.42, bright=1.5, seed=2400 + k),
              k * 1.6, 0.22)
    return loopfit(b, dur)


def bgm_workshop():
    """乙骨工作室：木工节奏 + 筝（匠人的秩序）。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 木工敲击（疏密有致）
    g = np.random.default_rng(2500)
    t0 = 0.0
    while t0 < dur - 0.5:
        place(b, inst_taiko(0.22, vel=g.uniform(0.22, 0.40), low=g.uniform(160, 240),
                            seed=int(2600 + t0 * 10)), t0, 0.12)
        t0 += g.uniform(0.62, 1.35)
    # 筝：稳定的分解（秩序感）
    for rep in range(12):
        off = rep * 3.95
        for k, st in enumerate([0, 2, 3, 0]):
            place(b, inst_koto(note_hz(st, S, octave=1), 2.4, vel=0.42, seed=2700 + rep * 4 + k),
                  off + k * 0.95, 0.22)
    drone_bed(b, note_hz(0, H) / 2, dur, gain=0.12, beats=0.18)
    return loopfit(b, dur)


def bgm_forest():
    """橡木林：风 + 木鱼 + 极疏的筝。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    place(b, noise_wind(dur, vel=1.0, seed=2800), 0.0, 0.16)
    drone_bed(b, note_hz(0, H) / 2, dur, gain=0.14, beats=0.10)
    # 木鱼（很稀疏，像林中的声响）
    g = np.random.default_rng(2810)
    t0 = 0.0
    while t0 < dur - 1.0:
        place(b, inst_taiko(0.30, vel=g.uniform(0.30, 0.5), low=g.uniform(300, 420),
                            seed=int(2820 + t0 * 10)), t0, 0.14)
        t0 += g.uniform(3.0, 6.5)
    # 疏的筝
    for k, (st, tm) in enumerate([(2, 5.0), (4, 14.0), (0, 24.0), (3, 35.0), (1, 43.0)]):
        place(b, inst_shakuhachi(note_hz(st, H), 3.2, vel=0.32, seed=2840 + k), tm, 0.22)
    return loopfit(b, dur)


def bgm_water_still():
    """静水·鹭之池/镜川：水声 + 筝泛音。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 水：低频起伏噪声
    g = np.random.default_rng(2900)
    t = np.arange(int(dur * SR)) / SR
    w = g.normal(0, 1, len(t))
    w = np.convolve(w, np.ones(60) / 60, mode="same")
    b += norm(w, 1.0) * 0.10 * (0.7 + 0.3 * np.sin(2 * np.pi * 0.09 * t))
    # 筝泛音：稀疏、清亮
    for k, (st, tm) in enumerate([(3, 1.0), (4, 7.5), (3, 14.0), (2, 20.5),
                                  (3, 27.0), (4, 33.5), (3, 40.0)]):
        place(b, inst_koto(note_hz(st, S, octave=1), 4.5, vel=0.38, bright=1.4,
                           seed=2920 + k), tm, 0.20)
    drone_bed(b, note_hz(0, H) / 2, dur, gain=0.12, beats=0.13)
    return loopfit(b, dur)


def bgm_funeral_rain():
    """葬礼·雨：雨 + 低钟。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    place(b, noise_rain(dur, vel=1.0, seed=3000), 0.0, 0.10)
    # 低钟：慢，沉（上移到 D3，首版 /2 落在 sub 区听不见）
    for k, tm in enumerate([0.0, 12.0, 24.0, 36.0]):
        place(b, inst_bell(note_hz(0, S), 10.0, vel=0.48, seed=3010 + k), tm, 0.40)
    drone_bed(b, note_hz(0, H) / 2, dur, gain=0.16, beats=0.12)
    # 筝的中频旋律（2026-10-25 校正：首版只有雨的 air 45.8% + 钟的 sub，
    # 中频仅 3.7% ⇒ 笔记本上只听见「嘶——」。补一条筝的哀歌线撑中频）
    for k, (st, tm) in enumerate([(2, 3.0), (0, 9.0), (1, 15.0), (2, 21.0),
                                  (3, 27.0), (1, 33.0), (0, 39.0), (2, 45.0)]):
        place(b, inst_koto(note_hz(st, H, octave=1), 4.0, vel=0.52, bright=1.2,
                           seed=3030 + k), tm, 0.46)
    # 低音的骨架（中低频，不是 sub）
    for k, tm in enumerate([0.0, 12.0, 24.0, 36.0]):
        place(b, inst_koto(note_hz(0, H), 6.0, vel=0.34, seed=3050 + k), tm, 0.20)
    return loopfit(b, dur)


def bgm_grief():
    """悲：筝的哀叹，慢速下行。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 下行的哀叹动机
    motif = [(4, 0.0, 3.0), (3, 3.4, 2.6), (2, 6.4, 3.4), (0, 10.2, 4.5)]
    for rep in range(4):
        off = rep * 11.6
        for k, (st, tm, du) in enumerate(motif):
            place(b, inst_koto(note_hz(st, S), du, vel=0.52, seed=3100 + rep * 4 + k),
                  off + tm, 0.30)
    # 尺八的长音（哭腔）
    for k, (st, tm, du) in enumerate([(3, 5.0, 4.0), (2, 16.0, 4.2), (1, 28.0, 4.0), (0, 38.0, 5.0)]):
        place(b, inst_shakuhachi(note_hz(st, S), du, vel=0.38, seed=3130 + k), tm, 0.26)
    drone_bed(b, note_hz(0, S) / 2, dur, gain=0.14, beats=0.10)
    return loopfit(b, dur)


def bgm_massacre():
    """惨案（90s 单次）：不协和爆发 + 崩塌。"""
    dur = 56.0
    b = np.zeros(int(dur * SR))
    # 不协和的持续
    for i, f in enumerate([note_hz(0, S) / 2, note_hz(1, S) / 2, note_hz(4, S) / 2]):
        drone_bed(b, f, dur, gain=0.12 - i * 0.02, beats=0.19 + i * 0.07)
    # 冲击（几处爆发）
    for k, tm in enumerate([0.0, 7.5, 15.0, 22.5, 31.0, 40.0]):
        place(b, inst_taiko(1.6, vel=0.95, low=42.0, seed=3200 + k), tm, 0.42)
        place(b, inst_taiko(0.9, vel=0.55, low=70.0, seed=3220 + k), tm + 0.18, 0.26)
    # 崩塌的噪声
    g = np.random.default_rng(3240)
    for k in range(5):
        tm = g.uniform(0, dur - 3)
        ln = int(2.5 * SR)
        nb = g.normal(0, 1, ln) * exp_decay(ln, 0.8)
        place(b, norm(nb, 1.0), tm, 0.14)
    # 筝的崩坏（快速不协和扫）
    for k in range(int(dur / 1.1)):
        st = int(g.integers(0, 5))
        place(b, inst_koto(note_hz(st, S, octave=1), 0.9, vel=0.30, bright=2.0,
                           seed=3260 + k), k * 1.1 + g.uniform(0, 0.3), 0.14)
    return loopfit(b, dur)


def bgm_fire():
    """火海（56s 单次）：火 + 鼓。"""
    dur = 56.0
    b = np.zeros(int(dur * SR))
    # 火：宽频噪声 + 爆裂
    g = np.random.default_rng(3300)
    t = np.arange(int(dur * SR)) / SR
    fire = g.normal(0, 1, len(t))
    fire = np.convolve(fire, np.ones(24) / 24, mode="same")
    fire *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.7 * t)
    b += norm(fire, 1.0) * 0.20
    # 爆裂
    for k in range(40):
        tm = g.uniform(0, dur - 0.4)
        ln = int(0.10 * SR)
        pop = g.normal(0, 1, ln) * exp_decay(ln, 0.02)
        place(b, pop, tm, g.uniform(0.08, 0.22))
    # 鼓：混乱的推进
    t0 = 0.0
    while t0 < dur - 0.7:
        place(b, inst_taiko(0.8, vel=g.uniform(0.35, 0.75), low=g.uniform(48, 80),
                            seed=int(3320 + t0 * 10)), t0, 0.28)
        t0 += g.uniform(0.45, 1.1)
    return loopfit(b, dur)


def bgm_truth():
    """真相·终（120s 单次）：全乐器收束。"""
    dur = 96.0
    b = np.zeros(int(dur * SR))
    # 从静到全：三段结构
    # 第一段（0-32s）：钟 + 低音
    for k, tm in enumerate([0.0, 10.0, 20.0]):
        place(b, inst_bell(note_hz(0, S) / 2, 12.0, vel=0.40, seed=3400 + k), tm, 0.38)
    drone_bed(b, note_hz(0, S) / 2, dur, gain=0.16, beats=0.12)
    # 第二段（32-64s）：筝的主题
    for k, (st, tm, du) in enumerate([(0, 32.0, 3.0), (2, 35.5, 2.6), (3, 39.0, 3.4),
                                      (4, 43.0, 3.0), (3, 47.0, 2.8), (2, 50.5, 3.2),
                                      (0, 54.5, 4.0), (3, 59.5, 3.5)]):
        place(b, inst_koto(note_hz(st, S), du, vel=0.58, seed=3420 + k), tm, 0.30)
    # 第三段（64-96s）：尺八 + 筝 + 太鼓，收束
    for k, (st, tm, du) in enumerate([(4, 64.0, 4.0), (3, 69.0, 3.6), (2, 73.5, 4.2), (0, 79.0, 5.0)]):
        place(b, inst_shakuhachi(note_hz(st, S), du, vel=0.42, seed=3450 + k), tm, 0.30)
    for k, tm in enumerate([64.0, 70.0, 76.0, 82.0]):
        place(b, inst_taiko(1.2, vel=0.42, low=56.0, seed=3470 + k), tm, 0.24)
    return loopfit(b, dur)


def bgm_mountain():
    """旅途·山路：风 + 稳定的足音感节奏。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    place(b, noise_wind(dur, vel=1.0, seed=3500), 0.0, 0.18)
    drone_bed(b, note_hz(0, H) / 2, dur, gain=0.14, beats=0.15)
    # 足音感：规则的低沉拨（每 0.85s）
    for k in range(int(dur / 0.85)):
        place(b, inst_taiko(0.28, vel=0.28 if k % 2 else 0.40, low=110.0,
                            seed=3520 + k), k * 0.85, 0.13)
    # 筝的旋律线
    for k, (st, tm, du) in enumerate([(0, 1.0, 2.6), (2, 6.0, 2.2), (3, 11.0, 2.8),
                                      (2, 16.0, 2.4), (0, 21.0, 3.0), (3, 27.0, 2.6),
                                      (4, 33.0, 2.4), (2, 38.0, 3.2)]):
        place(b, inst_koto(note_hz(st, H), du, vel=0.42, seed=3540 + k), tm, 0.24)
    return loopfit(b, dur)


def bgm_shrine_far():
    """宫殿·远方的权威：远钟 + 低吟。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 远钟（衰减极长；2026-10-25 校正：首版 /2 落 sub 区，<250Hz 占 62%
    # ⇒ 上移到 D3，保留「远」但让笔记本也能听见）
    for k, tm in enumerate([0.0, 16.0, 32.0]):
        place(b, inst_bell(note_hz(0, H), 16.0, vel=0.45, seed=3600 + k), tm, 0.40)
    # 低吟（人声般的持续）
    drone_bed(b, note_hz(0, H) / 2, dur, gain=0.20, beats=0.11)
    drone_bed(b, note_hz(3, H), dur, gain=0.09, beats=0.19)
    # 极疏的筝
    for k, (st, tm) in enumerate([(2, 6.0), (0, 22.0), (1, 38.0)]):
        place(b, inst_koto(note_hz(st, H), 4.0, vel=0.30, seed=3620 + k), tm, 0.16)
    return loopfit(b, dur)


def bgm_night_creep():
    """夜·潜行：夜虫 + 极轻节奏。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    # 夜虫：高频细碎
    g = np.random.default_rng(3700)
    t = np.arange(int(dur * SR)) / SR
    ins = g.normal(0, 1, len(t))
    ins = np.diff(ins, prepend=0.0) * 0.5 + ins * 0.5
    am = (0.5 + 0.5 * np.sin(2 * np.pi * 63.0 * t)) * (0.4 + 0.6 * np.sin(2 * np.pi * 0.19 * t) ** 2)
    b += norm(ins * am, 1.0) * 0.085
    # 极轻的脚步
    for k in range(int(dur / 1.9)):
        place(b, inst_taiko(0.22, vel=0.18, low=120.0, seed=3720 + k), k * 1.9, 0.09)
    drone_bed(b, note_hz(0, H) / 2, dur, gain=0.13, beats=0.10)
    # 筝点（2026-10-25 校正：首版 mid 仅 4.8%、air 44.6% ⇒ 只剩「嘶嘶」，
    # 补密中频筝点撑住「潜行」的旋律感）
    for k, (st, tm) in enumerate([(0, 2.0), (2, 6.5), (1, 11.0), (3, 15.5),
                                  (2, 20.0), (0, 24.5), (4, 29.0), (3, 33.5),
                                  (2, 38.0), (0, 42.5)]):
        place(b, inst_koto(note_hz(st, H, octave=1), 3.0, vel=0.40, bright=1.2,
                           seed=3740 + k), tm, 0.24)
    return loopfit(b, dur)


def bgm_well():
    """井底（60s loop）：滴水 + 混响。"""
    dur = 48.0
    b = np.zeros(int(dur * SR))
    g = np.random.default_rng(3800)
    # 滴水（间隔不规则）
    t0 = 0.4
    while t0 < dur - 0.6:
        ln = int(0.35 * SR)
        lt = np.arange(ln) / SR
        f = g.uniform(1100, 1700) * (1.0 - 0.4 * lt / (ln / SR))
        drop = np.sin(2 * np.pi * np.cumsum(f) / SR) * exp_decay(ln, 0.05)
        place(b, drop, t0, g.uniform(0.12, 0.26))
        t0 += g.uniform(1.6, 4.2)
    # 井壁的极低频共鸣
    drone_bed(b, note_hz(0, H) / 4, dur, gain=0.20, beats=0.07)
    drone_bed(b, note_hz(0, H) / 2, dur, gain=0.10, beats=0.13)
    return loopfit(b, dur)


BGM_SPECS = {
    "bgm_nohu_village_calm": bgm_village_calm,
    "bgm_nohu_unease": bgm_unease,
    "bgm_nohu_memory": bgm_memory,
    "bgm_nohu_sakura": bgm_sakura,
    "bgm_nohu_ruin": bgm_ruin,
    "bgm_nohu_death": bgm_death,
    "bgm_nohu_dread": bgm_dread,
    "bgm_nohu_doll": bgm_doll,
    "bgm_nohu_kagura": bgm_kagura,
    "bgm_nohu_matsuri": bgm_matsuri,
    "bgm_nohu_ritual_build": bgm_ritual_build,
    "bgm_nohu_mirror": bgm_mirror,
    "bgm_nohu_noh_mask": bgm_noh_mask,
    "bgm_nohu_crows_swarm": bgm_crows_swarm,
    "bgm_nohu_confront_low": bgm_confront_low,
    "bgm_nohu_deduction": bgm_deduction,
    "bgm_nohu_mercator": bgm_mercator,
    "bgm_nohu_workshop": bgm_workshop,
    "bgm_nohu_forest": bgm_forest,
    "bgm_nohu_water_still": bgm_water_still,
    "bgm_nohu_funeral_rain": bgm_funeral_rain,
    "bgm_nohu_grief": bgm_grief,
    "bgm_nohu_massacre": bgm_massacre,
    "bgm_nohu_fire": bgm_fire,
    "bgm_nohu_truth": bgm_truth,
    "bgm_nohu_mountain": bgm_mountain,
    "bgm_nohu_shrine_far": bgm_shrine_far,
    "bgm_nohu_night_creep": bgm_night_creep,
    "bgm_nohu_well": bgm_well,
}


# ---------------------------------------------------------------------
# SFX 定义
# ---------------------------------------------------------------------
def sfx_crow_cry():
    """单声鸦叫（C8：只作氛围，⛔ 不作线索提示）。"""
    return norm(noise_crows(1.6, vel=1.0, seed=4100, density=0.9), 0.80)


def sfx_taiko_hit():
    """太鼓单击（祭仪开场）。"""
    b = np.zeros(int(1.6 * SR))
    place(b, inst_taiko(1.5, vel=1.0, low=62.0, seed=4200), 0.0, 0.9)
    return norm(b, 0.88)


def sfx_hyoshigi():
    """拍子木：两片硬木相击（能乐/祭典开场）。"""
    g = np.random.default_rng(4300)
    b = np.zeros(int(0.55 * SR))
    for k, tm in enumerate([0.0, 0.16]):
        ln = int(0.09 * SR)
        lt = np.arange(ln) / SR
        # 木头的短促共鸣
        wood = (np.sin(2 * np.pi * 1050 * lt) * 0.5 +
                np.sin(2 * np.pi * 1680 * lt) * 0.3 +
                g.normal(0, 1, ln) * 0.4) * exp_decay(ln, 0.014)
        place(b, wood, tm, 0.9 - k * 0.25)
    return norm(b, 0.82)


def sfx_shoji_slide():
    """障子纸门滑动：纸与木轨的摩擦（≠西洋门的木头吱呀）。"""
    g = np.random.default_rng(4400)
    ln = int(0.62 * SR)
    lt = np.arange(ln) / SR
    n = g.normal(0, 1, ln)
    # 摩擦：带通噪声，随速度起伏
    n = np.convolve(n, np.ones(12) / 12, mode="same")
    env = np.sin(np.pi * np.clip(lt / 0.62, 0, 1)) ** 0.7
    # 末端轻碰（门框）
    y = n * env * 0.8
    end = int(0.52 * SR)
    hit = g.normal(0, 1, int(0.06 * SR)) * exp_decay(int(0.06 * SR), 0.012)
    y[end:end + len(hit)] += hit * 0.5
    return norm(y, 0.72)


def sfx_snow_step():
    """雪地脚步：单步（高频雪的碎裂 + 低频压实）。"""
    g = np.random.default_rng(4500)
    ln = int(0.34 * SR)
    lt = np.arange(ln) / SR
    # 雪：宽带噪声，快速衰减
    snow = g.normal(0, 1, ln) * exp_decay(ln, 0.055)
    # 压实：低频
    low = np.sin(2 * np.pi * 88 * lt) * exp_decay(ln, 0.09)
    y = snow * 0.75 + low * 0.35
    return norm(y, 0.70)


def sfx_doll_creak():
    """人偶关节的干涩声（人偶意象的声音签名）。"""
    g = np.random.default_rng(4600)
    ln = int(0.9 * SR)
    lt = np.arange(ln) / SR
    # 干涩的摩擦：频率跳变的正弦 + 噪声
    f = 620 + 180 * np.sin(2 * np.pi * 2.3 * lt) + g.normal(0, 12, ln)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR)
    rasp = g.normal(0, 1, ln)
    rasp = np.convolve(rasp, np.ones(6) / 6, mode="same")
    y = (tone * 0.35 + rasp * 0.45) * env_adsr(ln, a=0.05, d=0.2, s=0.5, r=0.4, hold=0.5)
    return norm(y, 0.62)


def sfx_cicada_burst():
    """蝉声突然齐鸣（时间流逝/夏末的点缀）。"""
    return norm(noise_cicada(2.4, vel=1.0, seed=4700), 0.62)


def sfx_breath_thin():
    """极轻的呼吸声（2026-10-25 · ch23 掐杀段专用）。

    为什么需要（P0 实机评估结论）：
      ch23 E 段实测 **3.0 分钟**（19 条 pause 合计 46s ＋ 旁白 9 条 ≈ 108s
      ＋ 台词 10 条 ≈ 24.5s）。若 3 分钟完全静默，玩家会以为「音频坏了」，
      而不是「更狠」——完全静默只在短段落才成立（对照 n1_wrong 的黑屏终局）。

    设计约束（宪法 C1／C17）：
      · ⛔ 不做成「角色呼吸」（那是替樱花表达情绪，违反 C1 的零操作权叙事）
      · ⛔ 不做成心跳（心跳＝可计时的紧张游戏，会把死亡变成关卡）
      · ✅ 只做一条**近不可闻的空气流动**：像录音棚底噪，玩家不会注意它存在，
         但一旦抽掉就会觉得「死寂得不对劲」

    实现：极低幅度的带通噪声 + 极慢的强弱起伏（0.12 Hz，约 8 秒一个周期）。
    峰值刻意压到 0.06（约 -24 dBFS），低于任何人耳主动注意阈值。
    """
    g = np.random.default_rng(6100)
    dur = 12.0
    n = int(dur * SR)
    t = np.arange(n) / SR
    # 带通噪声：先低通再差分（移出极低频的隆隆，保留「空气」的中高频）
    x = g.normal(0, 1, n)
    x = np.convolve(x, np.ones(4) / 4, mode="same")   # 轻微平滑
    x = np.diff(x, prepend=0.0)                        # 抬高频，去掉 dc
    # 极慢起伏（不是呼吸节奏，是空气的涨落）
    lfo = 0.55 + 0.45 * np.sin(2 * np.pi * 0.12 * t)
    y = x * lfo
    # 首尾淡入淡出（loop 无缝）
    fade = int(0.6 * SR)
    y[:fade] *= np.linspace(0, 1, fade)
    y[-fade:] *= np.linspace(1, 0, fade)
    y = norm(y, 1.0) * 0.06
    return y


SFX_SPECS = {
    "sfx_crow_cry": sfx_crow_cry,
    "sfx_taiko_hit": sfx_taiko_hit,
    "sfx_hyoshigi": sfx_hyoshigi,
    "sfx_shoji_slide": sfx_shoji_slide,
    "sfx_snow_step": sfx_snow_step,
    "sfx_doll_creak": sfx_doll_creak,
    "sfx_cicada": sfx_cicada_burst,
    "sfx_breath_thin": sfx_breath_thin,
}


# ---------------------------------------------------------------------
# 环境音定义（长的可 loop）
# ---------------------------------------------------------------------
def amb_cicada():
    """夏末蝉鸣（60s loop）。"""
    dur = 60.0
    b = noise_cicada(dur, vel=1.0, seed=5100) * 0.8
    b += noise_cicada(dur, vel=1.0, seed=5101) * 0.35
    return fade_loop(norm(b, 0.62), 400)


def amb_night_insects():
    """夜虫·铃虫/松虫（60s loop）—— 本章核心意象。"""
    dur = 60.0
    g = np.random.default_rng(5200)
    t = np.arange(int(dur * SR)) / SR
    b = np.zeros(len(t))
    # 铃虫：规律的「铃——」
    for k in range(int(dur / 1.45)):
        tm = k * 1.45 + g.uniform(-0.05, 0.05)
        ln = int(0.42 * SR)
        lt = np.arange(ln) / SR
        f = 4200 + g.uniform(-220, 220)
        tone = np.sin(2 * np.pi * f * lt) * (0.5 + 0.5 * np.sin(2 * np.pi * 46 * lt))
        place(b, tone * exp_decay(ln, 0.16), tm, g.uniform(0.10, 0.20))
    # 松虫（更低更疏）
    for k in range(int(dur / 3.6)):
        tm = k * 3.6 + g.uniform(0, 1.0)
        ln = int(0.30 * SR)
        lt = np.arange(ln) / SR
        f = 2800 + g.uniform(-160, 160)
        tone = np.sin(2 * np.pi * f * lt) * (0.5 + 0.5 * np.sin(2 * np.pi * 58 * lt))
        place(b, tone * exp_decay(ln, 0.12), tm, g.uniform(0.08, 0.15))
    # 底噪
    nb = g.normal(0, 1, len(t))
    nb = np.convolve(nb, np.ones(90) / 90, mode="same")
    b += norm(nb, 1.0) * 0.06
    return fade_loop(norm(b, 0.60), 400)


def amb_crowd_festival():
    """祭典人声远景（60s loop）——不可辨识的嗡鸣，⛔ 不做具体台词。"""
    dur = 60.0
    b = np.zeros(int(dur * SR))
    g = np.random.default_rng(5300)
    for k in range(6):
        nb = g.normal(0, 1, len(b))
        nb = np.convolve(nb, np.ones(600) / 600, mode="same")
        b += norm(nb, 1.0) * (0.12 + 0.05 * k)
    # 缓慢起伏（人群的移动）
    t = np.arange(len(b)) / SR
    b *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.045 * t)
    # 极远的太鼓
    for k in range(int(dur / 1.1)):
        place(b, inst_taiko(0.8, vel=0.16, low=64.0, seed=5320 + k), k * 1.1, 0.10)
    return fade_loop(norm(b, 0.58), 400)


def amb_water_well():
    """井底·滴水幽闭（60s loop）。"""
    dur = 60.0
    b = np.zeros(int(dur * SR))
    g = np.random.default_rng(5400)
    t0 = 0.5
    while t0 < dur - 0.8:
        ln = int(0.40 * SR)
        lt = np.arange(ln) / SR
        f = g.uniform(1000, 1600) * (1.0 - 0.35 * lt / (ln / SR))
        drop = np.sin(2 * np.pi * np.cumsum(f) / SR) * exp_decay(ln, 0.06)
        place(b, drop, t0, g.uniform(0.14, 0.28))
        t0 += g.uniform(2.0, 5.5)
    # 井壁共鸣
    tt = np.arange(len(b)) / SR
    b += 0.10 * np.sin(2 * np.pi * 36 * tt) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.08 * tt))
    # 极轻的水面
    nb = g.normal(0, 1, len(b))
    nb = np.convolve(nb, np.ones(80) / 80, mode="same")
    b += norm(nb, 1.0) * 0.045
    return fade_loop(norm(b, 0.58), 400)


def amb_indoor_air():
    """室内空气层（2026-10-26 · 主人 m「按你建议做」）。

    为什么需要：
      本轮补全后，仍有 37 个**真室内**段落（千本家和室／废屋实验室／宫殿内殿／
      仓库／宿舍）既无环境音也无音效。完全无声的室内段在长对话里显得「录音棚感」，
      而给它们加风声又明显出戏（屋子里的风从哪来？）。
      ⇒ 需要一条「听得见是室内，但注意不到它存在」的极轻底床。

    设计：
      · 极轻的宽带噪声，**无任何可辨识事件**（⛔ 不加脚步/钟摆/木头吱呀，
        那会变成"提示音"，违反 C17「系统不得代劳推理」）
      · 低频略抬（室内的房间共鸣感），高频压掉（避免嘶嘶声抢台词）
      · 极慢的起伏（0.05 Hz，约 20 秒一次），模拟空气流动
      · 峰值刻意压到 -34 dBFS（比呼吸层 -26 更轻）⇒ 只作"非真空"的暗示
    """
    g = np.random.default_rng(7100)
    dur = 30.0
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = g.normal(0, 1, n)
    # 两级低通：压掉高频嘶嘶（室内空气几乎没有高频成分）
    y = np.zeros(n)
    prev = 0.0
    for i in range(n):
        prev += 0.012 * (x[i] - prev)
        y[i] = prev
    # 房间共鸣：极轻的低频驻波
    y += 0.28 * np.sin(2 * np.pi * 58 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.03 * t))
    y += 0.14 * np.sin(2 * np.pi * 87 * t)
    # 极慢起伏
    lfo = 0.72 + 0.28 * np.sin(2 * np.pi * 0.05 * t)
    y = y * lfo
    # 首尾淡入淡出（loop 无缝）
    fade = int(1.2 * SR)
    y[:fade] *= np.linspace(0, 1, fade)
    y[-fade:] *= np.linspace(1, 0, fade)
    return norm(y, 1.0) * 0.02     # 幅度 0.02（≈ -34 dBFS）




def amb_stream():
    """开阔河岸·溪流（2026-11-06，野户村 river 挂点）。

    为什么需要：
      river 挂点此前用 wind（风声），但开阔河岸贴「水声」比风声更贴画面。
      与 water_well（井底离散滴水＋井壁低频共鸣·幽闭）相反：溪流是连续宽带水流，
      无幽闭共鸣。

    设计：
      · 宽带噪声（水流主体），轻低通去极高频嘶嘶（开阔空间无井壁低频）
      · 密集连续小气泡（区别于 well 的离散大水滴）：短促上升啾声
      · 缓慢起伏（0.09 Hz 水流强弱）
      · 无低频嗡嗡；峰值走默认 -1 dBFS（水声非"必须极轻"类）
    """
    g = np.random.default_rng(7200)
    dur = 60.0
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = g.normal(0, 1, n)
    y = np.convolve(x, np.ones(6) / 6, mode="same")   # 水流主体·去极高频嘶嘶
    b = y.copy()
    # 密集连续气泡：短促上升啾声（频率随时间升），与 well 的离散大水滴相反
    t0 = 0.0
    while t0 < dur - 0.05:
        ln = int(g.uniform(0.02, 0.08) * SR)
        lt = np.arange(ln) / SR
        f0 = g.uniform(600, 1800)
        f = f0 * (1.0 + 0.6 * lt / max(ln / SR, 1e-6))
        bub = np.sin(2 * np.pi * np.cumsum(f) / SR) * exp_decay(ln, 0.02)
        place(b, bub, t0, g.uniform(0.03, 0.10))
        t0 += g.uniform(0.03, 0.18)
    # 缓慢起伏（水流强弱）
    b *= 0.78 + 0.22 * np.sin(2 * np.pi * 0.09 * t + 1.3)
    return fade_loop(norm(b, 0.55), 400)

AMB_SPECS = {
    "ambience_cicada": amb_cicada,
    "ambience_night_insects": amb_night_insects,
    "ambience_crowd_festival": amb_crowd_festival,
    "ambience_water_well": amb_water_well,
    "ambience_stream": amb_stream,
    "ambience_indoor_air": amb_indoor_air,
}


# ---------------------------------------------------------------------
# 写盘
# ---------------------------------------------------------------------
def write_wav(path, samples, sr=SR):
    """16-bit mono PCM。samples 为 float（-1..1）。"""
    x = np.asarray(samples, dtype=np.float64)
    x = np.clip(x, -1.0, 1.0)
    pcm = (x * 32767.0).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def emit(name, builder, outdir, force=False, ext="wav", low_cut_db=None, peak_db=-1.0,
         edge_fade_ms=0.0):
    path = os.path.join(outdir, name + "." + ext)
    if os.path.exists(path) and not force:
        print("  [skip] %s（已存在）" % (name + "." + ext))
        return path, False
    print("  [gen ] %s ..." % (name + "." + ext), end="", flush=True)
    sig = builder()
    # 母带：低音过量的曲目按需做搁架衰减（见 master() 上方说明）
    # ⚠️ peak_db 默认 -1（对齐 audio_levels 的 PEAK_CEILING）；但「设计上就该极轻」
    #    的音效（如 sfx_breath_thin 峰值 0.06）必须显式传更低的目标，
    #    否则 master() 会把它归一化抬到 -1 dBFS ⇒ 设计意图被母带覆盖。
    sig = master(sig, low_cut_db=low_cut_db, peak_db=peak_db)
    if edge_fade_ms:
        sig = edge_fade(sig, edge_fade_ms)
    write_wav(path, sig)
    secs = len(sig) / float(SR)
    size = os.path.getsize(path)
    print(" %.1fs / %.1f MB" % (secs, size / 1048576.0))
    return path, True


# 峰值覆盖（dBFS）。默认 -1.0；设计上「必须极轻」的音效在此显式压低。
#   2026-10-25 实测踩坑：sfx_breath_thin 合成时已压到峰值 0.06（-24 dBFS），
#   但 master() 默认归一化到 -1 dBFS ⇒ 实际输出 -1 dBFS，设计的「近不可闻」被抹平。
PEAK_OVERRIDE = {
    "sfx_breath_thin": -26.0,
    "ambience_indoor_air": -34.0,   # 室内空气层：比呼吸层更轻，只作"非真空"暗示
}

# 低频搁架衰减量（dB）。256行频谱体检：>25% 能量堆在 200Hz 以下的曲目一律 -4~-7dB，
# 否则笔记本扬声器上「只听得到嗡嗡」。纯氛围曲（well/rain/insects）不削，那是设计意图。
LOW_CUT = {
    "bgm_nohu_death": -6.0,
    "bgm_nohu_shrine_far": -6.0,
    "bgm_nohu_ruin": -5.0,
    "bgm_nohu_confront_low": -4.0,
    "bgm_nohu_dread": -3.0,
    "bgm_nohu_mirror": -4.0,
    "bgm_nohu_grief": -3.0,
    "bgm_nohu_truth": -3.0,
    "bgm_nohu_ritual_build": -3.0,
    "bgm_nohu_tension": -3.0,
    "bgm_nohu_unease": -4.0,
    "bgm_nohu_well": -2.0,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="覆盖已存在文件")
    ap.add_argument("--only", choices=["bgm", "sfx", "amb"], help="只生成某一类")
    ap.add_argument("--list", action="store_true", help="只列清单")
    args = ap.parse_args()

    groups = []
    if args.only in (None, "bgm"):
        groups.append(("BGM", BGM_SPECS, BGM_DIR))
    if args.only in (None, "sfx"):
        groups.append(("SFX", SFX_SPECS, SFX_DIR))
    if args.only in (None, "amb"):
        groups.append(("AMBIENCE", AMB_SPECS, SFX_DIR))

    if args.list:
        total = 0
        for title, specs, _ in groups:
            print("%s（%d）" % (title, len(specs)))
            for k in specs:
                print("   ", k)
            total += len(specs)
        print("合计 %d" % total)
        return 0

    made = 0
    for title, specs, outdir in groups:
        os.makedirs(outdir, exist_ok=True)
        print("== %s → %s" % (title, os.path.relpath(outdir, ROOT)))
        for name, b in specs.items():
            _, did = emit(name, b, outdir, force=args.force,
                          low_cut_db=LOW_CUT.get(name),
                          peak_db=PEAK_OVERRIDE.get(name, -1.0),
                          edge_fade_ms=15.0 if title == "BGM" else 0.0)
            if did:
                made += 1
    print("\n完成：新生成 %d 个文件" % made)
    return 0


if __name__ == "__main__":
    sys.exit(main())
