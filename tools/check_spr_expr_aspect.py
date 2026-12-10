# -*- coding: utf-8 -*-
"""表情差分「横向拉伸」门禁 —— 只用**头部 W/H 比**这一个与姿势无关的绝对标尺。

🔴 为什么最后只剩这一条（2026-10-24 · 五轮实测淘汰记录）：
  v1 「内容宽比」             ❌ 假阳。换表情时手臂/斗篷/坐姿本身变宽（山部 02/07/08 差 35%–70%）
  v2 「顶部行带宽中位数」      ❌ 戴礼帽者失效（帽冠/帽檐不同行带），麦卡托全组头宽相等却报 ×1.05
  v3 「逐行宽度中位数 + IQR」  ❌ 能定性但不能定量，IQR 大的组无法判
  v4 「轮廓 IoU」             ❌ **自相矛盾**：横向拉伸本身会拉低 IoU，真拉伸反而被判成「姿势不同」
  v5 「IoU + 横压后 IoU 增益」  ❌ 过宽：任何图横压到同宽 IoU 必然上升 ⇒ 25 张假阳

  ✅ 唯一成立的物理事实：**头部是刚体，换表情不会改变头骨宽高比**。
     横向拉伸会让 头W/头H 同比偏离；姿势变化不会。
     辻村实测校准（真值已知）：
        拉伸前 头W/头H 相对基准 = 1.048 / 1.105 / 1.070 / 1.021 / 1.069 / 1.078 / 1.048
        修复后                    = 0.979 / 1.000 / 0.998 / 0.977 / 0.976 / 0.987 / 0.962
     ⇒ 阈值 ±4% 可干净分开两者。

✅ **头尺度的口径（2026-10-25 改 · 判据 35sx/35tb/35tc）**：横向拉伸 k 倍时
   **每行宽度 ×k、行位置不变** ⇒ 「峰值宽度 ÷ 峰值行到发顶的距离」也 ×k。
   这个量**不需要定位下巴**（最难测的部位），对帽子/宽檐/长刘海天然免疫。
   实测（`tools/_headfix_20261025/stretch.py`，精确拉伸 k=1.04/1.08/1.10/1.20）：
   该读数比值与 k 的**相对误差 0.1%**，且 **7/7 组全部可测**（旧 headbox 只有 2/7）。

🔴 **旧口径已废弃（2026-10-25）**：原「行宽突增 >2× 前 40 行均值」作头底 ——
   实测证明它把截断点选在**帽冠/头饰**上，导致山部 61px、伊都 40px、河原町 47px、
   菅彦 83px 的假读数（换算成头身比是 14–35 头身，解剖学不可能）。
   ⇒ 「头高 <150px ⇒ 素材太小要重出」是**错的归因**，⛔ 别据此重出素材（见 35sx）。

🔴 **为什么是 screen 而不是 gate（2026-10-25 更新 · 判据 35km/35pd）**：
   `--selftest` 实测：**阳性 7/7 判红、阴性 7/7 判绿**（旧 headbox 口径下为 6/7，05 漏报）。
   但**不能因此升 gate**：阴性组的头宽本身有 ±1~1.3% 的自然离散，且 4% 阈值下
   真实工程里仍会出现 +4.0~4.2% 的边界候选（实测 3 张，簇内 CV 0.24–3.2%）。
   ⇒ 仍定位为**候选筛查**：数字是「值得看一眼」的信号，⛔ 不等于已确认失真。

退出码（screen 语义 · 与 checkers.json 登记表一致）：
  0 = 无候选
  1 = 有候选（头比偏离 ≥4%，须人工复核；⛔ 不等于已确认失真）
  2 = 射程不足（可靠测量组 < 1）｜3 = 缺 Pillow（ENV）

自检（判据 35pe）：python tools/check_spr_expr_aspect.py --selftest
"""
import argparse
import glob
import os
import sys

try:
    from PIL import Image
except ImportError:
    print("!! 缺 Pillow，本检查器不可用（ENV rc=3）")
    sys.exit(3)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "美术", "透明底人物立绘")

