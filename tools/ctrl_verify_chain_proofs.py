#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_verify_chain_proofs.py —— 阳性对照：`tools/_verify_chain_proofs.py`

门禁读什么：`YYZA/game/data/reasoning_chains.rpy`（ROOT 由 __file__ 解析）。
哪类违规打印哪行：主链（RC_L3_/L4_/L5_/QUANT_）缺 steps/proof、
  proof 缺字段、derivation 步骤不以 `S<数字>:` 开头、conclusion 不以 `∎` 结尾
  ⇒ 打印 `⛔ CHAIN_PROOFS FAIL（N）` ＋ 逐条 `   <cid>: <原因>`，rc=1。

阳性对照：把 RC_L5_002 的 proof.conclusion 尾部 `∎` 删掉（唯一命中）
  ⇒ 期望门禁打印 `RC_L5_002: proof.conclusion 未以 ∎ 结尾`。

⛔ 只改沙箱副本 `_st_ctrl/_verify_chain_proofs/`，不触碰真实工程文件。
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
GATE = "_verify_chain_proofs.py"
SRC = "YYZA/game/data/reasoning_chains.rpy"

FILES = [SRC]
INJECTIONS = [{
    "rel": SRC,
    "old": '"conclusion": "¬G（雾绘不是凶手）∎"',
    "new": '"conclusion": "¬G（雾绘不是凶手）"',
}]
EXPECT = ["RC_L5_002: proof.conclusion 未以 ∎ 结尾"]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         note="违规＝RC_L5_002 证明结论丢失收尾符 ∎"))
