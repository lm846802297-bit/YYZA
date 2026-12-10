# -*- coding: utf-8 -*-
"""check_style_canon_parity.py —— 「设定集口径」与「机器判据」的一致性护栏（判据 35canon · 2026-10-29）

═══ 为什么要有这条器 ═══
2026-10-29 本轮暴露了**结构性风险**：判据的「依据」写在检查器自己的注释里，
权威设定（《角色设定集》）里没有对应表述 ⇒ 我按本表「内心吐槽、说书人插话」
**自行推出**「香月＝书面雅」，写进 MEMORY_DETAIL，又被 docstring 抄去当依据，
形成 **笔记 → 判据 → 再引笔记** 的自我引用闭环。结果判据禁 `挺`／`特别`，
而**原作者本人**在旁白里各用了 2／5 处 ⇒ 真旁白被判违规。

⇒ 本条器把「设定集里的口径」与「检查器里的词表／规则」**绑成可机检的一对**：
  任何一侧单方面改动，另一侧立刻报红。防的不是错字，是**判据失去权威依据**。

═══ 覆盖范围（2026-10-29 扩 · 主人指示）═══
设计成**表驱动**：新增一条口径 → 往 `CANON_RULES` 加一行即可，⛔ 不改判定逻辑。

  R1 旁白用词         设定集 §一·补    ↔  `COLLOQ` 正则
     · 「允许」词不得命中；「仍禁」字面量与「前缀+褒贬」组合必须命中
  R2 NPC 语气词       设定集 §一·补2   ↔  `MOOD` 字面量（逐字相等）
  R3 NPC 下限表       设定集 §一·补2   ↔  每行须有比例或「不要求」
  R4 角色硬禁（新增） 设定集 §一·补2   ↔  **设定集声明了硬禁就必须有机器判据**
     —— 这是本轮发现的**反向缺口**：设定集写着「麦卡托 ⛔ 破折号抒情、⛔ 哲思式收尾」
        是**硬禁**，而 `check_my_text_style.py` **一条对应对判据都没有**
        （grep `破折号|哲思` 零命中）⇒ 有规定、没执行。
        ⚠️ 本条器**只校验「有无判据」**，不实现该判据本身
           （判据实现需另行取证：实测麦卡托 384 条邻域引语中 14 条含 `——`（4%），
            但**全部是同位语/插入语**（「凶手——木更津君的同谋」），⛔ 不是抒情
            ⇒ 简单「有破折号即红」会把 14 条真台词判错，必须先定「抒情」的可判形态）。

═══ 断言（分组）═══
 A. 《角色设定集》口径节都在位
 B. R1 旁白 ↔ COLLOQ 双向一致（允许的放行、仍禁的判红）
 C. R2 语气词串与 MOOD 逐字相等
 D. R3 每人下限在表里（堀井／畝傍 是本器存在的理由：原比例最低）
 E. R4 **声明了硬禁就必须有判据**：设定集里标 ⛔ 的角色项，须在检查器里找到对应规则名；
    未实现 ⇒ 报 RED 并点名「哪条声明无判据」（⚠️ 可经 `DECLARED_GAPS` 显式豁免，
    但豁免必须带**理由与取证日期**，⛔ 不许静默放行）

⛔ 本器只读不写，不 import 检查器整器（避开模块级副作用：它会打印扫描结果）。
退出码：0 全绿 ｜ 1 口径不一致或有声明无判据 ｜ 3 环境不满足
用法：python tools/check_style_canon_parity.py [--json]
"""
import io
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CANON = os.path.join(ROOT, "脚本", "角色设定", "有翼之暗_角色设定集.md")
STYLE = os.path.join(ROOT, "tools", "check_my_text_style.py")

OK, RED, ENV = 0, 1, 3

# ── R1：旁白用词（设定集「允许」/「仍禁」 ↔ COLLOQ）────────────────────
CANON_ALLOW = ["特别", "挺", "相当", "颇为", "极"]
CANON_BAN_LITERAL = ["超级"]
CANON_BAN_PATTERN = [("巨", "好"), ("巨", "贵"), ("超", "好"), ("贼", "快"), ("巨", "可怕")]

# ── R2：NPC 语气词（须与 check_my_text_style.MOOD 逐字相等）─────────────
MOOD_STR = "啊吧嘛啰哪呢啦呀哦嗯哟"

# ── R3：每人下限（堀井/畝傍 原比例最低，最易被统一阈值误伤）─────────────
LOWER_BOUND_ROLES = ("堀井刑警", "畝傍")

