#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：selftest_checkers.py（检查器自测元器）

沙箱需求：`selftest_checkers.py` 会 `os.chdir(ROOT)` 并跑 7 个自测用例，其中
  · `ids-dup` / `ids-pair` 会 copy `tools/check_memory_ids.py` 到临时子沙箱；
  · `lint-parse` 会 `_load("tools/check_lint.py")`；
  · `run-checks` 会 copy `tools/run_checks.py` 到临时子沙箱；
  · `hook-syntax` 读 `.githooks/pre-commit`；
  · `json-valid` / `checkers-exist` 读 `tools/checkers.json` 与 `tools/generators.json`。
⇒ 镜像 `tools/checkers.json` 登记的全部 89 个检查器 ＋ 上述 5 个附加文件（共 93 个，约 0.83 MB）。

注入：往沙箱 `tools/checkers.json` 的 `"checkers": [` 之后插一条**虚构登记**
      `check_nope_ctrl.py`（磁盘上不存在）——模拟「登记表引用了不存在的检查器」。
期望：`checkers-exist` 用例必须变红，并打印缺失文件名清单。

⛔ 本文件只在 `_st_ctrl/` 沙箱里操作副本，不触碰真实 `tools/checkers.json`。
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "selftest_checkers.py"


def _mirror_list():
    """登记表里的全部检查器 ＋ 自测用例直接依赖的附加文件。"""
    with io.open(os.path.join(ROOT, "tools", "checkers.json"), encoding="utf-8") as f:
        reg = json.load(f)
    rels = ["tools/" + c["file"] for c in reg["checkers"]]
    rels += [
        "tools/checkers.json",
        "tools/generators.json",
        ".githooks/pre-commit",
        "tools/check_memory_ids.py",
        "tools/check_lint.py",
        "tools/run_checks.py",
    ]
    out = []
    for r in rels:
        if r not in out:
            out.append(r)
    return out


FILES = _mirror_list()

BOGUS = ('    {"file": "check_nope_ctrl.py", "kind": "gate", "ok_rc": [0], '
         '"review_rc": [], "desc": "ctrl 对照组虚构登记"},')

INJECTIONS = [{
    "rel": "tools/checkers.json",
    "old": '  "checkers": [',
    "new": '  "checkers": [\n' + BOGUS,
}]

EXPECT = [
    "❌ checkers-exist",                    # 用例名 + 变红
    "缺失 ['check_nope_ctrl.py']",          # 缺失文件名清单（违规证据本体）
    "通过 6 / 失败 1",                       # 全量计数：只有该用例失败
]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                         expect=EXPECT, base_rc=0, mut_rc=1,
                         note="登记表插入不存在的检查器 ⇒ checkers-exist 用例变红"))
