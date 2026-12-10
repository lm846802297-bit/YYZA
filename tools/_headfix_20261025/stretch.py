# -*- coding: utf-8 -*-
"""黄金标定：对每组基准图做**精确**横向拉伸 k 倍，看算法读数是否 ×k。

这是唯一无歧义的判据 —— 拉伸倍数 k 是我们自己给的，真值已知到小数位。
判据：读数相对基准的比值 应 ≈ k（偏离 = 算法误差）。
"""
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
spec = importlib.util.spec_from_file_location(
    "_ce", os.path.join(ROOT, "tools", "check_spr_expr_aspect.py"))
CE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CE)

TMP = tempfile.mkdtemp(prefix="stretch_")


def profile(path):
    im = Image.open(path).convert("RGBA")
    a = im.split()[3]
    px = a.load()
    w, h = im.size
    top = None
    for y in range(h):
        if any(px[x, y] > 8 for x in range(w)):
            top = y
            break
    if top is None:
        return None
    rows = []
    for y in range(top, h):
        xs = [x for x in range(w) if px[x, y] > 8]
        rows.append(((xs[-1] - xs[0] + 1) if xs else 0))
    return {"top": top, "w": w, "h": h, "rows": rows, "body": h - top, "wmax": max(rows)}


def smooth(rows, k):
    if k <= 1:
        return list(rows)
    n = len(rows)
    half = k // 2
    return [sum(rows[max(0, i - half):min(n, i + half + 1)]) /
            len(rows[max(0, i - half):min(n, i + half + 1)]) for i in range(n)]


def shoulder(pr):
    for i, v in enumerate(pr["rows"]):
        if v >= 0.62 * pr["wmax"]:
            return i
    return None


def f_ratio(pr):
    shy = shoulder(pr)
    if shy is None or shy < 20:
        return None
    kk = max(3, int(pr["body"] * 0.010)) | 1
    sm = smooth(pr["rows"][:shy], kk)
    pw = max(sm)
    if pw <= 0:
        return None
    pi = sm.index(pw)
    if pi < 10:
        return None
    return pw / float(pi)


def stretched(path, k):
    out = os.path.join(TMP, "s%g_%s" % (k, os.path.basename(path)))
    im = Image.open(path).convert("RGBA")
    im.resize((int(round(im.width * k)), im.height), Image.LANCZOS).save(out)
    return out


def main():
    KS = [1.04, 1.08, 1.10, 1.20]
    print("=" * 100)
    print("精确拉伸标定：读数比值应 ≈ k（偏差即算法误差）")
    print("=" * 100)
    for name, fn in [("旧 headbox", lambda p: (lambda b: CE.ratio_of(b) if b else None)(CE.headbox(p))),
                     ("候选 F", lambda p: f_ratio(profile(p)))]:
        print("\n【%s】" % name)
        print("%-11s %-9s %s" % ("组", "基准", "  ".join("k=%.2f" % k for k in KS)))
        print("-" * 100)
        errs = []
        for title, rel in CE.GROUPS:
            d = os.path.join(CE.BASE, rel)
            if not os.path.isdir(d):
                continue
            fs = sorted(p for p in glob.glob(os.path.join(d, "0*.png")) if ".bak" not in p)
            if not fs:
                continue
            p0 = fs[0]
            base = fn(p0)
            if not base:
                print("%-11s %-9s %s" % (title, "None", "（基准不可测，整行跳过）"))
                continue
            cells = []
            for k in KS:
                v = fn(stretched(p0, k))
                if v:
                    r = v / base
                    errs.append(abs(r - k) / k * 100)
                    cells.append("%.3f(%+.0f%%)" % (r, (r - k) / k * 100))
                else:
                    cells.append("None")
            print("%-11s %-9.4f %s" % (title, base, "  ".join(cells)))
        print("-" * 100)
        print("平均相对误差 %s（越接近 0 越好）"
              % (("%.1f%%" % (sum(errs) / len(errs))) if errs else "—"))


if __name__ == "__main__":
    main()
