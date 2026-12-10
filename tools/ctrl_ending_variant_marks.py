#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_ending_variant_marks.py —— `tools/check_ending_variant_marks.py` 的**沙箱式阳性对照**

⭐ 判据 35dh ④／35eh：新写扫描器**必须**有阳性对照 —— 证明它「不是沉默通过」。
⭐ 2026-10-12 改造（判据 **35fq**「阳性对照是危险品：新建一律沙箱式」）：
   本对照原为**重建式**（改 5 个真实文件 → 跑 → try/finally 复原 → md5 复验），
   实测两个恶果：①某次中断后把 `ending_profile.rpy`／`player_behavior.rpy` **真实文件改脏**
   （`"unwritten"` 登记项被清空、两处 `_who` 映射被删）②在 `run_checks.py` 里**间歇性** rc=1
   （实测 4 次跑里 1–2 次红：崩溃/占用/与其他检查器争用同一批真实文件）。
   ⇒ 改为经通用驱动器 `tools/ctrl_gate_common.run_control()` **只改沙箱副本**，
   真实工程 ⛔ 一个字节都不动（沙箱＝`<仓库根>/_st_ctrl/check_ending_variant_marks/`）。

六注入（每条证明一项断言真能红，全部**同时**施加、一次跑器 —— 六条期望 FAIL 标题互不遮蔽）：
  ① 登记表删 `"unwritten"`          ⇒ ②「双向相等：写侧键集 ↔ 登记表键集」必须红
  ② 写点塞未登记 key `"unregistered_x"` ⇒ 同上（并连带 ⑫ 写入点数量）
  ③ 回看中心屏内调用改成 `$ _bmarks = []` ⇒ ⑥「回看中心屏体内调 ending_branch_marks」必须红
     （⭐ 直接证明「可达」断言查的是**消费侧**，⛔ 不是「字符串在场」的假绿）
  ④ 陈列馆 `detail=_marks` 改成 `detail=""`   ⇒ ⑥「陈列馆结果落进条目」必须红
  ⑤ `_who` 映射删 `"nobody"`        ⇒ ⑧「speaker 字面量 ⊆ _who 键集」必须红（活体英文 id 泄漏）
  ⑥ 陈列馆足迹登记名删一条           ⇒ ⑦「足迹写点 id 集 ↔ 登记名键集」必须红

契约：沙箱基线 rc=0 且 FAIL=0；注入后 rc=1 且**六条标题全部出现**；沙箱随后清理。
退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "check_ending_variant_marks.py"
GAME = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "YYZA", "game")

EP = "YYZA/game/systems/ending_profile.rpy"
GAL = "YYZA/game/screens/ending_gallery.rpy"
MEM = "YYZA/game/systems/memory_chamber.rpy"
PB = "YYZA/game/systems/player_behavior.rpy"
N3 = "YYZA/game/script/n3_vote.rpy"


def _mirror():
    """镜像门禁会读的全部 `.rpy`（与门禁自身的过滤口径一致：⛔ 排除 .bak／_tmp）。"""
    out = []
    root = os.path.dirname(os.path.dirname(GAME))  # 仓库根
    for dp, _dn, fns in os.walk(GAME):
        for fn in fns:
            if not fn.endswith(".rpy") or ".bak" in fn or fn.startswith("_tmp"):
                continue
            p = os.path.join(dp, fn)
            out.append(os.path.relpath(p, root).replace("\\", "/"))
    return sorted(set(out))


INJ = [
    {"rel": EP, "old": '"unwritten": "那一条，没有记",', "new": ""},
    {"rel": N3, "old": '+ ["nobody"]))', "new": '+ ["nobody", "unregistered_x"]))'},
    {"rel": GAL, "old": "$ _bmarks = ending_branch_marks(_lv)", "new": "$ _bmarks = []"},
    {"rel": MEM, "old": 'detail=_marks, section="endings",', "new": 'detail="", section="endings",'},
    {"rel": PB, "old": ', "nobody": "两位侦探"}', "new": "}", "count": 2},
    {"rel": MEM,
     "old": '"d5_sunset_alone": ("一个人去了湖边", "你没有等谁。湖还是那个湖，路还是这条路。"),',
     "new": ""},
]

EXPECT = [
    "FAIL ②⭐双向相等：写侧键集 ↔ 登记表键集",
    "FAIL ⑥回看中心屏体内调 ending_branch_marks",
    "FAIL ⑥陈列馆结果落进条目（detail=_marks）",
    "FAIL ⑧⭐speaker 字面量 ⊆ _who 键集（⛔ 不泄漏英文 id）",
    "FAIL ⑦⭐双向相等：足迹写点 id 集 ↔ 陈列馆登记名键集",
]

sys.exit(run_control(
    gate=GATE,
    files=_mirror(),
    injections=INJ,
    expect=EXPECT,
    note="六注入同时施加；⛔ 只改沙箱副本（本对照原为重建式，2026-10-12 按判据 35fq 改沙箱式）",
))
