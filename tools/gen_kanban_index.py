# -*- coding: utf-8 -*-
"""
tools/gen_kanban_index.py —— 看板/待办清单「章节自动索引」生成与体检（2026-09-29）
============================================================================

为什么要有这个脚本
----------------------------------------------------------------------------
`docs/00_看板与总览/开发进度.md` 已 870 KB / 7688 行 / 236 章，主人反馈「找不到东西」。
人工维护目录会腐化（09-28 实测：2 组撞号 + 9 个章节完全没编号）。本脚本把
「扫描 → 体检 → 生成目录」做成一条命令，**可重跑**，新增章节后刷新一次即可。

用法
----------------------------------------------------------------------------
    python tools/gen_kanban_index.py              # 体检模式：只报问题，不改文件
    python tools/gen_kanban_index.py --write      # 写入/刷新两份文档的索引块
    python tools/gen_kanban_index.py --check      # 只读自检：0=索引已最新／1=有漂移／2=不可比
    python tools/gen_kanban_index.py --write --doc 开发进度   # 只处理指定文档

退出码
----------------------------------------------------------------------------
    0 = 无问题（或写入成功且无问题）
    N = 检出的问题条数（撞号 + 无编号 + 编号乱序），上限 255
    ⛔ 验收写 `exit != 0`，别写 `== 1`。

    🔴 `--check` 专用退出码（登记在 `tools/generators.json` 的 `check_flag`，
       `tools/check_gen_drift.py` 的只读入口）：
        0 = 索引块与正文一致；1 = 有漂移（点出首个差异行）；2 = 不可比（缺标记块／缺时间戳）。
    ⚠️ 裸跑（体检模式）**本来就是只读**（不写盘）⇒ 过去 `check_gen_drift.py`
       跑裸 argv 再比 md5，**恒「无漂移」＝假绿**。登记 `--check` 后这条假绿被堵死。

铁律（改本脚本前先读）
----------------------------------------------------------------------------
1. ⛔ **不复制任何基线数字**：章节数/行数/撞号数一律现算，别写死。
2. ⛔ **行尾必须原样保持**：开发进度.md 是 **LF**，待办清单是 **CRLF**。
   读 bytes → 检测 `b"\r\n"` → 按原分隔符 split/join。写裸 `\r` 会把多行粘成一坨
   （本库已踩过 2 次，见 MEMORY 铁律「CRLF 文档插块分隔符必须写 \r\n」）。
3. ⛔ **只改索引块 + 只改标题行**：不得增删正文行——正文行号是 R 挂点基线，
   动了会让 `_verify_progress_doc.py` 报漂移。改标题内容不改变行数，安全。
4. 索引块以 `<!-- AUTO-INDEX-BEGIN -->` / `<!-- AUTO-INDEX-END -->` 界定，
   重复运行是**替换**而非追加（幂等）。

编号规范（本库约定）
----------------------------------------------------------------------------
    `## <中文数字>、<标题>`  ——  例：`## 二百二十六、xxx（2026-09-29）`
    · `〇` / `零` 视为同一字符（规范化后再判撞号）
    · 允许 `二百零九·一` 这种「挂靠 + 点号后缀」形式，用于**事后插章**——
      避免把后面 N 章全部重排（重排会打断全库既有引用，代价远大于后缀）。
"""
import io
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径
import os
import re
import sys
import collections
import datetime

# 🔴 2026-10-09 修：Windows 控制台默认 GBK，print 含 emoji（⛔/⚠/✅）会抛
#   UnicodeEncodeError 崩在**最后一行打印** ⇒ 扫描已完成但结果打印失败、exit=1。
#   （与 check_rpy.py / _verify_progress_doc.py 同病，MEMORY §41.20/§41.21）
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs", "00_看板与总览")

TARGETS = {
    "开发进度": os.path.join(DOCS, "开发进度.md"),
    "待办清单": os.path.join(DOCS, "待办清单_20260915.md"),
    # 2026-09-29 切割：§七~§一百九十九 原文迁出，编号不变，同受编号体检与索引覆盖
    "历史归档": os.path.join(DOCS, "历史轮次章节_归档_20260929.md"),
}

BEGIN = "<!-- AUTO-INDEX-BEGIN -->"
END = "<!-- AUTO-INDEX-END -->"
# 文末全量索引（顶部只放精简版，避免 236 行目录把 §一 总览顶到几百行之后）
FULL_BEGIN = "<!-- AUTO-INDEX-FULL-BEGIN -->"
FULL_END = "<!-- AUTO-INDEX-FULL-END -->"

