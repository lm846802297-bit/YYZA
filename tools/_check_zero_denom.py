#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_check_zero_denom.py —— ⚠️ **已降级为参考**：零分母的**权威判据**是游戏内探针。

🔴 2026-10-09 全检查发现：本脚本用**自己模拟的清洗规则**，
与游戏内 `solution_proof_player_conclusion` / `_text` **不同步**——
游戏加了「分母清洗」后，本脚本仍报旧结果（误报 1 处）。

✅ **权威判据**＝`YYZA/game/_denom_probe.rpy`（门控 `YYZA_DENOM=1`）——
它调用**游戏真正的清洗函数**，输出 `tools/_denom_result.txt`。

本脚本保留用途：**快速粗查**（不需要跑 Ren'Py 时）。
⛔ 两者结果冲突时，**以游戏探针为准**。
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "YYZA/game/data/solution_proofs.rpy"

# 与游戏同源的清洗规则（solution_proof_player_conclusion / _text）
DEV = (r"§|classified|is_step|A-\d|NeverAdjudicated|falsification_pending|"
       r"unfalsifiable|pending_attribution|fact_claim|boundary|refuted|"
       r"规范|圣经|禁吸|公理|适用域|叙事台阶|检验口径")


def clean_conclusion(s):
    s = re.sub(r"（[^）]*(?:" + DEV + r")[^）]*）", "", s)
    s = re.sub(r"（[^）]*(?:检验口径|规范|禁吸|适用域|公理)[^）]*）", "", s)
    # 🔴 2026-10-09 同步游戏的分母清洗（solution_proof_player_conclusion）
    s = re.sub(r"\b1/(\d+)\s*案", "一案", s)
    s = re.sub(r"\b(\d+)/(\d+)\s*案", r"\1 案", s)
    s = re.sub(r"\b(\d+)\s*/\s*(\d+)\b", r"\1 比 \2", s)
    s = re.sub(r"∎", "■", s)
    return s


def clean_text(s):
    s = re.sub(r"（[^）]*(?:" + DEV + r")[^）]*）", "", s)
    # 🔴 2026-10-09 同步游戏的分母清洗（solution_proof_player_text）
    s = re.sub(r"\b1/(\d+)\s*案", "一案", s)
    s = re.sub(r"\b(\d+)/(\d+)\s*案", r"\1 案", s)
    s = re.sub(r"\b(\d+)\s*/\s*(\d+)\b", r"\1 比 \2", s)
    s = re.sub(r"∎", "■", s)
    return s


def main():
    t = SRC.read_text(encoding="utf-8")
    blocks = re.split(r'(?=^    "[A-Za-z0-9_\-]+":\s*dict\()', t, flags=re.M)
    ratio = re.compile(r"\d+\s*/\s*\d+")
    hits = []
    n = 0
    for b in blocks:
        m = re.match(r'^    "([A-Za-z0-9_\-]+)":\s*dict\(', b)
        if not m:
            continue
        n += 1
        cid = m.group(1)
        # conclusion
        cm = re.search(r'conclusion="((?:[^"\\]|\\.)*)"', b)
        if cm:
            c = clean_conclusion(cm.group(1))
            for r in ratio.findall(c):
                hits.append((cid, "conclusion", r, c[:70]))
        # symbols 值 / axioms / derivation
        sm = re.search(r'symbols=\{(.*?)\}', b, re.S)
        if sm:
            for v in re.findall(r'"(?:[^"\\]|\\.)*"\s*:\s*"((?:[^"\\]|\\.)*)"', sm.group(1)):
                c = clean_text(v)
                for r in ratio.findall(c):
                    hits.append((cid, "symbols", r, c[:70]))
        for key in ("axioms", "derivation"):
            km = re.search(key + r"=\[(.*?)\]", b, re.S)
            if km:
                for v in re.findall(r'"((?:[^"\\]|\\.)*)"', km.group(1)):
                    c = clean_text(v)
                    for r in ratio.findall(c):
                        hits.append((cid, key, r, c[:70]))

    print(f"扫描 proof 条目 {n} 条")
    print(f"清洗后仍残留 x/y 分母 = {len(hits)} 处")
    for cid, field, r, ctx in hits:
        print(f"  ⚠ {cid} [{field}] 分母「{r}」→ {ctx}")
    if not hits:
        print("  ✅ 零分母合规")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
