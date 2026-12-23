#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：verify_formal_spec.py（形式化规范 ↔ 游戏侧实装对账）

沙箱输入：规范 .md ＋ ontology .json ＋ 4 个 data/*.rpy ＋ endings.rpy ＋
          `tools/check_rpy.py`、`tools/check_zero_denominator.py` ＋
          全部 `YYZA/game/**/*.rpy`（304 个 · 5.33 MB · **纯文本**，⛔ 无图片/音频）。

三场景注入（各自独立沙箱，⛔ 只改沙箱副本）：
  ① 往 `YYZA/game/data/solution_cards.rpy` 末尾追加一条**命名空间非法**的卡
     `"QQ-1"`（合法前缀只有 AP- / P-P / U-）⇒ 只触发 A-26；
  ② 把 AP-G3 的 `nature` 改回误标的 `⛔ 边界条款` ⇒ 触发「AP 卡 nature「边界条款」↔ proof kind=boundary」一条 FAIL；
  ③ 把 `hypothesis_system.rpy` 的 status 隐藏判定改回 `"⛔" in _st` ⇒ 触发「hs_visible 隐藏判定只认 status 分类标记」一条 FAIL（QA213）。

⛔ 本文件只在 `_st_ctrl/` 沙箱里操作副本，不触碰真实 .rpy / .md。
"""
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
GATE = "verify_formal_spec.py"

DATA = [
    "脚本/真相圣经/真相圣经_形式化规范.md",
    "脚本/真相圣经/truth_bible_ontology.json",
    "YYZA/game/data/solution_proofs.rpy",
    "YYZA/game/data/solution_cards.rpy",
    "YYZA/game/data/clue_combinations.rpy",
    "YYZA/game/data/ending_variants.rpy",
    "YYZA/game/script/endings.rpy",
    "tools/check_rpy.py",
    "tools/check_zero_denominator.py",
    "tools/check_player_text_render.py",
    "tools/check_handbook_consistency.py",
]


def _all_rpy():
    base = os.path.join(ROOT, "YYZA", "game")
    out = []
    for dirpath, _dirnames, filenames in os.walk(base):
        for fn in filenames:
            if fn.endswith(".rpy"):
                out.append(os.path.relpath(os.path.join(dirpath, fn),
                                           ROOT).replace(os.sep, "/"))
    out.sort()
    return out


FILES = DATA + [r for r in _all_rpy() if r not in DATA]

SCENARIOS = [
    {
        "note": "卡库追加命名空间非法的 QQ-1 ⇒ 只触发 A-26",
        "injections": [{
            "rel": "YYZA/game/data/solution_cards.rpy",
            "append": ('    "QQ-1": dict(case="ctrl", nature="ctrl", summary="ctrl", '
                       'rebuttals=["ctrl"], drive=[]),\n'),
        }],
        "expect": [
            "FAIL A-26 卡库命名空间（AP-/P-P/U- 前缀） ['QQ-1']",
            "VERIFY_FORMAL_SPEC FAIL (1)",
        ],
    },
    {
        "note": "AP-G3 卡面误标「边界条款」⇒ nature ↔ proof kind 不一致",
        "injections": [{
            "rel": "YYZA/game/data/solution_cards.rpy",
            "old": '    "AP-G3": dict(case="AP", fam="G", title="共犯假设对排除法的摧毁（F31）", nature="🔵 叠加解",',
            "new": '    "AP-G3": dict(case="AP", fam="G", title="共犯假设对排除法的摧毁（F31）", nature="⛔ 边界条款",',
        }],
        "expect": [
            "FAIL AP 卡 nature「边界条款」↔ proof kind=boundary（仅 AP-A10）",
            "VERIFY_FORMAL_SPEC FAIL (1)",
        ],
    },
    {
        "note": "status 隐藏判定改回扫全串 ⛔ ⇒ 触发 QA213 分类标记断言",
        "injections": [{
            "rel": "YYZA/game/systems/hypothesis_system.rpy",
            "old": ('        if (_st.startswith("⛔") or "⛔不投放" in _st or "⛔已回退" in _st\n'
                    '                or "pending" in _st or "not_implemented" in _st):'),
            "new": '        if "⛔" in _st or "pending" in _st or "not_implemented" in _st:',
        }],
        "expect": [
            "FAIL hs_visible 隐藏判定只认 status 分类标记（⛔ 不扫备注）",
            "VERIFY_FORMAL_SPEC FAIL (1)",
        ],
    },
    {
        "note": "追加全角括号命名空间非法卡 QQ-1（变体）⇒ A-26 必须点名（旧 [\\w\\-]+ 会漏）",
        "injections": [{
            "rel": "YYZA/game/data/solution_cards.rpy",
            "append": ('    "QQ-1（变体）": dict(case="ctrl", nature="ctrl", summary="ctrl", '
                       'rebuttals=["ctrl"], drive=[]),\n'),
        }],
        "expect": [
            "FAIL A-26 卡库命名空间（AP-/P-P/U- 前缀） ['QQ-1（变体）']",
            "VERIFY_FORMAL_SPEC FAIL (1)",
        ],
    },
]

if __name__ == "__main__":
    rcs = []
    for i, sc in enumerate(SCENARIOS, 1):
        print(f"\n[场景 {i}/{len(SCENARIOS)}] {sc['note']}")
        rcs.append(run_control(gate=GATE, files=FILES, injections=sc["injections"],
                               expect=sc["expect"], base_rc=0, mut_rc=1,
                               note=sc["note"]))
    sys.exit(1 if 1 in rcs else (2 if 2 in rcs else 0))
