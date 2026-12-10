"""
SVG to PNG converter for game assets

渲染后端优先级（2026-10-17 重排 · 主人裁定「换 resvg 单个静态二进制」）：
  ① **resvg** —— 仓库内 vendored 的单个静态二进制 `tools/bin/resvg.exe`
     （v0.47.0 / 3,392,000 B / 零外部依赖；来源、sha256、更新命令见
     `tools/bin/resvg.SOURCE.txt`）。质量最好、跨机器一致、⛔ 不需要任何 pip 包。
     查找顺序：环境变量 `RESVG` → `tools/bin/resvg.exe` → `PATH` 上的 `resvg`。
  ② **svglib + reportlab**（纯 Python，`requirements.txt` 已登记）——**best-effort 回退**。
     ⚠️ 2026-10-17 实测：**本机跑不通**——reportlab 5.0.1 的 renderPM 需要 `rlPyCairo`
     后端（`RenderPMError: cannot import desired renderPM backend rlPyCairo`），而装上
     `rlPyCairo` 后它又会经 cairocffi 去加载**原生 cairo**（本机没有，见 ③）⇒ 回退实际无效。
     ⇒ 本机唯一可用后端＝① resvg（这也是把它 vendored 进仓库的理由）。
  ③ ⛔ **cairosvg 已移除**（2026-10-17）：本机（Windows）没有原生 cairo 库，
     该包装上后 import 直接 OSError（libcairo-2.dll 缺失，error 0x7e），而 pycairo 是
     **静态链接**、救不了 cairocffi 的 ctypes 加载 ⇒ 留着只会让 `tools/check_deps.py`
     长挂一个**无法收敛**的依赖项。若某台机器确有原生 cairo 且要用它，可自行加回第 ③ 路。

用法：
    python tools/convert_svg_to_png.py <in.svg> <out.png> [width] [height]  # 指定尺寸
    python tools/convert_svg_to_png.py <in.svg>                            # 输出同名 .png（默认 1920x1080）
    python tools/convert_svg_to_png.py                                     # ⚠️ 历史行为：批量转 3 个固定文件

⚠️ 注意（并行会话 2026-10-17 的取证）：Ren'Py 8.5.3 SDK 的 `renpy/display/im.py:705-731`
   **原生处理 `.svg`**（`is_svg` / `dpi` / `pixel_perfect`）⇒ 游戏运行时并不需要本脚本；
   本脚本用于「把 SVG 渲染成 PNG 资产」这类离线场景（仓内现有 40 个 .svg）。
"""

import io
import os
import shutil
import subprocess
import sys

from PIL import Image  # noqa: F401  （历史依赖，调用方可能用 PIL 读回结果）

# 编码护栏（2026-10-14 补）：Windows GBK 控制台下 print ✅/❌/⚠️ 会抛
# UnicodeEncodeError ⇒ 本器被 run_checks.py 管道拉起时自崩（判据 35hk）。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# ── ① resvg（首选：vendored 静态二进制）
def resvg_path():
    """返回可用的 resvg 可执行文件路径；找不到返回 ""。"""
    env = os.environ.get("RESVG")
    if env and os.path.exists(env):
        return env
    local = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin", "resvg.exe")
    if os.path.exists(local):
        return local
    return shutil.which("resvg") or ""


def convert_svg_to_png_resvg(svg_path, png_path, width=1920, height=1080, exe=None):
    """用 resvg 渲染（质量最好、零依赖）。返回 True/False。"""
    exe = exe or resvg_path()
    if not exe:
        return False
    cmd = [exe, "-w", str(int(width)), "-h", str(int(height)), svg_path, png_path]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not os.path.exists(png_path) or os.path.getsize(png_path) == 0:
        print("✗ resvg 失败 rc=%s：%s" % (r.returncode, r.stderr.decode("utf-8", "replace")[:300]))
        return False
    print("✓ Converted %s → %s (resvg %s)" % (svg_path, png_path, os.path.basename(exe)))
    return True


