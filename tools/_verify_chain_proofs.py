#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_verify_chain_proofs.py —— B1 验收：REASONING_CHAINS 与 SOLUTION_PROOFS 的 proof 覆盖与线索边界检查。

断言：
  1. 每条 RC_ 链都能被括号配平地解析（粗校验）。
  2. 主链（RC_L3_/RC_L4_/RC_L5_/RC_QUANT_）必须同时有 steps 与 proof。
  3. proof 必备字段：symbols/axioms/derivation/conclusion；truth_table 布尔。
  4. derivation 非空、每步以 "S<数字>:" 开头（与既有 10 条的写法一致）。
  5. conclusion 以 "∎" 结尾。
  6. 教学链（RC_M_）同样含 steps＋proof（B.2 已落）。
  7. 线索引用不越界：链内任一字串出现的 H/R/U 线索编号必须属于 required_clues。
  8. L3 链（RC_L3_*）不得提前携带 L4/L5 结论标记：steps/hint/conclusion/proof 中
     禁止出现「换头」「双头」「两颗头」「柜上的头／多侍摩的头」「不是…走动」「主谋」。
  9. 主链 proof.symbols 中每个符号都必须在该链 axioms/derivation/conclusion 中至少出现一次
     （防「定义后从未使用」的死符号）。
 10. 主链 proof.axioms 中每个以 "A<数字>:" 编号的公理，都必须在 derivation 中至少被引用一次
     （防「写了公理但推导从不使用」的摆设公理；支持 A1–A5 区间写法）。
 11. A+ 解答证明（SOLUTION_PROOFS）每条 proof.symbols 中每个符号都必须在
     axioms/derivation/conclusion 中至少出现一次（防死符号）。
 12. A+ 解答证明（SOLUTION_PROOFS）每条 proof.axioms 中每个 "A<数字>:" 公理都必须在
     derivation 中至少被引用一次（支持 A1–A5 区间写法）。
 13. A+ 解答证明（SOLUTION_PROOFS）schema 完整性：必填字段齐备、truth_table 为 bool、
     symbols/axioms/derivation/steps 非空、derivation 以 "S<数字>:" 开头、conclusion 含 "∎"。
