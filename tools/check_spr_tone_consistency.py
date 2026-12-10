#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_spr_tone_consistency.py —— 表情差分「同组亮度一致性」门禁（判据 35rm / 35rn）

为什么需要它（2026-10-24 主人裁定）：
  01_普通 是**原基准立绘直接复制**（真值），02~08 是 AI 生成的表情差分。
  实测全库 24 组里有 11 组 02~08 比 01 亮 10% 以上，最严重 1.33 倍
  ⇒ 游戏里换表情时人物整体忽明忽暗。这个漂移必须被门禁拦住。

判据（实测定型）：
  亮度量 = alpha>=250 区 CIELAB **L 通道中位数**
  报警 = 同组内 02~08 相对 01 的 **最大绝对偏离 > 阈值**（默认 3）

⚠️ 两种基准模式（必须按组配置，不可一刀切）：
  · 默认（向 01）      ：适用于 01 与其余表情**同底稿**的组
  · `--median-groups`  ：少数组的 01 与其余**景别/姿势不同**
    （实测 山部民生 人物包围盒高宽比跨 1.35~2.34、夕颜 IoU 0.84）
    ⇒ 这类组只能要求「组内一致」，不能要求向 01 靠。
    ⭐ 判别方法：把 alpha 掩膜裁到**人物包围盒**再归一化比 IoU，>0.90 即同底稿。
       ⛔ 不要按画布等比缩放后比 —— 画布宽窄不同会横向拉伸，产生 IoU 假性偏低
       （实测按画布比：山部 0.32、万里绘 0.64 全是假低；改按 bbox 比：0.82、0.98）

射程（35ro 三层筛）：只查 成果包主目录；跳过
  · ★全部立绘总览_* （硬链接汇总，源在成果包）
  · _重出_ / _旧版备份_ / _发色分析报告/_预览_* （不在役）

退出码：0 = 全部一致 ｜ 1 = 有超阈值组 ｜ 3 = 环境不满足（缺 cv2/numpy/PIL）
  ⚠️ 2026-10-25 起「环境不满足」统一用 **3**（判据 35st）：与该器的 2＝「没查到/仅提示」区分开；
     runner 见 `env_rc` 即判 **ENV（⛔ 不计 FAIL、⛔ 不拦退出码）**，不再每次回归都把环境缺库算成一个假红灯。
用法：
  python tools/check_spr_tone_consistency.py                 # 全库
  python tools/check_spr_tone_consistency.py --group 麦卡托鲇  # 只查某组（子串）
  python tools/check_spr_tone_consistency.py --bare           # 只打总数
