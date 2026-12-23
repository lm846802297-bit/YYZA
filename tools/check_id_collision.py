#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_id_collision.py —— 编号撞名检查器（2026-10-10 新增）

【为什么需要它】
本项目有**多套编号空间**且**互相极易混同**，历史上已踩 ≥5 次（MEMORY 明确记载）：

  · **H 两套**：`H01`–`H60`（两位补零＝现象层 Flag，`data/clues.rpy` `CLUES_H`）
              vs `H1`–`H20`（不补零＝外部替代假说，`data/solution_proofs.rpy`）
              —— `H1` 与 `H01` 肉眼与 grep 都极易混同（圣经 §28.1b 已立正式警告）
  · **P 三套**：`P1–P15`（U-1 现象编号，伪解答库）
              vs `P1–P12`＋`P5-b`（剧情解系列）
              vs `A-P-A1`～`A-P-G3`（外部伪解答全谱）／`AP-*`（实装卡 ID）
  · **R 两套**：`R01`–`R32`（线索钥匙，`clues.rpy`）
              vs `R1–R3`（文件 26 的守格标记，见 §26.7.2）
  · **D 两套**：`D-##`（裁定号）vs `D-01`（解答模式号，`solution_cards.pattern_id`）
  · **M 两套**：`M-##`（裁定/条目号）vs `M-01`（解答模式号）

【检查项】
  IC-1  同一文件内「补零 / 不补零」同号并存（如 `H1` 与 `H01` 同现）⇒ 极易读错
  IC-2  同一文件内同一 ID 被定义为**两个不同含义**（如 `KG_mitsue_010` 重复）
  IC-3  跨文件：某 ID 在一处是 A 类、在另一处被当 B 类使用（需人工确认，故只提示）
  IC-4  同名 ID 在注册表中出现多次定义
  IC-5  🔴 store 槽位冲突：`default X`／`define X`（数据变量）与 `def X(`（函数）同名
        —— 游戏开局 default **无条件覆盖** store 同名槽位（SDK renpy/ast.py:2589
        `if start or ...: d[self.varname] = <默认值>`），函数被顶掉 ⇒ 全会话期
        `'str' object is not callable`。实测 P0（2026-10-17）：`nohu_place` 双定义
        ⇒ DLC 地图屏必崩（runtime 探针 screen_sweep 复现；改数据侧为
        `nohu_cur_place` 修复）。射程＝default/define ↔ def（screen 名走
        store.screens、与 def 不冲突，⛔ 不在射程）。

【用法】
    python tools/check_id_collision.py          # 全量
    python tools/check_id_collision.py -v       # 附证据
