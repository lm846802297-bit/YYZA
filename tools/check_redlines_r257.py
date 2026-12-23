#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_redlines_r257.py —— R2／R5／R7 机器筛查器（2026-10-10 建 · 结构化版）。

⭐ 定位：**筛查器**——把「人工读全部」变成「人工读这 N 行」。检出的是**候选**。

用法：
    python tools/check_redlines_r257.py           # 跑全部
    python tools/check_redlines_r257.py r2 r5     # 只跑 R2+R5

━━ 判据来源（全部取自权威结构化数据，⛔ 不靠词表猜）━━
R2 驳回走现象层（C5）——扫卡库【反证（要点）】/【否证】段，
   反证行**必须含现象标记**（原作行号／Flag／卡片 ID 互引／物证物理词）；
   ⛔ 靠角色权威（「XX说不对」）＝违规；「设计内豁免」行豁免。
R5 乙型不写否证（C6）——**结构化**：读 `solution_proofs.rpy` 中 `kind="open"` 的 7 条
   （L2／L4／H10／H12／A-P-B5／A-P-D1／A-P-F6），其 `conclusion` **必须含开放标记**
   （开放／未决／未执行／不定论／待定／悬置…）；⛔ 若写成判定 ⇒ 违规。
R7 悬置不回收（C12）——**结构化**：读 `data/permanent_mysteries.rpy` 的
   `U_PERMANENT_MYSTERIES`（**8 条圣经留白**），扫剧本正文，筛出
   「同时含该悬置话题 ＋ 回收／解释词」的行（候选，供人工确认）。

⛔ 退出码：0＝零命中 ｜ 1＝有候选／**数据面违规**（含扫描面异常）

🔴 判据 29ey·补2（2026-10-26）＝堵一条**假绿通道**（普查 §三·12／13 落地）：
   旧 `check_r7()` 拿 `id` 当话题关键词扫剧本，判定是 `if core and core in ln`
   ⇒ **id 一空，该条被整条跳过**；全部跳过时照旧打印「✅ 零命中」并 rc=0
   ⇒ 器报绿而规则已空转。另 `question` 是**玩家面正本**
   （`systems/permanent_mysteries.rpy` 与 `systems/memory_chamber.rpy` 直接上屏），
   旧代码 `zip` 进来后**只打印 id**，`q` 一次都没用过 ⇒ 空文案／漏问号没有任何器看得见。
   ⇒ 本节加 4 条**数据面判据**，全部**进退出码**（⛔ 不是 print）：
     ① `id` 非空 ② `id` 互异（重名 ⇒ 两条话题关键词互相遮蔽）
     ③ `question` 非空且含「？」 ④ 扫描面 0 条 ⇒ 扫描面异常（dead += 1，⛔ 不许静默通过）
   解析口径同步修：旧版「两个正则各自 findall 再 zip」在有条目缺字段时会**错位配对**
   ⇒ 改为按「4 空格缩进的 `{`」逐块切分、逐块取 id／question（缺字段照实留 None）。
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
BIB = ROOT / "脚本/真相圣经"
GAME = ROOT / "YYZA/game"

