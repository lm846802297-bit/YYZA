#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""i2v 成片入库一条命令：下载 → 门禁 → 可选亮度修正 → 转 VP9 → 落位/剔除

为什么要有它
------------
2026-12-10 起 i2v 出片的失败率高得离谱（模型会把插画重画成照片、把构图推近）：
手工流程是「下载 → 自己算 corr → 判断 → 转码 → 起名 → 放进 i2v_vp9/」，
五步里任何一步偷懒，废片就会混进注册表，玩家看到的就是换脸/换场景。

本器把这条流水线固定下来，**不合格的片子自动进 `i2v/_rejected/`，绝不落进 i2v_vp9/**。

判定（与 tools/i2v_firstframe_corr.py 同一套口径）
--------------------------------------------------
    corr >= 0.95        PASS   → 转码落位
    0.80 - 0.95         REVIEW → 转码落位，但标「待人工复核」
    < 0.80              FAIL   → 不落位，移入 _rejected/
    亮度比不在 0.75-1.35 → 提示；加 --fix-brightness 则按关键帧反解 gamma 自动拉回
    水印峰值 >= 120     → 提示人工确认（亮画面会误报，不自动拦）

用法
----
    # 最常见：给一个槽位名 + 一个本地 mp4 或 http(s) 地址
    python tools/i2v_ingest.py --slot 62_d7_church_truth_reveal_p1_shot2 --src "https://..."

    # 只看门禁结果，不转码、不落位
    python tools/i2v_ingest.py --slot 62_xxx --src D:\\tmp\\a.mp4 --dry-run

    # 亮度不合格时自动按关键帧拉回（会重编 x264 再转 VP9）
    python tools/i2v_ingest.py --slot 62_xxx --src a.mp4 --fix-brightness

依赖 numpy + Pillow + ffmpeg（主解释器常缺 numpy ⇒ 用 tts env）：
    & "C:\\yyza_tts\\.venv\\Scripts\\python.exe" tools\\i2v_ingest.py --slot ... --src ...

退出码：0 入库成功（PASS/REVIEW）｜1 门禁不过、片子已剔除｜3 环境不满足
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOVIE = os.path.join(ROOT, "YYZA", "game", "movie")
MP4_DIR = os.path.join(MOVIE, "i2v")
WEBM_DIR = os.path.join(MOVIE, "i2v_vp9")
KF_DIR = os.path.join(MOVIE, "i2v_keyframes")
REJECT_DIR = os.path.join(MP4_DIR, "_rejected")

TH_PASS, TH_REVIEW = 0.95, 0.80
BRIGHT_LO, BRIGHT_HI = 0.75, 1.35
WM_THRESHOLD = 120
DEFAULT_FFMPEG = r"C:\Program Files\Loomy\resources\ffmpeg-static\ffmpeg.exe"

VP9_ARGS = ["-c:v", "libvpx-vp9", "-crf", "30", "-b:v", "0",
            "-deadline", "good", "-cpu-used", "4", "-row-mt", "1",
            "-pix_fmt", "yuv420p", "-an"]


def die_env(msg):
    print("[ENV] " + msg, file=sys.stderr)
    print('[ENV] 改用：& "C:\\yyza_tts\\.venv\\Scripts\\python.exe" tools\\i2v_ingest.py ...',
          file=sys.stderr)
    return 3


def first_frame(ffmpeg, path, png):
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", path,
                    "-vf", "select=eq(n\\,0)", "-vframes", "1", png], check=True)


def probe(ffmpeg, path):
    """返回 (时长秒, 宽, 高, 帧率字符串)。"""
    import re
    out = subprocess.run([ffmpeg, "-hide_banner", "-i", path],
                         capture_output=True, text=True, errors="ignore").stderr
    dur, size, fps = None, None, None
    for line in out.splitlines():
        if "Duration:" in line and dur is None:
            hms = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = hms.split(":")
            dur = int(h) * 3600 + int(m) * 60 + float(s)
        if "Video:" in line and size is None:
            m = re.search(r"(\d{2,5})x(\d{2,5})", line)
            if m:
                size = (int(m.group(1)), int(m.group(2)))
            mf = re.search(r"(\d+(?:\.\d+)?)\s*fps", line)
            if mf:
                fps = mf.group(0)
    return dur, (size or (0, 0))[0], (size or (0, 0))[1], fps


def measure(np, Image, ffmpeg, mp4_path, kf_path, tmpdir):
    png = os.path.join(tmpdir, "frame.png")
    first_frame(ffmpeg, mp4_path, png)
    a_full = np.asarray(Image.open(png).convert("L"))
    a = np.asarray(Image.open(png).convert("L").resize((320, 180), Image.BILINEAR)).astype("float32")
    b = np.asarray(Image.open(kf_path).convert("L").resize((320, 180), Image.BILINEAR)).astype("float32")
    corr = float(np.corrcoef(a.ravel(), b.ravel())[0, 1])
    ratio = float(a.mean() / max(b.mean(), 1e-6))
    h, w = a_full.shape
    x0, y0, x1, y1 = int(1211 * w / 1280), int(671 * h / 720), int(1253 * w / 1280), int(694 * h / 720)
    wm = float(a_full[max(y0, 0):min(y1, h), max(x0, 0):min(x1, w)].max())
    return corr, ratio, wm, float(b.mean())


def solve_gamma(src_mean, target_mean):
    import math
    if src_mean <= 1e-6 or target_mean <= 1e-6:
        return None
    return math.log(target_mean / 255.0) / math.log(src_mean / 255.0)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="i2v 成片入库：下载 → 门禁(corr/亮度/水印) → 可选亮度修正 → 转 VP9 → 落位或剔除")
    parser.add_argument("--slot", required=True, help="镜头槽位名（须与关键帧同名，不含扩展名）")
    parser.add_argument("--src", required=True, help="成片来源：本地 mp4 路径或 http(s) 地址")
    parser.add_argument("--dry-run", action="store_true", help="只跑门禁，不转码不落位")
    parser.add_argument("--fix-brightness", action="store_true",
                        help="亮度比越界时按关键帧均值反解 gamma 自动拉回")
    parser.add_argument("--ffmpeg", default=DEFAULT_FFMPEG, help="ffmpeg 可执行文件路径")
    parser.add_argument("--force", action="store_true", help="已存在同名 webm 时仍覆盖")
    args = parser.parse_args(argv)

    try:
        import numpy as np
        from PIL import Image
    except Exception as exc:
        return die_env("缺 numpy/Pillow：%s" % exc)

    if not os.path.isfile(args.ffmpeg):
        return die_env("找不到 ffmpeg：%s" % args.ffmpeg)
    kf = os.path.join(KF_DIR, args.slot + ".jpg")
    if not os.path.isfile(kf):
        print("[ENV] 缺关键帧：%s" % kf, file=sys.stderr)
        return 3

    os.makedirs(MP4_DIR, exist_ok=True)
    os.makedirs(WEBM_DIR, exist_ok=True)
    mp4 = os.path.join(MP4_DIR, args.slot + ".mp4")
    webm = os.path.join(WEBM_DIR, args.slot + ".webm")
    if os.path.exists(webm) and not args.force and not args.dry_run:
        print("[STOP] 已存在 %s，要覆盖请加 --force" % webm, file=sys.stderr)
        return 2

    # 1) 取片
    staging = os.path.join(tempfile.gettempdir(), "_i2v_stage_" + args.slot + ".mp4")
    if args.src.startswith("http://") or args.src.startswith("https://"):
        import urllib.request
        urllib.request.urlretrieve(args.src, staging)
        src_path = staging
        print("[1/4] 已下载 %d KB" % (os.path.getsize(staging) // 1024))
    else:
        if not os.path.isfile(args.src):
            print("[ENV] 源文件不存在：%s" % args.src, file=sys.stderr)
            return 3
        src_path = args.src
        print("[1/4] 使用本地文件")

    dur, w, h, fps = probe(args.ffmpeg, src_path)
    print("      规格：%s｜%dx%d｜%s" % ("%.2fs" % dur if dur else "时长未知", w, h, fps or "帧率未知"))

    # 2) 门禁
    with tempfile.TemporaryDirectory() as tmpdir:
        corr, ratio, wm, kf_mean = measure(np, Image, args.ffmpeg, src_path, kf, tmpdir)
    print("[2/4] 门禁：corr %.3f ｜ 亮度比 %.2f ｜ 水印峰 %.0f" % (corr, ratio, wm))

    verdict = "PASS" if corr >= TH_PASS else ("REVIEW" if corr >= TH_REVIEW else "FAIL")
    if verdict == "FAIL":
        if args.dry_run:
            print("[拒收] corr %.3f < %.2f ⇒ 构图已重画；--dry-run 不动文件" % (corr, TH_REVIEW))
            print("[4/4] 结论：FAIL")
            return 1
        os.makedirs(REJECT_DIR, exist_ok=True)
        kept = os.path.join(REJECT_DIR, "%s.%s.mp4" % (args.slot, time.strftime("%Y%m%d_%H%M%S")))
        if os.path.abspath(src_path) != os.path.abspath(kept):
            shutil.move(src_path, kept)
        print("[拒收] corr %.3f < %.2f ⇒ 构图已重画，片子移到 _rejected/，不进 i2v_vp9" % (corr, TH_REVIEW))
        print("       %s" % kept)
        return 1

    notes = []
    if not (BRIGHT_LO <= ratio <= BRIGHT_HI):
        notes.append("亮度比超出 %.2f-%.2f" % (BRIGHT_LO, BRIGHT_HI))
    if wm >= WM_THRESHOLD:
        notes.append("水印可疑（亮画面常误报，需人眼确认）")
    if notes:
        print("       ⚠ " + "；".join(notes))

    if args.dry_run:
        print("[3/4] --dry-run：跳过转码与落位")
        print("[4/4] 结论：%s" % verdict)
        return 0

    # 3) 亮度修正（可选）
    work = staging if src_path == staging else os.path.join(tempfile.gettempdir(), "_i2v_work_" + args.slot + ".mp4")
    if src_path != staging:
        shutil.copy2(src_path, work)
    if args.fix_brightness and not (BRIGHT_LO <= ratio <= BRIGHT_HI):
        # 用修正前均值反解：当前均值 ≈ ratio * kf_mean
        src_mean = ratio * kf_mean
        g = solve_gamma(src_mean, kf_mean)
        if g:
            fixed = work + ".fixed.mp4"
            lut = ("lutrgb=r='pow(val/255\\,%.4f)*255':g='pow(val/255\\,%.4f)*255':"
                   "b='pow(val/255\\,%.4f)*255'" % (g, g, g))
            subprocess.run([args.ffmpeg, "-y", "-loglevel", "error", "-i", work,
                            "-vf", lut, "-c:v", "libx264", "-crf", "16",
                            "-pix_fmt", "yuv420p", "-an", fixed], check=True)
            os.replace(fixed, work)
            with tempfile.TemporaryDirectory() as tmpdir:
                corr2, ratio2, wm2, _ = measure(np, Image, args.ffmpeg, work, kf, tmpdir)
            print("[3/4] 亮度修正 gamma=%.3f ⇒ 比值 %.2f → %.2f" % (g, ratio, ratio2))
            ratio = ratio2

    # 4) 转 VP9 + 落位
    subprocess.run([args.ffmpeg, "-y", "-loglevel", "error", "-i", work] + VP9_ARGS + [webm], check=True)
    shutil.copy2(work, mp4)
    # 🔴 2026-12-10（check_write_guard）：落位后必须校验，⛔ 不能「写完就走」
    if not os.path.isfile(webm) or os.path.getsize(webm) <= 0:
        print("[4/4] ⛔ 落位失败：%s 不存在或为空" % webm, file=sys.stderr)
        return 1
    if not os.path.isfile(mp4) or os.path.getsize(mp4) != os.path.getsize(work):
        print("[4/4] ⛔ 落位校验失败：mp4 与工作副本字节数不一致", file=sys.stderr)
        return 1
    dur2, w2, h2, fps2 = probe(args.ffmpeg, webm)
    print("[4/4] 落位：%s（%d KB／%s／%dx%d／%s）｜ 结论 %s"
          % (os.path.basename(webm), os.path.getsize(webm) // 1024,
             "%.2fs" % dur2 if dur2 else "?", w2, h2, fps2 or "?", verdict))
    if verdict == "REVIEW":
        print("       ⚠ REVIEW：构图轻微漂移，接段落前请人眼看一眼首帧")
    return 0


if __name__ == "__main__":
    sys.exit(main())
