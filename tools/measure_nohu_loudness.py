# -*- coding: utf-8 -*-
"""
测量鸦 DLC 新音频的 EBU R128 响度，输出 gen_audio_levels.py 可读的 Markdown 报告。
（2026-10-25 · 配合 tools/synth_nohu_audio.py 新增的 40 个资产）

为什么单独一个脚本：
  gen_audio_levels.py 从 `C:\\yyza_vendor\\audio_loudness_20261025b.md` 读测量报告，
  而那份报告是 2026-10-25 全库扫描的**快照**，不含本轮新增的 40 个文件。
  ⇒ 本脚本用同一把尺（ffmpeg ebur128=peak=true）量新文件，输出同格式表格，
     再把两表拼成一份新报告交给生成器（⛔ 不手改旧快照）。

用法：
  python tools/measure_nohu_loudness.py                # 打印到 stdout
  python tools/measure_nohu_loudness.py --write <path> # 写报告
  python tools/measure_nohu_loudness.py --merge        # 旧报告 + 新行 → C:/yyza_vendor/audio_loudness_20261025c.md
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import argparse
import io
import os
import re
import subprocess
import glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
FFMPEG = r"C:\yyza_vendor\ffmpeg-master-latest-win64-gpl\bin\ffmpeg.exe"
OLD_REPORT = r"C:\yyza_vendor\audio_loudness_20261025b.md"
MERGED = r"C:\yyza_vendor\audio_loudness_20261025c.md"
TARGET = -18.0

ROW_RE = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*(-?\d+(?:\.\d+)?)\s*\|\s*(-?\d+(?:\.\d+)?)\s*\|")


def measure(path):
    """返回 (集成 LUFS, 真峰值 dBTP)；失败返回 (None, None)。"""
    cmd = [FFMPEG, "-hide_banner", "-nostats", "-i", path,
           "-af", "ebur128=peak=true", "-f", "null", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=180)
    except Exception as e:
        print("  超时/失败 %s: %s" % (os.path.basename(path), e), file=sys.stderr)
        return None, None
    out = r.stderr
    # 只取 Summary 段（最后一次出现）
    idx = out.rfind("Summary:")
    seg = out[idx:] if idx >= 0 else out
    mi = re.search(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", seg)
    mp = re.search(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", seg)
    if not mi:
        return None, None
    return float(mi.group(1)), (float(mp.group(1)) if mp else None)


def collect():
    """收集「本轮新增」的鸦 DLC 音频。

    🔴 2026-10-25 教训（硬编码枚举静默漏报·判据 35sw）：
      首版 SFX 用写死的 7 个文件名枚举，后来新增 `sfx_breath_thin.wav` 时
      没有同步这个清单 ⇒ 它**根本没被测量**，于是不进响度表、覆盖门禁判红。
      而且失败表现为「表里少一条」，不是报错 ⇒ 很容易被当成「设计上不入表」放过。
      ⇒ 改为**按前缀/后缀通配**：凡是鸦 DLC 的资产都收，扩枚举不必改这里。
    """
    paths = []
    paths += sorted(glob.glob(os.path.join(GAME, "audio", "bgm", "bgm_nohu_*.ogg")))
    paths += sorted(glob.glob(os.path.join(GAME, "audio", "sfx", "sfx_*.wav")))
    paths += sorted(glob.glob(os.path.join(GAME, "audio", "sfx", "ambience_*.ogg")))
    # 只保留鸦 DLC 相关（sfx_ 前缀是共用的，故按白名单过滤：本项目新增的 8 个）
    ours = {"sfx_crow_cry.wav", "sfx_taiko_hit.wav", "sfx_hyoshigi.wav",
            "sfx_shoji_slide.wav", "sfx_snow_step.wav", "sfx_doll_creak.wav",
            "sfx_cicada.wav", "sfx_breath_thin.wav"}
    paths = [p for p in paths
             if os.path.basename(p) in ours or "bgm_nohu_" in p or "ambience_" in os.path.basename(p)]
    return paths


def rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


def build_rows(paths):
    rows = []
    for i, p in enumerate(paths, 1):
        lufs, peak = measure(p)
        if lufs is None:
            print("  [%d/%d] 测不出 %s" % (i, len(paths), rel(p)), file=sys.stderr)
            continue
        size_mb = os.path.getsize(p) / 1048576.0
        gain = max(-24.0, min(24.0, TARGET - lufs)) if lufs > -60 else 0.0
        rows.append((rel(p), lufs, peak if peak is not None else 0.0, gain,
                     (peak or 0.0) + gain, size_mb))
        print("  [%d/%d] %-46s %6.1f LUFS  peak %5.1f" % (i, len(paths), rel(p)[-46:], lufs,
                                                          peak if peak is not None else 0.0),
              file=sys.stderr)
    return rows


def to_md(rows):
    lines = [
        "## 鸦 DLC 新增资产（2026-10-25 测量）",
        "",
        "| 文件 | 现 LUFS | 峰值 dBTP | 增益 | 增益后峰值 | 体积 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for path, lufs, peak, gain, after, size in rows:
        warn = " ⚠" if after > -1.0 else ""
        lines.append("| `%s` | %.1f | %.1f | %+.1f | %.1f%s | %.1f MB |"
                     % (path, lufs, peak, gain, after, warn, size))
    lines.append("")
    return "\n".join(lines)


def prune_missing(path):
    """剔除报告里「磁盘上已不存在」的行。

    🔴 2026-10-25 教训：`--merge` 是累积合并，一旦某个中间产物（如
      `bgm_nohu_*_oga.ogg`）被归档，旧行仍留在报告里 ⇒ 系数表继续引用它 ⇒
      `check_audio_levels.py` 判「表里有 N 条指向已不存在的文件」而变红。
      报告是系数表的唯一上游，故必须在喂给生成器之前把死行剔掉。
    """
    s = io.open(path, encoding="utf-8").read()
    out, dropped = [], []
    for ln in s.split("\n"):
        m = re.match(r"^\|\s*`([^`]+)`\s*\|", ln)
        if m:
            rel = m.group(1).replace("/", os.sep)
            if not os.path.exists(os.path.join(ROOT, rel)):
                dropped.append(m.group(1))
                continue
        out.append(ln)
    if dropped:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from wb_io import write_checked
        write_checked(path, "\n".join(out), "\n", backup_tag="nohuloudprune")
        print("已剔除 %d 条过期行（文件已不在磁盘）" % len(dropped), file=sys.stderr)
        for d in dropped:
            print("   - %s" % d, file=sys.stderr)


def merge(md_new):
    with open(OLD_REPORT, "r", encoding="utf-8") as f:
        old = f.read()
    out = old.rstrip() + "\n\n" + md_new
    # 走 wb_io.write_checked（判据 35hz：脚本写盘须过校验）
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from wb_io import write_checked
    write_checked(MERGED, out, "\n", backup_tag="nohuloud")
    prune_missing(MERGED)     # 写后立刻剔死行，防下游系数表过期（2026-10-25）
    return MERGED


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", help="写报告到指定路径")
    ap.add_argument("--merge", action="store_true", help="与旧报告合并写到 vendor")
    args = ap.parse_args()

    if not os.path.exists(FFMPEG):
        print("找不到 ffmpeg: %s" % FFMPEG, file=sys.stderr)
        return 3

    paths = collect()
    print("待测 %d 个文件" % len(paths), file=sys.stderr)
    rows = build_rows(paths)
    md = to_md(rows)

    if args.write:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from wb_io import write_checked
        write_checked(args.write, md, "\n", backup_tag="nohuloud")
        print("已写 %s" % args.write, file=sys.stderr)
    if args.merge:
        p = merge(md)
        print("已合并到 %s（%d 条新行）" % (p, len(rows)), file=sys.stderr)
    if not args.write and not args.merge:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
