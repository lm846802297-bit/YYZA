# -*- coding: utf-8 -*-
"""决定性验证：候选 E/F 能否用已知真值分开「拉伸前后」。

阳性对照（必须判红）：辻村 *.bak_20261024_tsujiw（真值＝横向拉伸 1.10）
阴性对照（必须判绿）：辻村修复后现件
同时报「旧 headbox 算法」在同一对照上的表现，用于对比。
"""
import glob
import importlib.util
import os
import sys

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

NAMES = ["02_严肃", "03_惊讶", "04_愤怒", "05_微笑", "06_困惑", "07_冷静", "08_惊恐"]
D = os.path.join(CE.BASE, CE.GROUPS[0][1])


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


def algo_f(pr):
    shy = shoulder(pr)
    if shy is None or shy < 20:
        return None
    kk = max(3, int(pr["body"] * 0.010)) | 1
    sm = smooth(pr["rows"][:shy], kk)
    px_ = max(sm)
    if px_ <= 0:
        return None
    pi = sm.index(px_)
    if pi < 10:
        return None
    return px_ / float(pi)


def old_ratio(p):
    b = CE.headbox(p)
    return CE.ratio_of(b) if b else None


def run(label, fn, ref_of, is_fail_expected):
    print("\n" + "─" * 92)
    print("【%s】%s" % (label, "（必须判红）" if is_fail_expected else "（必须判绿）"))
    ok = tot = 0
    vals = []
    for n in NAMES:
        p = os.path.join(D, n + "_去背.png" + ref_of)
        if not os.path.exists(p):
            print("  缺件 %s" % n)
            continue
        v = fn(p)
        tot += 1
        vals.append(v)
    return vals


print("=" * 92)
print("阳性 vs 阴性：辻村真值＝横向拉伸 1.10")
print("=" * 92)

# 旧算法
print("\n【旧 headbox 算法】")
ref_old = old_ratio(os.path.join(D, "01_普通_去背.png"))
print("  基准 01 ratio=%.4f" % ref_old)
pos = []
neg = []
for n in NAMES:
    pb = os.path.join(D, n + "_去背.png.bak_20261024_tsujiw")
    pn = os.path.join(D, n + "_去背.png")
    if os.path.exists(pb):
        v = old_ratio(pb)
        if v:
            pos.append(v / ref_old)
    if os.path.exists(pn):
        v = old_ratio(pn)
        if v:
            neg.append(v / ref_old)
print("  阳性(拉伸前) 相对比值: %s" % " ".join("%.3f" % x for x in pos))
print("  阴性(修复后) 相对比值: %s" % " ".join("%.4f" % x for x in neg))
if pos and neg:
    print("  ⇒ 阳性 min=%.3f vs 阴性 max=%.3f ｜ 可分开=%s"
          % (min(pos), max(neg), "是" if min(pos) > max(neg) + 0.02 else "否"))

# 候选 F
print("\n【候选 F：峰宽/峰距】")
ref_f = algo_f(profile(os.path.join(D, "01_普通_去背.png")))
print("  基准 01 ratio=%.4f" % ref_f)
posf, negf = [], []
for n in NAMES:
    pb = os.path.join(D, n + "_去背.png.bak_20261024_tsujiw")
    pn = os.path.join(D, n + "_去背.png")
    if os.path.exists(pb):
        v = algo_f(profile(pb))
        if v:
            posf.append(v / ref_f)
    if os.path.exists(pn):
        v = algo_f(profile(pn))
        if v:
            negf.append(v / ref_f)
print("  阳性(拉伸前) 相对比值: %s" % " ".join("%.3f" % x for x in posf))
print("  阴性(修复后) 相对比值: %s" % " ".join("%.4f" % x for x in negf))
if posf and negf:
    print("  ⇒ 阳性 min=%.3f vs 阴性 max=%.3f ｜ 可分开=%s"
          % (min(posf), max(negf), "是" if min(posf) > max(negf) + 0.02 else "否"))
    print("  阳性被判红: %d/%d（阈值 ±4%%）" % (sum(1 for x in posf if abs(x - 1) >= 0.04), len(posf)))
    print("  阴性被判绿: %d/%d（阈值 ±4%%）" % (sum(1 for x in negf if abs(x - 1) < 0.04), len(negf)))