RECENT_N = 30      # 顶部精简索引保留的「最近章节」条数
HEAD_N = 6         # 顶部常驻的结构区章节数（开发进度的 §一~§六）

# 标题行：`## <编号>、<其余>`。编号允许中文数字/〇零/·/字母后缀
H2 = re.compile(r"^##\s+§?(?P<num>[〇零一二三四五六七八九十百千两]+(?:[·．.][〇零一二三四五六七八九十]+)?)、(?:[ \t]*)?(?P<rest>.*)$")
BARE_H2 = re.compile(r"^##\s+(?!<)(?P<rest>.*)$")
DATE = re.compile(r"(20\d\d-\d\d-\d\d)")
# 📜/📑 开头＝**有意不编号的结构块**（归档指针、索引块本身），豁免「缺编号」告警，
# 但仍计入索引（方便在目录里找到）。⛔ 别把它们改成中文数字编号——会占用正式号段。
STRUCT_H2 = re.compile(r"^##\s*(📜|📑|[-—=·\s]+[A-Za-z\u4e00-\u9fff]|[-—=]{3,})")


def read_lines(path):
    """按原文件行尾读取，返回 (lines, eol)。eol 为 '\r\n' 或 '\n'。"""
    with open(path, "rb") as f:
        raw = f.read()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8")
    # 统一按 \n 切，再去掉可能的 \r（保证后续处理简单，写回时再补回）
    lines = text.split("\n")
    if eol == "\r\n":
        lines = [l[:-1] if l.endswith("\r") else l for l in lines]
    return lines, eol


def write_lines(path, lines, eol):
    body = eol.join(lines)
    # 🔴 2026-10-09 自审修正：tail 以 FULL_END 收尾，而原文末换行（split 出的 ""
    #    元素）被挪到了索引块**之前** ⇒ 本函数写出的文件恒缺尾换行（实测看板/待办/
    #    归档三份均以 `>` 结尾）。文本文件应以行尾结束，此处统一补齐。
    if body and not body.endswith(eol):
        body += eol
    with open(path, "wb") as f:
        f.write(body.encode("utf-8"))


def norm_num(num):
    """编号规范化：〇→零，去首尾空白。用于撞号判定。"""
    return num.replace("〇", "零").strip()


def clean_title(rest, maxlen=52):
    """去掉标题里的日期括号与 markdown 噪音，截断到 maxlen。"""
    s = rest.strip()
    s = re.sub(r"[（(]\s*20\d\d-\d\d-\d\d[^）)]*[）)]", "", s)  # 去日期段
    s = s.replace("`", "").replace("**", "").replace("~~", "")
    s = re.sub(r"\s+", " ", s).strip(" ·-—")
    if len(s) > maxlen:
        s = s[: maxlen - 1] + "…"
    return s or "（无标题）"


def extract_date(rest):
    m = DATE.search(rest)
    return m.group(1) if m else "—"


def scan(lines):
    """扫描所有 ## 章节，返回 [(lineno, num|None, rest, date)] 与问题清单。"""
    rows, problems = [], []
    counter = collections.Counter()
    for i, line in enumerate(lines, 1):
        if not line.startswith("## "):
            continue
        m = H2.match(line)
        if m:
            num, rest = m.group("num").strip(), m.group("rest")
            # 🔴 2026-10-10 修：只把含「百/千」的编号当章节（二百XX/三百XX）
            #   否则章节内 `## 一、`～`## 五、` 子标题会污染索引表、引发撞号
            if "百" in num or "千" in num:
                counter[norm_num(num)] += 1
            else:
                # 子标题（一～八）不计数、不进索引，但仍记录行号供内部参考
                num = None
        elif STRUCT_H2.match(line):
            rows.append((i, None, line[3:], "—"))
            continue
        else:
            m2 = BARE_H2.match(line)
            num, rest = None, (m2.group("rest") if m2 else line[3:])
            problems.append("line %d：章节无编号（应写作 `## <中文数字>、<标题>`）→ %s"
                            % (i, line[:60]))
        rows.append((i, num, rest, extract_date(rest)))

    for k, v in sorted(counter.items()):
        if v > 1:
            hits = [r[0] for r in rows if r[1] and norm_num(r[1]) == k]
            problems.append("撞号 `%s` ×%d（行 %s）⛔ 改号前先 grep 全库引用"
                            % (k, v, "、".join(str(x) for x in hits)))
    return rows, problems


