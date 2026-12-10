#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：tools/check_style_canon_parity.py（设定集口径 × 机器判据 一致性护栏 · 判据 35canon）

═══ 为什么要有这个对照件 ═══
门禁 check_style_canon_parity.py 断言的是「《角色设定集》里的口径」与
「tools/check_my_text_style.py 里的机器判据」必须**成对存在、逐字一致**。
判据 35ny 族要求：**门禁必须能红**（否则它可能整组空转、恒绿不可信）。

═══ 怎么做到「零仓库写入」═══
门禁的输入路径是**模块级常量**（ROOT 由 __file__ 推算）⇒ ⛔ 不能改门禁源码来指向夹具。
⇒ 正解：把门禁源码**复制**到 tempfile.mkdtemp(prefix="ctrl_scp_") 下的副本里，
   在同一棵临时树里造两份夹具（《有翼之暗_角色设定集.md》＋ check_my_text_style.py），
   用 **subprocess** 跑那份**副本**（它自己算 ROOT ＝ 临时树）⇒ 真实仓库零写入。
   ⚠️ ⛔ 绝不 import 门禁整器（门禁模块级会打印扫描结果 ⇒ 用 subprocess）。
   ⚠️ E 组反例需要改门禁的 HARD_BANS 常量 ⇒ 改的**也只是临时副本**，仓库文件一字不动。

═══ 用例矩阵（每组至少一条反例 ＋ 一条干净基线）═══
  base  期望 rc=0 —— 干净夹具必须 PASS（否则红是「夹具不完整」造成的假红）
  A     期望 rc=1 —— 设定集缺「一·补」口径节
  B     期望 rc=1 —— 检查器 COLLOQ 与「仍禁」词不一致（漏禁 ⇒ 判据失效）
  C     期望 rc=1 —— 检查器 MOOD 与设定集语气词串不一致
  D     期望 rc=1 —— 设定集里某角色缺显式下限
  E-a   期望 rc=1 —— 设定集声明了硬禁、检查器既无判据也没登记缺口（有规定没执行）
  E-b   期望 rc=1 —— 缺口登记超期 ⇒ 升级 RED（E2；需门禁带 --today/EXPIRY_DAYS）
  E-c   期望 rc=1 —— 缺口项其实已实现却仍挂在缺口表里（E3；同上）

⛔ 临时目录**故意不删**：桌面端 deletions audit hook 会对 shutil.rmtree 抛
   「PermissionError: retention scan incomplete」⇒ 本对照件只在系统临时区留一次性
   小目录（每次运行 1 个根目录），无害，由系统临时区回收。