# ───────────────────────── ① R2 ─────────────────────────
PHENOMENON = re.compile(
    r"L\d{3,5}"                                       # 原作行号（最硬）
    r"|\b[HRU]\d{2,3}\b"                              # Flag 编号（H27/R08/U14）
    r"|U\d-[A-Z]\d+"                                  # 跨案条目（U2-E11）
    r"|§[\d.]+"                                       # 章节依据
    r"|\b[A-Z]\d{1,2}\b"                              # 卡片 ID 互引（C7／B8／A4）
    r"|\bP\d{1,2}\b|\bW\d\b"                          # P/W 编号
    r"|物证|尸体|尸|创口|伤口|指纹|血迹|勒痕|断头|棺|刀|绳|锁|钥匙|钟|"
    r"时间线|不在场|物理|重量|长度|高度|距离|温度|腐|冷冻|毒|砒霜|白粉|粉末|"
    r"橘核|酸橙|皮靴|铁靴|灰|信|包|唱片|戒指|管风琴|画|"
    r"门窗|门锁|窗|走廊|密室|箭眼|暗门|楼梯|日程|时刻|几点|天数|"
    r"比拟|作品位|国名|奎因|对应|比拟系统|"
    # 🔴 2026-10-10 补（R2 正则漏报修正）：宪法级「比拟系统」的**数量口径**词。
    #   依据：U-5:491 的反证靠「**十部覆盖十人**」立论——那是 §1.2 宪法级设定，
    #   ⛔ 但原正则只认「比拟/作品位/国名/奎因/对应」，不认数量口径 ⇒ 假阳性。
    #   实测来源：`tools/_r2_final2.py` 逐条判定（U-5:491 判「不算违规·正则漏报」）。
    r"十部|十一部|覆盖十人|二人共占|共占一部|一部作品|作品数|名单性"
)
AUTHORITY = re.compile(
    r"(木更津|香月|雾绘|静马|夕颜|日纱|菅彦|宫古|多侍摩|伊都|有马|畝傍|辻村)"
    r"\s*(说|认为|断言|指出|声称|表示|断定|指出)"
    r"|据(木更津|香月|侦探)"
)
EXEMPT_R2 = re.compile(
    r"设计内豁免|事实层|正向解答|同源|同族|同构|并悬|保持开放|悬置处理"
    # 🔴 2026-10-10 补（豁免词不全修正）：**开放悬置**类表述 ⇒ 不适用 R2。
    #   依据：U-3:471「两种读法并存，尚未裁定」是**明示悬置**（合 C6／C12），
    #   ⛔ 悬置 ≠ 驳回，本就不需要现象标记 ⇒ 原豁免表未收，产生假阳性。
    #   实测来源：`tools/_r2_final2.py` 逐条判定（U-3:471 判「不算违规·开放悬置」）。
    r"|尚未裁定|未裁定|待裁定|两种读法|多种读法|并存|悬而未决|不做裁定|不给裁决"
    # 🔴 2026-10-10 补（同批）：**与其他解的关系说明** ≠ 驳回理由 ⇒ 不受 R2 约束。
    #   依据：P系列:51「与『夕颜独谋』那条争同一批支点……本条让位」是**关系裁定**。
    r"|让位|以「|为准|互斥|不可叠加|本条让位"
    # 🔴 2026-10-10 补（同批）：**归类注记**（「不是独立答案」「只是氛围注解」）。
    #   依据：U-2:256 判「设计注记·不算违规」。
    r"|不是独立答案|氛围注解|归类|不投放|手帐 only"
)
R2_SECTION = re.compile(r"【反证（要点）】|【否证】")

# ───────────────────────── ② R5 ─────────────────────────
# 开放标记：正式码 `classified(falsification_pending)` ／ 类型名「乙型」／ 白话开放词
OPENNESS = re.compile(
    r"falsification_pending|乙型|开放|未决|未执行|不定论|待定|悬置|"
    r"永不给|不给结论|弱证伪|无提示|空格是资产"
)
# ⛔ 判定词（乙型 conclusion 里出现 ⇒ 疑似「写了否证」）
# ⚠️ 必须排除**否定形式**：「永不定论」「未定论」「不可证伪」＝开放 ✓，不是判定
VERDICT_IN_CONC = re.compile(
    r"已证伪|(?<![不未])确定(是|为)|证实(是|了)|已证明|真相(是|就是)|"
    r"(?<![不未])定论|已排除|不容置疑"
)

# ───────────────────────── ③ R7 ─────────────────────────
RECYCLE = re.compile(
    r"里面(是|装的|放着)|其实(是|装)|答案(是|就是)|真相(是|就是)|原来(是|装)|"
    r"揭开|揭晓|证实|坐实|说明(了|清楚)|解释(了|清楚)"
)


def _r5_open_proofs():
    p = GAME / "data/solution_proofs.rpy"
    if not p.exists():
        return []
    t = p.read_text(encoding="utf-8")
    out = []
    # QA216：proof 键用全键捕获（含全角括号等非 ASCII），⛔ 窄正则会让 open 条目静默漏检
    for b in re.split(r'(?=^\s{4}"[^"]+":\s*dict\()', t, flags=re.M):
        m = re.match(r'\s{4}"([^"]+)":\s*dict\(', b)
        if not m:
            continue
        k = re.search(r'kind="([^"]*)"', b)
        if not k or k.group(1) != "open":
            continue
        ti = re.search(r'title="([^"]*)"', b)
        co = re.search(r'conclusion="([^"]*)"', b)
        out.append((m.group(1), ti.group(1) if ti else "?", co.group(1) if co else ""))
    return out


