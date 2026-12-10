#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_verify_truth_tables.py —— 验算 REASONING_CHAINS 里手写的真值表。

背景：RC_L5_002 的 truth_rows 是**手写**的 8 行；2026-10-09 复核时发现
      两处 K→J 列该是 T 却写成「—」（F→T 有定值，不是无定义）。
      手写真值表必须机器验算，否则「给玩家看的证明本身是错的」。

做法：从 symbols 解析命题变量，按行 cells 断言每个蕴含式列的值，
      并用 axioms 判定该行是否「满足」（所有公理为真）。
      只校验能机械判定的部分：蕴含列 G→K / K→J 等（形如 "X→Y"）。
"""
import itertools
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "YYZA/game/data/reasoning_chains.rpy"


def parse_blocks(txt):
    blocks = {}
    for m in re.finditer(r'(?m)^    "(RC_[A-Za-z0-9_]+)": \{', txt):
        start = m.end()
        nxt = re.search(r'(?m)^    "RC_', txt[start:])
        end = start + (nxt.start() if nxt else len(txt) - start)
        blocks[m.group(1)] = txt[start:end]
    return blocks


def tf(s):
    return s.strip() == "T"


class _Unknown(Exception):
    """公理里出现未指派变量 ⇒ 该公理不可判定（跳过，⛔ 不算通过也不算失败）。"""


def _eval_bool(expr, env):
    """递归下降求值：¬/! 非 → ∧/& 与 → ∨/| 或 → →/-> 蕴含（右结合），支持括号。

    2026-12-10 加：旧实现只认 `X→Y` 与 `¬X` 两种形态；RC_M_001 的公理是
    `(¬C→B) ∧ ¬(¬A→B) ∧ (D→(A∧C))` ⇒ 整条被静默跳过 ⇒ sat 恒 True ⇒
    15 行标 ❌ 的行被误报「其实满足全部公理」。复合式必须真算。
    """
    toks = re.findall(r"->|[¬!~∧&∨|()→]|[A-Za-z_][A-Za-z0-9_]*", expr)
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None

    def take():
        t = peek()
        pos[0] += 1
        return t

    def atom():
        t = take()
        if t == "(":
            v = imp()
            if take() != ")":
                raise ValueError("括号不匹配")
            return v
        if t in ("¬", "!", "~"):
            return not atom()
        if t and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", t):
            if t not in env:
                raise _Unknown(t)
            return env[t]
        raise ValueError("无法解析 token: %r" % (t,))

    def conj():
        v = atom()
        while peek() in ("∧", "&"):
            take()
            v = atom() and v
        return v

    def disj():
        v = conj()
        while peek() in ("∨", "|"):
            take()
            v = conj() or v
        return v

    def imp():
        v = disj()
        if peek() in ("→", "->"):
            take()
            r = imp()
            return (not v) or r
        return v

    val = imp()
    if pos[0] != len(toks):
        raise ValueError("残余 token: %r" % (toks[pos[0]:],))
    return val


def main():
    txt = SRC.read_text(encoding="utf-8")
    fails = []
    checked = 0
    for cid, body in parse_blocks(txt).items():
        if '"truth_table": True' not in body:
            continue
        pm = re.search(r'"symbols":\s*\{(.*?)\}', body, re.S)
        if not pm:
            continue
        vars_ = re.findall(r'"([A-Za-z_][A-Za-z0-9_]*)":', pm.group(1))
        axm = re.search(r'"axioms":\s*\[(.*?)\]', body, re.S)
        axioms = re.findall(r'"([^"]+)"', axm.group(1)) if axm else []
        rows = re.findall(r'\{"cells":\s*\[(.*?)\],\s*"mark":\s*"([^"]*)"\}', body, re.S)
        if not rows:
            continue
        # 表头：最后一列是「满足」，之前是变量与蕴含式列
        hdr = [c.strip().strip('"') for c in rows[0][0].split(",")]
        for raw, mark in rows[1:]:
            cells = [c.strip().strip('"') for c in raw.split(",")]
            if len(cells) != len(hdr):
                fails.append(f"{cid}: 行宽 {len(cells)} ≠ 表头 {len(hdr)}")
                continue
            env = {}
            for h, c in zip(hdr, cells):
                if h in vars_:
                    env[h] = tf(c)
            # 逐列验算蕴含式
            for h, c in zip(hdr, cells):
                m = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)\s*→\s*([A-Za-z_][A-Za-z0-9_]*)", h)
                if not m:
                    continue
                L, R = m.group(1), m.group(2)
                if L not in env or R not in env:
                    continue
                want = (not env[L]) or env[R]
                got = c.strip()
                if got == "—":
                    fails.append(f"{cid}: 列 {h} 在 {mark or '行'} 写「—」，"
                                 f"但 F→T 有定值（应为 T）")
                elif got in ("T", "F") and tf(got) != want:
                    fails.append(f"{cid}: 列 {h} = {got} 应为 {'T' if want else 'F'}"
                                 f"（{L}={'T' if env[L] else 'F'}, {R}={'T' if env[R] else 'F'}）")
                checked += 1
            # 公理满足性：复合布尔式真算；不可判定的公理（含未指派变量/中文命题）
            # 跳过。若**一条都判不了** ⇒ 不据「未判定」判 ✅/❌（防假红，判据 29ey·补4）。
            sat = True
            known = 0
            for ax in axioms:
                a = ax.split(":", 1)[-1].strip()
                try:
                    val = _eval_bool(a, env)
                except _Unknown:
                    continue
                except Exception:
                    continue
                known += 1
                if not val:
                    sat = False
            # ⚠️ 只有**全部公理都可判定**时，才能断言「满足全部公理」；
            #    含中文命题等不可判定公理时，❌ 行可能只被未判定的公理约束 ⇒ ⛔ 不判假红。
            #    （✅ 行反向仍查：只要有一条可判定公理不满足就报。）
            complete = (known == len(axioms))
            if mark.startswith("✅") and not sat:
                fails.append(f"{cid}: 标 ✅ 的行按公理并不满足")
            if mark.startswith("❌") and sat and complete:
                fails.append(f"{cid}: 标 ❌ 的行其实满足全部公理")
    print(f"真值表列验算 = {checked} 格")
    if fails:
        print(f"⛔ TRUTH_TABLE FAIL（{len(fails)}）")
        for f in fails:
            print("   " + f)
        return 1
    print("TRUTH_TABLE PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
