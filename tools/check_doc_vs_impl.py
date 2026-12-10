#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_doc_vs_impl.py —— 🔴 **文档声明 vs 实装**核对（防「文档 vs 实现」漂移）

⭐ 来历（主人提问）：「文档的内容已装入游戏中吗？」
   ⇒ 我的答复必须先**取证**，⛔ 不能凭文档自述。
   本轮核对结论：**17/17 分支点全部真在游戏里**（从 `start` 完整寻路证实）。
   ⭐ 但这类核对**每次都要重做** ⇒ 固化为常驻检查器。

📌 核（针对《分支点可插性_逐条重审_20261010.md》）：
  ① §6.1 列的**分支文件**须都存在
  ② §6.1 声称的 **label / menu / full_restart 数**须与实际相符
     ⚠️ 2026-10-11 修（判据 35ei · 同族 35ch／35dh）：统计一律**先剥注释**——
     原实现含注释，恰好把「文档声称 6 处 vs 实装 5 处」的漂移抹平了。
  ③ §6.2 列的**调用点**须对得上：按 **label 名锚定** —— 该 label 在本文件恰好被 `call` 一次，
   且 call 点所属 label 与表中第 4 列一致（⛔ 行号不作判据，仅作参考漂移统计）
  ④ 🔴 **17 个分支点须「从 `start` 完整寻路可达」**
     （⚠️ 「有入口」≠「可达」——须全库 BFS）

