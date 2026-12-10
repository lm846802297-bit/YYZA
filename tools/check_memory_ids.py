#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""记忆编号查重器 —— 防「35xx 编号撞号」（本项目 2026-10-10 已撞 3+ 次）。

🔴 为什么需要它（取证 2026-10-10）：
    实测 MEMORY.md + MEMORY_DETAIL.md 共 **54 个编号，其中 9 个重复**：
      · `35ba` ×3（含并行会话刚加的）· `35ae` ×3 · `35ad`/`35af`/`35ag`/`35ah`/`35ai`/`35ao`/`35ay` 各 ×2
    ⇒ **并行会话各自追加，编号是共享资源**，靠人 grep 极易撞。
    ⭐ AGENTS.md 已写明两条坑（我都踩过）：
      ① ⛔ 别用纯 `sorted()` —— 字符串序把 `35z` 排在 `35aa` **之后**（实测证实）
      ② ⛔ 判重别用编号（会被占用）⇒ 用**内容特征**
    ⇒ 本检查器把「查重」变成**机器动作**（不再靠自觉）。

判据：
    · **重复编号** ⇒ FAIL（同一编号出现在多处，语义混淆）
      ⚠️ 例外一：**MEMORY.md 的一行指针 ↔ DETAIL 的细则节** 是**设计意图**
      （索引版 + 细则仓），不算重复。判据＝「一个在 MEMORY 行内、一个在 DETAIL 标题」。
      ⚠️ 例外二（2026-10-25 补）：**DETAIL 主节 ＋ 同号补充节**（`### 35xx 补一…`）
      也是设计意图 —— 实测 35jv／35sd 早就是这个写法。判据＝DETAIL 侧**主节唯一**
      （补充节标题含「补／另／续」）。⛔ 主节出现 2 个才是真撞号。
    · **跨文件一号两义** ⇒ FAIL（同一编号在 MEMORY 索引行与 DETAIL **独立主节**
      各一份，但两边**讲的是不同主题**）—— ⛔ 这不是「索引 ↔ 细则」配对（配对是
      设计意图，本器明确放行），而是**编号债**：一处讲 A 主题、另一处讲 B 主题。
      ⚠️ 判定只对「DETAIL 独立主节」生效；`## §35xx` **指针节**形态**结构放行**
      （实测 40 个正常配对里 35yr=0.077／35zx=0.127 属「同题不同措辞」
      ⇒ 任何相似度阈值都会误报它们 ⇒ 只能靠结构判）。
    · **编号跳号/空洞** ⇒ INFO（不影响正确性）
    · **下一个可用编号** ⇒ 报告（供追加时取号）

用法：
    python tools/check_memory_ids.py            # 查重
    python tools/check_memory_ids.py --list     # 列出全部编号与位置
    python tools/check_memory_ids.py --next     # 只报下一个可用编号（并集口径）
    python tools/check_memory_ids.py --used     # 并集口径明细（collect 漏认的那些，含出处文件）

🔴 取号口径（2026-10-14 治本，判据 35gq 记录的坑）：`collect()` 只认「编号出现在**标题/索引行的开头**」，
    实测漏掉 `### MEMORY 瘦身裁下 · 35az（原 L208）`（编号在标题**中间**）⇒ `35az` 不进 ids ⇒
    `--next` 把一个**有正文的真判据**当空号发出去（本会话差点据此取号撞车，手工跨四文件并集查重才拦住）。
    ⇒ 正解＝**查重口径与取号口径分开**：查重看「同一编号多处」，取号看「任意位置出现过没有」，
      取号文件集＝`MEMORY.md`／`MEMORY_DETAIL.md`／`AGENTS.md`／全部日报（`.workbuddy/memory/20*.md`）。
    ⚠️ 并集口径 ⛔ 不参与 rc（正文引用别的判据是常态，拿它查重会把正常引用误判成重复）。

退出码：0 = 无真重复且写入规范完好 ｜ 1 = 有真重复**或写入规范被破坏**
        ｜ 2 = 文件缺失
        🔴 2026-10-14 修复（35dn 遗留收口）：`_spec_bad` 自 2026-10-10 加入起**只打印不参与 rc**
        ⇒ 「打印违规却 rc=0」＝ 35fu② 同族假绿，且本器**未注册进 run_checks** ⇒ 完全隐身。
        本版起红字纳入退出码（--next 纯查询路径保持 0）。