def _table(rows):
    """把 rows 渲染成 markdown 表格行。"""
    out = ["| 编号 | 标题 | 日期 | 行号 |", "|---|---|---|---|"]
    for ln, num, rest, date in rows:
        # num=None ＝ 有意不编号的结构块（📜/📑），用 — 标记，不写「无编号」（后者像告警）
        tag = ("§" + num) if num else "—"
        out.append("| %s | %s | %s | %d |" % (tag, clean_title(rest), date, ln))
    return out


def _now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def build_index_block(name, rows, nlines, mode="brief", ts=None):
    """生成索引块文本（不含 BEGIN/END 标记行）。

    mode='brief' —— 顶部精简索引：结构区 + 最近章节，避免长目录把正文顶走。
    mode='full'  —— 文末全量索引：全部章节，供 Ctrl+F 检索。
    ts —— 生成时间戳。缺省取当前时间；`--check` 会**复用磁盘上的时间戳**，
        否则「用现在的时间比对昨天的索引」会恒报漂移（这是本条最容易踩的坑）。
    """
    ts = ts or _now_str()
    dated = [r for r in rows if r[3] != "—"]
    span = "｜记录跨度 %s → %s" % (dated[0][3], dated[-1][3]) if dated else ""
    out = []

    if mode == "brief":
        out.append("## 📑 自动章节索引（`tools/gen_kanban_index.py` 生成 · %s）" % ts)
        out.append("")
        out.append("> 本文档共 **%d 章 / %d 行**%s。⛔ **本块由脚本生成，手工改动会被下次运行覆盖**；"
                   % (len(rows), nlines, span))
        out.append("> 增删章节或改标题后重跑：`python tools/gen_kanban_index.py --write`")
        out.append(">")
        if name == "开发进度":
            out.append("> **🔎 查「当前状态」**：→ §一 总览（最新数字）／§二 资产明细／§五 待办清单。")
            out.append("> **🔎 查「下一步干什么」**：→ `待办清单_20260915.md`（头部即当前剩余项）。")
            out.append("> **🔎 查「某轮干了什么」**：按日期在文末**全量索引**里定位行号，再 Ctrl+F 跳转。")
            out.append("> 📦 §七~§一百九十九 已归档至 `历史轮次章节_归档_20260929.md`（编号不变，按同一编号去那里搜）。")
        elif name == "历史归档":
            out.append("> **🔎 本文件＝主看板 §七~§一百九十九 的原文归档**（2026-09-29 切割迁出，**编号一律未改**）。")
            out.append("> 全库引用 `§七`~`§一百九十九` 时，在主看板搜不到就来本文件搜**同一编号**。")
            out.append("> ⛔ **只读**：新章节一律追加到主看板并从 §二百二十八 起编号，不得复用本号段。")
        else:
            out.append("> **🔎 本文档＝可执行视图**（状态＋下一步）；记账权威＝`开发进度.md`。")
            out.append("> ⚠️ 文件名 `20260915`＝初版日期，**非最后更新日**（内容持续维护至今）。")
            out.append("> 📦 本文引用的 `§xxx` 若在主看板搜不到，去 `历史轮次章节_归档_20260929.md` 按同一编号找。")
        out.append(">")
        # 结构区（常驻）
        out.append("**① 结构区（常驻）**")
        out.append("")
        out += _table(rows[:HEAD_N])
        out.append("")
        # 最近章节
        recent = rows[-RECENT_N:] if len(rows) > HEAD_N + RECENT_N else rows[HEAD_N:]
        out.append("**② 最近 %d 章（倒序见文末全量索引）**" % len(recent))
        out.append("")
        out += _table(recent)
        out.append("")
        hidden = len(rows) - HEAD_N - len(recent)
        if hidden > 0:
            out.append("> 其余 **%d 章**（%s ~ %s）见**文末「全量章节索引」**，或直接 Ctrl+F 搜章节号。"
                       % (hidden,
                          rows[HEAD_N][0] and ("§" + (rows[HEAD_N][1] or "?")) or "",
                          "§" + (recent[0][1] or "?") if recent else ""))
        return out

    # full
    out.append("## 📑 全量章节索引（文末 · `tools/gen_kanban_index.py` 生成 · %s）" % ts)
    out.append("")
    out.append("> 共 **%d 章**。⛔ 脚本生成，手改会被覆盖。"
               "查当前状态看顶部索引；查某一轮按日期搜本节行号。" % len(rows))
    out.append("")
    out += _table(rows)
    return out


