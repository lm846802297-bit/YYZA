# -*- coding: utf-8 -*-
"""check_namemap_write.py —— 「改写 Ren'Py namemap」门禁（2026-10-28 新建）。

⭐⭐ 治什么（真实失效形态，⛔ 不是理论风险）：
   Ren'Py 的 `renpy.game.script.namemap` 把 **label 名 → AST 节点**。改它等于改「某个 label 指向哪段代码」。

   2026-10-28 实证（`_corridor_probe.rpy:49-53` 原代码）：
       _cbk_nm = renpy.game.script.namemap
       _cbk_nm["start"] = _cbk_nm["_cbk_probe_label"]
   —— 在 `init python` 里**无条件**执行、**没有任何 armed 门控**。
   一旦有人在跳过主菜单的环境里跑（`RENPY_SKIP_MAIN_MENU=1` 等），
   `start` 已被改成探针 label ⇒ 游戏**直接进探针、跑完 renpy.quit()** ⇒ **玩家根本进不去游戏**。

   ⚠️ 2026-11-01 订正：本行原文写「本项目 `RENPY_SKIP_MAIN_MENU` 恰好无效」——**该说法是错的**。
      判据 35jx（2026-10-30 读 SDK `00start.rpy:300`）＋ 2026-11-01 A/B 实测均证明
      **存在即跳过**。⇒ 上段那个危害**是活的**，⛔ 不是运气兜着。
      （当前仓内无 namemap 写入、本器 PASS ⇒ 无实际损害；但凡加回一处，玩家就真进不去游戏。）
   ⇒ 危害等级远高于「探针失效」（那是开发者看不到结果；这是玩家进不了游戏）。

本器判据（⛔ 不猜，三条都按「写入」定义）：
   ① `namemap["x"] = ...` 形态（排除 `==` 比较）
   ② `namemap.update(...)` / `.pop(...)` / `.clear(...)` / `.setdefault(...)`
   ③ 先 `_nm = ...namemap` 再 `_nm["x"] = ...` 的**别名写入**（本条最容易漏）
   ⛔ **只读用法不算**：`namemap.get(...)` / `X in namemap` 是查询，完全正常
      （`_search_probe` 有 5 处这种，用于「label 是否存在」断言）。

🔴 退出码语义（判据 35pe/35pd）：
     rc=0 ＝ 无 namemap 写入（PASS）
     rc=1 ＝ 存在写入（逐条点名 文件:行号 ＋ 形态 ＋ 是否加门控）
     rc=2 ＝ 扫描面为空（.rpy 0 个 ⇒ 不可信；判据 35ny）

⚠️ 口径：
   · 「加了门控的写入」也**照样报**，但标注 `[已门控]` 让复核者知道风险较低。
     ⛔ 不因为「有门控」就放行 —— 门控写错（如 env 名拼错）等于没门控。
   · 注释行一律跳过（迁移说明里会出现 `namemap["start"]` 字样）。
   · 本器**不判**「该不该改 namemap」，只判「有没有改」。

⛔ 只读：不写盘、不改任何文件。`--game` 仅用于阳性对照。
"""
import argparse
import glob
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _nm_scan  # 两套引擎（AST 精确 / 正则回退），判据见该库 docstring
DEFAULT_GAME = os.path.join(REPO, "YYZA", "game")

# 别名声明：`_nm = ...namemap`
RE_ALIAS_DEF = re.compile(r'''^\s*(\w+)\s*=\s*[^\n]*\bnamemap\b''')
# 门控迹象（用于标注，⛔ 不作为放行依据）
RE_GATE = re.compile(r'''if\s+.*(?:environ|_armed|enabled|getenv)''')
# 只读查询（仅用于统计读数，⛔ 不作为违规）
RE_READ = re.compile(r'''namemap\.get\(| in namemap|not in namemap|namemap\)|namemap\]''')