R7_REL = "YYZA/game/data/permanent_mysteries.rpy"
R7_ID = re.compile(r'"id":\s*"([^"]*)"')
R7_Q = re.compile(r'"question":\s*"([^"]*)"')
R7_BLOCK_OPEN = re.compile(r"^\s{4}\{\s*$")


def _r7_parse():
    """逐条解析 `U_PERMANENT_MYSTERIES`（按「4 空格缩进的 `{`」切块，⛔ 不再 zip 两个 findall）。

    返回 (entries, fatal)：
      entries = [(块起始行号, id or None, question or None), ...]
      fatal   = ["FAIL 扫描面异常：…", ...]（数据源缺失／找不到列表 ⇒ 无法解析）
    """
    p = GAME / "data/permanent_mysteries.rpy"
    if not p.exists():
        return [], ["FAIL 扫描面异常：%s 不存在（数据源缺失 ⇒ 规则空转）" % R7_REL]
    try:
        lines = p.read_text(encoding="utf-8").split("\n")
    except Exception as e:  # noqa: BLE001
        return [], ["FAIL 扫描面异常：%s 读不出（%s）⇒ 规则空转" % (R7_REL, e)]
    start = None
    for i, ln in enumerate(lines):
        if "U_PERMANENT_MYSTERIES" in ln and "[" in ln:
            start = i
            break
    if start is None:
        return [], ["FAIL 扫描面异常：%s 里找不到 `U_PERMANENT_MYSTERIES = [`（规则空转）" % R7_REL]
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].strip() == "]":
            end = j
            break
    entries = []
    cur = None
    for k in range(start + 1, end):
        ln = lines[k]
        if R7_BLOCK_OPEN.match(ln):
            if cur is not None:
                entries.append(cur)
            cur = [k + 1, None, None]
            continue
        if cur is None:
            continue
        m = R7_ID.search(ln)
        if m and cur[1] is None:
            cur[1] = m.group(1)
        m = R7_Q.search(ln)
        if m and cur[2] is None:
            cur[2] = m.group(1)
    if cur is not None:
        entries.append(cur)
    return entries, []