def strip_block(lines, begin, end):
    """移除一对标记之间的旧索引块（幂等的前提：先把上次产物清干净）。"""
    out, skip = [], False
    for l in lines:
        s = l.strip()
        if s == begin:
            skip = True
            continue
        if s == end:
            skip = False
            continue
        if not skip:
            out.append(l)
    return out


def shift_rows(rows, off):
    """行号整体平移 off（插入索引块后，正文章节行号会下移）。"""
    return [(ln + off, num, rest, date) for ln, num, rest, date in rows]


def _index_rows(lines, begin, end):
    """从索引块里抽 [(编号 or "", 行号), …]（判据 35ub·补5）。

    ⛔ 不依赖表格列数：只认「首格是编号、末格是数字」。
    """
    out, inside = [], False
    for l in lines:
        s = l.strip()
        if s == begin:
            inside = True
            continue
        if s == end:
            inside = False
            continue
        if not inside or not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 2 or not cells[-1].isdigit():
            continue
        out.append((cells[0], int(cells[-1])))
    return out


def self_check_lines(lines):
    """判据 35ub·补5：索引自检（纯函数，便于对照）。返回问题列表。"""
    probs = []
    n = len(lines)
    for label, b, e in (("顶部精简索引", BEGIN, END), ("文末全量索引", FULL_BEGIN, FULL_END)):
        if not any(l.strip() == b for l in lines):
            continue
        rows = _index_rows(lines, b, e)
        if not rows:
            probs.append("%s：块在但抽不到任何索引行（表格格式变了？）" % label)
            continue
        for num, ln in rows:
            if ln < 1 or ln > n:
                probs.append("%s：§%s 行号 %d 越界（共 %d 行）" % (label, num, ln, n))
                continue
            actual = lines[ln - 1]
            if not actual.startswith("## "):
                probs.append("%s：§%s 标 %d 行，实际不是 `## ` 行：%r"
                             % (label, num, ln, actual[:40]))
                continue
            key = num.lstrip("§")
            if key and key != "—" and key not in actual:
                probs.append("%s：§%s 标 %d 行，该行标题不含此编号：%r"
                             % (label, num, ln, actual[:40]))
    return probs


TS_IN_INDEX = re.compile(r"生成 · (\d{4}-\d{2}-\d{2} \d{2}:\d{2})")


def _index_ts(lines):
    """从磁盘上的**文末全量索引块**头部抽出生成时间戳。

    ⛔ 必须在 FULL_BEGIN..FULL_END 区间里找：两处索引头都带 `生成 · <ts>`，
    而 `--check` 要比的是「同一时刻的产物」。抽不到返回 None（⇒ rc=2 不可比）。
    """
    inside = False
    for l in lines:
        s = l.strip()
        if s == FULL_BEGIN:
            inside = True
            continue
        if s == FULL_END:
            break
        if inside:
            m = TS_IN_INDEX.search(l)
            if m:
                return m.group(1)
    return None


def _check_index(name, lines, clean, rows, eol):
    """`--check`：磁盘上的索引块是否等于「按当前正文应生成」的结果（⛔ 不写盘）。

    rc：0 = 一致；1 = 有漂移（点出首个差异行）；2 = 不可比（缺标记块或缺时间戳）。

    🔴 时间戳必须**取自磁盘**：索引头含 `生成 · <时间>`，若用 `datetime.now()`
       比对，昨天的索引永远不等于今天的期望值 ⇒ 恒报漂移（假红）。
    ⚠️ 比的是「文本」不是「列表」：`write_lines` 会补尾换行 ⇒ read 回来多一个 ""
       元素，按列表比会永远差 1 项（`--write` 自检那条踩过的坑）。
    """
    ts = _index_ts(lines)
    if ts is None:
        print("  CHECK-RC2: 索引块不存在或缺时间戳 ⇒ 无法比对（先跑 `--write`）")
        return 2

    brief = build_index_block(name, rows, len(clean), "brief", ts=ts)
    full = build_index_block(name, rows, len(clean), "full", ts=ts)
    OFF = len(brief) + 3          # BEGIN + brief + END + 1 空行
    brief = build_index_block(name, shift_rows(rows, OFF), len(clean), "brief", ts=ts)
    full = build_index_block(name, shift_rows(rows, OFF), len(clean), "full", ts=ts)

    pos = next((i for i, l in enumerate(clean) if l.startswith("## ")), None)
    if pos is None:
        pos = 1 if clean and clean[0].startswith("#") else 0
    head = clean[:pos]
    body = clean[pos:]
    want = head + [BEGIN] + brief + ["", END] + body + [FULL_BEGIN, ""] + full + [FULL_END]

    want_txt = "\n".join(want).rstrip("\n")
    got_txt = "\n".join(lines).rstrip("\n")
    if want_txt == got_txt:
        print("  CHECK-OK: 索引与正文一致（%d 章／正文 %d 行）" % (len(rows), len(clean)))
        return 0

    wl, gl = want_txt.split("\n"), got_txt.split("\n")
    ln = min(len(wl), len(gl)) + 1
    for i in range(min(len(wl), len(gl))):
        if wl[i] != gl[i]:
            ln = i + 1
            break
    print("  CHECK-DRIFT: 索引块与正文不一致（磁盘 %d 行／应生成 %d 行；首个差异第 %d 行）"
          % (len(gl), len(wl), ln))
    print("      ⛔ 刷新：`python tools/gen_kanban_index.py --write`"
          + ("（或 `--write --doc %s`）" % name if name != "开发进度" else ""))
    return 1