退出码：0 = 通过；1 = 有 IC-2/IC-5（硬错）；2 = 仅 IC-1/IC-3（提示）
"""
import io
import os
import re
import sys
from collections import defaultdict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
G = os.path.join("YYZA", "game")


def _read(p):
    p = p if os.path.isabs(p) else os.path.join(ROOT, p)
    if not os.path.exists(p):
        return None
    with io.open(p, "r", encoding="utf-8", errors="replace", newline="") as f:
        return f.read().replace("\r\n", "\n")


def _line_of(t, pos):
    return t[:pos].count("\n") + 1


def _all_rpy():
    out = []
    for r, d, fs in os.walk(G):
        d[:] = [x for x in d if x not in (".git", "__pycache__")]
        for f in fs:
            if f.endswith(".rpy"):
                p = os.path.join(r, f)
                t = _read(p)
                if t is not None:
                    out.append((os.path.relpath(p, ROOT).replace("\\", "/"), t))
    return out


# ============================================================================
# IC-1：补零 / 不补零 同号并存
# ============================================================================
ZERO_PAD_FAMILIES = ("H", "R", "U")


def _strip_comments(t):
    """⛔ 排除注释行——注释里引卡号（`U3-G8`）是常见写法，不是定义。"""
    out = []
    for ln in t.split("\n"):
        s = ln.lstrip()
        if s.startswith("#"):
            out.append("")            # 注释行清空（保行号）
        else:
            # 去掉行尾注释（⛔ 不处理字符串内 #，保守起见只在 ` # ` 处切）
            out.append(ln.split(" # ")[0])
    return "\n".join(out)


def check_ic1(files, verbose=False):
    """在同一文件内，若 `H01` 与 `H1` 同时出现 ⇒ 报告（极易读错）。

    🔴 收紧（2026-10-10 实测后）——⛔ 三类假阳性必须排除：
      ① **注释行**：注释里引卡号（`U3-G8`／`R1=C`）是常见写法，不是定义
      ② **字段值**：`case="U1"` 里的 `U1` 是值不是 ID
      ③ **复合 ID 的一部分**：`U3-G8` 中的 `U3`
    判据（保守）：只统计**非注释行**上、**不是字段值**、**后面不紧跟 `-`/数字**的裸编号。
    """
    issues = []
    for rel, t in files:
        clean = _strip_comments(t)
        # 去掉字段值形态：case="U1" / fam="A" / layer="L1"
        clean = re.sub(r'(?:case|fam|unit|layer)\s*=\s*"[^"]*"', "", clean)
        # ⛔ 去掉 Unicode 转义（`\U0001F300` 会被误当 U0001）与正则字符类里的码点
        clean = re.sub(r"\\U[0-9A-Fa-f]{8}", "", clean)
        clean = re.sub(r"\\u[0-9A-Fa-f]{4}", "", clean)
        for fam in ZERO_PAD_FAMILIES:
            padded, bare = {}, {}
            # 判据：编号必须**独立成词**——后面不接数字/`-`/`_`，前面不接字母数字/`\`
            for m in re.finditer(r"(?<![A-Za-z0-9_\\])%s(\d+)(?![0-9A-Za-z_\-])" % fam, clean):
                num = m.group(1)
                ln = clean[:m.start()].count("\n") + 1
                if len(num) >= 2 and num[0] == "0":
                    padded.setdefault(num, []).append(ln)
                elif len(num) == 1:
                    bare.setdefault(num, []).append(ln)
            both = {p for p in padded if p.lstrip("0") in bare and p.lstrip("0")}
            for p in sorted(both):
                b = p.lstrip("0")
                issues.append({
                    "kind": "IC-1", "file": rel, "family": fam,
                    "padded": fam + p, "bare": fam + b,
                    "lines_padded": sorted(set(padded[p]))[:6],
                    "lines_bare": sorted(set(bare[b]))[:6],
                    "reason": "%s 内 `%s`(%d 处) 与 `%s`(%d 处) **同号并存**"
                              % (rel, fam + p, len(set(padded[p])), fam + b, len(set(bare[b]))),
                })
    return issues


# ============================================================================
# IC-2 / IC-4：同一 ID 重复定义
# ============================================================================
def check_ic2(files, verbose=False):
    """找**顶层 ID 键**的重复定义，同一文件内同 ID 出现 >1 次 ⇒ 硬错。

    🔴 关键：⛔ 不能把字典**字段名**（`gate`／`proof`／`quiz`／`left_record`…）
    当 ID —— 它们在不同条目里重复出现是**正常的**。

    判据（保守，宁漏不误报）：
      ① 键名形如编号式 ID：`H01`/`R01`/`U01`/`KG_xxx_NNN`/`P-P9`/`AP-X1`；
         QA216：卡号允许全角括号变体 `P-P5（P5-b）` 与鸦 DLC `C1-` 域，⛔ 不被窄正则静默漏掉；
      ② 或键名在同文件内**出现在不同顶层容器**里（缩进 ≤4）。
    """
    ID_PAT = re.compile(
        r'"('
        r'(?:H|R|U)\d{2,3}'          # H01 / R32 / U135
        r'|[A-Z]{1,4}_[A-Za-z]+_\d{2,3}'   # KG_mitsue_010
        r'|(?:P-P|AP-|U\d-|C1-)[A-Za-z0-9\-]+(?:（[^"）]+）)?' # P-P9 / P-P5（P5-b） / AP-X1 / U2-P13 / C1-A1
        r')"\s*:\s*(?:dict\(|\{)')
    issues = []
    for rel, t in files:
        defs = defaultdict(list)
        for m in ID_PAT.finditer(t):
            defs[m.group(1)].append(_line_of(t, m.start()))
        for k, lns in sorted(defs.items()):
            if len(lns) > 1:
                issues.append({
                    "kind": "IC-2", "file": rel, "id": k, "lines": lns,
                    "reason": "%s 内 `%s` 被**定义 %d 次**（行 %s）——"
                              "后定义会覆盖前定义，或其中一处是笔误"
                              % (rel, k, len(lns), ", ".join(str(x) for x in lns)),
                })
    return issues


# ============================================================================
# IC-3：跨命名空间同号（提示级）
# ============================================================================
def check_ic3(verbose=False):
    """跨文件：同一 ID 在两处被赋予不同语义（抽样判据＝同名 → 不同 title/name）。"""
    issues = []
    # 线索注册表
    clues = _read(os.path.join(G, "data", "clues.rpy")) or ""
    clue_ids = set(re.findall(r'"(H\d{2}|R\d{2}|U\d{2})"\s*:\s*dict\(', clues))
    # proof 表（外部假说 H1–H20 不补零）
    proofs = _read(os.path.join(G, "data", "solution_proofs.rpy")) or ""
    # QA216：solution_proofs.rpy 用 `dict(` 而非 `{`——旧正则恒 0 条，IC-3 空转
    proof_ids = set(re.findall(r'"(H\d{1,2})"\s*:\s*(?:dict\(|\{)', proofs))
    # 撞名：H1..H20 同时出现在两表
    both = sorted(clue_ids & proof_ids)
    if both:
        issues.append({
            "kind": "IC-3", "ids": both,
            "reason": "`%s` 同时出现在线索注册表（`clues.rpy`，补零系）与 proof 表"
                      "（`solution_proofs.rpy`，不补零系）——若数值相同则**是撞名**；"
                      "若前者是 H01 系、后者是 H1 系则**仅是字面巧合**（需人工确认）"
                      % ", ".join(both),
        })
    # N## vs N# （节点号）
    if verbose:
        print("  · clues.rpy 中 %d 个 H/R/U 号；proofs 中 %d 个 H 号"
              % (len(clue_ids), len(proof_ids)))
        print("  · 交集（疑撞名）: %s" % (both or "无"))
    return issues


# ============================================================================
# IC-5：store 槽位冲突（default/define 数据变量 ↔ def 函数 同名）
# ============================================================================
# 🔴 2026-10-17 新增（实测 P0：nohu_place 双定义 ⇒ DLC 地图屏 TypeError 必崩）。
# 机制：Ren'Py 游戏开局 default 无条件覆盖 store 同名槽位（SDK renpy/ast.py:2589
#   `if start or (varname not in ever_been_changed): d[name] = <默认值>`）
#   ⇒ init 期 def 出来的函数被顶掉 ⇒ 该函数全会话期不可调用。
# 判据（保守）：
#   ① 只认**非注释行**上 `^\s*(?:default|define)\s+(\w+)\s*=` 与 `^\s*def\s+(\w+)\s*\(`
#   ② 两侧交集 ⇒ 硬错（⛔ 无「设计内」豁免——同名即崩，没有合法用例）
#   ③ 射程声明：`screen X` 走 store.screens 命名空间、与 def 不冲突，⛔ 不在射程；
#     跨文件 def-def 重复（静默覆盖）是**另一类**，未经实测不进本规则（35jg：判据
#     宽度落地前必须量测；本类落地前全库量测＝恰好 1 例，即 nohu_place）。
STORE_VAR_RE = re.compile(r'^\s*(?:default|define)\s+([A-Za-z_]\w*)\s*=', re.M)
STORE_DEF_RE = re.compile(r'^\s*def\s+([A-Za-z_]\w*)\s*\(', re.M)


def check_ic5(files, verbose=False):
    """default/define 数据变量与 def 函数同名 ⇒ 硬错（开局 default 无条件覆盖函数）。"""
    issues = []
    store_vars = defaultdict(list)   # name -> [(rel, line, kind)]
    store_defs = defaultdict(list)   # name -> [(rel, line)]
    for rel, t in files:
        clean = _strip_comments(t)
        for m in STORE_VAR_RE.finditer(clean):
            ln = clean[:m.start()].count("\n") + 1
            kind = clean[m.start():].split(None, 1)[0]
            store_vars[m.group(1)].append((rel, ln, kind))
        for m in STORE_DEF_RE.finditer(clean):
            ln = clean[:m.start()].count("\n") + 1
            store_defs[m.group(1)].append((rel, ln))
    for name in sorted(set(store_vars) & set(store_defs)):
        issues.append({
            "kind": "IC-5", "name": name,
            "vars": store_vars[name], "defs": store_defs[name],
            "reason": "store 槽位冲突：`%s` 既是 %s 又是 def 函数——开局 default/define "
                      "会**无条件覆盖**函数（SDK ast.py:2589）⇒ 该函数全会话期不可调用"
                      % (name,
                         "／".join(sorted({k for _, _, k in store_vars[name]}))),
        })
    return issues


# ============================================================================
def main():
    verbose = "-v" in sys.argv or "--verbose" in sys.argv
    print("=" * 74)
    print("编号撞名检查（check_id_collision.py）")
    print("=" * 74)

    files = _all_rpy()
    print("\n【取证】扫过 %d 个 .rpy" % len(files))

    print("\n" + "=" * 74)
    print("IC-1 补零 / 不补零 同号并存（提示级）")
    print("=" * 74)
    i1 = check_ic1(files, verbose)
    if not i1:
        print("  ✅ 无同号并存")
    for it in i1:
        print("  ⚠️ %s" % it["reason"])
        print("     `%s` 行：%s" % (it["padded"], ", ".join(str(x) for x in it["lines_padded"])))
        print("     `%s` 行：%s" % (it["bare"], ", ".join(str(x) for x in it["lines_bare"])))

    print("\n" + "=" * 74)
    print("IC-2/IC-4 同一 ID 重复定义")
    print("=" * 74)
    i2 = check_ic2(files, verbose)
    if not i2:
        print("  ✅ 无重复定义")
    for it in i2:
        print("  🔴 %s" % it["reason"])

    print("\n" + "=" * 74)
    print("IC-3 跨命名空间同号（提示级）")
    print("=" * 74)
    i3 = check_ic3(verbose)
    if not i3:
        print("  ✅ 无跨表同号")
    for it in i3:
        print("  ⚠️ %s" % it["reason"])

    print("\n" + "=" * 74)
    print("IC-5 store 槽位冲突（default/define ↔ def 同名 · 硬错）")
    print("=" * 74)
    i5 = check_ic5(files, verbose)
    if not i5:
        print("  ✅ 无 store 槽位冲突")
    for it in i5:
        print("  🔴 %s" % it["reason"])
        for rel, ln, kind in it["vars"]:
            print("     变量 %-6s %s:%d" % (kind, rel, ln))
        for rel, ln in it["defs"]:
            print("     函数 def        %s:%d" % (rel, ln))

    print("\n" + "=" * 74)
    hard = len(i2) + len(i5)
    print("结论：IC-1 %d 处（提示）／ IC-2 %d 处（硬）／ IC-3 %d 处（提示）／ IC-5 %d 处（硬）"
          % (len(i1), len(i2), len(i3), len(i5)))
    if hard:
        print("🔴 存在硬错（IC-2/IC-5）⇒ 退出码 1")
        print("=" * 74)
        return 1
    if i1 or i3:
        print("⚠️ 仅提示项（IC-1／IC-3 需人工确认）⇒ 退出码 2")
        print("=" * 74)
        return 2
    print("✅ 编号空间无撞名")
    print("=" * 74)
    return 0


if __name__ == "__main__":
    sys.exit(main())
