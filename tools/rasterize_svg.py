# -*- coding: utf-8 -*-
"""SVG → PNG 栅格化（本机无 inkscape/rsvg/cairosvg 时的可用路径）

为什么需要：外发包路线 A′ 要求以 `*_tri_ink.svg` 为图生图基底，
但本机既无 inkscape / rsvg-convert / ImageMagick，两个 Python 环境的
cairosvg 也都因缺 cairo 而不可用（2026-10-01 实测复核）。

可用替代：**Edge/Chromium headless 截图**（Windows 自带 Edge，`--headless=new --screenshot`）。
它就是浏览器渲染 SVG 的那套管线，输出与游戏内 Ren'Py 呈现同源（都走标准 SVG 渲染）。

用法：
    python tools/rasterize_svg.py                 # 批量：所有 *_tri_ink.svg
    python tools/rasterize_svg.py <file.svg>      # 单张

输出：<同名>.png，尺寸 = SVG 声明的 width×height（本项目恒为 1600×480）
"""


import glob
import os
import subprocess
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import time

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
SRC_DIR = os.path.join(ROOT, "YYZA", "game", "images", "diagrams")
# 中间产物落 generated-images/，**不进游戏目录**（否则会被自动扫描注册成无用图像）
OUT_DIR = os.path.join(ROOT, "generated-images", "triptych_20261001")
UD = os.path.join(os.environ.get("TEMP", "."), "edge_svg_raster")


def rasterize(svg_path, timeout=45):
    out = os.path.join(OUT_DIR, "base_" + os.path.basename(svg_path)[:-4] + ".png")
    os.makedirs(OUT_DIR, exist_ok=True)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        print("  [skip] " + os.path.basename(out))
        return out
    os.makedirs(UD, exist_ok=True)
    uri = "file:///" + os.path.abspath(svg_path).replace("\\", "/")
    cmd = [EDGE, "--headless=new", "--disable-gpu", "--no-first-run",
           "--user-data-dir=" + UD, "--hide-scrollbars",
           "--force-device-scale-factor=1",
           "--window-size=1600,480", "--screenshot=" + out, uri]
    try:
        subprocess.run(cmd, capture_output=True, timeout=timeout)
    except Exception as e:
        print("  [err] {!r}".format(e))
        return None
    # Edge 启动/渲染需要短暂时间
    for _ in range(20):
        if os.path.exists(out) and os.path.getsize(out) > 0:
            break
        time.sleep(0.25)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        print("  [ok] {} ({} B)".format(os.path.basename(out),
                                        os.path.getsize(out)))
        return out
    print("  [FAIL] " + os.path.basename(out))
    return None


def main():
    if len(sys.argv) > 1:
        files = sys.argv[1:]
    else:
        files = sorted(glob.glob(os.path.join(SRC_DIR, "*_tri_ink.svg")))
    print("栅格化 {} 个 SVG".format(len(files)))
    ok = sum(1 for f in files if rasterize(f))
    print("完成 {}/{}".format(ok, len(files)))
    sys.exit(0 if ok == len(files) else 1)


if __name__ == "__main__":
    main()