def process(name, path, do_write, do_check=False):
    if not os.path.exists(path):
        print("  ⛔ 文件不存在：%s" % path)
        return 2 if do_check else 1
    lines, eol = read_lines(path)

    print("=" * 74)
    print("【%s】%s" % (name, os.path.relpath(path, ROOT)))
    print("=" * 74)

    # 体检用「去掉旧索引块后的正文」——否则会把索引自身的标题也算成章节
    clean = strip_block(strip_block(lines, BEGIN, END), FULL_BEGIN, FULL_END)
    # 🔴 2026-10-11 修「非幂等」bug：strip_block 只删**标记之间**的行，
    #    `FULL_END` 之后残留的尾元素（write_lines 补的尾换行 ⇒ split 出的 ""）
    #    会在下一轮落进 `body` 末尾、紧挨 `FULL_BEGIN` 累积
    #    ⇒ 每跑一次 `--write` 就多 1 个空行（实测 1089→1090→1091…；待办/归档/进度三份均中招）。
    #    ⛔ 修法＝重建前统一剥掉正文尾部空行（这些空行只是索引块的分隔副产物，无内容）。
    while clean and clean[-1] == "":
        clean.pop()
    rows, problems = scan(clean)
    print("  章节 %d ／ 正文行数 %d ／ 行尾 %s" % (
        len(rows), len(clean), "CRLF" if eol == "\r\n" else "LF"))
    if problems:
        for p in problems:
            print("  ⚠ " + p)
    else:
        print("  ✅ 编号体检通过：无撞号、无缺编号章节")

    if do_check:
        # 🔴 体检问题（撞号／缺编号）与「索引是否最新」是两件事：
        #    本分支只判**索引新鲜度**（check_gen_drift 的契约），
        #    编号问题由 `tools/check_kanban_index.py` 管。⛔ 别混成一个 rc。
        return _check_index(name, lines, clean, rows, eol)

    if do_write:
        had = (len(lines) != len(clean))
        _before_rows = len(_index_rows(lines, FULL_BEGIN, FULL_END))
        brief = build_index_block(name, rows, len(clean), "brief")
        full = build_index_block(name, rows, len(clean), "full")
        # brief 插在首个 `## ` 之前；此后所有章节行号统一 +OFF（章节必在该点之后）
        OFF = len(brief) + 3          # BEGIN + brief + END + 1 空行
        brief = build_index_block(name, shift_rows(rows, OFF), len(clean), "brief")
        full = build_index_block(name, shift_rows(rows, OFF), len(clean), "full")

        pos = next((i for i, l in enumerate(clean) if l.startswith("## ")), None)
        if pos is None:
            pos = 1 if clean and clean[0].startswith("#") else 0
        head = clean[:pos]
        body = clean[pos:]
        # ⛔ 分隔空行必须放在标记块**内部**——放在块外会被 strip 漏掉，每次运行累积一行（已踩过）
        top = [BEGIN] + brief + ["", END]
        tail = [FULL_BEGIN, ""] + full + [FULL_END]
        new = head + top + body + tail
        write_lines(path, new, eol)

        # 🔴 判据 35ub·补5（2026-10-27）：写完自己算账 —— ⛔ 别等 check_kanban_index 事后发现。
        after_lines, _ = read_lines(path)
        sc = self_check_lines(after_lines)
        after_rows = len(_index_rows(after_lines, FULL_BEGIN, FULL_END))
        if after_rows < _before_rows:
            sc.append("文末索引行数减少：%d → %d（章节被吃掉？）"
                      % (_before_rows, after_rows))
        if not sc:
            # ⚠️ 比「文本」不比「列表」：write_lines 会补尾换行 ⇒ read_lines 回来多一个 "" 元素，
            #    按列表比会永远差 1 项（实测报了「有 0 行不同」的假红）。
            want = "\n".join(head + top + body + tail).rstrip("\n")
            got = "\n".join(after_lines).rstrip("\n")
            if want != got:
                wl, gl = want.split("\n"), got.split("\n")
                diff = sum(1 for a, b in zip(wl, gl) if a != b) + abs(len(wl) - len(gl))
                sc.append("幂等性不合：同输入再生成有 %d 行不同（%d vs %d 行）"
                          % (diff, len(wl), len(gl)))
        if sc:
            print("  ⛔ 索引自检失败 %d 项（判据 35ub·补5 · rc=3）：" % len(sc))
            for _p in sc[:8]:
                print("     · " + _p)
            return 3
        print("  ✅ 索引自检通过：%d 行索引全部指向对应 `## ` 行（%d→%d 只增不减）"
              % (after_rows, _before_rows, after_rows))
        print("  ✅ 已%s索引（顶部精简 %d 行 ＋ 文末全量 %d 行；行尾保持 %s）"
              % ("刷新" if had else "新建", len(brief), len(full),
                 "CRLF" if eol == "\r\n" else "LF"))
    return len(problems)