# ── R4：设定集声明「硬禁」的角色项，检查器里必须找得到对应规则 ──────────
#   口径：设定集里该行出现 "⛔" 且同一行出现这些关键词 ⇒ 视为一条硬禁声明。
#   check 列＝检查器里应出现的规则标识（正则片段）；未命中即 RED。
#   ⚠️ 已知未实现项写进 DECLARED_GAPS（含理由＋取证日期），⛔ 不许静默放行。
HARD_BANS = [
    ("麦卡托", "破折号抒情", r"破折号"),
    ("麦卡托", "哲思式收尾", r"哲思"),
]
DECLARED_GAPS = {
    # (角色, 禁令): (取证日期, 为何暂不实现)
    ("麦卡托", "破折号抒情"):
        ("2026-10-29",
         "实测麦卡托 384 条邻域引语中 14 条含 `——`（4%），但**全部是同位语/插入语**"
         "（「凶手——木更津君的同谋」「证人——香月君」）⇒ 简单「有破折号即红」会误判这 14 条。"
         "须先定「抒情」的可判形态（如：破折号前为情绪形容词 / 破折号后无实指对象）再落地。"),
    ("麦卡托", "哲思式收尾"):
        ("2026-10-29",
         "「哲思」无客观形态，无法正则化。可用近似口径「长句（≥15 字）末尾带抽象名词且无语气词」，"
         "但需先量化原作基线（实测麦卡托长句无语气词 174/384＝45%），否则又是拿阈值误伤。"),
}


