# -*- coding: utf-8 -*-
"""
生成 multi-shot 音效变体（2026-09-14 · 《有翼之暗》音频系统 v1.1）

背景
----
`play_sfx_v` 的多变体机制（基文件 sfx_x.ext + 兄弟变体 sfx_x_01.ext / _02.ext…）
此前从未真正用过——库里一个变体文件都没有，运行时永远回退到基文件。
本脚本把这套机制第一次真正落地。

引擎约束：Ren'Py 8.5.3 无 pitch 变调 → 变体必须靠文件本身。
本脚本用「重采样变调 + 二阶均衡 + 响度对齐」在文件层面做出可分辨的变体，
这是行业标准的 multi-shot 做法（不同距离/材质/力度的同一类声音）。

顺带修复（同脚本内，避免二次改映射表）
--------------------------------------
`sfx_paper.ogg` 实测是 **77.95 秒**的长录音（153 个翻纸事件），却作为一次性
SFX 挂在 8 个 passage 上：每次「翻纸」会播 78 秒并长期占用 sound 通道，
阻塞后续所有音效。本脚本把它裁剪成 ~0.6 秒，转 mp3（本机 PyAV 无 Vorbis
编码器，故 paper 家族统一为 mp3），原件归档到 assets_archive/ 供主人核查/回退。

用法
----
  python tools/gen_sfx_variants.py              # 生成全部 + 自动回读校验
  python tools/gen_sfx_variants.py --verify     # 只回读校验现有产物
  python tools/gen_sfx_variants.py --dry        # 只分析源文件，不写盘

依赖：PyAV（libmp3lame / vorbis 解码）+ numpy
"""


import os
import shutil
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np

try:
    import av
except ImportError:
    sys.exit("缺少 PyAV：python -m pip install av")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "sfx")
ARCHIVE = os.path.join(ROOT, "assets_archive")
FS = 44100
FR = 4096            # 编码帧样本数（PyAV 18 的 frame_size 只读且 vorbis 下为 0）
TARGET_PEAK = 0.708  # -3.0 dBFS，SFX 家族的头部余量基线

DRY = "--dry" in sys.argv
VERIFY_ONLY = "--verify" in sys.argv


# ==============================================================================
# 解码 / 编码
# ==============================================================================
def decode(path):
    """解码任意格式 → 单声道 float32 @44100（范围 -1..1）。"""
    c = av.open(path)
    st = c.streams.audio[0]
    rs = av.AudioResampler(format="s16", layout="mono", rate=FS)
    out = []
    for fr in c.decode(st):
        for r in rs.resample(fr):
            out.append(r.to_ndarray().flatten())
    for r in rs.resample(None):
        out.append(r.to_ndarray().flatten())
    c.close()
    if not out:
        raise RuntimeError("解码为空: %s" % path)
    return np.concatenate(out).astype(np.float32) / 32768.0


def encode(arr, path, bitrate=160000):
    """float32 → MP3（libmp3lame）。本机 PyAV 无 Vorbis 编码器。"""
    c = av.open(path, "w", format=None)
    st = c.add_stream("libmp3lame", rate=FS, layout="mono")
    st.bit_rate = bitrate
    i16 = (np.clip(arr, -1, 1) * 32767).astype(np.int16)
    npts = 0
    for off in range(0, i16.size, FR):
        ch = i16[off:off + FR]
        if len(ch) < FR:
            ch = np.pad(ch, (0, FR - len(ch)))
        f = av.AudioFrame.from_ndarray(ch.reshape(1, -1), format="s16", layout="mono")
        f.rate = FS
        f.pts = npts
        npts += FR
        for p in st.encode(f):
            c.mux(p)
    for p in st.encode(None):
        c.mux(p)
    c.close()
    return os.path.getsize(path)


# ==============================================================================
# DSP 原语
# ==============================================================================
def _df(x, b, a1, a2):
    """二阶直接 I 型滤波（逐样本递推）。"""
    b0, b1, b2 = b
    y = np.empty(len(x), dtype=np.float32)
    if len(x) == 0:
        return y
    y[0] = b0 * x[0]
    for i in range(1, len(x)):
        xi = x[i]
        y[i] = b0 * xi + b1 * x[i - 1] + b2 * x[i - 2] - a1 * y[i - 1] - a2 * y[i - 2]
    return y