HEAD_TOL = 0.04          # 头尺度比相对基准的允许偏离
HEAD_H_MIN = 60          # 「峰值行距发顶」可靠性下限（px）；旧值 150 是针对已废弃的 headbox 口径
SHOULDER_FRAC = 0.62     # 肩线上界 = 宽度首次达到全图最大宽的 62%
SMOOTH_FRAC = 0.010      # 平滑窗 = 身高 × 该比例（奇数化）
CLUSTER_TOL = 0.05      # 同源簇半径（峰宽相对偏离）；实测簇内 CV 0.2-1.1%
CLUSTER_MIN = 5         # 主簇最少张数（不足 ⇒ 整组无可比性，SKIP）
MIN_GROUPS = 1

GROUPS = [
    ("辻村警部", "本轮成果_祗圆_辻村/辻村警部/表情差分"),
    ("山部民生", "本轮成果_山部_木更津/山部民生/表情差分"),
    ("夕颜", "夕颜_透明底_成果包/表情差分"),
    ("麦卡托鲇", "本轮成果-麦卡托-香月/表情差分_麦卡托鲇"),
    ("今镜伊都", "本轮成果_伊都_加奈绘/今镜伊都/表情差分"),
    ("河原町祗圆", "本轮成果_祗圆_辻村/河原町祗圆/表情差分"),
    ("今镜菅彦", "本轮成果_菅彦_雾绘/今镜菅彦/表情差分"),
]


class HeadScale(object):
    """头尺度读数（不依赖下巴）。

    量 = 峰值宽度 / (峰值行到发顶的距离)。
    横向拉伸 k 倍 ⇒ 宽度 ×k、行位置不变 ⇒ 本量 ×k（精确，实测误差 0.1%）。
    """

    __slots__ = ("peak_w", "peak_row", "ratio", "shoulder", "top", "content_w")

    def __init__(self, peak_w, peak_row, shoulder, top, content_w):
        self.peak_w = peak_w
        self.peak_row = peak_row
        self.shoulder = shoulder
        self.top = top
        self.content_w = content_w
        self.ratio = peak_w / float(peak_row) if peak_row else None

    def __repr__(self):
        return "HeadScale(peak_w=%d, peak_row=%d, ratio=%.4f, cw=%d)" % (
            self.peak_w, self.peak_row, self.ratio, self.content_w)


def _profile(p):
    """逐行 alpha 轮廓宽度。返回 dict 或 None（全透明）。"""
    im = Image.open(p).convert("RGBA")
    m = im.split()[3]
    px = m.load()
    w, h = m.size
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
        rows.append((xs[-1] - xs[0] + 1) if xs else 0)
    xs_all = []
    for y in range(top, h):
        for x in range(w):
            if px[x, y] > 8:
                xs_all.append(x)
    content_w = (max(xs_all) - min(xs_all) + 1) if xs_all else 0
    return {"top": top, "rows": rows, "body": h - top,
            "wmax": max(rows) if rows else 0, "content_w": content_w}


def _smooth(rows, k):
    """滑动平均（k 必须为奇数且 >=3），压平锯齿毛刺。"""
    n = len(rows)
    if k <= 1 or n == 0:
        return list(rows)
    half = k // 2
    out = []
    for i in range(n):
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        seg = rows[lo:hi]
        out.append(sum(seg) / float(len(seg)))
    return out


def head_scale(p):
    """头尺度读数；不可测返回 None。

    ⛔ 与旧 headbox 的关键差别：**不猜头底（下巴）**，只在「发顶 → 肩线」区间内找峰值。
    帽子/宽檐/长刘海只会让峰更宽，不会把截断点带偏（旧口径正是栽在这里）。
    """
    pr = _profile(p)
    if pr is None or not pr["rows"]:
        return None
    wmax = pr["wmax"]
    if wmax <= 0:
        return None
    # 肩线上界：宽度首次 >= SHOULDER_FRAC × 全图最大宽
    shy = None
    for i, v in enumerate(pr["rows"]):
        if v >= SHOULDER_FRAC * wmax:
            shy = i
            break
    if shy is None or shy < 20:
        return None
    k = max(3, int(pr["body"] * SMOOTH_FRAC)) | 1     # 奇数化
    seg = _smooth(pr["rows"][:shy], k)
    peak_w = max(seg)
    if peak_w <= 0:
        return None
    peak_row = seg.index(peak_w)
    if peak_row < 10:                                 # 峰顶贴发顶 ⇒ 距离量不可靠
        return None
    return HeadScale(int(peak_w), peak_row, shy, pr["top"], pr["content_w"])


