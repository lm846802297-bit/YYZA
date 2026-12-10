#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""i2v 首帧一致性门禁：成片首帧 vs 关键帧

用途
----
AI 图生视频（i2v）最常见的失败不是「不好看」，而是**模型把画面重画了**——
人物换脸、房间换位、镜头推近裁切。肉眼看十秒才发现，成本太高。
本器把「有没有真的只动环境」变成一个可复算的数字：

    取成片第 0 帧与对应关键帧，各缩到 320x180 灰度，算皮尔逊相关系数。

判据（2026-12-10 立）
---------------------
    >= 0.95  同构图，可用
    0.80-0.95 轻微漂移，可人工复核后接受
    <  0.80  重画，不可用 ⇒ 删片，不进注册表

⚠️ FAIL 仍要人眼分两类，处置不同（2026-12-10 复核结论）：
    · 构图漂移：画风与人物一致，只是推近／裁切／丢前景 ⇒ 观感影响小，可留用并登记
    · 风格崩坏：插画被改写成照片／换脸换衣 ⇒ 必须删片重制

同时给出两个辅助读数：
    · 亮度比 = 成片首帧均值 / 关键帧均值（模型常自作主张提亮或压暗，正常应 0.75-1.35）
    · 水印峰值 = 右下角水印框内的最大亮度（阈值 120；低于即视为无残留水印）

用法
----
    python tools/i2v_firstframe_corr.py                 # 全部有对应关键帧的成片
    python tools/i2v_firstframe_corr.py --only 62 63    # 只测文件名含这些片段的
    python tools/i2v_firstframe_corr.py --json          # 机器可读输出

依赖：numpy + Pillow（主解释器常缺 numpy ⇒ 用 tts env 的解释器跑）：
    & "C:\\yyza_tts\\.venv\\Scripts\\python.exe" tools\\i2v_firstframe_corr.py

退出码：0 全部达标 ｜ 1 有镜头低于阈值 ｜ 3 环境不满足（缺 numpy/PIL/ffmpeg）
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile

TH_PASS = 0.95
TH_REVIEW = 0.80
BRIGHT_LO, BRIGHT_HI = 0.75, 1.35
WM_THRESHOLD = 120

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOVIE = os.path.join(ROOT, "YYZA", "game", "movie")
MP4_DIR = os.path.join(MOVIE, "i2v")
KF_DIR = os.path.join(MOVIE, "i2v_keyframes")
DEFAULT_FFMPEG = r"C:\Program Files\Loomy\resources\ffmpeg-static\ffmpeg.exe"


def load_deps():
    try:
        import numpy as np  # noqa: F401
        from PIL import Image  # noqa: F401
    except Exception as exc:  # pragma: no cover - 环境分支
        print("[ENV] 缺 numpy/Pillow：%s" % exc, file=sys.stderr)
        print("[ENV] 改用：& \"C:\\yyza_tts\\.venv\\Scripts\\python.exe\" tools\\i2v_firstframe_corr.py",
              file=sys.stderr)
        return None
    import numpy as np
    from PIL import Image
    return np, Image


def first_frame(ffmpeg, mp4_path, out_png):
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-i", mp4_path,
         "-vf", "select=eq(n\\,0)", "-vframes", "1", out_png],
        check=True,
    )


def watermark_peak(np, Image, png_path):
    """右下角水印框（1280x720 基准）按实际尺寸等比换算，返回峰值。"""
    img = Image.open(png_path).convert("L")
    arr = np.asarray(img).astype("float32")
    h, w = arr.shape
    sx, sy = w / 1280.0, h / 720.0
    x0, y0, x1, y1 = int(1211 * sx), int(671 * sy), int(1253 * sx), int(694 * sy)
    box = arr[max(y0, 0):min(y1, h), max(x0, 0):min(x1, w)]
    return float(box.max()) if box.size else 0.0


def measure(np, Image, ffmpeg, name, tmpdir):
    mp4_path = os.path.join(MP4_DIR, name + ".mp4")
    kf_path = os.path.join(KF_DIR, name + ".jpg")
    png = os.path.join(tmpdir, name + ".png")
    first_frame(ffmpeg, mp4_path, png)

    a = np.asarray(Image.open(png).convert("L").resize((320, 180), Image.BILINEAR)).astype("float32")
    b = np.asarray(Image.open(kf_path).convert("L").resize((320, 180), Image.BILINEAR)).astype("float32")
    corr = float(np.corrcoef(a.ravel(), b.ravel())[0, 1])
    ratio = float(a.mean() / max(b.mean(), 1e-6))
    wm = watermark_peak(np, Image, png)

    if corr >= TH_PASS:
        verdict = "PASS"
    elif corr >= TH_REVIEW:
        verdict = "REVIEW"
    else:
        verdict = "FAIL"

    notes = []
    if not (BRIGHT_LO <= ratio <= BRIGHT_HI):
        notes.append("亮度比异常")
    if wm >= WM_THRESHOLD:
        notes.append("水印可疑")
    return {
        "name": name,
        "corr": round(corr, 4),
        "brightness_ratio": round(ratio, 2),
        "watermark_peak": round(wm, 1),
        "verdict": verdict,
        "notes": notes,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="i2v 首帧一致性门禁：成片第 0 帧 vs 关键帧（皮尔逊相关）"
    )
    parser.add_argument("--only", nargs="*", default=None,
                        help="只测文件名包含这些片段的成片（例：--only 62 63）")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--ffmpeg", default=DEFAULT_FFMPEG, help="ffmpeg 可执行文件路径")
    args = parser.parse_args(argv)

    deps = load_deps()
    if deps is None:
        return 3
    np, Image = deps

    if not os.path.isfile(args.ffmpeg):
        print("[ENV] 找不到 ffmpeg：%s" % args.ffmpeg, file=sys.stderr)
        return 3
    if not os.path.isdir(MP4_DIR) or not os.path.isdir(KF_DIR):
        print("[ENV] 目录不存在：%s / %s" % (MP4_DIR, KF_DIR), file=sys.stderr)
        return 3

    names = sorted(
        os.path.splitext(f)[0] for f in os.listdir(MP4_DIR) if f.endswith(".mp4")
    )
    names = [n for n in names if os.path.isfile(os.path.join(KF_DIR, n + ".jpg"))]
    if args.only:
        keys = tuple(args.only)
        names = [n for n in names if any(k in n for k in keys)]
    if not names:
        print("[INFO] 没有可比对的成片（缺关键帧或筛选后为空）")
        return 0

    rows = []
    with tempfile.TemporaryDirectory() as tmpdir:
        for name in names:
            rows.append(measure(np, Image, args.ffmpeg, name, tmpdir))

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        print("%-40s %6s %6s %6s  %s" % ("镜头", "corr", "亮度比", "水印峰", "判定"))
        for r in rows:
            note = ("  ← " + "/".join(r["notes"])) if r["notes"] else ""
            print("%-40s %6.3f %6.2f %6.0f  %-6s%s"
                  % (r["name"], r["corr"], r["brightness_ratio"],
                     r["watermark_peak"], r["verdict"], note))
        n_pass = sum(1 for r in rows if r["verdict"] == "PASS")
        n_rev = sum(1 for r in rows if r["verdict"] == "REVIEW")
        n_fail = sum(1 for r in rows if r["verdict"] == "FAIL")
        print("\n合计 %d ｜ PASS %d ｜ REVIEW %d ｜ FAIL %d ｜ 阈值 %.2f/%.2f"
              % (len(rows), n_pass, n_rev, n_fail, TH_REVIEW, TH_PASS))

    return 0 if all(r["verdict"] != "FAIL" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
