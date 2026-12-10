# -*- coding: utf-8 -*-
"""候选 E/F：不依赖「下巴定位」的头宽高比。

几何依据：横向拉伸 k 倍 ⇒ 每行宽度 ×k、行位置不变
  ⇒ 「峰值行到顶的距离」不变，「峰值宽度」×k
  ⇒ ratio = 峰值宽 / (峰值行 − 发顶) 也 ×k
优点：不需要找下巴（最难定位的部位），对帽子/宽檐/长刘海天然免疫。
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
    """肩线上界（距顶）：宽度首次 >= 0.62*全图最大宽。"""
    for i, v in enumerate(pr["rows"]):
        if v >= 0.62 * pr["wmax"]:
            return i
    return None


# ---- E：在 [top, 肩线) 内找峰值，ratio = 峰宽 / 峰位距顶 ----
def algo_e(pr):
    shy = shoulder(pr)
    if shy is None or shy < 20:
        return None
    seg = pr["rows"][:shy]
    peak_w = max(seg)
    if peak_w <= 0:
        return None
    peak_i = seg.index(peak_w)
    if peak_i < 10:
        return None
    return peak_w, peak_i, peak_w / float(peak_i)


# ---- F：平滑后在 [top, 肩线) 内找峰值（抗锯齿毛刺） ----
def algo_f(pr, k=None):
    shy = shoulder(pr)
    if shy is None or shy < 20:
        return None
    kk = k or max(3, int(pr["body"] * 0.010)) | 1
    sm = smooth(pr["rows"][:shy], kk)
    peak_w = max(sm)
    if peak_w <= 0:
        return None
    peak_i = sm.index(peak_w)
    if peak_i < 10:
        return None
    return peak_w, peak_i, peak_w / float(peak_i)


def report(fn, label):
    print("\n" + "─" * 96)
    print("【%s】" % label)
    print("%-11s %-10s %-9s %-9s %-11s %s" % ("组", "01(峰宽/峰距)", "ratio", "组内极差", "可测", "峰位距顶"))
    print("-" * 96)
    spreads = []
    for title, rel in CE.GROUPS:
        d = os.path.join(CE.BASE, rel)
        if not os.path.isdir(d):
            continue
        fs = sorted(p for p in glob.glob(os.path.join(d, "0*.png")) if ".bak" not in p)
        vals = {}
        for p in fs:
            num = os.path.basename(p)[:2]
            pr = profile(p)
            if pr is None:
                continue
            r = fn(pr)
            if r:
                vals[num] = r
        if not vals:
            print("%-11s %s" % (title, "全组不可测"))
            continue
        rs = [v[2] for v in vals.values()]
        spread = ((max(rs) - min(rs)) / float(max(rs)) * 100) if len(rs) >= 4 else None
        if spread is not None:
            spreads.append(spread)
        r01 = vals.get("01")
        print("%-11s %-10s %-9s %-9s %-11s %s"
              % (title,
                 ("%d/%d" % (r01[0], r01[1])) if r01 else "—",
                 ("%.3f" % r01[2]) if r01 else "—",
                 ("%.1f%%" % spread) if spread is not None else "—",
                 "%d/%d" % (len(vals), len(fs)),
                 r01[1] if r01 else "—"))
    print("-" * 96)
    print("组内极差中位 %s（越小越稳；门禁现有阈值 25%%）"
          % (("%.1f%%" % sorted(spreads)[len(spreads) // 2]) if spreads else "—"))


def main():
    report(algo_e, "E 峰宽/峰距（未平滑）")
    report(algo_f, "F 峰宽/峰距（平滑）")


if __name__ == "__main__":
    main()