def biquad_lp(x, fc, Q=0.707, fs=FS):
    """低通：吸收/距离感（高频衰减）。"""
    w0 = 2 * np.pi * fc / fs
    cw, sw = np.cos(w0), np.sin(w0)
    al = sw / (2 * Q)
    b0 = (1 - cw) / 2
    a0 = 1 + al
    return _df(x, [b0 / a0, (1 - cw) / a0, b0 / a0], -2 * cw / a0, (1 - al) / a0)


def biquad_hp(x, fc, Q=0.707, fs=FS):
    """高通：去掉沉重低频，提亮。"""
    w0 = 2 * np.pi * fc / fs
    cw, sw = np.cos(w0), np.sin(w0)
    al = sw / (2 * Q)
    b0 = (1 + cw) / 2
    a0 = 1 + al
    return _df(x, [b0 / a0, -(1 + cw) / a0, b0 / a0], -(1 + cw) / a0, (1 - al) / a0)


def pitch_time_scale(x, ratio, fs=FS):
    """线性重采样变调：ratio>1 = 变短且变高，ratio<1 = 变长且变低。

    关键点：输出第 k 个样本取自输入位置 k*ratio（不是 k/ratio）。
    写反了会变成「等音高的时间拉伸」——上一版 dry-run 就抓到这个错误。
    线性插值有轻微高频混叠，对 0.6s 以内的 SFX 变体无可闻影响（音乐素材不可用）。
    """
    n_out = int(len(x) / ratio)
    if n_out < 2:
        return x.copy()
    xs = np.arange(n_out, dtype=np.float64) * ratio
    return np.interp(xs, np.arange(len(x), dtype=np.float64), x,
                     left=0.0, right=0.0).astype(np.float32)


def fade_edges(x, ms_in=4.0, ms_out=12.0, fs=FS):
    """端点淡入淡出，避免硬切割的咔哒声。"""
    y = x.copy()
    ni = int(fs * ms_in / 1000)
    no = int(fs * ms_out / 1000)
    if ni > 1 and len(y) > ni:
        y[:ni] *= (np.linspace(0, 1, ni, dtype=np.float32))
    if no > 1 and len(y) > no:
        y[-no:] *= (np.linspace(1, 0, no, dtype=np.float32))
    return y


def norm_peak(x, peak):
    """峰值对齐到指定振幅（dBFS 一致 → multi-shot 池内无响度跳动）。"""
    p = float(np.abs(x).max())
    if p < 1e-9:
        return x
    return (x * (peak / p)).astype(np.float32)


def pad_silence(x, pad_s=0.03, fs=FS):
    n = int(fs * pad_s)
    return np.concatenate([np.zeros(n, np.float32), x, np.zeros(n, np.float32)])


# ==============================================================================
# 长录音切段：从能量包络里挑最强的若干段
# ==============================================================================
def pick_clips(x, fs=FS, win=0.02, min_dur=0.32, max_dur=0.90, top_n=3, rel_th=0.15):
    """返回 [(start_s, end_s, rms), ...]，按段内 RMS 降序。
    超过 max_dur 的段会截取其中能量最高的 max_dur 窗口（保持池内时长一致）。"""
    w = int(fs * win)
    n = len(x) - w
    if n <= 0:
        return []
    rms = np.array([np.sqrt((x[i:i + w] ** 2).mean()) for i in range(0, n, w)])
    th = rms.max() * rel_th
    on = rms > th
    runs, s = [], None
    for i, v in enumerate(on):
        t = i * win
        if v and s is None:
            s = t
        if not v and s is not None:
            runs.append((s, t))
            s = None
    if s is not None:
        runs.append((s, n / fs))
    keep = []
    mw = int(max_dur * fs)
    for a, b in runs:
        seg = x[int(a * fs):int(b * fs)]
        if len(seg) < min_dur * fs:
            continue
        if len(seg) > mw:
            # 滑窗取能量最高的 max_dur 段
            step = int(0.01 * fs)
            best, best_r = 0, -1.0
            for off in range(0, len(seg) - mw + 1, step):
                sub = seg[off:off + mw]
                r = float(np.sqrt((sub ** 2).mean()))
                if r > best_r:
                    best, best_r = off, r
            seg = seg[best:best + mw]
            a = a + best / fs
            b = a + max_dur
        keep.append((a, b, float(np.sqrt((seg ** 2).mean()))))
    keep.sort(key=lambda r: r[2], reverse=True)
    return keep[:top_n]


