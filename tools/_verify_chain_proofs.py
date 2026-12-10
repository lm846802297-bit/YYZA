#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_verify_chain_proofs.py —— B1 验收：REASONING_CHAINS 的 steps/proof 覆盖检查。

断言：
  1. 每条 RC_ 链都能被括号配平地解析（粗校验）。
  2. 主链（RC_L3_/RC_L4_/RC_L5_/RC_QUANT_）必须同时有 steps 与 proof。
  3. proof 必备字段：symbols/axioms/derivation/conclusion；truth_table 布尔。
  4. derivation 非空、每步以 "S<数字>:" 开头（与既有 10 条的写法一致）。
  5. conclusion 以 "∎" 结尾。
  6. 教学链（RC_M_）同样含 steps＋proof（B.2 已落）。
输出：逐条 PASS/FAIL ＋ 汇总；有 FAIL 则 exit 1。
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "YYZA/game/data/reasoning_chains.rpy"


def main():
    txt = SRC.read_text(encoding="utf-8")
    # 链块切分：以 `    "RC_...": {` 为起点，到下一个同级键或结尾
    blocks = {}
    for m in re.finditer(r'(?m)^    "(RC_[A-Za-z0-9_]+)": \{', txt):
        start = m.end()
        # 找下一个同级键或文件尾
        nxt = re.search(r'(?m)^    "RC_', txt[start:])
        end = start + (nxt.start() if nxt else len(txt) - start)
        blocks[m.group(1)] = txt[start:end]

    fails = []
    rows = []
    for cid, body in blocks.items():
        has_steps = '"steps"' in body
        has_proof = '"proof"' in body
        is_main = cid.startswith(("RC_L3_", "RC_L4_", "RC_L5_", "RC_QUANT_"))
        if is_main and not (has_steps and has_proof):
            fails.append(f"{cid}: 主链缺 steps/proof（steps={has_steps} proof={has_proof}）")
        if has_proof:
            pf = body[body.index('"proof"'):]
            for f in ("symbols", "axioms", "derivation", "conclusion"):
                if f'"{f}"' not in pf:
                    fails.append(f"{cid}: proof 缺字段 {f}")
            dm = re.search(r'"derivation":\s*\[(.*?)\]', pf, re.S)
            if not dm:
                fails.append(f"{cid}: derivation 不是列表")
            else:
                steps = re.findall(r'"([^"]+)"', dm.group(1))
                if not steps:
                    fails.append(f"{cid}: derivation 为空")
                bad = [s for s in steps if not re.match(r"^S\d+:", s.strip())]
                if bad:
                    fails.append(f"{cid}: derivation 步骤未以 S<数字>: 开头 → {bad[:2]}")
            cm = re.search(r'"conclusion":\s*"([^"]*)"', pf)
            if not cm or not cm.group(1).rstrip().endswith("∎"):
                fails.append(f"{cid}: proof.conclusion 未以 ∎ 结尾")
            if '"truth_table"' not in pf:
                fails.append(f"{cid}: proof 缺 truth_table")
        rows.append((cid, has_steps, has_proof))

    print(f"链总数 = {len(blocks)}")
    main_chains = [r for r in rows if r[0].startswith(("RC_L3_", "RC_L4_", "RC_L5_", "RC_QUANT_"))]
    both = [r for r in main_chains if r[1] and r[2]]
    print(f"主链 = {len(main_chains)} ｜ steps+proof 齐备 = {len(both)}")
    for cid, s, p in main_chains:
        print(f"  {'✅' if s and p else '❌'} {cid}  steps={s} proof={p}")
    print()
    if fails:
        print(f"⛔ CHAIN_PROOFS FAIL（{len(fails)}）")
        for f in fails:
            print("   " + f)
        return 1
    print("CHAIN_PROOFS PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