退出码：0=通过 / 1=有 FAIL
"""
import io
import json
import os
import re
import sys
from collections import deque

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ── 2026-10-26：`--json` 机读输出（模式照抄 `tools/_verify_progress_doc.py` L91-102＋L850-865）──
#   ⛔ 只登记、不改判：退出码仍是「0=通过 / 1=有 FAIL」；`log` 就是不带 `--json` 时的全部输出。
#   契约：① stdout 只有一个 JSON 对象 ② `pass`/`fail` 与 PASS/FAIL 行一致，
#        且 `rc == (0 if fail == 0 else 1)` ③ 不带 `--json` 时行为**逐字节不变**。
_JSON_MODE = "--json" in sys.argv
_REAL_STDOUT = sys.stdout
_JSON_LOG = io.StringIO()
_FINDINGS = []
_BAD_ROWS = []      # ③ 的逐行不符明细（机读附带信息，⛔ 不参与判定）
_ADRIFT = []        # ③ 的行号参考漂移（⛔ 不参与判定）


def _add(kind, ident, file=None, doc_line=None, real_line=None, note=""):
    """登记一条 FAIL。取不到的字段一律 None（⛔ 编造）。"""
    _FINDINGS.append({"kind": kind, "id": str(ident), "file": file,
                      "doc_line": doc_line, "real_line": real_line,
                      "note": (note or "")[:200]})


def _cid(t):
    """findings 的 `id` ＝ 该核标号（①/②/③/④），与打印的反对应（⛔ 另编号）。"""
    m = re.match(r"^([①②③④⓪])", t)
    return m.group(1) if m else t[:60]


def _finish(rc):
    """退出的**唯一出口**：`--json` 时把 JSON 吐到真 stdout（人工行已在 `log` 里）。"""
    if _JSON_MODE:
        _ok = sum(1 for _, o, _ in C if o)
        _fail = len(C) - _ok
        sys.stdout = _REAL_STDOUT
        print(json.dumps({"checker": "check_doc_vs_impl.py",
                          "pass": _ok, "fail": _fail,
                          "findings": _FINDINGS,
                          "bad_rows": [list(r) for r in _BAD_ROWS],
                          "adrift": list(_ADRIFT),
                          "log": _JSON_LOG.getvalue()}, ensure_ascii=False))
    sys.exit(rc)


if _JSON_MODE:
    sys.stdout = _JSON_LOG

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")
DOC = os.path.join(ROOT, "docs", "02_系统设计", "分支点可插性_逐条重审_20261010.md")

C = []


def ck(t, ok, d="", kind=None, file=None, doc_line=None, real_line=None, note=None):
    """登记一条核对。`ok` 仍决定 PASS/FAIL 行与汇总（`_finish` 只读 `C`）；
    FAIL 时额外登记一条结构化 finding（`kind`／`id`／`file`／`doc_line`／`real_line`／`note`）。"""
    C.append((t, bool(ok), str(d) if d else ""))
    if not ok:
        _add(kind or "ck", _cid(t), file=file, doc_line=doc_line,
             real_line=real_line, note=(str(d) if (note is None and d) else note))


def code_only(t):
    """⚠️ 判据 35ch／35dh：统计前**必须剥注释**——否则注释里的示例／判据原文会被计入。"""
    return "\n".join(l for l in t.split("\n")
                     if not l.lstrip().startswith("#"))


if not os.path.exists(DOC):
    print("🔴 文档不存在: %s" % DOC)
    # ⚠️ 该分支不会走到下方打印段 ⇒ 此处登记一条 FAIL 只为让 `--json` 的
    #    `rc == (0 if fail == 0 else 1)` 契约在此路径也成立（人类可读输出零变化）。
    ck("⓪文档存在", False, DOC, kind="doc_missing")
    _finish(1)
doc = io.open(DOC, encoding="utf-8", errors="replace").read()

ALL = {}
for root, sub, fs in os.walk(G):
    sub[:] = [x for x in sub if x not in (".git", "__pycache__")]
    for f in fs:
        if f.endswith(".rpy") and not f.startswith("_"):
            p = os.path.join(root, f)
            ALL[os.path.relpath(p, G).replace("\\", "/")] = \
                io.open(p, encoding="utf-8", errors="replace").read()

BYNAME = {}
for rel, s in ALL.items():
    BYNAME[os.path.basename(rel)] = (rel, s)

print("=" * 96)
print("文档 vs 实装核对")
print("=" * 96)

# ── ① 分支文件存在 ──
files = sorted(set(re.findall(r"`(\w+_branch_\w+\.rpy)`", doc)))
miss = [f for f in files if f not in BYNAME]
ck("①文档列的 %d 个分支文件都存在" % len(files), not miss, str(miss),
   kind="branch_file_missing")
print("  ①分支文件 %d 个 ｜ 缺失 %d" % (len(files), len(miss)))

# ── ② label / menu / full_restart 数 ──
allbr = [r for r in ALL if "_branch_" in os.path.basename(r)]
tl = tm = tf = 0
for rel in allbr:
    s = ALL[rel].lstrip("\ufeff")
    tl += len(re.findall(r"^label (\w+):", s, re.M))
    tm += len(re.findall(r"^\s*menu:", s, re.M))
    # ⚠️ 2026-10-11 修（判据 35ei）：⛔ **必须先剥注释再数**——原实现 `s.count(...)` 含注释，
    #   把 `d4_branch_snow.rpy:424` 那句注释 `#   ⛔ 死亡/迷失结局走 renpy.full_restart()…`
    #   计了进去 ⇒ 恰好**抹平**「文档声称 6 处 vs 实装 5 处」的漂移（门禁 PASS 却看不见缺口）。
    tf += code_only(s).count("renpy.full_restart()")
m_lab = re.search(r"\*\*(\d+) 个 label\s*／\s*(\d+) 个 menu\s*／\s*(\d+) 处", doc)
if m_lab:
    d_lab, d_menu, d_fr = (int(x) for x in m_lab.groups())
    ck("②label 数（文档 %d）" % d_lab, tl == d_lab, "实际 %d" % tl,
       kind="label_count", doc_line=d_lab, real_line=tl)
    ck("②menu 数（文档 %d）" % d_menu, tm == d_menu, "实际 %d" % tm,
       kind="menu_count", doc_line=d_menu, real_line=tm)
    ck("②full_restart 数（文档 %d）" % d_fr, tf == d_fr, "实际 %d" % tf,
       kind="full_restart_count", doc_line=d_fr, real_line=tf)
    print("  ②label %d／menu %d／full_restart %d（文档 %d／%d／%d）" % (
        tl, tm, tf, d_lab, d_menu, d_fr))
else:
    ck("②文档含「N 个 label／N 个 menu／N 处」", False, "未找到声明",
       kind="doc_decl_missing")

# ── ③ 调用点（label 名锚定 · 2026-10-25 起行号不作判据）──
rows = re.findall(r"\|\s*`(\w+)`\s*\|\s*`(\w+\.rpy)`\s*\|\s*([^|]*?)\s*\|\s*`(\w+)`\s*\|", doc)
bad_rows, adrift = [], []
for target, fn, pos, where in rows:
    ent = BYNAME.get(fn)
    if not ent:
        bad_rows.append((target, fn, "文件缺失"))
        continue
    s = ent[1].lstrip("\ufeff")
    calls = [m.start(0) for m in re.finditer(r"^[ \t]*call %s\b" % re.escape(target), s, re.M)]
    jumps = [m.start(0) for m in re.finditer(r"^[ \t]*jump %s\b" % re.escape(target), s, re.M)]
    if not calls and not jumps:
        bad_rows.append((target, fn, "无 call/jump 接入"))
        continue
    if len(calls) > 1:
        bad_rows.append((target, fn, "call 点 %d 处（应唯一）" % len(calls)))
    calls = sorted(calls + jumps)
    labs = [(m.start(), m.group(1)) for m in re.finditer(r"^label (\w+):", s, re.M)]
    owners = set()
    for cp in calls:
        own = None
        for st, name in labs:
            if st < cp:
                own = name
            else:
                break
        owners.add(own)
    if where not in owners:
        bad_rows.append((target, fn, "所属 label 文档 %s vs 实际 %s" % (
            where, "/".join(sorted(str(o) for o in owners)))))
    m = re.match(r"L(\d+)", pos)
    if m:
        real = [i + 1 for i, l in enumerate(s.split("\n"))
                if re.search(r"\bcall %s\b" % re.escape(target), l)]
        if real and abs(real[0] - int(m.group(1))) > 30:
            adrift.append("%s L%s→%d" % (target, m.group(1), real[0]))
# 🔴 35ur（2026-10-25）：**空集守卫**——§6.2 表若再被改格式，`rows` 会变 0，
#   而 `not bad_rows` 恒真 ⇒ 静默 PASS（同族事故：`check_branches_reread.py` 已因它恒绿过一次）。
if not rows:
    bad_rows.append(("—", "—", "§6.2 表派生 0 行（表格式与正则不符 ⇒ ③ 无从核对）"))
_BAD_ROWS.extend(bad_rows)   # ⛔ 只供 `--json` 附带，不参与判定
_ADRIFT.extend(adrift)
ck("③调用点（%d 行 · label 锚定）" % len(rows), not bad_rows, str(bad_rows[:3]),
   kind="call_point_mismatch", file=(bad_rows[0][1] if bad_rows else None),
   note=str(bad_rows[:3]))
print("  ③调用点 %d 行 ｜ 不符 %d ｜ 行号仅参考（漂移 %d 处%s）" % (
    len(rows), len(bad_rows), len(adrift), ("：" + "；".join(adrift[:3])) if adrift else ""))

# ── ④ 🔴 从 start 完整寻路可达 ──
GRAPH = {}
for rel, s in ALL.items():
    ss = s.lstrip("\ufeff")
    labs = [(m.start(), m.group(1)) for m in re.finditer(r"^label (\w+):", ss, re.M)]
    for i, (st, name) in enumerate(labs):
        end = labs[i + 1][0] if i + 1 < len(labs) else len(ss)
        edges = set(re.findall(r"^\s*(?:jump|call) (\w+)", ss[st:end], re.M))
        # Ren'Py 语义：label 块末尾不是 return/jump/call 时，执行会**落空续行**
        # 进同文件下一个 label（2026-12-10 实证：d3 章改用落空续行后，
        # 旧图只认显式 jump/call ⇒ 可达 431→110、后半部全被判死代码）。
        _lines = [x.rstrip() for x in ss[st:end].split("\n") if x.strip()]
        _last = _lines[-1].strip() if _lines else ""
        if (i + 1 < len(labs) and _last
                and not _last.startswith(("return", "jump ", "call "))
                and "renpy.jump" not in _last and "full_restart" not in _last):
            edges.add(labs[i + 1][1])
        GRAPH.setdefault(name, set()).update(edges)
seen, dq = set(), deque(["start"] if "start" in GRAPH else [])
while dq:
    n = dq.popleft()
    if n in seen:
        continue
    seen.add(n)
    for t in GRAPH.get(n, ()):
        if t not in seen and t in GRAPH:
            dq.append(t)

TARGETS = re.findall(r"\|\s*`((?:d0|d1|d1b|d2|d3|d4|d5|d6|d7|d8|n3)_\w+)`\s*\|\s*`\w+\.rpy`\s*\|\s*[^|]*?\s*\|", doc)
TARGETS = sorted(set(TARGETS))
unreach = [t for t in TARGETS if t not in seen]
ck("④分支点从 `start` 完整寻路可达（%d 个）" % len(TARGETS), not unreach,
   "不可达: %s" % unreach, kind="unreachable",
   note="不可达: %s" % unreach)
print("  ④分支点 %d 个 ｜ 不可达 %d（从 start 可达 %d 个 label）" % (
    len(TARGETS), len(unreach), len(seen)))

_ok = sum(1 for _, o, _ in C if o)
print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
print("⭐ 结论：文档声明与实装%s" % ("**一致**" if _ok == len(C) else "**有漂移**"))
# 🔴 退出：`--json` ⇒ 同一份事实机读吐一遍（`pass`／`fail` 与 rc 语义严格一致）
_finish(0 if _ok == len(C) else 1)