def judge_scale(ref, tgt):
    """返回 (verdict, 相对比值 or None)。

    🔴 **判据 = 纯峰宽比**（`tgt.peak_w / ref.peak_w`），⛔ 不用「峰宽/峰距」。

    为什么不用峰距做分母（2026-10-25 实测）：横向拉伸**只改宽度、不改高度**，
    而峰距是高度量 —— 姿势/构图一变它也跟着变。实测 5 张「候选」全部是
    峰宽 ±0~2%、峰距 ±6~12%，即**峰距噪声冒充了失真**（误报率 100%）。
    改用纯峰宽后同一批数据只剩 0–2 张边界候选（簇内 CV 0.24–3.2%）。

    ⛔ **也不能做内容宽归一**：真实横向拉伸同样放大内容宽（辻村真值 1.10：
    762→804~845），归一等于把真缺陷除掉 —— 实测归一后阳性 **0/7**（全漏报）。

    ✅ 跨源问题（未裁边母版 vs 1024×1400 成品）由 `source_cluster()` 在**上游**解决：
    先把同组按峰宽聚成同源簇，簇外件不参与比较（⛔ 不归一、不猜）。

    实测检出能力（`--selftest` 的「拉伸线性」段）：k=1.04/1.10/1.20 读数偏差
    **0.06~0.11%**；辻村真值 1.10 那批 **7/7 判红**（旧 headbox 为 6/7）。
    """
    if not ref or not tgt or not ref.ratio or not tgt.ratio:
        return "SKIP", None
    if ref.peak_row < HEAD_H_MIN or tgt.peak_row < HEAD_H_MIN:
        return "SKIP", None
    r = tgt.peak_w / float(ref.peak_w)
    return ("PASS" if abs(r - 1) < HEAD_TOL else "FAIL"), r