# ── ② svglib + reportlab（回退）
HAS_SVGLIB = False
try:
    from svglib.svglib import svg2rlg
    from reportlab.graphics import renderPM
    HAS_SVGLIB = True
except Exception as e:
    # 🔴 2026-10-17：⛔ 不能只接 ImportError —— 装了 rlPyCairo 而缺原生 cairo 时，
    #    这条 import 会经 cairocffi 抛 OSError（cannot load library 'libcairo-2.dll'），
    #    当时本模块**import 即崩**、resvg 主路径也一起失效。回退后端坏了不该拖死主路径。
    print("svglib not available（回退已禁用）: %s: %s" % (type(e).__name__, e))


def convert_svg_to_png_svglib(svg_path, png_path, width=1920, height=1080):
    """Convert SVG to PNG using svglib + reportlab"""
    drawing = svg2rlg(svg_path)
    if drawing:
        # Scale to target size
        scale_x = width / drawing.width
        scale_y = height / drawing.height
        drawing.width = width
        drawing.height = height
        drawing.scale(scale_x, scale_y)

        renderPM.drawToFile(drawing, png_path, fmt='PNG')
        print("✓ Converted %s → %s (svglib)" % (svg_path, png_path))
        return True
    print("✗ Failed to parse %s" % svg_path)
    return False


def convert_svg_to_png(svg_path, png_path, width=1920, height=1080):
    """Convert SVG to PNG using the best available method（resvg → svglib）。"""
    if convert_svg_to_png_resvg(svg_path, png_path, width, height):
        return True
    if HAS_SVGLIB:
        try:
            return convert_svg_to_png_svglib(svg_path, png_path, width, height)
        except Exception as e:
            # 🔴 回退坏了不许把调用方一起拖死（2026-10-17：本机 reportlab 缺 renderPM 后端）
            print("✗ svglib 回退失败（%s: %s）" % (type(e).__name__, e))
    print("✗ 无可用的 SVG → PNG 后端（resvg 与 svglib 都不成）")
    print("  · 仓库内置：%s" % os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin", "resvg.exe"))
    print("    缺失时按 tools/bin/resvg.SOURCE.txt 的下载命令补回（或设环境变量 RESVG）")
    print("  · svglib 回退还需 reportlab 的 renderPM 后端 ＋**原生 cairo**（本机无）")
    return False


if __name__ == "__main__":
    argv = sys.argv[1:]
    if argv:
        # 单文件模式（2026-10-17 加：让本脚本对仓内 40 个 .svg 真正可用）
        src = argv[0]
        dst = argv[1] if len(argv) > 1 else os.path.splitext(src)[0] + ".png"
        w = int(argv[2]) if len(argv) > 2 else 1920
        h = int(argv[3]) if len(argv) > 3 else 1080
        if not os.path.exists(src):
            print("✗ Source file not found: %s" % src)
            sys.exit(1)
        # ⛔ 退出码必须反映成败（2026-10-17 修：原先无论成败都 exit 0 ＝静默失败）
        sys.exit(0 if convert_svg_to_png(src, dst, w, h) else 1)

    # 历史行为：批量转 3 个固定文件
    assets_dir = "docs/06_美术需求/generated_assets"
    output_dir = "YYZA/game/images/cg"

    files = [
        ("plan_1f.svg", "plan_1f.png"),
        ("plan_2f.svg", "plan_2f.png"),
        ("seat_d1_dinner.svg", "seat_d1_dinner.png")
    ]
    _failed = []

    os.makedirs(output_dir, exist_ok=True)

    for svg_file, png_file in files:
        svg_path = os.path.join(assets_dir, svg_file)
        png_path = os.path.join(output_dir, png_file)

        if os.path.exists(svg_path):
            if not convert_svg_to_png(svg_path, png_path):
                _failed.append(svg_file)
        else:
            print("✗ Source file not found: %s" % svg_path)
            _failed.append(svg_file)

    if _failed:
        print("\n✗ 有 %d 个转换失败：%s" % (len(_failed), "、".join(_failed)))
        sys.exit(1)
    print("\n✓ All conversions complete!")
