#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_verify_chain_proofs.py —— 阳性对照：`tools/_verify_chain_proofs.py`

门禁读什么：`YYZA/game/data/reasoning_chains.rpy` ＋ `YYZA/game/data/solution_proofs.rpy`
（ROOT 由 __file__ 解析）。
哪类违规打印哪行：
  · 主链（RC_L3_/L4_/L5_/QUANT_）缺 steps/proof、proof 缺字段、
    derivation 步骤不以 `S<数字>:` 开头、conclusion 不以 `∎` 结尾
    ⇒ 打印 `⛔ CHAIN_PROOFS FAIL（N）` ＋ 逐条 `   <cid>: <原因>`，rc=1。
  · 链内引用 H/R/U 线索编号不在 required_clues ⇒ `<cid>: 引用非前置线索 Hxx`
  · RC_L3_* 的 steps/hint/conclusion/proof 出现 L4/L5 结论标记
    ⇒ `<cid>: L3 链出现 L4/L5 结论标记「换头」`
  · 主链 proof.symbols 的符号定义后从未使用
    ⇒ `<cid>: proof 符号「Q」定义后从未使用`
  · 主链 proof.axioms 的 A<数字> 公理定义后未被 derivation 引用
    ⇒ `<cid>: 公理「A9」定义后未被推导引用`
  · A+ 解答证明（SOLUTION_PROOFS）的死符号、未用公理与 schema／truth_table 口径
    ⇒ `<sid>: proof 符号「Q」定义后从未使用` / `<sid>: 公理「A9」定义后未被推导引用`
    ⇒ `<sid>: proof truth_table 不是 bool`

阳性对照八场景（各自独立沙箱，⛔ 只改沙箱副本 `_st_ctrl/_verify_chain_proofs/`，
不触碰真实工程文件）：
  ① RC_L5_002 证明结论尾部 `∎` 删掉；
  ② RC_L3_002 步骤里加一个不在 required_clues 的 H08；
  ③ RC_L3_007 hint 里注入「换头」；
  ④ RC_L3_001 proof.symbols 注入一个从未使用的死符号 Q；
  ⑤ RC_L3_001 proof.axioms 注入一个从未被推导引用的公理 A9；
  ⑥ H13 proof.symbols 注入一个从未使用的死符号 Q；
  ⑦ L1 proof.axioms 注入一个从未被推导引用的公理 A9；
  ⑧ H13 proof.truth_table 从 bool 改为字符串。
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
PROOFS = "YYZA/game/data/solution_proofs.rpy"

FILES = [SRC, PROOFS]
SCENARIOS = [
    {
        "note": "违规＝RC_L5_002 证明结论丢失收尾符 ∎",
        "injections": [{
            "rel": SRC,
            "old": '"conclusion": "¬G（雾绘不是比拟的构思者）∎"',
            "new": '"conclusion": "¬G（雾绘不是比拟的构思者）"',
        }],
        "expect": ["RC_L5_002: proof.conclusion 未以 ∎ 结尾"],
    },
    {
        "note": "违规＝RC_L3_002 步骤引用非前置线索 H08",
        "injections": [{
            "rel": SRC,
            "old": '"前提2：恐吓信是报纸铅字剪贴而成（H25）",',
            "new": '"前提2：恐吓信是报纸铅字剪贴而成（H25）（H08）",',
        }],
        "expect": ["RC_L3_002: 引用非前置线索 H08"],
    },
    {
        "note": "违规＝RC_L3_007 hint 混入 L4/L5 结论标记「换头」",
        "injections": [{
            "rel": SRC,
            "old": '"hint": "这一案与第一案在门锁上的差别",',
            "new": '"hint": "两处被发现的时间差（换头）",',
        }],
        "expect": ["RC_L3_007: L3 链出现 L4/L5 结论标记「换头」"],
    },
    {
        "note": "违规＝RC_L3_001 证明符号表加入从未使用的死符号 Q",
        "injections": [{
            "rel": SRC,
            "old": '"G": "宅内存在主仆盲区",',
            "new": '"Q": "从未使用的死符号",\n                "G": "宅内存在主仆盲区",',
        }],
        "expect": ["RC_L3_001: proof 符号「Q」定义后从未使用"],
    },
    {
        "note": "违规＝RC_L3_001 proof.axioms 注入从未被推导引用的公理 A9",
        "injections": [{
            "rel": SRC,
            "old": '"A6: M → G",\n            ],',
            "new": '"A6: M → G",\n                "A9: 从未被推导引用的公理",\n            ],',
        }],
        "expect": ["RC_L3_001: 公理「A9」定义后未被推导引用"],
    },
    {
        "note": "违规＝A+ H13 证明符号表加入从未使用的死符号 Q",
        "injections": [{
            "rel": PROOFS,
            "old": 'symbols={"S": "苍鸦＝死神、重解有马案"},',
            "new": 'symbols={"S": "苍鸦＝死神、重解有马案", "Q": "从未使用的死符号"},',
        }],
        "expect": ["H13: proof 符号「Q」定义后从未使用"],
    },
    {
        "note": "违规＝A+ L1 proof.axioms 注入从未被推导引用的公理 A9",
        "injections": [{
            "rel": PROOFS,
            "old": '"A3: C（L5600）"],',
            "new": '"A3: C（L5600）", "A9: 从未被推导引用的公理"],',
        }],
        "expect": ["L1: 公理「A9」定义后未被推导引用"],
    },
    {
        "note": "违规＝A+ H13 proof.truth_table 改为非 bool",
        "injections": [{
            "rel": PROOFS,
            "old": '        steps=[\n            "推理：苍鸦＝死神 → 重解首案",\n            "推翻条件：🔴 只处理 1/11 案",\n            "证伪：已观察（覆盖率不足）",\n        ],\n        truth_table=False,',
            "new": '        steps=[\n            "推理：苍鸦＝死神 → 重解首案",\n            "推翻条件：🔴 只处理 1/11 案",\n            "证伪：已观察（覆盖率不足）",\n        ],\n        truth_table="否",',
        }],
        "expect": ["H13: proof truth_table 不是 bool"],
    },
]

if __name__ == "__main__":
    rcs = []
    for i, sc in enumerate(SCENARIOS, 1):
        print(f"\n[场景 {i}/{len(SCENARIOS)}] {sc['note']}")
        rcs.append(run_control(
            gate=GATE, files=FILES, injections=sc["injections"],
            expect=sc["expect"], note=sc["note"],
        ))
    sys.exit(1 if 1 in rcs else (2 if 2 in rcs else 0))