def _r7_assert(entries, rel):
    """R7 数据面三条判据（①id 非空 ②id 互异 ③question 非空含「？」）。

    返回 checks = [(ok, 标签, 通过时的读数后缀, 失败时的整行), ...]。
    ⚠️ 失败行的**行首必须是 `FAIL`**：`ctrl_gate_common._fail_lines()` 按行首 `FAIL` 计数
       （⛔ 别加 ⛔ 之类前缀），`ctrl_redlines_r257.py` 的 `expect` 也照此行文断言。
    """
    if not entries:
        return [(False, "扫描面 ≥1 条", "",
                 "FAIL 扫描面异常：%s 解析到 0 条 `U_PERMANENT_MYSTERIES` 条目"
                 "（扫描面＝0 ⇒ 规则空转）" % rel)]
    ids = [(ln, mid) for ln, mid, _ in entries]
    checks = []

    # ① id 非空（＝本条假绿通道的直接源头）
    empty_ids = [(ln, mid) for ln, mid in ids if not (mid or "").strip()]
    checks.append((
        not empty_ids, "id 非空",
        "：%d/%d" % (len(ids) - len(empty_ids), len(ids)),
        "FAIL id 非空：%d 条 id 为空（%s）⇒ `check_r7()` 的 `if core and core in ln` 会整条跳过，"
        "全部跳过即「✅ 零命中 ＋ rc=0」的假绿通道" % (
            len(empty_ids), "、".join("L%d" % ln for ln, _ in empty_ids[:4])),
    ))

    # ② id 互异（重名 ⇒ 两条用同一话题关键词，命中互相遮蔽，35ek 同类）
    vals = [mid for _, mid in ids if (mid or "").strip()]
    dup = sorted({v for v in vals if vals.count(v) > 1})
    checks.append((
        not dup, "id 互异",
        "：%d 个唯一值／%d 条" % (len(set(vals)), len(vals)),
        "FAIL id 互异：重名 %s ⇒ 两条用同一话题关键词扫剧本，命中互相遮蔽"
        "（35ek：注入只能打到其中一条）" % "、".join("「%s」" % d for d in dup[:4]),
    ))

    # ③ question 非空（玩家面正本）
    empty_q = [(ln, mid) for ln, mid, q in entries if not (q or "").strip()]
    checks.append((
        not empty_q, "question 非空",
        "：%d/%d" % (len(entries) - len(empty_q), len(entries)),
        "FAIL question 非空：%d 条 question 为空（%s）⇒ 玩家面上屏文案缺失"
        "（旧代码 `zip` 后 q 从未被核对）" % (
            len(empty_q), "、".join("「%s」" % (mid or "?") for _, mid in empty_q[:4])),
    ))

    # ④ question 含「？」——⚠️ 只在**非空**问句上判（空已由 ③ 抓 ⇒ 不让同一缺陷计两次）
    nonq = [(ln, mid, q) for ln, mid, q in entries if (q or "").strip()]
    no_mark = [(ln, mid, q) for ln, mid, q in nonq if "？" not in q]
    checks.append((
        not no_mark, "question 含「？」",
        "：%d/%d" % (len(nonq) - len(no_mark), len(nonq)),
        "FAIL question 含「？」：%d 条问句未含「？」（%s）⇒ 玩家面问句形态异常" % (
            len(no_mark), "、".join("「%s」" % mid for _, mid, _ in no_mark[:4])),
    ))
    return checks


def check_r2():
    print("\n" + "=" * 70)
    print("  R2「驳回走现象层」——反证行是否含现象标记")
    print("=" * 70)
    files = [(p, "md") for p in sorted(BIB.glob("有翼之暗_伪解答库*.md")) if ".bak" not in p.name]
    sp = GAME / "data/solution_proofs.rpy"
    if sp.exists():
        files.append((sp, "rpy"))
    hits = []
    for path, _ in files:
        try:
            lines = path.read_text(encoding="utf-8").split("\n")
        except Exception:
            continue
        in_sec = False
        for i, ln in enumerate(lines, 1):
            if R2_SECTION.search(ln):
                in_sec = True
                continue
            if in_sec and (ln.strip().startswith("【") or ln.strip() == "---" or ln.startswith("####")):
                in_sec = False
            if not in_sec:
                continue
            s = ln.strip()
            if not s or s.startswith(">") or s.startswith("|"):
                continue
            if EXEMPT_R2.search(s):
                continue
            if not PHENOMENON.search(s):
                tag = "⚠️靠角色权威" if AUTHORITY.search(s) else "无现象标记"
                hits.append((path.name, i, tag, s[:64]))
    if not hits:
        print("  ✅ 零命中——所有反证行均含现象标记")
    else:
        print(f"  ⚠️ {len(hits)} 行无现象标记（候选，供人工确认）:")
        for f, i, tag, s in hits[:20]:
            print(f"    [{tag}] {f}:L{i} 「{s}」")
        if len(hits) > 20:
            print(f"    …其余 {len(hits) - 20} 行")
    return len(hits), 0


def check_r5():
    print("\n" + "=" * 70)
    print("  R5「乙型不写否证」——7 条 open proof 的 conclusion 必须含开放标记")
    print("=" * 70)
    proofs = _r5_open_proofs()
    if not proofs:
        print("  ⛔ 未读到 `kind=\"open\"` 的 proof —— 数据源异常，请检查")
        print("FAIL 扫描面异常：`solution_proofs.rpy` 的 `kind=\"open\"` 解析到 0 条（R5 规则空转）")
        return 0, 1
    print(f"  数据源：`solution_proofs.rpy` 的 `kind=\"open\"` ＝ **{len(proofs)} 条**")
    bad = []
    for pid, ti, co in proofs:
        has_open = bool(OPENNESS.search(co))
        has_verdict = bool(VERDICT_IN_CONC.search(co))
        ok = has_open and not has_verdict
        note = ""
        if not has_open:
            note = "缺开放标记"
        elif has_verdict:
            note = "含判定词"
        print(f"    {'✅' if ok else '⛔'} {pid:10s} {ti[:30]:32s} {note}")
        if not ok:
            bad.append((pid, ti, co, note))
    if bad:
        print(f"\n  ⛔ {len(bad)} 条不合规——疑似「写了否证」:")
        for pid, ti, co, note in bad:
            print(f"    [{note}] {pid} 「{co[:66]}」")
    else:
        print("  ✅ 7 条均合规（含正式开放码／无判定词）")
    return len(bad), 0