def _grab_pattern(src, name):
    m = re.search(r'^%s\s*=\s*re\.compile\(\s*(r?"(?:[^"\\]|\\.)*"(?:\s*\n\s*r?"(?:[^"\\]|\\.)*")*)\s*\)'
                  % name, src, re.M)
    if not m:
        return None
    parts = re.findall(r'r?"((?:[^"\\]|\\.)*)"', m.group(1))
    return "".join(parts)


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return OK
    as_json = "--json" in sys.argv

    for p in (CANON, STYLE):
        if not os.path.exists(p):
            print("ENV: 缺文件 %s" % p)
            return ENV

    canon = io.open(CANON, encoding="utf-8", errors="replace").read()
    style = io.open(STYLE, encoding="utf-8", errors="replace").read()

    print("=" * 78)
    print("设定集口径 × 机器判据 · 一致性护栏（判据 35canon）")
    print("=" * 78)

    problems = []

    # ---- A ----
    for name, key in (("§一·补 旁白用词口径", "一·补 · 旁白用词口径"),
                      ("§一·补2 NPC 用词边界", "一·补2 · NPC 台词用词边界")):
        if key in canon:
            print("✅ A: %s 存在" % name)
        else:
            problems.append("A: 设定集缺 %s" % name)
            print("❌ A: 设定集缺 %s" % name)

    # ---- B ----
    colloq_pat = _grab_pattern(style, "COLLOQ")
    if colloq_pat is None:
        print("ENV: 抠不到 COLLOQ 定义")
        return ENV
    try:
        COLLOQ = re.compile(colloq_pat)
    except re.error as e:
        print("ENV: COLLOQ 编译失败 %r" % (e,))
        return ENV

    print("\n-- B. R1 旁白口径 ↔ COLLOQ --")
    for w in CANON_ALLOW:
        if COLLOQ.search(w):
            problems.append("B: 设定集「允许」%r，但 COLLOQ 会命中 ⇒ 冲突" % w)
            print("  ❌ 允许 %-4s 却命中" % w)
        else:
            print("  ✅ 允许 %-4s 放行" % w)
    for w in CANON_BAN_LITERAL:
        if not COLLOQ.search(w):
            problems.append("B: 设定集「仍禁」%r，但 COLLOQ 不命中 ⇒ 失效" % w)
            print("  ❌ 仍禁 %-4s 却不命中" % w)
        else:
            print("  ✅ 仍禁 %-4s 判红" % w)
    for a, b in CANON_BAN_PATTERN:
        probe = a + b
        if not COLLOQ.search(probe):
            problems.append("B: 设定集「仍禁」%s+褒贬，COLLOQ 不命中（探针 %r）" % (a, probe))
            print("  ❌ 仍禁 %-8s 不命中（探针 %r）" % (a + "+褒贬", probe))
        else:
            print("  ✅ 仍禁 %-8s 判红（探针 %r）" % (a + "+褒贬", probe))

    # ---- C ----
    print("\n-- C. R2 NPC 语气词 ↔ MOOD --")
    mood = re.search(r'^MOOD\s*=\s*"([^"]*)"', style, re.M)
    if not mood:
        print("ENV: 抠不到 MOOD")
        return ENV
    if mood.group(1) == MOOD_STR:
        print("  ✅ 逐字相等：%s" % MOOD_STR)
    else:
        problems.append("C: 设定集 %r ≠ MOOD %r" % (MOOD_STR, mood.group(1)))
        print("  ❌ 不一致：设定集 %r ／ MOOD %r" % (MOOD_STR, mood.group(1)))
    if MOOD_STR not in canon:
        problems.append("C: 设定集找不到语气词串 %r" % MOOD_STR)
        print("  ❌ 设定集找不到该串")

    # ---- D ----
    print("\n-- D. R3 每人下限 --")
    for nm in LOWER_BOUND_ROLES:
        row = [l for l in canon.splitlines() if l.startswith("|") and nm in l]
        good = [l for l in row if ("不要求" in l or re.search(r'\d+%', l))]
        if good:
            print("  ✅ %-6s 有显式下限" % nm)
        else:
            problems.append("D: %s 缺显式下限" % nm)
            print("  ❌ %-6s 缺显式下限" % nm)

    # ---- E（新增）：声明了硬禁就必须有判据 ----
    print("\n-- E. R4 硬禁声明 ↔ 检查器规则（防「有规定、没执行」）--")
    # 🔴 2026-10-29 修：设定集里 ⛔ 子项与角色名**不在同一行**（角色在条目首行、
    #   ⛔ 项在其后的缩进行）⇒ 原先按「行」判会永远「跳过」＝断言空转（判据 35ny 族）。
    #   改为按**编号条目块**切分，在块内找 role + ⛔ + ban 三要素。
    _m2 = re.search(r'一·补2 · NPC 台词用词边界(.*?)\n---\n\n## 二、', canon, re.S)
    _body2 = _m2.group(1) if _m2 else ''
    _items = re.split(r'\n(?=\d+\.\s)', _body2)
    _n_decl = 0
    for role, ban, must in HARD_BANS:
        declared = any((role in it) and ("⛔" in it) and (ban in it) for it in _items)
        if declared:
            _n_decl += 1
        if not declared:
            print("  ○ %s · %s：设定集未声明硬禁，跳过" % (role, ban))
            continue
        implemented = re.search(must, style) is not None
        if implemented:
            print("  ✅ %s · %s：设定集已声明 且 检查器有对应规则（%r）" % (role, ban, must))
            continue
        gap = DECLARED_GAPS.get((role, ban))
        if gap:
            print("  🟡 %s · %s：设定集已声明硬禁，但**检查器无判据** —— 已登记为已知缺口" % (role, ban))
            print("      登记日 %s ｜ 理由：%s" % (gap[0], gap[1][:70] + "…"))
            continue
        problems.append("E: 设定集声明硬禁「%s·%s」，检查器却无对应规则（%r 未命中）"
                        "⇒ 有规定没执行" % (role, ban, must))
        print("  ❌ %s · %s：声明了硬禁却没有判据" % (role, ban))

    # E 组空转断言（判据 35ny）：一条声明都没扫到 ⇒ 匹配口径坏了，不许静默通过
    print("     （声明面自检：HARD_BANS %d 条中，设定集实际声明 %d 条）"
          % (len(HARD_BANS), _n_decl))
    if HARD_BANS and _n_decl == 0:
        problems.append("E: 一条硬禁声明都没扫到 ⇒ E 组空转（匹配口径坏了）")

    print("\n" + "-" * 78)
    if problems:
        for p in problems:
            print("❌ " + p)
        print("RESULT: FAIL（%d 条）" % len(problems))
        if as_json:
            print(json.dumps({"result": "FAIL", "problems": problems}, ensure_ascii=False))
        return RED
    n_gap = len(DECLARED_GAPS)
    print("RESULT: PASS（A 口径节在位／B 旁白↔COLLOQ／C NPC↔MOOD／D 下限表／"
          "E 硬禁声明均有判据或已登记缺口 %d 条）" % n_gap)
    if as_json:
        print(json.dumps({"result": "PASS", "declared_gaps": n_gap}, ensure_ascii=False))
    return OK


if __name__ == "__main__":
    sys.exit(main())
