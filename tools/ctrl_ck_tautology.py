#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_ck_tautology.py —— **沙箱式阳性对照**：tools/check_ck_tautology.py

【被验门禁】**恒真断言**普查（判据 29ex）：`ck(` 的第 2 个实参不得是字面量 `True`/`1`
    （含 `(True)`／`(1)` 这种无谓括号形态），否则该断言永远绿、什么都没验证。
    例外＝`READING_OK` 逐条点名的「负债表读数」类，且例外条目本身也有卫生判据
    （⛔ 幽灵例外：源码里已不存在就该删）。

【沙箱基线】镜像 1 个输入：`tools/check_branch_downstream.py`
    —— 它已被本批普查修过（原有一处 `ck(…, True, …)` 已改成真判据）
       ⇒ 沙箱里**清一色真判据**，基线必须是 rc=0。
    （沙箱 `tools/` 里的 `check_ck_tautology.py` 自身贡献 0 条 `ck` 调用，已实测。）

【场景①（恒真断言）】向该文件尾追加一行：
        ck("ctrl 注入的恒真断言", True, "")
    ⇒ 门禁扫到「条件字面量 True」⇒ 必红，且红行形如
        🔴 check_branch_downstream.py:NNN ck("ctrl 注入的恒真断言", True, …) ⇒ 恒真、永远绿
    ⭐ 注入直接对应「绿灯但没验证」这一被禁形态。

【场景②（弱判据读数 · 判据 29ey 新增）】向同一文件尾追加**一条典型弱判据**：
        ck("①演示表 定义在场", "DEMO_TABLE = {" in src)
    —— 条件形态＝「左侧字符串字面量是声明形态 `X = {` 且含 `in`」⇒ 分类器应归入
       **签名在场**（弱）。断言三件事：
         ① 它被计入签名在场类（分类明细行出现「签名在场 N+1 ｜」）
         ② 弱判据计数 **+1**（出现「弱 W+1 条 / 共 T+1 条」）
         ③ **rc 不变**（`mut_rc=0`：⛔ 弱判据**不判红** —— 占比是读数，不是 FAIL）
    ⚠️ 期望里的 N／W／T 在**运行时**由门禁自己的 `scan_conds()`＋`classify_cond()` 现算
       （沙箱镜像与真实文件字节一致）⇒ 该被镜像文件以后加了几条 `ck` 也不用改本对照，
       且不会退化成「写死数字碰巧命中」。

【为什么沙箱式】`tools/ctrl_gate_common.py` 把门禁 ＋ 本表输入镜像到
    `_st_ctrl/check_ck_tautology/`，**只在副本里注入**，跑完整目录删除
    ⇒ 真实工程文件零触碰（对照末尾有 md5 快照自证）。

退出码：0＝两个场景都成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败。
"""
import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 🔴 35hk（判据：spawn python 的调用必须给子进程 UTF-8 环境）：
#    本器自身不直接 subprocess，拉起门禁子进程的是 ctrl_gate_common.run_control()，
#    它 `subprocess.run(...)` **不传 env** ⇒ 子进程继承 os.environ ⇒ 在这里显式写入
#    等价于 env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")：
#    ⛔ 不设则门禁里的 ✅/⛔ 在 GBK 管道下 UnicodeEncodeError ⇒ 对照假红。
os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["PYTHONUTF8"] = "1"

from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
GATE = "check_ck_tautology.py"
MIRROR = "check_branch_downstream.py"     # 唯一镜像的真实输入（沙箱基线的载体）

FILES = [
    "tools/" + MIRROR,                    # 已修过：沙箱基线里无恒真断言
]

# ── 场景①：恒真断言（绿但没验证）──
INJECTIONS = [
    {
        "rel": "tools/" + MIRROR,
        "append": '\nck("ctrl 注入的恒真断言", True, "")\n',
    },
]

EXPECT = [
    "🔴 %s:" % MIRROR,
    "恒真 1",
]

# ── 场景②：典型**弱判据**（签名在场）——应计入弱判据、弱计数 +1、rc 不变 ──
WEAK_INJECTIONS = [
    {
        "rel": "tools/" + MIRROR,
        "append": '\nck("①演示表 定义在场", "DEMO_TABLE = {" in src)\n',
    },
]


def _baseline_counts():
    """用**门禁自己的**解析器＋分类器，算沙箱基线（两个 check_*.py）的读数。

    返回 (总条数, 弱判据条数, 签名在场条数)。
    ⭐ 为什么不写死数字：写死的期望会在被镜像文件变动时**静默过期**（要么假红、要么
    碰巧命中别处）——这正是本轮普查要治的「双事实源漂移」。
    """
    spec = importlib.util.spec_from_file_location("_ckt_gate_for_ctrl",
                                                 os.path.join(TOOLS, GATE))
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    total = weak = sign = 0
    for rel in (GATE, MIRROR):
        for _line, mc, rc in gate.scan_conds(os.path.join(TOOLS, rel)):
            cls = gate.classify_cond(mc, rc)
            total += 1
            if cls in gate.WEAK_CLS:
                weak += 1
            if cls == gate.CLS_SIGN:
                sign += 1
    return total, weak, sign


if __name__ == "__main__":
    total, weak, sign = _baseline_counts()
    print("ℹ️  场景② 基线（沙箱里那两个 check_*.py 的实测）："
          "共 %d 条 ｜ 弱 %d 条 ｜ 签名在场 %d 条" % (total, weak, sign))
    rc1 = run_control(
        gate=GATE,
        files=FILES,
        injections=INJECTIONS,
        expect=EXPECT,
        note="恒真断言：向检查器注入 ck(…, True, …)（绿灯但没验证）",
    )
    rc2 = run_control(
        gate=GATE,
        files=FILES,
        injections=WEAK_INJECTIONS,
        expect=[
            "弱判据占比：",                              # 读数确实打出来了
            "弱 %d 条 / 共 %d 条" % (weak + 1, total + 1),  # ② 弱判据计数 +1
            "签名在场 %d ｜" % (sign + 1),                # ① 计入签名在场类
        ],
        mut_rc=0,                                     # ③ rc 不变：⛔ 弱判据不判红
        note="弱判据读数：注入「签名在场」弱判据（要求 +1 且 rc 不变）",
    )
    sys.exit(0 if rc1 == 0 and rc2 == 0 else 1)