# ==============================================================================
# 生成任务
# ==============================================================================
def gen_footsteps():
    """base: 0.575s 单声脚印，peak≈0.983。
    _01 轻快/近：变高 7% + 去低频重量
    _02 沉厚/稍远：变低 8% + 高频吸收"""
    src = os.path.join(SFX_DIR, "sfx_footsteps.mp3")
    x = decode(src)
    base_peak = float(np.abs(x).max())
    print("\n--- sfx_footsteps 变体 ---")
    print("  源: %.3fs  peak=%.3f (%.2f dBFS)" %
          (len(x) / FS, base_peak, 20 * np.log10(max(base_peak, 1e-9))))

    v1 = biquad_hp(pitch_time_scale(x, 1.07), 110.0)
    v1 = norm_peak(fade_edges(v1, 3, 10), base_peak)
    v2 = biquad_lp(pitch_time_scale(x, 0.92), 3600.0)
    v2 = norm_peak(fade_edges(v2, 3, 12), base_peak)

    for fname, tag, arr in [("sfx_footsteps_01.mp3", "变体 01 轻快/近 (+7% 调高, HP110)", v1),
                            ("sfx_footsteps_02.mp3", "变体 02 沉厚/远 (-8% 调低, LP3.6k)", v2)]:
        out = os.path.join(SFX_DIR, fname)
        if DRY:
            print("  [dry] %s  %.3fs  peak=%.3f" % (tag, len(arr) / FS, np.abs(arr).max()))
            continue
        sz = encode(arr, out)
        print("  %s -> %s (%d bytes, %.3fs, peak=%.3f)" %
              (tag, fname, sz, len(arr) / FS, np.abs(arr).max()))


def gen_paper():
    """base: 77.95s 长录音（缺陷）。归档原件 → 裁最佳段转 mp3 → 再生 2 个变体。"""
    src = os.path.join(SFX_DIR, "sfx_paper.ogg")
    x = decode(src)
    print("\n--- sfx_paper 变体 + 缺陷修复 ---")
    print("  源: %.2fs  peak=%.3f  (%.1f 秒！作为一次性 SFX 会占满 sound 通道)" %
          (len(x) / FS, np.abs(x).max(), len(x) / FS))

    clips = pick_clips(x, top_n=3)
    if len(clips) < 3:
        print("  ! 只找到 %d 个可用段，降级处理" % len(clips))
    print("  候选段（按段内 RMS 降序，前 %d）:" % len(clips))
    for a, b, r in clips:
        print("    %5.2fs -> %5.2fs  (%.2fs)  rms=%.4f" % (a, b, b - a, r))

    picked = clips[:3]
    base_clip, v1_clip, v2_clip = picked[0], picked[1], picked[2]

    # 归档原件（不删，主人可核查/回退）
    if not DRY:
        os.makedirs(ARCHIVE, exist_ok=True)
        arch = os.path.join(ARCHIVE, "sfx_paper_full_77s_20260914.ogg")
        if not os.path.exists(arch):
            shutil.copy2(src, arch)
            print("  原件已归档: assets_archive/sfx_paper_full_77s_20260914.ogg (%d bytes)" %
                  os.path.getsize(arch))
        else:
            print("  原件已归档过: %s" % os.path.basename(arch))

    def carve(clip, peak=TARGET_PEAK, pad=0.035):
        """clip 是 pick_clips 返回的 (start, end, rms) 三元组——只取前两项。"""
        a, b = clip[0], clip[1]
        seg = x[int(a * FS):int(b * FS)]
        return norm_peak(fade_edges(pad_silence(seg, pad), 4, 14), peak)

    jobs = [
        ("sfx_paper.mp3",        "新基文件（原 77.95s → 裁剪，归档原件）", carve(base_clip)),
        ("sfx_paper_01.mp3",     "变体 01（另一段翻纸）", carve(v1_clip)),
        ("sfx_paper_02.mp3",     "变体 02（再一段翻纸）", carve(v2_clip)),
    ]
    for fname, tag, arr in jobs:
        out = os.path.join(SFX_DIR, fname)
        if DRY:
            print("  [dry] %s  %s  %.3fs  peak=%.3f" % (fname, tag, len(arr) / FS, np.abs(arr).max()))
            continue
        sz = encode(arr, out)
        print("  %s -> %s (%d bytes, %.3fs, peak=%.3f)" %
              (tag, fname, sz, len(arr) / FS, np.abs(arr).max()))

    # 旧 ogg 从音频目录移除（原件已归档到 assets_archive/，映射改为指向 mp3）
    if not DRY:
        os.remove(src)
        print("  旧 ogg 已从 audio/sfx 移除（原件存于 assets_archive/，可回退）")


