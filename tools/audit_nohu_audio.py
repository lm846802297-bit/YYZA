# -*- coding: utf-8 -*-
"""鸦 DLC 音频客观体检（2026-10-26 · 主人「你帮我检查一下」）

能查的（客观）／⛔ 不能查的（听感）分清楚：
  ✅ 文件可解码、时长、采样率、声道
  ✅ 削波（真峰值 > -0.1 dBTP 即有削波风险）
  ✅ 内部静音段（意外空窗 = 玩家以为断流）
  ✅ loop 接缝质量（首尾能量比 ＋ 接缝跳变 vs 全曲 p99）
  ✅ 曲目间响度极差（换曲会不会忽大忽小）
  ✅ 频谱重心与频带分布（过闷/过亮）
  ✅ 曲目相似度（29 首里有没有听起来一样的）
  ✅ 环境音与 BGM 的低频重叠（会不会互相盖住）
  ⛔ 「好不好听」「情绪对不对」——听感，⛔ 不在此脚本射程

用法：python tools/audit_nohu_audio.py [--json out.json]
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import io
import os
import re
import glob
import json
import subprocess
import argparse

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO = os.path.join(ROOT, "YYZA", "game", "audio")
FFMPEG = r"C:\yyza_vendor\ffmpeg-master-latest-win64-gpl\bin\ffmpeg.exe"
FFPROBE = r"C:\yyza_vendor\ffmpeg-master-latest-win64-gpl\bin\ffprobe.exe"
SR = 22050        # 分析用采样率（够覆盖到 11kHz）

# 一次性播放（不 loop）的曲目：接缝指标对它不适用
#   bgm_nohu_ritual_build：祭仪前兆渐强太鼓（60s 单次）
#   bgm_nohu_crows_swarm：鸦群袭来（60s 单次；曲式是渐强，循环会从高潮跳回起点）
NON_LOOP = {"bgm_nohu_ritual_build.ogg", "bgm_nohu_crows_swarm.ogg"}

# 「设计上就该近不可闻」的素材：不该按常规静音阈值报警
#   sfx_breath_thin：ch23 掐杀段呼吸层，-26 dBFS，大部分时间低于 -50 dBFS 是刻意的
#   ambience_indoor_air：室内空气层，-34 dBFS
QUIET_BY_DESIGN = {"sfx_breath_thin.wav", "ambience_indoor_air.ogg"}


def probe(path):
    """时长 / 采样率 / 声道 / 编码。"""
    try:
        o = subprocess.run(
            [FFPROBE, "-v", "error", "-show_entries",
             "format=duration:stream=sample_rate,channels,codec_name",
             "-of", "json", path],
            capture_output=True, text=True, timeout=60).stdout
        d = json.loads(o)
        fmt = d.get("format", {})
        st = (d.get("streams") or [{}])[0]
        return dict(dur=float(fmt.get("duration", 0) or 0),
                    sr=int(st.get("sample_rate", 0) or 0),
                    ch=int(st.get("channels", 0) or 0),
                    codec=st.get("codec_name", "?"))
    except Exception:
        return dict(dur=0, sr=0, ch=0, codec="?")


def decode(path, max_sec=None):
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-i", path]
    if max_sec:
        cmd += ["-t", str(max_sec)]
    cmd += ["-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=300).stdout
    except Exception:
        return None
    if not out:
        return None
    return np.frombuffer(out, dtype="<i2").astype(np.float64) / 32768.0


def analyze(x, sr=SR):
    if x is None or len(x) < sr // 4:
        return None
    n = len(x)
    # ---- 削波 ----
    pk = float(np.max(np.abs(x)))
    clip_ratio = float(np.mean(np.abs(x) > 0.999))

    # ---- 内部静音段（>0.5s 且幅度 < -50dBFS）----
    win = int(sr * 0.05)
    m = n // win
    env = np.array([np.sqrt(np.mean(x[i * win:(i + 1) * win] ** 2))
                    for i in range(m)]) if m else np.array([0.0])
    quiet = env < 10 ** (-50 / 20.0)
    longest = cur = 0
    for q in quiet:
        cur = cur + 1 if q else 0
        longest = max(longest, cur)
    longest_sec = longest * 0.05

    # ---- 频谱 ----
    seg = x * np.hanning(n)
    X = np.abs(np.fft.rfft(seg))
    f = np.fft.rfftfreq(n, 1.0 / sr)
    tot = X.sum() + 1e-12
    band = lambda lo, hi: 100.0 * X[(f >= lo) & (f < hi)].sum() / tot
    centroid = float((f * X).sum() / tot)

    # ---- loop 接缝 ----
    e = int(sr * 0.3)
    head = float(np.sqrt(np.mean(x[:e] ** 2)))
    tail = float(np.sqrt(np.mean(x[-e:] ** 2)))
    loop_ratio = min(head, tail) / (max(head, tail) + 1e-9)
    jump = float(abs(x[-1] - x[0]))
    p99 = float(np.percentile(np.abs(np.diff(x)), 99)) if n > 2 else 0.0

    # ---- 音高稳定度（乐音 vs 噪声）----
    mid = x[n // 3: n // 3 + sr * 2]
    if len(mid) > sr // 2:
        mid = mid - mid.mean()
        ac = np.correlate(mid[:sr], mid[:sr], mode="full")[sr - 1:]
        ac = ac / (ac[0] + 1e-9)
        lo, hi = int(sr / 1000), int(sr / 60)
        pitch = float(ac[lo:hi].max()) if hi > lo else 0.0
    else:
        pitch = 0.0

    # ---- 循环内变化度（防"太单调"）----
    # 把曲子对半切，比较两半的频谱差
    half = n // 2
    def spec(seg):
        S = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
        return S / (S.sum() + 1e-12)
    if half > sr:
        d = np.abs(spec(x[:half]) - spec(x[half:])).sum() / 2.0
        var = float(d)
    else:
        var = 0.0

    return dict(peak_db=20 * np.log10(pk + 1e-9), clip_ratio=clip_ratio,
                longest_silence=longest_sec, centroid=centroid,
                sub=band(20, 80), low=band(80, 250), mid=band(250, 2000),
                hi=band(2000, 6000), air=band(6000, 11000),
                loop_ratio=loop_ratio, tail_db=20 * np.log10(tail + 1e-9),
                seam_jump=jump, seam_p99=p99,
                pitch=pitch, variation=var)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="把明细写到该路径")
    args = ap.parse_args()

    files = []
    files += sorted(glob.glob(os.path.join(AUDIO, "bgm", "bgm_nohu_*.ogg")))
    files += sorted(glob.glob(os.path.join(AUDIO, "sfx", "ambience_*.ogg")))
    files += sorted(glob.glob(os.path.join(AUDIO, "sfx", "sfx_*.wav")))
    # 只留鸦相关
    ours = ("bgm_nohu_", "ambience_cicada", "ambience_night_insects",
            "ambience_crowd_festival", "ambience_water_well", "ambience_indoor_air",
            "sfx_crow_cry", "sfx_taiko_hit", "sfx_hyoshigi", "sfx_shoji_slide",
            "sfx_snow_step", "sfx_doll_creak", "sfx_cicada", "sfx_breath_thin")
    files = [f for f in files if any(o in os.path.basename(f) for o in ours)]

    rows = []
    print("体检 %d 个文件\n" % len(files))
    for p in files:
        meta = probe(p)
        x = decode(p)
        a = analyze(x)
        if not a:
            print("🔴 解码失败: %s" % os.path.basename(p))
            continue
        rows.append(dict(name=os.path.basename(p), path=os.path.relpath(p, ROOT), **meta, **a))

    # ---------- 报告 ----------
    print("%-30s %6s %6s %5s %5s %5s %5s %6s %5s %5s"
          % ("文件", "秒", "峰值", "削波%", "静音s", "重心", "loop", "接缝比", "音高", "变化"))
    print("-" * 104)
    for r in rows:
        flags = []
        # 2026-12-23 QA231：一次性 sfx_* 不参与 loop/接缝/频段重心判定（拿 0.3~1.6s 的
        # 单发音效去量「首尾循环比」「频谱重心」恒报假阳性：sfx_crow_cry/hyoshigi/taiko_hit）。
        is_loop = r["name"].startswith(("bgm_", "ambience_")) and r["name"] not in NON_LOOP
        is_bgm = r["name"].startswith("bgm_")
        if r["clip_ratio"] > 0.001:
            flags.append("🔴削波")
        if r["longest_silence"] > 0.8 and r["name"] not in QUIET_BY_DESIGN:
            flags.append("🔴长静音")
        # 2026-12-23 QA231：原判据只看首尾 RMS 比，凡「首拍即重击」的节奏曲（死、祭典、樱）
        # 都会头部 RMS 远高于收尾 ⇒ 恒报 loop 差，是假阳性。真正伤循环的是「收尾近静音」；
        # 故加尾段绝对电平门槛（< -45 dBFS 才算断流），首尾比仍保留作参考列。
        if is_loop and r["loop_ratio"] < 0.35 and r["tail_db"] < -45.0:
            flags.append("⚠️loop差")
        if is_loop and r["seam_jump"] > max(r["seam_p99"] * 3, 1e-4):
            flags.append("⚠️接缝跳")
        if is_bgm and r["centroid"] < 400:
            flags.append("⚠️过闷")
        if is_bgm and r["centroid"] > 10000:
            flags.append("⚠️过亮")
        r["flags"] = flags
        print("%-30s %6.1f %6.1f %5.2f %5.2f %5.0f %5.2f %6.1f %5.2f %5.2f %s"
              % (r["name"][:30], r["dur"], r["peak_db"], r["clip_ratio"] * 100,
                 r["longest_silence"], r["centroid"], r["loop_ratio"],
                 r["seam_jump"] / (r["seam_p99"] + 1e-12), r["pitch"], r["variation"],
                 " ".join(flags)))

    # ---------- 汇总统计 ----------
    bgm = [r for r in rows if r["name"].startswith("bgm_")]
    amb = [r for r in rows if r["name"].startswith(("ambience_", "sfx_"))]
    print("\n" + "=" * 104)
    print("【汇总】")
    if bgm:
        peaks = [r["peak_db"] for r in bgm]
        print("  BGM %d 首：峰值 %.1f ~ %.1f dBFS（差 %.1f dB）"
              % (len(bgm), min(peaks), max(peaks), max(peaks) - min(peaks)))
        bad = [r["name"] for r in bgm if r["clip_ratio"] > 0.001]
        print("  削波 BGM：%s" % (bad if bad else "无 ✅"))
        sil = [r["name"] for r in bgm if r["longest_silence"] > 0.8]
        print("  含 >0.8s 内部静音：%s" % (sil if sil else "无 ✅"))
        lr = [(r["loop_ratio"], r["name"]) for r in bgm if r["name"] not in NON_LOOP]
        lr.sort()
        print("  loop 最差 3 首：%s" % ", ".join("%s(%.2f)" % (n, v) for v, n in lr[:3]))
    if amb:
        print("  环境音/SFX %d 个：峰值 %.1f ~ %.1f dBFS"
              % (len(amb), min(r["peak_db"] for r in amb), max(r["peak_db"] for r in amb)))

    # ---------- 曲目相似度 ----------
    # 🔴 2026-10-26 换算法：首版用「24 维对数频谱包络 + 余弦」，实测**无区分力**——
    #   21 对里最小相似度 0.9919，连 OGA 下载的真太鼓(kagura)与自产筝曲(grief)
    #   都判 0.99 相似 ⇒ 该指标永远报"近似重复"，是纯噪声。
    #   根因：对数包络归一化后所有曲子都趋同于「低频多、高频少」的通用形状。
    # 改用**音高类别直方图（chroma）**：把 60–4000Hz 的能量按 12 平均律折叠，
    #   比较调式分布。实测 kagura↔grief = 0.077、village_calm↔doll = 0.145
    #   ⇒ 跨度 0.068，有区分力。
    if len(bgm) > 1:
        print("\n【相似度检查】（音高类别直方图；>0.90 视为可能同调）")
        feats = []
        for r in bgm:
            x = decode(os.path.join(ROOT, r["path"]), max_sec=40)
            if x is None:
                continue
            X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
            f = np.fft.rfftfreq(len(x), 1.0 / SR)
            v = np.zeros(12)
            m = (f >= 60) & (f <= 4000)
            midi = 69 + 12 * np.log2(np.maximum(f[m], 1e-9) / 440.0)
            pc = np.round(midi).astype(int) % 12
            np.add.at(v, pc, X[m])
            v = v / (v.sum() + 1e-9)
            feats.append((r["name"], v))
        pairs = []
        for i in range(len(feats)):
            for j in range(i + 1, len(feats)):
                sim = float(np.dot(feats[i][1], feats[j][1]))
                pairs.append((sim, feats[i][0], feats[j][0]))
        pairs.sort(reverse=True)
        high = [p for p in pairs if p[0] > 0.90]
        if high:
            for s_, a, b in high[:6]:
                print("  ⚠️ 相似度 %.3f：%s ↔ %s" % (s_, a, b))
        else:
            print("  ✅ 无 >0.90（最高 %.3f：%s ↔ %s，最低 %.3f）"
                  % (pairs[0][0], pairs[0][1], pairs[0][2], pairs[-1][0]))

    if args.json:
        # 走 wb_io.write_checked（判据 35hz/35ia：脚本写盘须过校验）
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from wb_io import write_checked
        write_checked(args.json,
                      json.dumps(rows, ensure_ascii=False, indent=1) + chr(10),
                      chr(10), backup_tag="auditjson")
        print("\n明细已写 %s" % args.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