输出：逐条 PASS/FAIL ＋ 汇总；有 FAIL 则 exit 1。
"""
import ast
import builtins
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "YYZA/game/data/reasoning_chains.rpy"
PROOFS = ROOT / "YYZA/game/data/solution_proofs.rpy"

ID_RE = re.compile(r"\b(?:[HRU]\d{2})\b")
L3_LEAK_PATTERNS = (
    ("换头", re.compile(r"换头")),
    ("双头", re.compile(r"双头")),
    ("两颗头", re.compile(r"(?:两|二|第[二2])颗?头")),
    ("柜上的头", re.compile(r"(?:柜上|多侍摩)的?头")),
    ("不是…走动", re.compile(r"不是.{0,4}走动")),
    ("主谋", re.compile(r"主谋")),
)


def _iter_strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _iter_strings(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _iter_strings(v)


def _symbol_used(key, hay):
    k = str(key)
    if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", k):
        pat = r"(?<![A-Za-z0-9_])" + re.escape(k) + r"(?![A-Za-z0-9_])"
        return re.search(pat, hay) is not None
    return k in hay


def _axiom_refs(hay):
    refs = set(re.findall(r"(?<![A-Za-z0-9_])(A\d+)(?![A-Za-z0-9_])", hay))
    for m in re.finditer(
        r"(?<![A-Za-z0-9_])(A\d+)\s*[–—\-~～至]\s*(A\d+)(?![A-Za-z0-9_])", hay
    ):
        a, b = int(m.group(1)[1:]), int(m.group(2)[1:])
        if a <= b:
            refs.update(f"A{i}" for i in range(a, b + 1))
    return refs


def _load_solution_proofs(txt, fails):
    m = re.search(r"(?m)^define\s+SOLUTION_PROOFS\s*=\s*", txt)
    if not m:
        fails.append("SOLUTION_PROOFS 定义不存在")
        return {}
    brace = txt.find("{", m.end())
    if brace < 0:
        fails.append("SOLUTION_PROOFS 缺少左大括号")
        return {}
    depth = 0
    end = None
    in_string = None
    escaped = False
    for i in range(brace, len(txt)):
        ch = txt[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_string:
                in_string = None
            continue
        if ch in ('"', "'"):
            in_string = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end is None:
        fails.append("SOLUTION_PROOFS 大括号不配对")
        return {}
    safe = {
        n: getattr(builtins, n)
        for n in ("dict", "list", "tuple", "str", "int", "float", "bool")
    }
    try:
        obj = eval(txt[brace:end], {"__builtins__": safe}, {})
    except Exception as e:
        fails.append(f"SOLUTION_PROOFS 解析失败：{type(e).__name__}: {e}")
        return {}
    if not isinstance(obj, dict):
        fails.append("SOLUTION_PROOFS 不是 dict")
        return {}
    return obj


def _load_chains(txt, fails):
    m = re.search(r"(?m)^default\s+REASONING_CHAINS\s*=\s*", txt)
    if not m:
        fails.append("REASONING_CHAINS 定义不存在")
        return {}
    start = m.end()
    depth = 0
    end = None
    for i in range(start, len(txt)):
        ch = txt[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end is None:
        fails.append("REASONING_CHAINS 大括号不配对")
        return {}
    try:
        obj = ast.literal_eval(txt[start:end])
    except Exception as e:
        fails.append(f"REASONING_CHAINS 解析失败：{type(e).__name__}: {e}")
        return {}
    if not isinstance(obj, dict):
        fails.append("REASONING_CHAINS 不是 dict")
        return {}
    return obj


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

    chains = _load_chains(txt, fails)
    extra_ref_hits = 0
    leak_hits = 0
    dead_symbol_hits = 0
    unused_axiom_hits = 0
    for cid, c in chains.items():
        req = c.get("required_clues")
        if not isinstance(req, list) or not req:
            fails.append(f"{cid}: required_clues 缺失或为空")
            continue
        req_set = set(str(x) for x in req)
        refs = set()
        for s in _iter_strings(c):
            refs.update(ID_RE.findall(s))
        extra = sorted(refs - req_set)
        if extra:
            extra_ref_hits += 1
            fails.append(f"{cid}: 引用非前置线索 {'/'.join(extra)}（required_clues 未含）")
        if cid.startswith("RC_L3_"):
            visible = " ".join(_iter_strings({
                k: c.get(k) for k in ("steps", "hint", "conclusion", "proof")
            }))
            for label, pat in L3_LEAK_PATTERNS:
                if pat.search(visible):
                    leak_hits += 1
                    fails.append(f"{cid}: L3 链出现 L4/L5 结论标记「{label}」")
        if cid.startswith(("RC_L3_", "RC_L4_", "RC_L5_", "RC_QUANT_")):
            pf = c.get("proof") or {}
            syms = pf.get("symbols") or {}
            hay = "\n".join(str(x) for x in _iter_strings({
                "axioms": pf.get("axioms") or [],
                "derivation": pf.get("derivation") or [],
                "conclusion": pf.get("conclusion") or "",
            }))
            for k in syms:
                if not _symbol_used(k, hay):
                    dead_symbol_hits += 1
                    fails.append(f"{cid}: proof 符号「{k}」定义后从未使用")
            dv_hay = "\n".join(str(x) for x in (pf.get("derivation") or []))
            dv_refs = _axiom_refs(dv_hay)
            for ax in (pf.get("axioms") or []):
                am = re.match(r"^\s*(A\d+)\s*:", str(ax))
                if am and am.group(1) not in dv_refs:
                    unused_axiom_hits += 1
                    fails.append(f"{cid}: 公理「{am.group(1)}」定义后未被推导引用")

    sp_dead_symbol_hits = 0
    sp_unused_axiom_hits = 0
    sp_schema_hits = 0
    proof_txt = PROOFS.read_text(encoding="utf-8")
    sproofs = _load_solution_proofs(proof_txt, fails)
    sp_required = ("title", "kind", "symbols", "axioms", "derivation",
                   "steps", "truth_table", "conclusion")
    sp_kinds = {"refuted", "open", "unfalsifiable", "pending", "trap", "fact", "boundary"}
    for sid, pf in sproofs.items():
        if not isinstance(pf, dict):
            fails.append(f"{sid}: SOLUTION_PROOFS 条目不是 dict")
            continue
        schema_issues = []
        missing = [f for f in sp_required if f not in pf]
        if missing:
            schema_issues.append("缺字段 " + "/".join(missing))
        if not isinstance(pf.get("truth_table"), bool):
            schema_issues.append("truth_table 不是 bool")
        if not isinstance(pf.get("title"), str) or not pf.get("title", "").strip():
            schema_issues.append("title 为空")
        if not isinstance(pf.get("kind"), str) or pf.get("kind") not in sp_kinds:
            schema_issues.append("kind 非法")
        if not isinstance(pf.get("symbols"), dict) or not pf.get("symbols"):
            schema_issues.append("symbols 为空或非 dict")
        if not isinstance(pf.get("axioms"), list) or not pf.get("axioms"):
            schema_issues.append("axioms 为空或非 list")
        if not isinstance(pf.get("derivation"), list) or not pf.get("derivation"):
            schema_issues.append("derivation 为空或非 list")
        if not isinstance(pf.get("steps"), list) or not pf.get("steps"):
            schema_issues.append("steps 为空或非 list")
        if not isinstance(pf.get("conclusion"), str) or "∎" not in pf.get("conclusion", ""):
            schema_issues.append("conclusion 缺 ∎")
        bad_sp_steps = [
            s for s in (pf.get("derivation") or [])
            if not isinstance(s, str) or not re.match(r"^S\d+:", s.strip())
        ]
        if bad_sp_steps:
            schema_issues.append("derivation 步骤未以 S<数字>: 开头")
        for issue in schema_issues:
            sp_schema_hits += 1
            fails.append(f"{sid}: proof {issue}")
        syms = pf.get("symbols") or {}
        hay = "\n".join(str(x) for x in _iter_strings({
            "axioms": pf.get("axioms") or [],
            "derivation": pf.get("derivation") or [],
            "conclusion": pf.get("conclusion") or "",
        }))
        for k in syms:
            if not _symbol_used(k, hay):
                sp_dead_symbol_hits += 1
                fails.append(f"{sid}: proof 符号「{k}」定义后从未使用")
        dv_hay = "\n".join(str(x) for x in (pf.get("derivation") or []))
        dv_refs = _axiom_refs(dv_hay)
        for ax in (pf.get("axioms") or []):
            am = re.match(r"^\s*(A\d+)\s*:", str(ax))
            if am and am.group(1) not in dv_refs:
                sp_unused_axiom_hits += 1
                fails.append(f"{sid}: 公理「{am.group(1)}」定义后未被推导引用")

    print(f"链总数 = {len(blocks)}")
    main_chains = [r for r in rows if r[0].startswith(("RC_L3_", "RC_L4_", "RC_L5_", "RC_QUANT_"))]
    both = [r for r in main_chains if r[1] and r[2]]
    print(f"主链 = {len(main_chains)} ｜ steps+proof 齐备 = {len(both)}")
    for cid, s, p in main_chains:
        print(f"  {'✅' if s and p else '❌'} {cid}  steps={s} proof={p}")
    print(f"线索引用越界 = {extra_ref_hits} ｜ L3 剧透标记 = {leak_hits} ｜ 死符号 = {dead_symbol_hits} ｜ 未用公理 = {unused_axiom_hits}")
    print(f"A+ 解答证明 = {len(sproofs)} ｜ 死符号 = {sp_dead_symbol_hits} ｜ 未用公理 = {sp_unused_axiom_hits} ｜ 结构违规 = {sp_schema_hits}")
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