"""
import argparse
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)
ART = os.path.join(WS, "美术", "透明底人物立绘")

THRESH_DEFAULT = 3.0
EMO_CODES = ("02", "03", "04", "05", "06", "07", "08")

# 🔴 2026-10-24 gate 化：MEDIAN_GROUPS 已清空。
#   原先把 山部民生/夕颜 归入「中位基准」，理由是「01 与其余景别不同」——**已实测推翻**：
#   ① 目视 8 张同高对比：8 张是同一角色的不同**姿势**（山部搓帽/抱臂/扶帽），不是景别；
#   ② 按 _SPR_FIG 等比缩放后，全部 8 张人物显示高**精确等于 800px** ⇒ 游戏端已消除占位差异，
#      剩下「人物宽/高 0.43~0.74」是姿势差异，本就该不同；
#   ③ 这两组 02~08 组内亮度高度一致（山部全部 p50=48、夕颜 35~36），只是整体比 01 高
#      ⇒ 是**纯亮度漂移**，正是本门禁该抓的。
#   ⇒ 两组已按 01 对齐（tools/fix_spr_tone_to_01_yamabe_yugao_20261024.py），
#     游戏侧已同步（tools/sync_spr_tone_yamabe_yugao_20261024.py），全库 20 组全部 0 超阈值。
#   ⚠️ 若将来又出现「01 与其余确实不是同底稿」的组，⛔ 不要直接加进这个集合了事——
#     先用人物包围盒归一化比 IoU（>0.90 即同底稿，判据 35rq）确认，再决定。
MEDIAN_GROUPS = ()

try:
    import cv2
    import numpy as np
    from PIL import Image
except Exception as e:      # pragma: no cover
    print("环境不满足：缺少 cv2/numpy/Pillow（%s）" % e)
    print("  本机请用装了 requirements.txt 的解释器：见 tools/check_deps.py")
    sys.exit(3)          # 判据 35st：环境不满足 ⇒ 3（runner 判 ENV，⛔ 不计 FAIL）


def lab_l50(path):
    a = np.array(Image.open(path).convert("RGBA"))
    m = a[:, :, 3] >= 250
    if m.sum() < 10000:
        return None
    lab = cv2.cvtColor(a[:, :, :3][:, :, ::-1], cv2.COLOR_BGR2LAB)
    return float(np.median(lab[:, :, 0][m]))


def find_groups():
    out = []
    for dirpath, dirnames, files in os.walk(ART):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        pngs = [f for f in files if f.endswith(".png") and ".bak" not in f]
        if not any(f.startswith("01_") for f in pngs):
            continue
        others = sorted(f for f in pngs if f[:2] in EMO_CODES)
        if len(others) >= 5:
            out.append((dirpath, sorted(f for f in pngs if f.startswith("01_"))[0], others))
    return sorted(out)


def skip_reason(dirpath):
    rel = os.path.relpath(dirpath, ART).replace("\\", "/")
    for seg in rel.split("/"):
        if seg.startswith("★"):
            return "S1 重复链接（硬链接汇总）"
        if seg.startswith("_重出_") or seg.startswith("_旧版备份_") \
                or seg.startswith("_发色分析报告"):
            return "S2 旧版/备份（不在役）"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default=None, help="只查目录名含该子串的组")
    ap.add_argument("--bare", action="store_true", help="只打总数不逐组列")
    ap.add_argument("--thresh", type=float, default=THRESH_DEFAULT)
    a = ap.parse_args()

    groups = find_groups()
    checked = skipped = 0
    bad = []
    for dirpath, f01, others in groups:
        rel = os.path.relpath(dirpath, ART)
        if a.group and a.group not in rel:
            continue
        why = skip_reason(dirpath)
        if why:
            skipped += 1
            if not a.bare:
                print("  ⏭  %-52s 跳过（%s）" % (rel, why))
            continue
        v1 = lab_l50(os.path.join(dirpath, f01))
        if v1 is None:
            continue
        vals = []
        for f in others:
            v = lab_l50(os.path.join(dirpath, f))
            if v is not None:
                vals.append((f, v))
        if not vals:
            continue
        checked += 1
        devs = [(f, abs(v - v1)) for f, v in vals]
        worst_f, worst = max(devs, key=lambda t: t[1])
        is_median = any(t in rel for t in MEDIAN_GROUPS)
        eff = a.thresh
        if is_median:
            # 组内一致性：相对组内中位
            med = float(np.median([v for _, v in vals]))
            worst_f, worst = max(((f, abs(v - med)) for f, v in vals), key=lambda t: t[1])
        ok = worst <= eff
        if not ok:
            bad.append((rel, v1, worst_f, worst, is_median))
        if not a.bare:
            tag = "中位基准" if is_median else "01 基准"
            mark = "✅" if ok else "❌"
            print("  %s %-52s 01=%-6.1f 最大偏离 %5.1f（%s）"
                  % (mark, rel, v1, worst, tag))

    print("-" * 78)
    print("检查 %d 组 ｜ 跳过 %d 组 ｜ 超阈值 %d 组（阈值 %.0f）"
          % (checked, skipped, len(bad), a.thresh))
    if bad:
        print("\n超阈值明细：")
        for rel, v1, wf, w, med in bad:
            print("   %-52s %-20s 偏离 %.1f%s"
                  % (rel, wf, w, "（中位基准）" if med else ""))
        print("\n修法：python tools/fix_spr_tone_align_all_20261024.py --apply")
        print("      （CIELAB L 通道 CDF 匹配，a/b 与 alpha 一位不动）")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