def main():
    # 🔴 判据 36as：⛔ 未知参数不得静默落进「裸跑＝写盘」分支
    guard(("--write", "--check", "--doc", "--help", "-h"), takes_value=("--doc",))
    argv = sys.argv[1:]
    # 🔴 判据 35nq：只读出口必须排在**任何写盘动作之前**（`--help` 静默写盘＝事故）。
    #    2026-11-03 实测：给 `--check` 开白名单却漏了 `--help` ⇒ `check_argv_help_guard` 判红。
    if "--help" in argv or "-h" in argv:
        print(__doc__ or "用法: python tools/gen_kanban_index.py [--write|--check]")
        print("选项：")
        print("  （无参数）   只做编号体检（**不写盘**；裸跑本来就是只读）")
        print("  --write      重跑并写盘（刷新三份文档的 AUTO-INDEX 块）")
        print("  --check      只读自检：0=索引与正文一致／1=有漂移／2=有目标不可比（⛔ 不写盘）")
        print("  --doc <名>   只处理单个目标（开发进度 / 待办清单 / 历史归档）")
        print("  --help, -h   显示本帮助（只读）")
        return 0
    do_write = "--write" in argv
    do_check = "--check" in argv
    only = None
    if "--doc" in argv:
        try:
            only = argv[argv.index("--doc") + 1]
        except IndexError:
            print("⛔ --doc 后需跟文档名（开发进度 / 待办清单）")
            return 2

    if do_check:
        # 🔴 契约：rc 0=所有目标索引最新／1=有漂移／2=有目标不可比。
        #    ⛔ 别把「编号体检有问题」折进这里（那是 check_kanban_index 的事）。
        worst = 0
        for name, path in TARGETS.items():
            if only and only != name:
                continue
            worst = max(worst, process(name, path, False, do_check=True))
        print("=" * 74)
        if worst == 0:
            print("✅ --check：所有目标的索引与正文一致")
        elif worst == 1:
            print("⚠ --check：检出索引漂移 ⇒ 跑 `python tools/gen_kanban_index.py --write`")
        else:
            print("⛔ --check：有目标无法比对（rc=2，⛔ 别当成「一致」）")
        print("=" * 74)
        return worst

    total = 0
    for name, path in TARGETS.items():
        if only and only != name:
            continue
        total += process(name, path, do_write)

    print("=" * 74)
    if total == 0:
        print("✅ 全部通过：编号体检零问题%s。" % ("，索引已刷新" if do_write else ""))
    else:
        print("⚠ 共检出 %d 处编号问题%s。" % (total, "（索引仍已刷新）" if do_write else ""))
    print("=" * 74)
    return min(total, 255)


if __name__ == "__main__":
    sys.exit(main())