def main():
    ap = argparse.ArgumentParser(description="改写 Ren'Py namemap 门禁")
    ap.add_argument("--game", default=DEFAULT_GAME)
    ap.add_argument("--max-print", type=int, default=40)
    args = ap.parse_args()

    game = os.path.abspath(args.game)
    print("=" * 78)
    print("check_namemap_write —— 改写 Ren'Py namemap（会让玩家进不去游戏）")
    print("=" * 78)
    print("扫描面: %s" % game)

    if not os.path.isdir(game):
        print("\n❌ 目录不存在 ⇒ 扫描面为空，不可信（判据 35ny）")
        print("=" * 78)
        return 2

    files = sorted(glob.glob(os.path.join(game, "**", "*.rpy"), recursive=True))
    if not files:
        print("\n❌ 找不到任何 .rpy ⇒ 扫描面为空，不可信")
        print("=" * 78)
        return 2

    print("扫描 %d 个 .rpy" % len(files))

    # 第一遍：收集别名变量名（跨文件也算，保守）
    aliases = set()
    for f in files:
        try:
            t = io.open(f, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for line in t.split("\n"):
            if line.strip().startswith("#"):
                continue
            m = RE_ALIAS_DEF.match(line)
            if m:
                aliases.add(m.group(1))

    RE_ALIAS_WRITE = re.compile(
        r'''\b(?:%s)\s*\[[^\]]*\]\s*=(?!=)''' % "|".join(re.escape(a) for a in aliases)
    ) if aliases else None

    hits = []
    reads = 0
    ast_blocks = regex_blocks = 0
    ast_files = regex_files = 0

    for f in files:
        rel = os.path.relpath(f, game).replace("\\", "/")
        try:
            text = io.open(f, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        lines = text.split("\n")

        # ── 引擎 1：AST（精确，认复合赋值 += |= 等）──
        #   ⚠️ `.rpy` 不一定是纯 Python（有 Ren'Py 语句）⇒ 整文件 parse 常失败。
        #   ⇒ 只切出 `init python:` 块（及其缩进体）喂给 AST；失败再回退正则。
        #   🔴 2026-11-06 修射程：⛔ 不能「有一个块能解析 ⇒ continue 整文件」——
        #      label 里的 `$ namemap[...] = ...` 不在 init 块内，会被整段吞掉。
        #      实测：AST 修好后真仓「只读查询」从 5 掉到 0（`_search_probe.rpy` 的 5 处
        #      都在 label 内），即射程被 AST 吃掉。现改为**按块覆盖**：AST 只认领
        #      init 块的行，其余行一律由正则兜底。
        ast_covered = set()
        ast_hits = []
        m_init = list(re.finditer(r"(?m)^init\s+python\s*:", text))
        for mi in m_init:
            # 取该 init python 的缩进体
            tail = text[mi.end():]
            blk_lines = []
            for raw in tail.split("\n")[1:]:
                if raw.strip() and not raw.startswith(" ") and not raw.startswith("\t"):
                    break
                blk_lines.append(raw)
            blk = "\n".join(blk_lines)
            if not blk.strip():
                continue
            init_line = text[:mi.end()].count("\n") + 1
            try:
                for ln0, form, sym in _nm_scan.scan_ast(blk, aliases):
                    # 行号换算：init 行号 + 块内偏移（scan_ast 已按「init 下一行为 1」加 1）
                    ast_hits.append((init_line + ln0 - 1, form, sym))
            except SyntaxError:
                regex_blocks += 1
                continue
            ast_blocks += 1
            for k in range(1, len(blk_lines) + 1):
                ast_covered.add(init_line + k)
        if ast_covered:
            ast_files += 1
        if len(ast_covered) < len(lines):
            regex_files += 1

        for ln, form, sym in ast_hits:
            s = lines[ln - 1].strip() if 0 < ln <= len(lines) else ""
            gated = any(RE_GATE.search(lines[k]) for k in range(max(0, ln - 13), ln))
            hits.append((rel, ln, s[:92], form, gated))

        # ── 引擎 2：正则（覆盖 AST 没认领的行）──
        for i, line in enumerate(lines, 1):
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if i in ast_covered:
                # 该行已由 AST 精确判过写入；这里只补只读读数（⛔ 不重复计写入）
                if RE_READ.search(s):
                    reads += 1
                continue
            forms = _nm_scan.scan_regex(line, tuple(aliases))
            if forms:
                if RE_ALIAS_WRITE and RE_ALIAS_WRITE.search(line):
                    forms.append("**别名写入**")
                gated = any(RE_GATE.search(lines[k]) for k in range(max(0, i - 13), i))
                hits.append((rel, i, s[:92], " + ".join(forms), gated))
                continue
            if RE_READ.search(s):
                reads += 1

    print("\n① 统计")
    print("   namemap **写入** %d 处 ｜ 只读查询 %d 处（⛔ 不报，属正常断言用法）"
          % (len(hits), reads))
    print("   引擎：AST 覆盖 init 块 %d 个（解析失败回退 %d 个）｜其余行正则兜底（%d 个文件含非块区）"
          % (ast_blocks, regex_blocks, regex_files))
    if aliases:
        print("   别名变量（会被检查）: %s" % "、".join(sorted(aliases)))

    if hits:
        print("\n② 写入点（❌ 必须复核：这会让 label 指向被篡改 ⇒ 玩家可能进不去游戏）")
        for rel, ln, s, form, gated in hits[: args.max_print]:
            tag = "[已门控]" if gated else "**[无门控]**"
            print("   ❌ %s:%d %s" % (rel, ln, tag))
            print("        形态: %s" % form)
            print("        代码: %s" % s)
        if len(hits) > args.max_print:
            print("   … 其余 %d 处略" % (len(hits) - args.max_print))
        print("\n   ⇒ 正确做法（2026-10-28 `_corridor_probe` 已按此修）：")
        print("      ① 加 armed 门控（env／flag），⛔ 不要无条件执行；")
        print("      ② ⛔ 不再改 namemap，改挂 `label splashscreen`（`_voice_probe.rpy` 内）；")
        print("      ③ 该模式判据依据见 `_voice_probe.rpy` 文件头（判据 35mx）。")

    print("\n" + "=" * 78)
    if hits:
        print("OVERALL: FAIL  （namemap 写入 %d 处 · 其中未门控 %d 处）"
              % (len(hits), sum(1 for h in hits if not h[4])))
        print("=" * 78)
        return 1
    print("OVERALL: PASS  （namemap 写入 0 处 · 只读查询 %d 处属正常）" % reads)
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
