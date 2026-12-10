#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_ending_layer_semantics.py —— 结局**层号语义**一致性

🔴 **为什么需要**（2026-10-10 自我审计抓到）：
   `record_ending(N)` 的参数**不是任意 id，而是「层号」**——
   权威判据在 `systems/week.rpy:43 week_for_layer()`：
       layer >= 5  ⇒ 三周目
       layer >= 4  ⇒ 二周目
       其余        ⇒ 一周目
   ⚠️ 我最初给 D4/D5 的分支结局用了 `record_ending(0)`：
      · 语义上：D1 结案文书（d1b_ch3:917）**已让玩家到达 L1**
        ⇒ D4 的结局**不可能是 L0**（用 0 会让「周目＝认知深度」失真）
      · 副作用：(0)/(1)/(2)/(3) 在 `week_for_layer` 里**效果完全相同**（都一周目）
   ⇒ 本器核：**结局层号是否与该时点的认知深度相符**。

判据：
  ①`record_ending(N)` / `show_ending(layer=N)` 的 N 必须 **0 ≤ N ≤ 7**
  ②层号 ≥ 1 的时点下限（按文件）：
     · `d1b_ch3` 之后（D2+）⇒ **N ≥ 1**（D1 已到 L1）
     · `d7_church` 之后（D7+）⇒ **N ≥ 2**（D2 状况构筑）
     · `d8_l4_reveal` ⇒ **N ≥ 4**（L4）
  ③`record_ending` 与 `show_ending` 的 N **必须一致**（同一结局不能两处不同）

退出码：0=通过 / 1=有问题
"""
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

G = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "YYZA", "game")

# ⚠️ 2026-10-10 修：下限**只对我新增的分支文件**设（那是我能确定的时点）
#   既有文件（d7_church／epilogue／n3_vote 等）**只查范围 0–7 ＋ record/show 一致**
#   —— ⛔ 不判既有对错（同一文件内含多个不同时点的节点，按文件设下限必误报）。
# 🔴 2026-10-11 主人裁定 A 后清理：
#   `d4_branch_snow`（原 1）与 `d7_branch_cost`（原 2）**已不再调用 record_ending**
#   —— 它们的 5 处失败结局改走 `register_bad_end`（⛔ 不占 E 槽位）。
#   ⇒ 本表删去这两项（保留也无害但会误导后人以为那里还该有层号）。
#   ⛔ 防回归由新检查器 `tools/check_bad_end_handling.py` 承担（断言这 5 处
#      ⛔ 不得出现 `record_ending` / `show_ending(`）。
MIN_LAYER = {
    "d5_branch_makkato": 1,   # D5
    "d5_branch_sunset": 1,    # D5
    "d7_branch_gathering": 2, # D7
}

problems = []
n = 0
for root, sub, fs in os.walk(G):
    sub[:] = [x for x in sub if x not in (".git", "__pycache__")]
    for f in fs:
        if not f.endswith(".rpy") or f.startswith("_"):
            continue
        rel = os.path.relpath(os.path.join(root, f), G).replace("\\", "/")
        key = os.path.splitext(f)[0]
        lo = MIN_LAYER.get(key)      # None ⇒ 既有文件，只查范围与一致性
        s = io.open(os.path.join(root, f), encoding="utf-8", errors="replace").read()
        # ⚠️ 2026-10-10 修两处判据错：
        #   ①正则原为 `record_ending\((\d+)\)` ⇒ ⛔ 匹配不到**带第二参数**的形式
        #     实测 `record_ending(4, getattr(store, "week_count", 1))` 被漏掉
        #     ⇒ 改为 `record_ending\((\d+)`（⛔ 不要求右括号紧跟）
        #   ②原按**文件** zip 配对 ⇒ 同文件多结局会跨 label 乱配（误报「(7) vs (4)」）
        #     ⇒ 改为**按 label 切分**后在段内配对
        blocks = re.split(r"^label (\w+):", s, flags=re.M)
        segs = []
        if len(blocks) > 1:
            for _i in range(1, len(blocks), 2):
                segs.append((blocks[_i], blocks[_i + 1] if _i + 1 < len(blocks) else ""))
        else:
            # ⚠️ 2026-10-10 修：⛔ **无 label 的文件跳过**——它们是**数据表**
            #    （如 `data/ending_variants.rpy`：注释里同时提及 E3/E5/E7 多层
            #      ⇒ 按 zip/首项配对必然误报）
            continue
        for _name, _body in segs:
            # ⚠️ 2026-10-10 修：⛔ **排除注释行**（判据 35ch）——
            #    阳性对照暴露：注释里写「归属现有层 record_ending(1)」也被扫进来
            #    ⇒ 若注释与实际代码不一致会**误报**
            _body = "\n".join(_l for _l in _body.split("\n")
                              if not _l.lstrip().startswith("#"))
            recs = [int(x) for x in re.findall(r"record_ending\((\d+)", _body)]
            shows = [int(x) for x in re.findall(r"show_ending\(layer=(\d+)", _body)]
            for v in recs + shows:
                n += 1
                if not (0 <= v <= 7):
                    problems.append("%s[%s]: 层号 %d 越界（应 0–7）" % (rel, _name, v))
                elif lo is not None and v < lo:
                    problems.append("%s[%s]: 层号 %d < 下限 %d（该时点已到第 %d 层）"
                                    % (rel, _name, v, lo, lo))
            # record 与 show 在**同一 label 内**一致
            if recs and shows and recs[0] != shows[0]:
                problems.append("%s[%s]: record_ending(%d) 与 show_ending(layer=%d) 不一致"
                                % (rel, _name, recs[0], shows[0]))

print("=" * 88)
print("结局层号语义一致性")
print("=" * 88)
print("  检查 %d 处 record_ending / show_ending" % n)
if problems:
    print("  ⛔ 问题 %d 条：" % len(problems))
    for p in problems[:20]:
        print("     %s" % p)
else:
    print("  ✅ 全部符合（层号在界内 ＋ 不低于该时点下限 ＋ record/show 一致）")
sys.exit(0 if not problems else 1)