"""
import glob
import io
import os
import re
import string
import sys
from collections import defaultdict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

MEM = ".workbuddy/memory/MEMORY.md"
DET = ".workbuddy/memory/MEMORY_DETAIL.md"

# 判据 35wr（2026-10-28）：MEMORY.md 体积护栏与「取号前先看余量」。
#   写入规范第 ⑧ 条：≤9,400 字符；余量 <600 即触发下沉（m04377 口径：查余量＝9400−字符数）。
#   ⛔ 别在这里另写一份数字——两个常量就是唯一出处，改护栏只改这里。
MEM_CAP = 9400
MEM_HEADROOM_WARN = 600


def memory_headroom(path=MEM, cap=MEM_CAP, warn=MEM_HEADROOM_WARN):
    """返回一行「MEMORY.md 余量」说明（纯函数，便于对照注入）。

    ⛔ 读不到文件时回「未知」，别拿 0 当余量（判据 35pd：不知道也判红，⛔ 装作够用）。
    """
    try:
        # 🔴 口径统一（2026-11-07）：`newline=""` 保留 CRLF ⇒ 按**磁盘原始字符**算，
        #   与 `run_checks.py` 软提醒、`mem_sink.py::disk_chars` 完全一致。
        #   旧写法 `io.open()` 默认 universal newline 会吞掉 \r ⇒ 同一份 MEMORY.md
        #   少算每行 1 字符，余量虚高（实测 713 vs 938）⇒ 误判是否触发下沉。
        with io.open(path, encoding="utf-8", newline="") as f:
            n = len(f.read())
    except OSError:
        return "（MEMORY.md 体积：读不到 ⇒ 余量未知，⛔ 别当够用）"
    left = cap - n
    if left < 0:
        return ("⛔ MEMORY.md %d 字符 ≥ 上限 %d（超 %d）⇒ 先下沉再取号"
                % (n, cap, -left))
    if left < warn:
        return ("⚠ MEMORY.md %d 字符／余量 %d < %d ⇒ **先下沉 1 条再取号**（写入规范 ⑦⑧）"
                % (n, left, warn))
    return "✅ MEMORY.md %d 字符／余量 %d（≥%d，可直接取号）" % (n, left, warn)

# 编号形态：3[0-9] + 1~2 个小写字母（如 35a / 35ab / 35ba）
ID_RE = re.compile(r"\b(3[0-9][a-z]{1,2})\b")
# 标题式（DETAIL 的 ### 35xx）
# 🔴 C-9 收口修（2026-11-02）：认可选 `§` 前缀——`## §35ek·补` 这类指针节标题的
#   `§` 在编号前，旧正则 `^#{2,4}\s*` 后接 `§` 非数字 ⇒ 整个·补 条目被漏计，
#   导致「MEMORY 多指针 ↔ DETAIL 多·补条目」本应配对却被误判成真重复（实测 35ek×3/35lt×4）。
#   ✅ `§?` 只认一个可选前缀，编号本体仍是 `3[0-9][a-z]{1,2}`（⛔ 不放宽编号）。
TITLE_RE = re.compile(r"^#{2,4}\s*§?\s*(3[0-9][a-z]{1,2})\b")
# 行内式（MEMORY 的 `- **35xx`／`- 35xx`／裸 `35xx`）
# 🔴 2026-10-12 修（**实测漏 145 行**，判据 35fu）：
#   旧式 `r"^(?:-\s*\*\*)?(3[0-9][a-z]{1,2})\b"` 只认「裸 `35xx`」与「`- **35xx`」——
#   而 MEMORY.md 实际有 **145 行**写成 **`- 35xx …`（短横＋空格、⛔ 不带粗体）**
#   （如 `- 35f 看板章节编号先查最大号…`）⇒ 一条正则都不认 ⇒ **整批索引行隐形**。
#   实测口径：编号总数 **136（错）→ 172（对）**；真重复仍为 0（⛔ 不是误报源）。
#   ⚠️ 只放宽「行首前缀」，⛔ 不放宽编号本体（仍是 `3[0-9][a-z]{1,2}`）。
INLINE_RE = re.compile(r"^(?:-\s*(?:\*\*)?)?(3[0-9][a-z]{1,2})\b")
# ⭐ 2026-10-10 Round 5 补：MEMORY 里也可能用 `### 35xx` 形式（瘦身后留下的指针）
#    🔴 首版漏了这个 ⇒ **漏计 MEMORY 内的撞号**（实测 `35ba` 在 MEMORY 有 2 处，
#       一处是 `35ba …`、一处是 `- **35ba …**`，而 `### 35ba` 形式**两处都不匹配** ⇒ 漏报）。
#    ⭐ 教训：**判"编号重复"必须穷举该编号在本文件里的全部书写形态**
#       （与 35t/35af/35av/35bc 同族）。
MEM_TITLE_RE = re.compile(r"^#{2,4}\s*§?\s*(3[0-9][a-z]{1,2})\b")


def sort_key(i):
    """⭐ 正解排序：字母段按「长度 + 字母序」（⛔ 不用纯 sorted）。"""
    return (len(i[2:]), i[2:])


def _iter_content_lines(path):
    """产出 (行号, 行文本)：⛔ 跳过代码围栏内的行、跳过「编号范围」写法行。

    🔴 2026-10-31 加（跨文件一号两义）：`collect()` 与 `collect_detail_sections()`
       **必须共用同一份围栏/范围口径**——否则同一个节在两处被数成不同形态
       （「collect 看不见、sections 看得见」）⇒ 判据自相矛盾（判据 35t/35af 同族：
       形态不全 ⇒ 结论必错）。
    """
    if not os.path.exists(path):
        return
    range_re = re.compile(r"3[0-9][a-z]{1,2}\s*[–—\-~至]\s*3[0-9][a-z]{1,2}")
    in_fence = False
    for i, l in enumerate(open(path, encoding="utf-8").read().split("\n"), 1):
        # 围栏切换
        if l.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue          # ⛔ 代码块内不算
        if range_re.search(l):
            continue          # ⛔ 范围写法不算
        yield i, l


def collect():
    """返回 {编号: [(来源, 行号, 文本), ...]}"""
    ids = defaultdict(list)
    # ⚠️ 2026-10-10 修两处判据错：
    #    ① ⛔ **节标题里的「编号范围」不算独立编号**
    #       病灶：`## 35db–35di（…）`（表示本节含 8 条）被匹配到第一个编号 `35db`
    #             ⇒ 与真正的 `### 35db（…）` 撞 ⇒ 误报「真重复」。
    #       ✅ 行里若出现「编号 ＋ 连接符 ＋ 编号」⇒ 是**范围写法**，跳过该行。
    #    ② ⛔ **代码块（```…```）内的行不算** —— 实测：细则里举例
    #       「`### 35ad · 原文（下沉前…）`」被当成真标题 ⇒ 误报「35ad ×3」。
    #       ✅ 正解：跟踪 ``` 围栏状态，围栏内的行跳过。
    def _scan(path, kind, title_re, inline_re=None):
        for i, l in _iter_content_lines(path):
            m = title_re.match(l)
            if m is None and inline_re is not None:
                m = inline_re.match(l)
            if m:
                ids[m.group(1)].append((kind, i, l.strip()))

    _scan(DET, "DETAIL", TITLE_RE)
    _scan(MEM, "MEMORY", MEM_TITLE_RE, INLINE_RE)
    return ids


# 补充节识别：标题里编号之后紧跟「补N」「补充」「补记」等 ⇒ 是同一判据的追加段。
# 🔴 2026-10-25 修（4 组假报）：旧 classify 见 DETAIL >1 处即判 dup，
#    ⇒ 把「## 35jv 主节 + ### 35jv 补一」这种**本设计就允许**的写法误判成撞号。
#    实测 4 组：35jv／35sd（补充节写了「补」字）与 35ii／35kx（补充节⛔没写「补」）。
#    ⇒ 双管：① 判据认「补」类词；② 那两个不规范标题已改名为「补一」（不动编号，守 35ij／35nv）。
SUPP_RE = re.compile(r"^#{2,4}\s*§?\s*(3[0-9][a-z]{1,2})\s*(?:[｜|·・:：\-—–]\s*)?(补|另|续)")


def classify(entries):
    """判定该编号的重复是否「设计意图」。

    ✅ 设计意图（三种）：
      ① 恰好 1 处 —— 只有细则或只有索引，正常；
      ② 恰好 2 处且 DETAIL/MEMORY 各一 —— 索引 ↔ 细则配对；
      ③ DETAIL 内**主节唯一**，其余全是**补充节**（标题含「补/另/续」）——
         `## 35xx 主节` + `### 35xx 补一` 是既有惯例（35jv／35sd 都是），⛔ 不是撞号。
    ⛔ 真重复：
      · DETAIL 内出现 **≥2 个主节**（同一编号开了两条独立判据）——这是真撞号；
      · MEMORY 内两处；
      · 索引与细则形态对不上（如 3 处但 DETAIL 无主节）。

    ⚠️ ⛔ 别把判据放宽成「DETAIL 多处一律放行」：那样 `## 35xx` 写两遍也绿，
       等于把 35pe 要防的撞号彻底放过去（元门禁 ctrl_memory_ids 会因此失效）。
    """
    srcs = [e[0] for e in entries]
    if len(entries) == 1:
        return "ok"
    if len(entries) == 2 and sorted(srcs) == ["DETAIL", "MEMORY"]:
        return "ok"          # 索引 + 细则，正常

    det = [e for e in entries if e[0] == "DETAIL"]
    mem = [e for e in entries if e[0] == "MEMORY"]

    # 🔴 C-9 收口修（2026-11-02）：DETAIL 侧过滤两种「非独立主节」形态，⛔ 不判 dup：
    #   ① 合并标题（`§35gk／35ek`）——一个 `##` 标题含 2+ 编号（`／` 分隔），
    #      是「合并例」写法（35ls 并入不另立号），非第二个独立主节。
    #   ② `### 35xx` 子节——同编号已有 `## 35xx` 主节在**更早行号**（L15208 的
    #      `## §35po` 与 L15236 的 `### 35po` 同主题）⇒ `###` 是主节的展开子节。
    #   ⛔ 保留 `### 35xx` 无 `##` 父节的**独立判据**（315 个 `###` 中大量是独立判据，
    #      如 `### 35cj` 无父节）——只有「有父节」的 `###` 才是子节。
    _det_filtered = []
    for _e in det:
        _txt = _e[2]
        # ① 合并标题：`／` 后紧跟另一编号
        if re.search(r"／\s*(3[0-9][a-z]{1,2})", _txt):
            continue
        # ② `###` 子节：3 级标题且同编号已有更早的 `##` 主节
        if _txt.startswith("###"):
            _id = TITLE_RE.match(_txt)
            if _id:
                _has_parent = any(
                    d[0] == "DETAIL" and d[1] < _e[1] and d[2].startswith("##")
                    and not d[2].startswith("###")
                    and TITLE_RE.match(d[2]) and TITLE_RE.match(d[2]).group(1) == _id.group(1)
                    for d in det if d is not _e)
                if _has_parent:
                    continue
        _det_filtered.append(_e)
    det = _det_filtered

    if len(mem) > 1:
        # 🔴 C-9 收口修（2026-11-02）：MEMORY 多条指针 ↔ DETAIL 多条·补条目 = 合法配对。
        #   旧逻辑 `len(mem) > 1 ⇒ dup` 把「每条 MEMORY 指针各指向 DETAIL 一个·补条目」
        #   误判成真撞号（实测 35ek·补：DETAIL 有正向+反向 2 条 ·补，MEMORY 有 2 条指针
        #   各指其一，本应配对）。判据：① MEMORY 都是**指针行**（含 ⇒ §／·补／已下沉）；
        #   ② DETAIL 的**补充节数 ≥ MEMORY 指针数**（每个·补 最多被一条指针指向）。
        #   ⛔ 不放宽「MEMORY 真索引行」——那是讲独立内容的行，多条仍是真撞号。
        supps = [e for e in det if SUPP_RE.match(e[2])]
        ptr_like = all(re.search(r"⇒\s*§|·补|已下沉|详见", e[2]) for e in mem)
        if ptr_like and len(supps) >= len(mem):
            return "ok"
        return "dup"         # MEMORY 索引行重复 = 真撞号

    # DETAIL 侧：数「主节」（⛔ 非补充节）
    mains = [e for e in det if not SUPP_RE.match(e[2])]
    if len(mains) > 1:
        return "dup"         # 同一编号开了 2 条独立判据 = 真撞号
    if len(mains) == 0:
        # 只有补充节、没有主节 ⇒ 细则本体丢了（形如「补一」却无正文起点）
        return "dup" if len(det) > 1 else "ok"
    # 1 个主节 + N 个补充节（N≥1）⇒ 合法
    return "ok"


# ══════════════════════════════════════════════════════════════════════
# 🔴 跨文件一号两义（2026-10-31 · task-3）
#     形态：MEMORY.md 索引行讲主题 A ＋ MEMORY_DETAIL.md 同号**独立主节**讲主题 B
#           ⇒ 同一编号两处讲两件事 ＝ **编号债**（⛔ 不是「索引 ↔ 细则」配对）。
#     ⛔ 现有 classify() 只判「同号出现在多处」，**看不见**这种「一多一少」形态：
#        35zi＝MEMORY.md 讲「git 中文路径转义」／DETAIL 讲「运镜幅度不能用 MAD」。
# ══════════════════════════════════════════════════════════════════════
# 判定口径（**实测标定**，2026-10-31 于真实记忆文件）：
#   结构条件：MEMORY 有该 id 索引行（非纯指针行）∧ DETAIL 有该 id **独立主节**
#             （同名 `## §35xx` 指针节 ⇒ **整体放行**）
#   证据条件：① **识别性词元零重叠** ② 主题词元包含度 < 0.25
#   ⛔ 为什么必须用「识别性词元零重叠」而不是单一相似度阈值（实测）：
#       单一包含度阈值会把 **35xy 误报**：MEM 讲「新器验收…ctrl_ 对照件」、
#       DETAIL 讲「新建门禁器必须同一批补对照件」⇒ **同题**，却因措辞不同
#       只重合 0.167（＜阈值）⇒ 阈值口径分不开。
#       而 35zi 命中的只有「匹配」「工具」＝**全是通用词**；35xy 命中「ctrl」
#       ＝**专有词** ⇒ 判别式是「**共享里有没有专有词**」，不是「共享了多少」。
#   ⛔ 口径稳健性（判据 35mp：别拿一张人工关键词表当承重墙）：
#       本判据在 **3 张停用表（原/瘦身/零）× 5 档稀有度分档 = 15 种参数组合**下，
#       命中集合**恒为 {35zi}**（16 个候选群里唯一命中）⇒ 结论不依赖那张表。
#   ⛔ 只对「独立主节」生效：`## §35xx` 指针节**结构放行**（同题不同措辞普遍：
#       40 个正常配对里 35yr=0.077／35zx=0.127 属同题不同措辞）。
TWO_WAY_RECALL_MAX = 0.25
# 证据下限：主题词太少就没有「主题」可比（⛔ 别拿两三个字的短行判两义）。
TWO_WAY_MIN_MEM_TOKENS = 4
TWO_WAY_MIN_DET_TOKENS = 2
# 「稀有」判定：df ≤ N/divisor（实测 divisor 20/35/50/100/200 结果一致）
TWO_WAY_RARE_DIVISOR = 50
# 登记表超期天数（⛔ 默认只提示、不改退出码；见「失效断言」那条才是 rc=1）
TWO_WAY_PENDING_EXPIRY_DAYS = 30
TWO_WAY_PENDING_EXPIRY_IS_RED = False

# 🔴 显式「待裁定」登记表（⛔ 不静默放行、⛔ 也不直接报红卡住回归）。
#   每条带**理由 ＋ 取证日期**；「失效断言」见 two_way_status()。
#   ⚠️ 为何放在本文件内部常量、而不是新建 tools/*.json：
#      新建表会引入「文件漏 `git add` ⇒ 登记表读不到 ⇒ 判定行为漂移」的失败模式；
#      且本表**不豁免检查、只豁免后果**（每轮独立复算 ＋ 双向交叉断言）
#      ⇒ 它吞不了真红（判据 35ys：豁免不得吞真红）。
#   2026-10-31 主人裁定（35zi 让号）：DETAIL 运镜侧已改 36ag、MEMORY git 转义条
#   指针订正回真身 §43.18 ⇒ 本表清空；检出器**保留**（同形态再犯仍会被抓）。
#   历史标定叙述（上方注释块）保留——「35zi」在其中的引用是对 2026-10-31 之前状态的记录。
TWO_WAY_PENDING: dict = {}

# ── 主题词元 ─────────────────────────────────────────────────────────
# CJK 二元组（去虚词）＋ ASCII 词（≥3 字符、去停用词）
_ASCII_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_./\\-]*")
# 🔴 停用字表刻意**只收结构助词/虚词**（⛔ 不收实词承载字：收了会把「对照」这类
#    真词元切成碎片，如 35xy 的「对照件」→「照件」⇒ 反而制造假阴/假阳）。
#    ⚠️ 判据 35mp：这张表**不是承重墙**——实测去掉整张表，命中集合不变。
_STOP_CJK = set("的了在和也都而及与那你我他它这那些个只把被将从到就还会能可给让使"
                "并且以及一二三四五六七八九十零中上下里外前后每个再更还要没有无")
_STOP_ASCII = set("""the and for that this with from have has not are was were you your our
its his her they them then than also but out off over under again very can will just
should now about into more most some such only own same too here what which who whom
because while during before after above below between both each few nor""".split())

# MEMORY 索引行的「主题部分」解析
_MEM_ID_HEAD_RE = re.compile(r"^(?:-\s*(?:\*\*)?)?3[0-9][a-z]{1,2}\b")
_MEM_PTR_CLAUSE_RE = re.compile(r"[（(][^）)]{0,60}?§\s*3[0-9][a-z]{1,2}[^）)]{0,10}[）)]")
_MEM_TRAIL_SEC_RE = re.compile(r"(?:[｜|]?\s*(?:⇒|→|->)\s*)?§\s*3[0-9][a-z]{1,2}\s*$")
_PURE_PTR_RE = re.compile(r"^(已下沉|已退役|下沉|退役|⛔\s*已下沉)")
# DETAIL 节标题（⛔ 比 TITLE_RE 多认「§ 指针节」形态）
_DET_SEC_RE = re.compile(r"^(#{2,4})\s*(§\s*)?(3[0-9][a-z]{1,2})\b(.*)$")
_ANY_HEAD_RE = re.compile(r"^#{1,6}\s")
# 「识别性词元」判据：技术标识（含 _ . / + - 、数字、大小写混排）｜ASCII 术语（≥4 字母）
_TECHY_RE = re.compile(r"[_.+/\\-]|\d|[a-z][A-Z]")


def _topic_tokens(text):
    """主题词元集＝CJK 二元组（去虚词）＋ ASCII 词（≥3 字符、去停用词）。"""
    out = set()
    chars = [c for c in text if "\u4e00" <= c <= "\u9fff"]
    for i in range(len(chars) - 1):
        bg = chars[i] + chars[i + 1]
        if bg[0] in _STOP_CJK or bg[1] in _STOP_CJK:
            continue
        out.add(bg)
    for w in _ASCII_WORD_RE.findall(text):
        w = w.lower()
        while w and w[0] in "./-_":
            w = w[1:]
        while w and w[-1] in "./-_":
            w = w[:-1]
        if len(w) >= 3 and w not in _STOP_ASCII and not w.isdigit():
            out.add(w)
    return out


def _mem_core(line):
    """MEMORY 索引行的「主题部分」：去掉行首编号、尾部指针、纯指针标记。"""
    s = line.strip()
    s = _MEM_ID_HEAD_RE.sub("", s, count=1)
    s = _MEM_PTR_CLAUSE_RE.sub("", s)
    s = _MEM_TRAIL_SEC_RE.sub("", s)
    return s.strip("｜|·・:：-—– ").strip()


def collect_detail_sections():
    """返回 {编号: [节, ...]}，节＝dict(kind, line, head, body)。

    kind ∈ {"pointer"(`## §35xx` 指针节) / "main"(独立主节) / "supp"(补充节)}。

    🔴 2026-10-31 加：⛔ **别把 § 指针节塞进 collect()**——
       实测那样会让「真重复」从 10 个虚报到 30 个（`§35xx·补N` 补充节形态被
       当成第二个主节）⇒ 本器宁可维持原口径，另扫一份节形态表专门判「是不是指针节」。
    ⚠️ 节正文**到下一个标题（任意层级）为止**——⛔ 不然会把后面 `### 43.x` 那种
       无编号节的正文算进本节 ⇒ 主题词被无关内容稀释（判据 35t 同族：形态不全）。
    """
    out = defaultdict(list)
    cur = None
    for i, l in _iter_content_lines(DET):
        m = _DET_SEC_RE.match(l)
        if m:
            if m.group(2):
                kind = "pointer"
            elif SUPP_RE.match(l):
                kind = "supp"
            else:
                kind = "main"
            cur = {"kind": kind, "line": i, "head": l.strip(), "body": []}
            out[m.group(3)].append(cur)
        elif cur is not None:
            if _ANY_HEAD_RE.match(l):
                cur = None          # 任意标题 ⇒ 本节正文到此为止
                continue
            cur["body"].append(l)
    for lst in out.values():
        for sec in lst:
            sec["body"] = "\n".join(sec["body"])
    return out


def _doc_freq(sections):
    """df＝词元在多少个 DETAIL 节里出现过（N＝节数）。"""
    df = defaultdict(int)
    n = 0
    for sl in sections.values():
        for sec in sl:
            n += 1
            for t in _topic_tokens(sec["head"] + "\n" + sec["body"]):
                df[t] += 1
    return df, n


def _is_identifying(tok, df, n):
    """「识别性词元」＝能指名道姓的词：技术标识｜ASCII 术语（≥4 字母）｜稀有 CJK 二元组。"""
    if _TECHY_RE.search(tok):
        return True
    if tok.isascii() and len(tok) >= 4:
        return True
    return df.get(tok, 0) <= max(3, n // TWO_WAY_RARE_DIVISOR)


def detect_two_way(ids, sections=None):
    """🔴 跨文件一号两义：同一编号在 MEMORY 索引行与 DETAIL **独立主节**各一份，
    但两边**主题不重合** ⇒ 候选（编号债，须裁定改号 or 改内容）。

    返回 {编号: {...}}。
    ⛔ 放行四档（**绝不能**把正常配对判红）：
      ① DETAIL 侧是 `## §35xx` **指针节** ⇒ 结构放行（指针节就是索引行指向的细则本体）；
      ② MEMORY 侧是**纯指针行**（`已下沉 ⇒ §35xx`）⇒ 无主题可比 ⇒ 放行；
      ③ 主题词元太少（不足证据下限）⇒ 无主题可比 ⇒ 放行；
      ④ 索引行的**识别性词元在同号细则节里至少命中一个** ⇒ 同题 ⇒ 放行
         （35xy 属这一档：MEM「…ctrl_ 对照件」vs DETAIL「…补对照件…ctrl_*.py」⇒ 同题）。
    ⚠️ 多主节时取**最相似**那节（max recall）——⛔ 取 min 会把「一条真配对 ＋
       一条无关补充节」误判成两义 ⇒ 宁可漏报也不误报（判据 35fu：误报会打回合法写法）。
    """
    secs = collect_detail_sections() if sections is None else sections
    df, n_docs = _doc_freq(secs)
    out = {}
    for did in sorted(ids, key=sort_key):
        entries = ids[did]
        mem = [e for e in entries if e[0] == "MEMORY"]
        if not mem:
            continue
        sl = secs.get(did, [])
        if not sl:
            continue
        if any(s["kind"] == "pointer" for s in sl):
            continue                      # ① 指针节 ⇒ 天然同义
        mains = [s for s in sl if s["kind"] == "main"]
        if not mains:
            continue
        core = _mem_core(mem[0][2])
        if not core or _PURE_PTR_RE.match(core):
            continue                      # ② 纯指针行
        mt = _topic_tokens(core)
        if len(mt) < TWO_WAY_MIN_MEM_TOKENS:
            continue                      # ③ 证据不足
        mem_ident = sorted(t for t in mt if _is_identifying(t, df, n_docs))
        if not mem_ident:
            continue                      # 索引行没有专有词 ⇒ 无从判「是不是同题」
        best = None
        for sec in mains:
            dt = _topic_tokens(sec["head"] + "\n" + sec["body"])
            if len(dt) < TWO_WAY_MIN_DET_TOKENS:
                continue
            shared = mt & dt
            recall = len(shared) / float(len(mt))
            ident_hit = sorted(t for t in shared if _is_identifying(t, df, n_docs))
            cand = {"recall": recall, "ident_hit": ident_hit,
                    "mem_ident": mem_ident,
                    "ident_absent": [t for t in mem_ident if t not in dt],
                    "mem_line": mem[0][1], "mem_core": core,
                    "det_line": sec["line"], "det_head": sec["head"],
                    "mem_tokens": len(mt)}
            if best is None or cand["recall"] > best["recall"]:
                best = cand
        if best is None:
            continue
        if best["ident_hit"]:
            continue                      # ④ 有专有词重合 ⇒ 同题
        if best["recall"] >= TWO_WAY_RECALL_MAX:
            continue                      # 主题重合度过高 ⇒ 同题
        out[did] = best
    return out


def two_way_status(ids, two_way):
    """把两义候选分成三类，返回 (problems, warns, notes)。

    problems ⇒ rc=1 的真问题；warns ⇒ 只提示；notes ⇒ 已登记待裁定（🟡 不拦回归）。
    🔴 「失效断言」：登记表里的编号若**仍在两份记忆里、却已不再是两义**
       （＝已被修正）⇒ 报红「登记项失效」⇒ 逼人删登记项（参照
       `tools/scale_claims_allow.json` 的白名单失效断言 ＋
       `tools/check_style_canon_parity.py` 的 DECLARED_GAPS E3）。
       ⚠️ 范围：文件里**根本没有**这个编号时**不报红**（精简仓/沙箱夹具 ⛔ 不该假红）
          ⇒ 只提示「登记项已无对应编号，可删」。
    """
    import datetime as _dt
    problems, warns, notes = [], [], []
    for did in sorted(two_way, key=sort_key):
        info = TWO_WAY_PENDING.get(did)
        if info is None:
            problems.append("⛔ 跨文件一号两义（**未登记**）：%s" % did)
            continue
        age = None
        try:
            age = (_dt.date.today() - _dt.date.fromisoformat(info["since"])).days
        except Exception:
            age = None
        notes.append((did, info, age))
    for did, info in sorted(TWO_WAY_PENDING.items()):
        if did in two_way:
            continue
        ent = ids.get(did) or []
        has_mem = any(e[0] == "MEMORY" for e in ent)
        has_det = any(e[0] == "DETAIL" for e in ent)
        if has_mem and has_det:
            problems.append("⛔ 登记项失效：%s 仍在两份记忆里、却已不再是「跨文件一号两义」"
                            "（很可能已修正）⇒ 请从 TWO_WAY_PENDING 删除" % did)
        elif not has_mem and not has_det:
            warns.append("🟡 登记项「%s」在两份记忆里都已无此编号 ⇒ 可从 TWO_WAY_PENDING 删除"
                         % did)
    for did, info, age in notes:
        if age is not None and age > TWO_WAY_PENDING_EXPIRY_DAYS:
            msg = ("🟡 登记项「%s」已登记 %d 天 > %d 天上限 ⇒ 请主人裁定（改号 or 改内容）"
                   "，或重新复核后更新 since" % (did, age, TWO_WAY_PENDING_EXPIRY_DAYS))
            if TWO_WAY_PENDING_EXPIRY_IS_RED:
                problems.append(msg)
            else:
                warns.append(msg)
    return problems, warns, notes


def next_available(ids, used=None):
    """下一个可用编号（**按段轮转**：先 35xx，全耗尽后兜底 36xx）。

    🔴 `used`＝**取号专用并集**（见 `union_used`）：给了就一并排除。
    ⛔ 别把它并进 `ids`——那会把「正文里引用过别的判据」全算成重复（判据 35bc 同族）。

    🔴 2026-10-31 加（主理人实测：`35xx` 号池已全占 ⇒ `--next` 返回 None）：
       35xx 段（`35{a}{b}` 676 个 ＋ `35{a}` 26 个）全部用尽 ⇒ 往后没法再取新号。
       ⇒ 加**兜底段 36xx**。⛔ 兼容要求：**35xx 还有空号时输出与今天逐字一致**
         （⛔ 换段顺序就会改掉既有取号习惯）——故 35xx 的两个循环原样保留在前。
       ⚠️ 连带影响（⛔ 不在本器职责内，只报告不改）：`tools/gen_task_record.py`
          的取号正则写死 `35[a-z]{1,2}` ⇒ 落到 36xx 时它取不到号。
    """
    blocked = set(ids) | set(used or ())
    for prefix in ("35", "36"):
        for a in string.ascii_lowercase:
            for b in string.ascii_lowercase:
                c = f"{prefix}{a}{b}"
                if c not in blocked:
                    return c
        for a in string.ascii_lowercase:
            c = f"{prefix}{a}"
            if c not in blocked:
                return c
    return None


# 🔴 2026-10-14 取号口径治本（判据 35gq 记录的坑）：
#   `collect()` 只认「编号在**标题/索引行开头**」，实测漏掉
#   `MEMORY_DETAIL.md:4530` 的 `### MEMORY 瘦身裁下 · 35az（原 L208）`——编号在标题**中间**，
#   既不是 `^## 35xx` 也不是 `- 35xx` ⇒ `35az` 不进 `ids` ⇒ `--next` 把**有正文的真判据**当空号发出。
#   本会话因此差点撞号（手工跨四文件并集查重才拦住，实取 `35gq`／`35gs`）。
#   ⇒ 正解：**查重口径与取号口径分开**。取号看「任意位置出现过没有」，且必须穷举书写形态
#     （同 `35t`／`35af`／`35av`／`35bc` 一族：形态不全 ⇒ 结论必错）。
UNION_FILES = (
    "AGENTS.md",
    ".workbuddy/memory/MEMORY.md",
    ".workbuddy/memory/MEMORY_DETAIL.md",
)
UNION_GLOBS = (".workbuddy/memory/2*.md",)


def union_used():
    """取号用「已用编号集」＝上述文件里**任意位置**出现的 `3[0-9][a-z]{1,2}`。
    返回 (ids:set, where:{id: [文件, ...]})。⛔ 不参与重复判定与退出码。"""
    found = defaultdict(set)
    paths = list(UNION_FILES)
    for g in UNION_GLOBS:
        paths.extend(sorted(glob.glob(g)))
    for p in paths:
        if not os.path.exists(p):
            continue
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for m in ID_RE.finditer(text):
            found[m.group(1)].add(os.path.basename(p))
    return set(found), {k: sorted(v) for k, v in found.items()}



def check_spec_intact():
    """🔴 断言：**写入规范 6 条不得被下沉/改写**。

    ⭐ 来历：我**连犯 2 次**——MEMORY.md 超护栏时，第一/二批下沉
       都把写入规范**第 6 条（退役条款）**当普通长行沉掉了
        （它恰好在规范块末尾、行长 ~250 字符 ⇒ 被「挑最长行」命中）。
    ⭐ 判据：规范块在 MEMORY.md **开头**，其 6 条**必须完整留在 MEMORY.md**，
        ⛔ 不得被 `- **35xx** — 下沉见` 替代。

    🔴 2026-10-12 修（判据 35fu）：**旧版每跑必误报**——
        它只认 `> N. ` 行首形态，而 2026-10-12 瘦身把规范块压成**单行** `①…⑥`
        （`> 🔴🔴 **写入规范…**：① … ⑥ …`）⇒ 旧判据查 `> 1. ` 一条不中
        ⇒ 每次跑都打印「写入规范被破坏」6 条＋「不连续」1 条（**恒真误报**），
        而 rc 仍为 0（**它没参与退出码** ⇒ 更隐蔽：玩家只看到红字、门禁照绿）。
        ✅ 正解：**两种形态都认**——① `> N. ` 六行式；② 单行 `①…⑥` 式。
        ⚠️ 仍保留「连续性」检查：`> N. ` 形态须按序出现（防中间被挖走）。
    """
    _p = ".workbuddy/memory/MEMORY.md"
    if not os.path.exists(_p):
        return []
    _s = open(_p, encoding="utf-8", errors="replace").read()
    _bad = []

    # 形态②：单行 `①…⑥`（2026-10-12 起的现行形态）
    _circled = "\u2460\u2461\u2462\u2463\u2464\u2465"
    _single_ok = all(c in _s for c in _circled)
    if _single_ok:
        return []

    # 形态①：六行 `> N. `
    for _n in range(1, 7):
        _mark = "> %d. " % _n
        if _mark not in _s:
            _bad.append("写入规范第 %d 条不在 MEMORY.md（被下沉/删除？）" % _n)
    # ⚠️ 2026-10-10 修：原有一条**反向断言**「出现『下沉见…退役条款』即报」——
    #    但它会被**判据自己写的说明文字**匹配（我在 35dn 里写了这句）
    #    ⇒ 自指陷阱，恒真 ⇒ 误报（同 35ca「判重特征词太宽 ⇒ 恒真」一族）。
    #    ✅ 正解：改为**结构性检查**——规范块须**连续、按序**出现（⛔ 不查关键词）。
    _marks = []
    for _i, _l in enumerate(_s.split("\n")[:40], 1):
        _m = re.match(r"^>\s*([1-6])\.\s", _l)
        if _m:
            _marks.append((_i, int(_m.group(1))))
    _nums = [n for _, n in _marks]
    if _nums != [1, 2, 3, 4, 5, 6]:
        _bad.append("写入规范块不连续/不全（实测序号 %s，应 [1,2,3,4,5,6]）" % _nums)
    return _bad


def index_vanished(ids, ok_pairs):
    """🔴 判据 35ij：**索引整块消失**的自动报警。

    病灶（2026-10-14 实测）：MEMORY.md 被人从 337 行 20,567 字符改写为 41 行 4,214 字符，
    191 条判据索引条目消失；而本器是**行首锚定**（INLINE_RE = `^(?:- **)?35xx`），
    改写后的 id 全写在行内 ⇒ 一条也匹配不到 ⇒ 「索引+细则配对」从 122 掉到 **0**，
    但本器**照样 rc=0 全绿**（35fu② 同族：打印的数变了、退出码不变）。
    ⇒ 修法：DETAIL 侧仍有大量 `## 35xx` 细则、而 MEMORY 侧**一个行首编号都没有**时判红。
    """
    det = [k for k, v in ids.items() if any(e[0] == "DETAIL" for e in v)]
    mem = [k for k, v in ids.items() if any(e[0] == "MEMORY" for e in v)]
    return (len(det) >= 50 and not mem and not ok_pairs), len(det), len(mem)


def main():
    args = sys.argv[1:]
    if not os.path.exists(MEM) or not os.path.exists(DET):
        print("!! 记忆文件缺失")
        return 2

    _spec_bad = check_spec_intact()
    # 🔴 2026-10-14 修复（判据 35dn 遗留项收口）：红字**参与退出码**，不再只打印。
    if _spec_bad:
        print("🔴 写入规范被破坏：")
        for _b in _spec_bad:
            print("   %s" % _b)
        print("   详见 check_spec_intact 与 MEMORY.md 顶部写入规范块（形态错位还是被删须分判）。")
    ids = collect()
    # 🔴 取号并集（⛔ 不并入 ids，见 union_used 注释）：只用于 --next／报告，不参与重复判定
    _union, _where = union_used()
    dups = {k: v for k, v in ids.items() if classify(v) == "dup"}
    ok_pairs = {k: v for k, v in ids.items() if classify(v) == "ok" and len(v) == 2}
    nxt = next_available(ids, _union)
    _vanished, _n_det, _n_mem = index_vanished(ids, ok_pairs)
    if _vanished:
        print("🔴 MEMORY.md 里**一个行首形态的编号都没有**（实得 MEMORY %d / DETAIL %d / 配对 %d）"
              % (_n_mem, _n_det, len(ok_pairs)))
        print("   ⇒ 索引整块消失（⛔ 不是「下沉」）：改写成行内 id 会让本器的行首锚定全部漏掉。")
        print("   ⇒ 处置：复原 MEMORY.md 的索引条目（保留新增编号），或改造本器判据形态并登记。")

    if "--next" in args:
        print(nxt or "（用尽）")
        # 判据 35wr（2026-10-28 主人 m00896 ⑤）：取号前就知道该不该先下沉 ——
        #   手工数余量实测要数到 605 才停手（多会话在写、随时变），⇒ 让 --next 顺手报余量。
        print(memory_headroom())
        return 0

    # 🔴 2026-10-14 新增：并集口径明细（⛔ 只读，不参与 rc）
    if "--used" in args:
        only = sorted(set(_union) - set(ids), key=sort_key)
        print("取号并集口径（任意位置出现即算已用；⛔ 不作查重用）")
        print("─" * 96)
        print(f"  collect 口径（标题/索引行开头）: {len(ids)} 个")
        print(f"  并集口径                      : {len(_union)} 个")
        print(f"  并集独有（**只在正文/标题中间出现**，旧版 --next 会把它们当空号）: {len(only)} 个")
        for k in only:
            print(f"    {k:8} {'/'.join(_where.get(k, [])[:4])}")
        print()
        print(f"⭐ 下一个可用（并集口径）: {nxt or '（用尽）'}")
        return 0

    # 🔴 2026-10-31 加：跨文件一号两义（⛔ 放在 --next/--used 之后 ⇒ 查询路径保持快）
    _two_way = detect_two_way(ids)
    _tw_problems, _tw_warns, _tw_notes = two_way_status(ids, _two_way)

    if "--list" in args:
        print(f"{'编号':8} {'处数':>4}  位置")
        print("─" * 96)
        for k in sorted(ids, key=sort_key):
            v = ids[k]
            pos = "; ".join(f"{s} L{ln}" for s, ln, _ in v)
            if classify(v) == "dup":
                flag = " ⛔ 真重复"
            elif k in _two_way:
                # 🔴 2026-10-31 修（判据 35fu② 同族：打印红字但 rc 不变＝假绿）：
                #   原版对**已登记**的 35zi 也打 `⛔`，而 --list 的 rc 又不看两义
                #   ⇒ 红字与退出码两张皮。⇒ 已登记＝🟡（只提示）／未登记＝⛔（进 rc），
                #   与主路径 `two_way_status()` 的三分语义保持一致。
                flag = (" 🟡 跨文件一号两义（已登记待裁定）"
                        if k in TWO_WAY_PENDING else " ⛔ 跨文件一号两义（未登记）")
            elif len(v) == 2:
                flag = " （索引+细则）"
            else:
                flag = ""
            print(f"{k:8} {len(v):>4}  {pos}{flag}")
        print()
        print(f"编号总数 {len(ids)}  真重复 {len(dups)}  "
              f"索引+细则配对 {len(ok_pairs)}  下一个可用: {nxt}")
        # 🔴 2026-10-14：红字纳入退出码（同主路径语义）
        # 🔴 2026-10-31：未登记的跨文件一号两义也纳入（⛔ 打印 ⛔ 却 rc=0 ＝ 35fu② 假绿）
        _tw_unreg = [k for k in _two_way if k not in TWO_WAY_PENDING]
        return 1 if (dups or _spec_bad or _vanished or _tw_unreg) else 0

    print("=" * 96)
    print(f"记忆编号查重（{MEM} + {MEM_DETAIL_NAME}）")
    print("=" * 96)
    print(f"  编号总数: {len(ids)}")
    print(f"  取号并集口径已用: {len(_union)}（独有 {len(set(_union) - set(ids))} 个只在正文/标题中间出现）")
    print(f"  真重复  : {len(dups)}")
    print(f"  索引+细则配对（正常）: {len(ok_pairs)}")
    print(f"  跨文件一号两义（编号债）: {len(_two_way)}")
    print(f"  ⭐ 下一个可用编号: {nxt}")

    if dups:
        print()
        print("⛔ 真重复（同一编号出现在多处 ⇒ 语义混淆，须改号）：")
        for k in sorted(dups, key=sort_key):
            print(f"\n   {k} ×{len(dups[k])}")
            for s, ln, txt in dups[k]:
                print(f"      [{s} L{ln}] {txt[:84]}")
        print()
        print("⇒ 修复：保留先写入者，把后来者改为 **%s** 起的新号" % nxt)
        print("   ⚠️ 改号后须同步：MEMORY 指针 / 引用它的文档 / 日志")
        return 1

    # 🔴 2026-10-31：跨文件一号两义 ⇒ 报告 ＋ rc（未登记 ⇒ 红；已登记 ⇒ 🟡 不拦回归）
    if _two_way or _tw_problems or _tw_notes or _tw_warns:
        print()
        if _two_way:
            print("🔍 跨文件一号两义（同一编号两处讲两件事 ⇒ 编号债，须裁定）：")
            for did in sorted(_two_way, key=sort_key):
                info = _two_way[did]
                reg = TWO_WAY_PENDING.get(did)
                print("\n   %s｜主题重合度 %.3f < 阈值 %.2f ｜识别性词元零重叠（%s）"
                      % (did, info["recall"], TWO_WAY_RECALL_MAX,
                         "已登记待裁定" if reg else "**未登记**"))
                print("      [MEMORY L%-4d] %s" % (info["mem_line"], info["mem_core"][:88]))
                print("      [DETAIL L%-4d] %s" % (info["det_line"], info["det_head"][:88]))
                if reg:
                    print("      登记日 %s ｜ 理由：%s" % (reg["since"], reg["why"]))
                    print("      ⇒ ⛔ 待主人裁定（改号 or 改内容）；已登记 ⇒ 本条不拦回归")
        for _w in _tw_warns:
            print()
            print(_w)
        for _p in _tw_problems:
            print()
            print(_p)
        if _tw_problems:
            print("   ⇒ 处置：主人裁定改号 or 改内容；改完须**同步删除**登记项"
                  "（否则「失效断言」会报红）")
            print("   ⚠️ 改号后须同步：MEMORY 指针 / 引用它的文档 / 日志")
            return 1

    # 🔴 2026-10-14：写入规范被破坏 ⇒ rc=1（此前红字只打印不拦＝35fu② 同族假绿）
    if _spec_bad:
        print()
        print("🔴 写入规范被破坏 %d 处 ⇒ **rc=1**（已纳入退出码；须修复 MEMORY.md 或按团队裁定适配判据形态）"
              % len(_spec_bad))
        return 1

    # 🔴 2026-10-14：索引整块消失 ⇒ rc=1（判据 35ij；此前配对归零仍全绿）
    if _vanished:
        return 1
    print()
    print("✅ 无真重复（同号若为「MEMORY 索引 ↔ DETAIL 细则」配对，属设计意图）"
          "＋无未登记的跨文件一号两义")
    return 0


MEM_DETAIL_NAME = "MEMORY_DETAIL.md"

if __name__ == "__main__":
    sys.exit(main())