def check_r7():
    print("\n" + "=" * 70)
    print("  R7「悬置不回收」——8 条永久之谜是否被回收／解释")
    print("=" * 70)
    entries, fatal = _r7_parse()
    if fatal:
        for f in fatal:
            print("  " + f)
        print("  汇总: PASS=0 FAIL=%d" % len(fatal))
        return 0, len(fatal)
    checks = _r7_assert(entries, R7_REL)
    print("  数据源：`data/permanent_mysteries.rpy` 的 `U_PERMANENT_MYSTERIES` ＝ **%d 条**"
          % len(entries))
    for i, (ln, mid, q) in enumerate(entries, 1):
        print("    %d. [%s] L%d %s" % (i, mid if mid is not None else "（缺 id）", ln,
                                       q if q is not None else "（缺 question）"))
    print("  ── 数据面判据（id 非空／互异 · question 非空含「？」）──")
    for ok, label, ok_txt, fail_txt in checks:
        print("    %s" % (("✅ PASS " + label + ok_txt) if ok else fail_txt))
    n_ok = sum(1 for c in checks if c[0])
    n_fail = len(checks) - n_ok
    print("  汇总: PASS=%d FAIL=%d（数据面 %d 条判据）" % (n_ok, n_fail, len(checks)))
    # 只扫剧本正文；⛔ 排除「展示悬置」的文件本身
    EXCLUDE = {"permanent_mysteries.rpy", "permanent_mysteries_intro.rpy",
               "memory_chamber.rpy"}
    hits = []
    for p in sorted((GAME / "script").rglob("*.rpy")):
        if ".bak" in p.name or p.name.startswith("_") or p.name in EXCLUDE:
            continue
        try:
            lines = p.read_text(encoding="utf-8").split("\n")
        except Exception:
            continue
        for i, ln in enumerate(lines, 1):
            if not RECYCLE.search(ln):
                continue
            for _blk, mid, _q in entries:
                core = mid  # 用 id 当话题关键词
                if core and core in ln:
                    hits.append((mid, p.name, i, ln.strip()[:60]))
                    break
    if not hits:
        print("\n  ✅ 零命中——未发现对 %d 条永久之谜的回收／解释表述" % len(entries))
    else:
        print(f"\n  ⚠️ {len(hits)} 行**同时含悬置话题 + 回收词**（候选，供人工确认）:")
        for mid, f, i, s in hits[:20]:
            print(f"    [{mid}] {f}:L{i} 「{s}」")
    return len(hits), n_fail


def main():
    args = [a.lower() for a in sys.argv[1:]]
    run = args or ["r2", "r5", "r7"]
    print("=" * 70)
    print("  R2／R5／R7 红线筛查（check_redlines_r257）")
    print("  ⭐ 筛查器——输出**候选**，须人工确认后才算违规")
    print("=" * 70)
    cand = dead = 0
    if "r2" in run:
        c, d = check_r2()
        cand += c
        dead += d
    if "r5" in run:
        c, d = check_r5()
        cand += c
        dead += d
    if "r7" in run:
        c, d = check_r7()
        cand += c
        dead += d
    total = cand + dead
    print("\n" + "=" * 70)
    if total == 0:
        print("  ✅ 三条红线：全部零命中")
    else:
        print(f"  ⚠️ 三条红线：共 {total} 处待处理"
              f"（候选 {cand} ＋ 扫描面异常／数据面违规 {dead}）")
    print("=" * 70)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
