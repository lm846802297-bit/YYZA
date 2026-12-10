#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_fix_ap_backrefs.py —— A 系列卡格式收口（check_hypothesis_cards 零违规）。

两件事（幂等，可重复跑）：
  1. 反证段每条要点补**出处锚点**（总集 §16.x／§15.x／§17.3）——缺回指才补，
     已有回指（L 行号/Flag/系列互引）的行不动。
  2. F1–F12／G1–G3 的【实装】行：载体=无 → 手帐假设卡；门控=无 → 持驱动线索
     （这 15 张已有 summary/rebuttals/drive，载体早已是手帐卡）。
玩家面安全：§ 锚点由 `hs_player_text` 在显示层洗掉（含 L 行号/Flag 代号）——
与既有卡同规，⛔ 不新增玩家可见术语。

素材出处：总集 §16.1(A)/§16.2(B)/§16.3(C)/§16.4(D)/§16.5(E)/§16.6(F)/§16.7(G)、
          §15.1–15.4(X)、§17.3(证伪条件反读行)。
⛔ 项目纪律：中文 md 先 .bak → 临时文件 → os.replace。
用法：python tools/_fix_ap_backrefs.py [--check]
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
MD = ROOT / "脚本/真相圣经/有翼之暗_伪解答库_A系列.md"
sys.path.insert(0, str(ROOT / "tools"))
from check_hypothesis_cards import (BACKREF, BACKREF_U1M,  # noqa: E402
                                    EXEMPT_FACT, EXEMPT_PAT)

CIRCLED = re.compile(r"^[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]")

# 卡族 → 总集 §16 章节（X 系走 §15 留白章节）
SEC = {}
for t in ["A%d" % i for i in range(1, 11)]:
    SEC[t] = "§16.1"
for t in ["B%d" % i for i in range(1, 6)]:
    SEC[t] = "§16.2"
SEC["C1"] = SEC["C2"] = "§16.3"
SEC["D1"] = "§16.4"
for t in ("E1", "E2", "E3"):
    SEC[t] = "§16.5"
for t in ["F%d" % i for i in range(1, 14)]:
    SEC[t] = "§16.6"
for t in ("G1", "G2", "G3"):
    SEC[t] = "§16.7"
SEC.update({"X1": "§15.1", "X2": "§15.1", "X3": "§15.2",
            "X4": "§15.2", "X5": "§15.3", "X6": "§15.4"})


def needs_anchor(s):
    if EXEMPT_PAT.search(s) or EXEMPT_FACT.search(s):
        return False
    return not (BACKREF.search(s) or BACKREF_U1M.search(s))


def main():
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    check = "--check" in sys.argv
    src = MD.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^(?=#### )", src)
    out = [parts[0]]
    added_anchors = 0
    fixed_impl = 0

    for blk in parts[1:]:
        first = blk.split("\n", 1)[0]
        tok = first[5:].split(" · ", 1)[0].strip()
        lines = blk.split("\n")
        in_rebut = False
        new_lines = []
        for ln in lines:
            s = ln.strip()
            if s.startswith("【反证（要点）】"):
                in_rebut = True
                new_lines.append(ln)
                continue
            if in_rebut and s.startswith("【"):
                in_rebut = False
            # ① 反证要点补锚
            if in_rebut and CIRCLED.match(s) and needs_anchor(s):
                sec = SEC.get(tok, "§16")
                # 证伪条件行的权威出处是总集 §17.3
                if "证伪条件反读" in s:
                    sec = "§17.3"
                anchor = f"（{sec}）"
                if not s.endswith(anchor):
                    ln = ln.rstrip() + anchor
                    added_anchors += 1
            # ② 【实装】载体/门控收口（仅 F1–F12／G1–G3）
            if s.startswith("【实装】") and tok in SEC and "载体=无" in s:
                ln = ln.replace("载体=无", "载体=手帐假设卡", 1)
                ln = re.sub(r"门控=无( ｜ 驱动=(?!无))", r"门控=持驱动线索\1", ln)
                fixed_impl += 1
            new_lines.append(ln)
        out.append("\n".join(new_lines))

    dst = "".join(out)
    if dst == src:
        print("✔ 无需改动（已收口）")
        return 0
    print(f"补锚 {added_anchors} 行 ｜ 实装行收口 {fixed_impl} 张")
    if check:
        return 0
    bak = MD.with_suffix(MD.suffix + ".bak_20261009_fix")
    shutil.copy2(MD, bak)
    tmp = MD.with_suffix(MD.suffix + ".tmp_fix")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(dst)
    os.replace(tmp, MD)
    print(f"✅ 已写入（备份 {bak.name}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