"""
import io
import os
import re
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# 🔴 35hk／核 D：子进程（门禁副本）必须拿到 UTF-8 环境，否则它自己一 print
#    非 GBK 字符（✅❌⛔）就 UnicodeEncodeError ⇒ 对照假红（实测已踩）。
#    模块级 setdefault ⇒ 所有 spawn 到的 python 子进程都继承。
#    ⚠️ 与核 E 是一对：父端 text=True 必须同时显式给 encoding=（本文件已给）。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")

GATE = "check_style_canon_parity.py"          # ← 被对照的门禁（本对照件的「被测对象」）
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GATE_SRC = os.path.join(HERE, GATE)
CANON_REL = os.path.join("脚本", "角色设定", "有翼之暗_角色设定集.md")
STYLE_REL = os.path.join("tools", "check_my_text_style.py")
CTRL_REL = os.path.join("tools", "ctrl_style_canon_parity.py")


# ── 小工具 ───────────────────────────────────────────────────────────
def _read(path):
    with io.open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def _write(path, text):
    """UTF-8 无 BOM ＋ LF 行尾写盘。"""
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _git_status():
    """`git status --porcelain` 的条目集合（None ＝ git 不可用）。"""
    try:
        r = subprocess.run(["git", "-C", ROOT, "status", "--porcelain"],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    except Exception:
        return None
    if r.returncode != 0:
        return None
    return set(l.rstrip() for l in (r.stdout or "").splitlines() if l.strip())


# ── 从门禁源码里抠常量（⛔ 不手抄 ⇒ 门禁改常量时夹具自动跟随）────────
def _consts(src):
    c = {}

    def _grp(name, pat):
        m = re.search(pat, src, re.S)
        return m.group(1) if m else ""

    c["MOOD_STR"] = _grp("MOOD_STR", r'MOOD_STR\s*=\s*"([^"]*)"')
    c["ALLOW"] = re.findall(r'"([^"]*)"', _grp("ALLOW", r'CANON_ALLOW\s*=\s*\[(.*?)\]'))
    c["BAN_LIT"] = re.findall(r'"([^"]*)"', _grp("BAN_LIT", r'CANON_BAN_LITERAL\s*=\s*\[(.*?)\]'))
    c["BAN_PAT"] = re.findall(r'\(\s*"([^"]*)"\s*,\s*"([^"]*)"\s*\)',
                               _grp("BAN_PAT", r'CANON_BAN_PATTERN\s*=\s*\[(.*?)\]'))
    c["ROLES"] = re.findall(r'"([^"]*)"', _grp("ROLES", r'LOWER_BOUND_ROLES\s*=\s*\(([^)]*)\)'))
    c["HARD_BANS"] = re.findall(r'\(\s*"([^"]*)"\s*,\s*"([^"]*)"\s*,\s*r?"([^"]*)"\s*\)',
                                _grp("HARD_BANS", r'HARD_BANS\s*=\s*\[(.*?)\]'))
    c["GAPS"] = re.findall(r'\(\s*"([^"]*)"\s*,\s*"([^"]*)"\s*\)\s*:\s*\(\s*"([^"]*)"',
                           _grp("GAPS", r'DECLARED_GAPS\s*=\s*\{(.*?)\}'))
    pairs = re.findall(r'\("([^"]*)",\s*"([^"]+)"\)', src)
    c["ANCHOR_NAMES"] = [p[0] for p in pairs if p[0].startswith("§")]
    c["ANCHOR_KEYS"] = [p[1] for p in pairs if p[0].startswith("§")]
    c["HAS_TODAY"] = ("--today" in src) and ("EXPIRY_DAYS" in src)
    c["HAS_E3"] = ("E3:" in src)
    return c


# ── 夹具生成 ─────────────────────────────────────────────────────────
def _make_canon(c, opts):
    """造一份《有翼之暗_角色设定集.md》夹具。

    必须照抄门禁的可判形态：
      · A 组：两个口径锚点（`一·补 · 旁白用词口径` / `一·补2 · NPC 台词用词边界`）
      · C 组：语气词串 MOOD_STR 必须出现在正文里
      · D 组：每个下限角色都要有一行以 `|` 开头、含百分比或「不要求」的表行
      · E 组：§一·补2 块末尾必须是 `\n---\n\n## 二、`（门禁按它切块），
        且块内要有「角色名 ＋ ⛔ ＋ 禁令名」三要素（⛔ 项可与角色名不同行）
    """
    a1, a2 = c["ANCHOR_KEYS"][0], c["ANCHOR_KEYS"][1]
    omit = set(opts.get("omit_roles") or ())
    roles = [r for r in c["ROLES"] if r not in omit]
    extra = list(opts.get("extra_bans") or ())

    L = []
    L.append("# 角色设定集（阳性对照夹具 · 非真实文件 · 请勿当真）")
    L.append("")
    L.append("## 一、台词风格速查表")
    L.append("")
    L.append("| 角色 | 句式长度 | 自称 | 标志性动作/腔调 |")
    L.append("|---|---|---|---|")
    L.append("| 木更津悠也 | 短断言＋长段炫学 | 我 | 反问问完自己答 |")
    L.append("| 麦卡托鲇 | 极长，讲义式 | 我 | 分类列举 |")
    for r in roles:
        L.append("| " + r + " | 短，冷 | 我 | 冷淡陈述 |")
    L.append("")
    L.append("### " + a1 + "（夹具）")
    L.append("")
    L.append("1. ✅ **旁白允许**常见的书面程度副词："
             + "／".join("`" + w + "`" for w in c["ALLOW"]) + "。")
    L.append("2. ⛔ **旁白仍禁**网络／现代口语腔："
             + "／".join("`" + w + "`" for w in c["BAN_LIT"]) + "。")
    L.append("")
    L.append("### " + a2 + "（夹具）")
    L.append("")
    L.append("> NPC 语气词口径（与检查器 MOOD 逐字相等）：`" + c["MOOD_STR"] + "`")
    L.append("")
    L.append("| 角色 | 长句数 | 带语气词 | 比例 | 据此定的**下限** |")
    L.append("| --- | ---: | ---: | ---: | --- |")
    L.append("| 麦卡托鲇 | 21 | 8 | 38% | ≥ 1/3 |")
    for r in roles:
        L.append("| " + r + " | 19 | 3 | 16% | ≥ 1/6 |")
    L.append("")
    L.append("**用词边界（写作与判据共用）**")
    L.append("")
    L.append("1. ✅ **各角色按本表腔调**，不必每句带语气词；上表「下限」是新写长句的比例参考。")

    bans = [(r, b) for r, b, m in c["HARD_BANS"]]
    for role, ban in extra:
        bans.append((role, ban))
    by_role = {}
    for role, ban in bans:
        by_role.setdefault(role, []).append(ban)
    idx = 2
    for role, bl in by_role.items():
        L.append(str(idx) + ". ✅ **" + role + "**：语气词＋挑衅俏皮＋短句口语；")
        L.append("   ⛔ " + "、".join("⛔ " + b for b in bl) + "（这些是**硬禁**，非比例）。")
        idx += 1
    L.append(str(idx) + ". ✅ **辻村**：口语直率＋牢骚。")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 二、木更津悠也（名侦探）")
    L.append("")
    L.append("（夹具正文到此为止 · 门禁只需要上面两节口径与 E 组块结构）")
    text = "\n".join(L) + "\n"

    if opts.get("drop_anchor") == "a1":
        # 反例 A：把「一·补 · 旁白用词口径」这个锚点从设定集里抹掉
        text = text.replace(a1, "旁白用词口径（锚点已删除）")
    return text


def _make_style(c, opts):
    """造一份 check_my_text_style.py 夹具。

    门禁从里面抠两样东西：
      · `MOOD = "…"`（行首）→ 与设定集语气词串逐字比
      · `COLLOQ = re.compile(r"…")`（行首，可跨行拼串）→ 与「允许/仍禁」双向比
    ⛔ 基线夹具**不得**含 HARD_BANS 的 must 词（否则 E3 反向断言会红）
    """
    mood = opts.get("mood")
    if mood is None:
        mood = c["MOOD_STR"]
    alts = []
    if opts.get("colloq") != "no_literal" and c["BAN_LIT"]:
        alts.append("(" + "|".join(re.escape(w) for w in c["BAN_LIT"]) + ")")
    for a, b in c["BAN_PAT"]:
        alts.append("(?:" + re.escape(a) + ")(?:" + re.escape(b) + ")")
    pattern = "|".join(alts)

    L = []
    L.append("# -*- coding: utf-8 -*-")
    L.append('"""check_my_text_style.py（阳性对照夹具 · 非真实文件）"""')
    L.append("import re")
    L.append("")
    L.append('MOOD = "' + mood + '"')
    L.append('COLLOQ = re.compile(r"' + pattern + '")')
    for mk in (opts.get("markers") or ()):
        L.append("# 夹具标记：" + mk)
    L.append("")
    return "\n".join(L) + "\n"


def _mutate_add_ban(src, role, ban):
    """在**临时副本**的门禁源码里加一条 HARD_BANS（仓库文件不动）。

    用途：E-a 反例要触发「设定集声明了硬禁、但既无机器判据也没登记缺口」这一条
    —— 该路径需要一条**不在 DECLARED_GAPS 里**的 HARD_BANS ⇒ 只能改副本。
    """
    marker = "HARD_BANS = ["
    if marker not in src:
        raise RuntimeError("门禁源码里找不到 HARD_BANS = [ ⇒ 注入方式已失效（门禁结构变了）")
    add = marker + '\n    ("%s", "%s", r"%s"),' % (role, ban, ban)
    return src.replace(marker, add, 1)


# ── 单个用例 ─────────────────────────────────────────────────────────
def _run_case(tmp, c, case):
    """在一棵新的临时树里跑门禁副本，返回 (rc, 输出)。"""
    d = os.path.join(tmp, case["dir"])
    tools = os.path.join(d, "tools")
    if not os.path.isdir(tools):
        os.makedirs(tools)

    src = _read(GATE_SRC)
    if case.get("gate_mut") == "add_ban":
        src = _mutate_add_ban(src, case["ban_role"], case["ban_name"])
    _write(os.path.join(tools, GATE), src)

    _write(os.path.join(d, CANON_REL), _make_canon(c, case.get("canon") or {}))
    _write(os.path.join(d, STYLE_REL), _make_style(c, case.get("style") or {}))

    cmd = [sys.executable, "-X", "utf8", os.path.join(tools, GATE)] + list(case.get("args") or ())
    r = subprocess.run(cmd, cwd=d, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode, ((r.stdout or "") + (r.stderr or ""))


# ── 主流程 ───────────────────────────────────────────────────────────
def main():
    if not os.path.isfile(GATE_SRC):
        print("ENV: 找不到门禁源码 " + GATE_SRC)
        return 3
    src = _read(GATE_SRC)
    c = _consts(src)
    if len(c["ANCHOR_KEYS"]) < 2:
        print("ENV: 门禁源码里抠不到两个口径锚点 ⇒ 结构已变，对照件需同步")
        return 3

    # 基线「今天」＝ 最早登记日（⇒ 所有缺口 age ≤ 0 ⇒ 走 🟡 而非 E2，
    # ⛔ 不读系统时钟做不可测；门禁没实现 --today 时该参数被忽略，无副作用）
    import datetime as _dt
    since = []
    for g in c["GAPS"]:
        try:
            since.append(_dt.date.fromisoformat(g[2]))
        except Exception:
            pass
    base_today = min(since).isoformat() if since else None
    base_args = ["--today", base_today] if (base_today and c["HAS_TODAY"]) else []

    roles = c["ROLES"]
    d_role = roles[-1] if roles else ""
    must_marker = ""
    for (gr, gb, _gs) in c["GAPS"]:
        for (hr, hb, hm) in c["HARD_BANS"]:
            if hr == gr and hb == gb:
                must_marker = hm
                break
        if must_marker:
            break

    a1_name = c["ANCHOR_NAMES"][0]
    ban_word = c["BAN_LIT"][0] if c["BAN_LIT"] else "超级"

    cases = [
        dict(name="base · 干净夹具（基线）", dir="base", expect=0,
             markers=["RESULT: PASS"], forbid=["RESULT: FAIL"], args=base_args,
             min_declared=1,
             note="干净夹具必须 PASS（否则红是夹具不完整造成的假红）；"
                  "且 E 组必须真的扫到硬禁声明（声明数 ≥1 ⇒ E 组非空转）"),
        dict(name="A · 设定集缺「一·补」口径节", dir="a_missing", expect=1,
             canon={"drop_anchor": "a1"},
             markers=["A: 设定集缺 " + a1_name, "RESULT: FAIL"],
             forbid=["RESULT: PASS"], args=base_args,
             note="抹掉设定集里的口径节锚点 ⇒ 门禁必须点名「缺哪一节」"),
        dict(name="B · COLLOQ 漏禁「仍禁」词", dir="b_colloq", expect=1,
             style={"colloq": "no_literal"},
             markers=[ban_word, "却不命中", "RESULT: FAIL"],
             forbid=["RESULT: PASS"], args=base_args,
             note="检查器 COLLOQ 漏掉「仍禁」字面量 ⇒ 口径与判据脱钩"),
        dict(name="C · MOOD 与设定集语气词串不一致", dir="c_mood", expect=1,
             style={"mood": c["MOOD_STR"][:3]},
             markers=["≠ MOOD", "RESULT: FAIL"],
             forbid=["RESULT: PASS"], args=base_args,
             note="检查器 MOOD 被改动 ⇒ 与设定集逐字比对必须红"),
        dict(name="D · 设定集缺显式下限（角色 " + d_role + "）", dir="d_bounds", expect=1,
             canon={"omit_roles": [d_role]},
             markers=["缺显式下限", "RESULT: FAIL"],
             forbid=["RESULT: PASS"], args=base_args,
             note="设定集里没有该角色的下限行 ⇒ 必须报「缺显式下限」"),
        dict(name="E-a · 声明了硬禁却无判据（未登记缺口）", dir="e_declared", expect=1,
             canon={"extra_bans": [("麦卡托", "网络腔")]},
             gate_mut="add_ban", ban_role="麦卡托", ban_name="网络腔",
             markers=["E: 设定集声明硬禁", "RESULT: FAIL"],
             forbid=["RESULT: PASS"], args=base_args,
             note="有规定、没执行 ⇒ RED（副本里加一条不在缺口表的 HARD_BANS）"),
    ]

    if c["HAS_TODAY"]:
        cases.append(dict(
            name="E-b · 缺口登记超期 ⇒ 升级 RED（E2）", dir="e_expiry", expect=1,
            markers=["E2:", "RESULT: FAIL"], forbid=["RESULT: PASS"],
            args=["--today", "2099-12-31"],
            note="登记了不等于会做：超 EXPIRY_DAYS 未实现 ⇒ 升级 RED"))
    if c["HAS_E3"] and must_marker:
        cases.append(dict(
            name="E-c · 已实现却仍挂缺口表（E3）", dir="e_reverse", expect=1,
            style={"markers": [must_marker]},
            markers=["E3:", "RESULT: FAIL"], forbid=["RESULT: PASS"],
            args=base_args,
            note="缺口项其实已实现 ⇒ 必须从缺口表删掉（反向断言）"))

    before = _git_status()

    tmp = tempfile.mkdtemp(prefix="ctrl_scp_")
    print("=" * 78)
    print("阳性对照：check_style_canon_parity.py（设定集口径 × 机器判据 · 判据 35canon）")
    print("=" * 78)
    print("门禁副本树：%s" % tmp)
    print("（门禁源码被复制进临时树 ⇒ ROOT ＝ 临时树 ⇒ 真实仓库零写入）")
    print("-" * 78)

    passed = failed = skipped = 0
    for i, case in enumerate(cases, 1):
        rc, out = _run_case(tmp, c, case)
        miss = [m for m in case["markers"] if m not in out]
        # ⛔ 反向断言：反例输出里**不许**出现基线的 PASS 字样
        #    （防「rc=1 但正文里另有 PASS」这种半绿输出蒙混过关）
        hit_forbid = [m for m in (case.get("forbid") or ()) if m in out]
        # ⛔ 空转断言：基线用例里 E 组必须真的扫到硬禁声明（声明数 ≥ N）
        #    ⇒ 否则「E 组因为匹配口径坏了而空转」也会让基线假绿
        n_decl = -1
        md = re.search(r"设定集实际声明\s*(\d+)\s*条", out)
        if md:
            n_decl = int(md.group(1))
        min_decl = case.get("min_declared")
        if min_decl is not None and n_decl < min_decl:
            miss.append("E 组声明数 %s < %d（E 组空转 ⇒ 基线不可信）"
                        % (n_decl, min_decl))
        if rc == case["expect"] and not miss and not hit_forbid:
            passed += 1
            mark = "PASS"
        else:
            failed += 1
            mark = "FAIL"
        print("[%d/%d] %-46s 期望 rc=%d ｜ 实际 rc=%d  → %s"
              % (i, len(cases), case["name"], case["expect"], rc, mark))
        print("        说明：%s" % case["note"])
        if miss:
            print("        ⛔ 输出里缺这些点名：%s" % " ／ ".join(miss))
        if hit_forbid:
            print("        ⛔ 反例输出里出现了禁见字样：%s" % " ／ ".join(hit_forbid))
        if mark == "FAIL":
            tail = out.strip().splitlines()[-12:]
            for t in tail:
                print("        | " + t)

    print("-" * 78)
    # 仓库自证：对照前后 git status 增量必须为 0（本对照件不写仓库任何文件）
    after = _git_status()
    if before is None or after is None:
        print("仓库自证：git 不可用 ⇒ 跳过 git status 读数")
    else:
        delta = sorted(after - before)
        print("仓库自证：git status --porcelain 条目 %d → %d ｜ 本次新增/修改 %d 条"
              % (len(before), len(after), len(delta)))
        for d in delta:
            print("        ⛔ 意外变动：%s" % d)
        mine = [l for l in after if l.endswith("ctrl_style_canon_parity.py")]
        print("        本任务唯一新增文件（对照件自身）：%s"
              % (mine[0] if mine else "（未出现在 status 里）"))

    print("-" * 78)
    total = len(cases)
    if failed:
        print("阳性对照总结：FAIL（%d/%d 用例符合预期，%d 例失败）"
              % (passed, total, failed))
        return 1
    print("阳性对照总结：PASS（%d/%d 用例期望 rc 与实际 rc 一致%s）"
          % (passed, total,
             ("，%d 例按门禁能力跳过" % skipped) if skipped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
