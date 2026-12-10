# -*- coding: utf-8 -*-
"""headbox() 截断判据改造：4 个候选算法，用「目视真值」＋「组内稳定性」双指标打分。

真值来源：tools/_headcheck_20261025/ 的标注图目视读数（±10~20px）。
自身不写任何工程文件，只读美术源。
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

# 目视真值（发顶/帽顶 → 下巴），单位 px；None = 未测
TRUTH = {
    "辻村警部": 285,
    "山部民生": 275,
    "夕顔": 480,
    "麦卡托鲇": None,
    "今镜伊都": 400,
    "河原町祗圆": 350,
    "今镜菅彦": 275,
}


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
    return {"top": top, "w": w, "h": h, "rows": rows, "body": h - top}


def smooth(rows, k):
    if k <= 1:
        return list(rows)
    out = []
    n = len(rows)
    half = k // 2
    for i in range(n):
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        seg = rows[lo:hi]
        out.append(sum(seg) / len(seg))
    return out


# ---------- 候选 A：现状（固定 40 行 × 2.0） ----------
def algo_a(pr):
    rows = pr["rows"]
    base = [x for x in rows[:40] if x > 0]
    ref = sum(base) / len(base) if base else 0
    for i in range(40, len(rows)):
        if rows[i] > ref * 2.0:
            return i, "2.0x/40行"
    return None, "无触发"


# ---------- 候选 B：比例窗（窗口按身高比例，阈值不变） ----------
def algo_b(pr):
    rows, body = pr["rows"], pr["body"]
    k = max(6, int(body * 0.03))
    base = [x for x in rows[:k] if x > 0]
    ref = sum(base) / len(base) if base else 0
    for i in range(k, len(rows)):
        if rows[i] > ref * 2.0:
            return i, "2.0x/%d行(3%%身高)" % k
    return None, "无触发"


# ---------- 候选 C：首峰→首个局部极小（颈部） ----------
def algo_c(pr):
    rows, body = pr["rows"], pr["body"]
    sm = smooth(rows, max(3, int(body * 0.012)) | 1)
    n = len(sm)
    limit = min(n, int(body * 0.45))
    wmax = max(sm[:limit]) if limit > 0 else 0
    if wmax <= 0:
        return None, "全空"
    # 首个达到 0.85*wmax 的峰位
    peak = None
    for i in range(limit):
        if sm[i] >= 0.85 * wmax:
            peak = i
            break
    if peak is None:
        return None, "无峰"
    # 峰后找局部极小：宽度 <= 0.92*该峰宽，且为 ±k 窗内最小
    k = max(3, int(body * 0.015))
    for i in range(peak + k, limit):
        if sm[i] > 0.92 * wmax:
            continue
        lo = max(0, i - k)
        hi = min(n, i + k + 1)
        if sm[i] == min(sm[lo:hi]):
            return i, "首峰%d→颈%d" % (peak, i)
    return None, "无局部极小"


# ---------- 候选 D：肩线上界 + 其下宽度极小 ----------
def algo_d(pr):
    rows, body = pr["rows"], pr["body"]
    sm = smooth(rows, max(3, int(body * 0.012)) | 1)
    n = len(sm)
    wmax = max(sm)
    if wmax <= 0:
        return None, "全空"
    shy = None
    for i in range(n):
        if sm[i] >= 0.62 * wmax:
            shy = i
            break
    if shy is None:
        return None, "无肩线"
    band = min(n, int(body * 0.45))
    cand = [i for i in range(max(2, shy - int(body * 0.30)), min(shy, band))
            if sm[i] <= 0.60 * wmax]
    if not cand:
        return None, "肩线上无窄段"
    return max(cand), "肩%d→取最下窄段" % shy


ALGOS = [("A 现状", algo_a), ("B 比例窗", algo_b), ("C 首峰→颈", algo_c), ("D 肩线", algo_d)]


def measure_group(algo, d):
    fs = sorted(p for p in glob.glob(os.path.join(d, "0*.png")) if ".bak" not in p)
    out = {}
    for p in fs:
        num = os.path.basename(p)[:2]
        pr = profile(p)
        if pr is None:
            continue
        hh, why = algo(pr)
        out[num] = (hh, why)
    return out


def main():
    print("=" * 100)
    print("候选算法对照（真值＝目视读数 ±10~20px；组内极差＝同角色 8 张表情的头高离散）")
    print("=" * 100)
    for name, fn in ALGOS:
        print("\n" + "─" * 100)
        print("【%s】" % name)
        print("%-11s %-8s %-8s %-9s %-9s %-8s %s"
              % ("组", "01头高", "真值", "误差", "组内极差", "可测", "备注"))
        print("-" * 100)
        n_ok = 0
        n_grp = 0
        errs = []
        spreads = []
        for title, rel in CE.GROUPS:
            d = os.path.join(CE.BASE, rel)
            if not os.path.isdir(d):
                continue
            n_grp += 1
            res = measure_group(fn, d)
            v01 = res.get("01", (None, ""))[0]
            vals = [v for v, _ in res.values() if v]
            truth = TRUTH.get(title)
            spread = ((max(vals) - min(vals)) / float(max(vals)) * 100) if len(vals) >= 4 else None
            if v01:
                n_ok += 1
            if v01 and truth:
                errs.append(abs(v01 - truth) / float(truth) * 100)
            if spread is not None:
                spreads.append(spread)
            print("%-11s %-8s %-8s %-9s %-9s %-8s %s"
                  % (title, str(v01), str(truth) if truth else "—",
                     ("%.0f%%" % (abs(v01 - truth) / float(truth) * 100)) if (v01 and truth) else "—",
                     ("%.0f%%" % spread) if spread is not None else "—",
                     "%d/%d" % (len(vals), len(res)),
                     res.get("01", (None, ""))[1][:26]))
        print("-" * 100)
        print("可测组 %d/%d ｜ 平均相对误差 %s ｜ 组内极差中位 %s"
              % (n_ok, n_grp,
                 ("%.1f%%" % (sum(errs) / len(errs))) if errs else "—",
                 ("%.1f%%" % sorted(spreads)[len(spreads) // 2]) if spreads else "—"))


if __name__ == "__main__":
    main()
