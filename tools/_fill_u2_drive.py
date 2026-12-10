#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_fill_u2_drive.py —— 给 U-2 分册的卡补「出处锚点」（使生成器自动提取 drive）。

## 为什么这样做（链路真相）
`tools/gen_solution_cards_rpy.py` 的 drive 是**自动提取**：
    flags.update(re.findall(r"\\b(?:H|R|U)\\d{2}\\b", text))
⇒ md 正文**没有 H/R/U 两码编号** ⇒ 该卡 drive=[] ⇒ `hs_visible` 恒 False ⇒ **玩家永远看不到**。
实测整个 U-2 分册 md 只含 3 个两码编号（H08／H27／U14），故 80 张卡 drive 全空。

## 做法
在每张卡的 md 块**【反证（要点）】末尾**追加一行锚点（格式与 AP 卡先例一致）：
    ⭐ 出处：本案线索 H08／H38（第 3 日可得）。
⛔ 只追加，不改既有行；⛔ 不写不可达编号（H/R 全 60/32 已确认可达）。

## 选锚点原则
按卡的主题，引用**本案（第 3 日 d3_amine.rpy）实际发放**的线索编号：
    H08 畝傍的白粉 ｜ H37 先被发现的身体 ｜ H38 不上锁的储藏室 ｜ H39 看漏的人
    H05 皆活体斩首 ｜ H33 被打昏后斩首 ｜ U61 北欧箱 ｜ U13 楼梯的时刻 ｜ U14 黑旅行包
    U15 看漏的人 ｜ U16 畝傍案的那一小时 ｜ U54 一天三次

用法：python tools/_fill_u2_drive.py [--check]
"""
import os
import re
import shutil
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
MD = ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-2.md"

# ── 卡 ID → 本案线索锚点（按主题选；全部取自 d3_amine.rpy 的发放点）──
ANCHORS = {
    # E 族：头部/躯体的搬运与分置
    "U2-E1":  ["U14", "H37"],
    "U2-E2":  ["U14"],
    "U2-E3":  ["H37", "H38"],
    "U2-E4":  ["H08", "H38"],
    "U2-E5":  ["H37"],
    "U2-E6":  ["U61"],
    "U2-E7":  ["H39", "U15"],
    "U2-E9":  ["H39"],
    "U2-E10": ["U54"],
    "U2-E11": ["H37"],
    "U2-E12": ["H37"],
    "U2-E13": ["H38"],
    "U2-E14": ["H38"],
    "U2-E15": ["H37", "U13"],
    "U2-E16": ["H38"],
    "U2-E17": ["H08", "U61"],
    "U2-E18": ["H37", "H08"],
    # F 族：比拟与化妆
    "U2-F1":  ["H05"],
    "U2-F3":  ["H08"],
    "U2-F4":  ["H05"],
    "U2-F5":  ["H08"],
    "U2-F6":  ["H33", "H08"],
    "U2-F7":  ["H08"],
    "U2-F8":  ["H08"],
    "U2-F9":  ["H08"],
    "U2-F10": ["H08"],
    "U2-F12": ["H08"],
    # G 族：储藏室与定时
    "U2-G1":  ["H38", "U54"],
    "U2-G2":  ["H38"],
    "U2-G3":  ["H38"],
    "U2-G4":  ["H37"],
    "U2-G5":  ["H37"],
    "U2-G6":  ["H38", "H05"],
    "U2-G7":  ["H37", "H38"],
    "U2-G8":  ["H38"],
    "U2-G9":  ["U54", "H38"],
    "U2-G11": ["H38"],
    "U2-G12": ["U13", "H39"],
    "U2-G13": ["U61"],
    "U2-G14": ["H38"],
    # M 族：动机
    "U2-M1":  ["U61"],
    "U2-M2":  ["U14"],
    "U2-M3":  ["U61"],
    "U2-M4":  ["H05", "H08"],
    "U2-M5":  ["H08"],
    "U2-M6":  ["H05", "H08"],
    "U2-M7":  ["H08"],
    "U2-M8":  ["H38"],
    "U2-M9":  ["H38", "U13"],
    "U2-M10": ["H38"],
    "U2-M11": ["H05"],
    "U2-M12": ["H08"],
    "U2-M13": ["H08"],
    "U2-M14": ["H39", "U13"],
    "U2-M15": ["H05"],
    "U2-M16": ["H38"],
    # S 族：人物
    "U2-S3":  ["U16"],
    "U2-S4":  ["U16", "H38"],
    "U2-S5":  ["U16"],
    "U2-S6":  ["H08", "H38"],
    "U2-S7":  ["U54"],
    "U2-S8":  ["U13", "H39"],
    "U2-S9":  ["H39"],
    "U2-S10": ["U16"],
    "U2-S11": ["U16"],
    "U2-S12": ["U16"],
    "U2-S13": ["H05"],
    "U2-S14": ["U16"],
    "U2-S15": ["H38"],
    # W 族：WHY（新洞察）
    "U2-W1":  ["H05"],
    "U2-W2":  ["H33"],
    "U2-W3":  ["H05", "H37"],
    "U2-W4":  ["H08"],
    "U2-W5":  ["H38", "U54"],
    "U2-W6":  ["H38"],
    "U2-W7":  ["U61"],
    "U2-W8":  ["H37"],
}

MARK = "⭐ 出处："


def main():
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    check = "--check" in sys.argv
    src = MD.read_text(encoding="utf-8")
    lines = src.split("\n")
    out = list(lines)
    done, miss = [], []

    for cid, flags in ANCHORS.items():
        # ⚠ 每轮都用**当前** out 重新定位（插入会改变行号）
        cur = out
        idx = None
        for i, ln in enumerate(cur):
            if re.match(r"^#+\s*" + re.escape(cid) + r"\s*·", ln):
                idx = i
                break
        if idx is None:
            miss.append(cid)
            continue
        # 块内找下一个卡标题／章标题
        end = len(cur)
        for j in range(idx + 1, len(cur)):
            if re.match(r"^#+\s*U2-", cur[j]) or re.match(r"^##\s", cur[j]):
                end = j
                break
        # 幂等：块内已有锚点则跳过
        if any(MARK in cur[k] for k in range(idx, end)):
            continue
        # 插入点：块内最后一个非空行之后
        ins = end
        while ins > idx and cur[ins - 1].strip() == "":
            ins -= 1
        anchor_line = f"   {MARK}{'／'.join(flags)}（本案线索，第 3 日可得）。"
        out.insert(ins, anchor_line)
        done.append(f"{cid} → {'/'.join(flags)}")

    print(f"补锚点 {len(done)} 张；未定位 {len(miss)}：{miss}")
    for d in done[:12]:
        print("   " + d)
    if check:
        return 0
    bak = MD.with_suffix(MD.suffix + ".bak_20261009_u2drive")
    shutil.copy2(MD, bak)
    tmp = MD.with_suffix(MD.suffix + ".tmp_u2")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(out))
    os.replace(tmp, MD)
    print(f"✅ 已写入（备份 {bak.name}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
