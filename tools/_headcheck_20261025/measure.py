# -*- coding: utf-8 -*-
"""复核 check_spr_expr_aspect.py 的「头高 <150px」前提是否成立（只读，不改任何素材/门禁）。

用法：
    python tools/_headcheck_20261025/measure.py              # 打印读数表
    python tools/_headcheck_20261025/measure.py --scale      # 追加放大 2x/4x 受控实验

判据（本脚本用的三个几何量）：
    触发 off  = 宽度首次 > 2.0*mean(前40行宽) 的行距顶部偏移   ← headbox() 认定的「头底」
    肩线 off  = 宽度首次 >= 0.62*全图最大宽   的行距顶部偏移   ← 解剖学「头底」上界
    触发宽%   = 触发点宽度 / 全图最大宽                        ← 判断触发点是否已到肩
若 触发宽% 远小于 50% ⇒ 触发点仍在头部/发饰区 ⇒ 该「头高」是低估。
"""
import argparse
import glob
import importlib.util
import os
import sys
import tempfile

from PIL import Image

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CHECKER = os.path.join(ROOT, "tools", "check_spr_expr_aspect.py")

SHOULDER_FRAC = 0.62   # 肩线 = 宽度达到全身最大宽的 62%
TRIG_FACTOR = 2.0      # headbox() 的宽度突增倍数（与门禁同值）
REF_ROWS = 40          # headbox() 的基准窗口行数（与门禁同值）


def load_checker():
    """按文件路径加载门禁模块，直接复用它的 GROUPS / BASE / headbox（保证同源）。"""
    spec = importlib.util.spec_from_file_location("_spr_expr_aspect", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def profile(path):
    """返回 (top_y, [(y, width), ...], canvas_w, canvas_h)；全透明则 top_y=None。"""
    im = Image.open(path).convert("RGBA")
    alpha = im.split()[3]
    px = alpha.load()
    w, h = im.size
    top = None
    for y in range(h):
        if any(px[x, y] > 8 for x in range(w)):
            top = y
            break
    if top is None:
        return None, [], w, h
    rows = []
    for y in range(top, h):
        xs = [x for x in range(w) if px[x, y] > 8]
        rows.append((y, (xs[-1] - xs[0] + 1) if xs else 0))
    return top, rows, w, h


def analyze(mod, path):
    top, rows, w, h = profile(path)
    if top is None or not rows:
        return None
    widths = [x[1] for x in rows]
    wmax = max(widths)
    head = [x for x in widths[:REF_ROWS] if x > 0]
    ref = (sum(head) / len(head)) if head else 0.0

    trig_off = None
    for y, ww in rows[REF_ROWS:]:
        if ww > ref * TRIG_FACTOR:
            trig_off = y - top
            break
    shoulder_off = None
    for y, ww in rows:
        if ww >= SHOULDER_FRAC * wmax:
            shoulder_off = y - top
            break
    wtrig = None
    if trig_off is not None:
        wtrig = widths[trig_off] if trig_off < len(widths) else None

    box = mod.headbox(path)
    return dict(
        file=os.path.basename(path), top=top, ref=round(ref, 1),
        trig_off=trig_off, shoulder_off=shoulder_off,
        algo_h=(box[1] if box else None), wmax=wmax, body=h - top,
        trig_width_pct=(round(wtrig / wmax * 100) if wtrig else None),
    )


def collect(mod):
    out = []
    for title, rel in mod.GROUPS:
        d = os.path.join(mod.BASE, rel)
        if not os.path.isdir(d):
            print("  ⚠ 缺目录：%s" % rel)
            continue
        fs = sorted(p for p in glob.glob(os.path.join(d, "0*.png")) if ".bak" not in p)
        if not fs:
            continue
        r = analyze(mod, fs[0])
        if r is None:
            print("  ⚠ 全透明：%s" % fs[0])
            continue
        r["group"] = title
        out.append(r)
    return out


def print_table(rows):
    print("%-16s %-7s %-8s %-8s %-9s %-7s %-8s %s"
          % ("组", "算法H", "触发off", "肩线off", "触发宽%", "头身比", "人物高", "判定"))
    print("-" * 88)
    for r in rows:
        ratio = "%.1f" % (r["body"] / r["shoulder_off"]) if r["shoulder_off"] else "—"
        if r["trig_off"] and r["shoulder_off"] and r["trig_off"] < r["shoulder_off"]:
            verdict = "截断偏早 %d px" % (r["shoulder_off"] - r["trig_off"])
        else:
            verdict = "—"
        print("%-16s %-7s %-8s %-8s %-9s %-7s %-8d %s"
              % (r["group"], str(r["algo_h"]), str(r["trig_off"]), str(r["shoulder_off"]),
                 str(r["trig_width_pct"]), ratio, r["body"], verdict))
    print()
    print("判读：触发宽% < 50 ⇒ 触发点仍在头部/发饰区 ⇒ 该「算法H」是低估，不是素材头太小。")


def scale_experiment(mod, rows_meta):
    """受控：同图整数放大后 headbox() 是否同比例放大（若否 ⇒ 放大素材无用）。"""
    tmp = tempfile.mkdtemp(prefix="headscale_")
    print("\n受控实验：整数放大（NEAREST，无 alpha 扩散）后 headbox 读数")
    print("%-16s %-8s %-8s %-8s %-8s" % ("组", "1x", "2x", "4x", "2x/1x(应=2.00)"))
    print("-" * 58)
    for title, rel in mod.GROUPS:
        d = os.path.join(mod.BASE, rel)
        fs = sorted(p for p in glob.glob(os.path.join(d, "0*.png")) if ".bak" not in p)
        if not fs:
            continue
        p = fs[0]
        im = Image.open(p).convert("RGBA")
        vals = []
        for k in (1, 2, 4):
            q = p
            if k != 1:
                big = im.resize((im.width * k, im.height * k), Image.NEAREST)
                q = os.path.join(tmp, "%s_%dx.png" % (title, k))
                big.save(q)
            box = mod.headbox(q)
            vals.append(box[1] if box else None)
        r = "%.2f" % (vals[1] / vals[0]) if (vals[0] and vals[1]) else "—"
        print("%-16s %-8s %-8s %-8s %-8s" % (title, str(vals[0]), str(vals[1]), str(vals[2]), r))
    print("⇒ 若无一组接近 2.00 ⇒ headbox 的固定 40 行基准 ref 随缩放漂移（非线性），放大素材修不好。")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", action="store_true", help="追加放大 2x/4x 受控实验")
    a = ap.parse_args()

    if not os.path.exists(CHECKER):
        print("!! 找不到门禁：%s" % CHECKER)
        return 2
    mod = load_checker()
    rows = collect(mod)
    print_table(rows)
    if a.scale:
        scale_experiment(mod, rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