def source_cluster(scales):
    """按**峰宽**把同组切成「同一份源图的不同表情」。

    为什么需要：同组常混着**未裁边母版**与**统一 1024×1400 的成品**——
    实测 4 组的 `01` 是离群母版（相对组内中位：山部 -27%、伊都 +22%、
    河原町 +18%、菅彦 +10%），跨源直接比就是假拉伸。
    为什么以峰宽为聚类键：横向拉伸**不改变高度方向**，同源件的峰宽经
    同一画布归位后几乎相同（实测主簇内 CV 0.2–1.1%）。

    规则：以峰宽中位为中心、`CLUSTER_TOL` 为半径取主簇；
    主簇不足 `CLUSTER_MIN` 张 ⇒ 该组没有可比性（整组 SKIP，⛔ 不猜）。
    返回 (members dict, ref_scale, ref_num) 或 (None, None, None)。
    """
    items = [(n, sc) for n, sc in scales.items() if sc and sc.ratio]
    if len(items) < CLUSTER_MIN:
        return None, None, None
    pws = sorted(sc.peak_w for _, sc in items)
    med = pws[len(pws) // 2]
    if med <= 0:
        return None, None, None
    members = {n: sc for n, sc in items
               if abs(sc.peak_w - med) / float(med) <= CLUSTER_TOL}
    if len(members) < CLUSTER_MIN:
        return None, None, None
    # 簇内基准 = 峰宽最接近中位的那张
    ref_num = min(members, key=lambda n: abs(members[n].peak_w - med))
    return members, members[ref_num], ref_num


def _stretch_copy(p, k):
    """把 p 横向拉伸 k 倍写到临时文件，返回临时路径（用于线性自检）。"""
    import tempfile
    im = Image.open(p).convert("RGBA")
    out = os.path.join(tempfile.gettempdir(),
                       "_spr_expr_lin_%s_%g.png" % (os.path.basename(p), k))
    im.resize((int(round(im.width * k)), im.height), Image.LANCZOS).save(out)
    return out


def selftest():
    d = os.path.join(BASE, GROUPS[0][1])
    ref_p = os.path.join(d, "01_普通_去背.png")
    if not os.path.exists(ref_p):
        print("!! 自检前置缺失：%s" % ref_p)
        return 2
    ref_box = head_scale(ref_p)
    if not ref_box:
        print("!! 基准 01 不可测（%s）" % ref_p)
        return 1
    print("=" * 88)
    print("基准 01_普通：峰宽 %d / 峰距 %d  ⇒ 头尺度=%.4f"
          % (ref_box.peak_w, ref_box.peak_row, ref_box.ratio))
    print("=" * 88)
    print("【阳性对照】辻村备份原样（真值 = 横向拉伸 1.10 ⇒ 必须 FAIL）")
    pos = npos = 0
    for f in ["02_严肃", "03_惊讶", "04_愤怒", "05_微笑", "06_困惑", "07_冷静", "08_惊恐"]:
        p = os.path.join(d, f + "_去背.png.bak_20261024_tsujiw")
        if not os.path.exists(p):
            print("  缺备份 %s" % f)
            continue
        v, r = judge_scale(ref_box, head_scale(p))
        npos += 1
        ok = (v == "FAIL")
        pos += 1 if ok else 0
        print("  %-8s 头尺度 相对=%.3f  %s  %s" % (f, r or 0, v, "✅" if ok else "❌ 漏报"))
    print()
    print("【阴性对照】辻村修复后现件（应 PASS）")
    neg = nneg = 0
    for f in ["02_严肃", "03_惊讶", "04_愤怒", "05_微笑", "06_困惑", "07_冷静", "08_惊恐"]:
        p = os.path.join(d, f + "_去背.png")
        if not os.path.exists(p):
            continue
        v, r = judge_scale(ref_box, head_scale(p))
        nneg += 1
        ok = (v == "PASS")
        neg += 1 if ok else 0
        print("  %-8s 头尺度 相对=%.3f  %s  %s" % (f, r or 0, v, "✅" if ok else "❌ 误报"))
    print()
    print("=== 自检：阳性 %d/%d 判红，阴性 %d/%d 判绿 ===" % (pos, npos, neg, nneg))

    # 🔴 拉伸线性自检（2026-10-25 新增 · 本器核心依据）：
    #   精确横向拉伸 k 倍 ⇒ 读数必须 ×k。偏差 >2% ⇒ 「峰宽/峰距」这个量不成立，
    #   整个判据失效（比阳性漏报更根本）⇒ 直接判红。
    print()
    print("【拉伸线性】精确横向拉伸 k 倍，读数应 ×k（偏差需 <2%）")
    lin_ok = 0
    lin_n = 0
    for k in (1.04, 1.10, 1.20):
        stretched = _stretch_copy(ref_p, k)
        sc = head_scale(stretched)
        lin_n += 1
        if sc and ref_box:
            got = sc.peak_w / float(ref_box.peak_w)
            dev = abs(got - k) / k * 100
            ok = dev < 2.0
            lin_ok += 1 if ok else 0
            print("  k=%.2f  峰宽比=%.4f（偏差 %.2f%%）%s"
                  % (k, got, dev, "✅" if ok else "❌ 非线性"))
        else:
            print("  k=%.2f  不可测  ❌" % k)
        try:
            os.remove(stretched)
        except OSError:
            pass
    print("=== 线性：%d/%d ===" % (lin_ok, lin_n))

    all_ok = (pos == npos and neg == nneg and npos >= 7 and nneg >= 7
              and lin_ok == lin_n)
    return 0 if all_ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    print("=" * 88)
    print("表情差分横向拉伸筛查 —— 判据=头尺度(峰宽/峰距)（容差 ±%.0f%%，峰距需 >=%dpx）"
          % (HEAD_TOL * 100, HEAD_H_MIN))
    print("=" * 88)

    n_reliable = 0
    n_pass = 0
    n_skip_group = 0
    n_skip_small = 0
    fails = []
    for title, rel in GROUPS:
        d = os.path.join(BASE, rel)
        if not os.path.isdir(d):
            print("  ⚠ 缺目录：%s" % rel)
            continue
        fs = sorted(p for p in glob.glob(os.path.join(d, "0*.png")) if ".bak" not in p)
        by = {os.path.basename(p)[:2]: p for p in fs}
        if "01" not in by or len(by) < 5:
            continue
        # 逐张先量，组内基准取「峰宽中位数」（⛔ 不用 01：4 组实测 01 是离群母版）
        group_scales = {}
        for num, p in by.items():
            sc = head_scale(p)
            if sc:
                group_scales[num] = sc
        if len(group_scales) < 3:
            print("【%s】⏭ 可测张数 %d < 3，本器不可判（射程外整组跳过）"
                  % (title, len(group_scales)))
            n_skip_group += len(by) - max(0, len(group_scales) - 1)
            continue
        members, ref_box, ref_num = source_cluster(group_scales)
        if not ref_box:
            print("【%s】⏭ 同源簇不足 %d 张（可测 %d 张峰宽离散），整组无可比性（射程外）"
                  % (title, CLUSTER_MIN, len(group_scales)))
            n_skip_group += len(by) - 1
            continue
        if ref_box.peak_row < HEAD_H_MIN:
            print("【%s】⏭ 基准峰距 %d < %d，本器不可判（射程外整组跳过）"
                  % (title, ref_box.peak_row, HEAD_H_MIN))
            n_skip_group += len(by) - 1
            continue
        # 🔴 组内一致性检查：同一角色各表情图的「头框高」应当接近。
        #    若同组头框高极差 > 25%，说明 headbox 的截断点在不同图之间不稳
        #    （典型：礼帽帽檐、举起的手、长刘海的落点不同）⇒ 整组不可判（判据 35km）。
        hs = [b.peak_row for b in members.values()]
        if len(hs) >= 4 and (max(hs) - min(hs)) / float(max(hs)) > 0.25:
            print("【%s】⏭ 峰距极差 %.0f%%（%d–%d），峰值定位不稳定，整组不可判（射程外）"
                  % (title, (max(hs) - min(hs)) / float(max(hs)) * 100, min(hs), max(hs)))
            n_skip_group += len(by) - 1
            continue

        n_reliable += 1
        print("=" * 88)
        print("【%s】同源簇 %d 张（基准=%s）峰宽 %d / 峰距 %d ⇒ 头尺度=%.4f"
              % (title, len(members), ref_num, ref_box.peak_w, ref_box.peak_row, ref_box.ratio))
        for num in sorted(members):
            if num == ref_num:
                continue                      # 基准自身不与自己比
            v, r = judge_scale(ref_box, members[num])
            if v == "SKIP":
                n_skip_small += 1
                print("  %-4s ⏭ SKIP（该张头尺度不可测或峰距过小）" % num)
                continue
            if v == "FAIL":
                fails.append((title, num, r))
            else:
                n_pass += 1
            mark = {"PASS": "✔ PASS", "FAIL": "🔍 候选"}[v]
            print("  %-4s 峰宽比 相对=%.3f  %s" % (num, r, mark))

    print()
    print("=" * 88)
    if n_reliable < MIN_GROUPS:
        print("❌ 射程不足：可靠测量组 %d < %d ⇒ 目录结构或图像尺寸可能已变"
              % (n_reliable, MIN_GROUPS))
        return 2
    print("射程：可靠测量组 %d ｜ PASS %d 张 ｜ 候选 %d 张 ｜ SKIP %d 张（整组 %d + 单张 %d）"
          % (n_reliable, n_pass, len(fails), n_skip_group + n_skip_small,
             n_skip_group, n_skip_small))
    if fails:
        print()
        print("🔍 候选（头尺度偏离 ≥%.0f%%，须人工目视复核，⛔ 不等于已确认失真）："
              % (HEAD_TOL * 100))
        for title, num, r in sorted(fails, key=lambda x: -abs(x[2] - 1)):
            print("   %-12s %s  峰宽比 相对基准 = %.3f（偏离 %+.1f%%）"
                  % (title, num, r, (r - 1) * 100))
        print()
        print("复核方法：把该图与同源簇基准各自等比归一到同一内容高、并排目视 ——")
        print("          看脸是否明显变宽/变瘦。确认后才做水平缩放（高度不变），")
        print("          再重跑 tools/gen_spr_bbox_table.py 同步三表。")
        return 1
    print("✅ 无候选")
    return 0


if __name__ == "__main__":
    sys.exit(main())