# ==============================================================================
# 回读校验
# ==============================================================================
def verify():
    print("\n=== 回读校验（重新解码确认产物可用）===")
    expect = [
        ("sfx_footsteps.mp3",     "基文件（未改动）"),
        ("sfx_footsteps_01.mp3",  "变体 01"),
        ("sfx_footsteps_02.mp3",  "变体 02"),
        ("sfx_paper.mp3",         "新基文件"),
        ("sfx_paper_01.mp3",      "变体 01"),
        ("sfx_paper_02.mp3",      "变体 02"),
    ]
    ok = 0
    for fname, tag in expect:
        p = os.path.join(SFX_DIR, fname)
        if not os.path.exists(p):
            print("  ✗ %s  缺失" % fname)
            continue
        try:
            x = decode(p)
        except Exception as e:
            print("  ✗ %s  解码失败: %s" % (fname, e))
            continue
        pk = float(np.abs(x).max())
        rms = float(np.sqrt((x ** 2).mean()))
        good = pk > 0.02
        ok += good
        print("  %s %-20s %-24s %6.3fs  peak=%-6.3f  rms=%.4f  %d bytes" %
              ("✓" if good else "✗ SILENT", fname, tag, len(x) / FS, pk, rms, os.path.getsize(p)))
    print("\n可解码且有声音: %d/%d" % (ok, len(expect)))

    # 池内响度一致性（multi-shot 的核心质量指标）
    def peak_of(f):
        p = os.path.join(SFX_DIR, f)
        return float(np.abs(decode(p)).max()) if os.path.exists(p) else None
    for fam in [("sfx_footsteps", ["sfx_footsteps.mp3", "sfx_footsteps_01.mp3", "sfx_footsteps_02.mp3"]),
                ("sfx_paper",     ["sfx_paper.mp3", "sfx_paper_01.mp3", "sfx_paper_02.mp3"])]:
        peaks = [peak_of(f) for f in fam[1]]
        if any(p is None for p in peaks):
            continue
        span = max(peaks) - min(peaks)
        db = 20 * np.log10(max(peaks) / min(peaks)) if min(peaks) > 0 else 0
        flag = "✓ 一致" if db < 1.5 else "⚠ 偏离 %.2f dB" % db
        print("  池 %s: peak %.3f/%.3f/%.3f → %s" % (fam[0], peaks[0], peaks[1], peaks[2], flag))
    return ok == len(expect)


if __name__ == "__main__":
    if "--help" in sys.argv or "-h" in sys.argv:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        sys.exit(0)
    if VERIFY_ONLY:
        sys.exit(0 if verify() else 1)
    gen_footsteps()
    gen_paper()
    if DRY:
        print("\n[dry 模式] 未写盘")
        sys.exit(0)
    sys.exit(0 if verify() else 1)
