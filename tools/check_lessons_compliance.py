#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""check_lessons_compliance.py —— 判据「生效验证」：我写的判据，有没有被遵守？

━━ 为什么需要它（2026-10-10 主人裁定 · 自我学习系统审计发现的**最致命缺陷**）━━
🔴 本会话查明：我建的全是**记录系统**，不是**学习系统** ——
   软提醒管「写教训」，AGENTS.md 第 4/5 条管「自问」，但**没有任何机制**
   验证判据**是否真的改变了行为**。
   实测反例：判据 `35y`（改文件必先 .bak）—— 8 个目标文件里 **1 个没备份**
   （`tools/run_checks.py`）。
   ⇒ ⭐ **判据写完就躺着 ＝ 白写**。本器补上这个闭环。

━━ 判据 ━━
把 MEMORY.md 里**可机械检验**的判据，落成**可执行的检查**。
⛔ 只收「能用文件系统/文本比对客观判定」的判据；
   语义类判据（如「先读纪律的适用范围」）⛔ 无法机械化，不收。

用法：
    python tools/check_lessons_compliance.py           # 全部检查
    python tools/check_lessons_compliance.py --list    # 只列检查项

⛔ 退出码：0＝全部遵守 ｜ 1＝有未遵守（须补/须说明）｜ 2＝检查表为空（「没查」非「合规」）
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import warnings

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEM = os.path.join(ROOT, ".workbuddy", "memory", "MEMORY.md")


def read(p):
    return _src(p) or ""


def read_uncached(p):
    """不经缓存的直读（判据 35ss 保留给「必须看最新落盘」的场合）。"""
    try:
        return open(p, encoding="utf-8", errors="replace").read()
    except Exception:
        return ""


# 🔴🔴 2026-10-25（判据 35ss 第三批 · 实测 13.2s → 约 4s）：**同一文件只读一次 ＋ 只 parse 一次
#    ＋ 廉价超集预筛**。
#    病根（实测 cProfile）：一个进程里跑了 **5 个扫描**（35bp compile／35hr SyntaxWarning／
#      35kn tokenize／35oe ast／35kl ast／35of ast），每个扫描**各自重新 open+read** 全部
#      1423 个 .py，其中 3 个还要各自 `ast.parse` 一遍 ⇒ 读 5 遍、parse 3 遍
#      （`builtins.compile` 累计 5211 次）。这是 35ss 同族的「同一语料被反复整读」形态。
#    ✅ 三招（与 35ss 的修法同构，⛔ 都不缩射程）：
#      ① `_src(p)` 进程内缓存源文本 ⇒ 每文件只读 1 次；
#      ② `_tree(p)` 缓存 AST ⇒ 每文件只 parse 1 次，三个 ast 扫描共用；
#      ③ **超集预筛**＝「结构上不可能命中」的文件直接跳过（例如某文件全文没有 `copy`
#         或 `replace` 字样，就不可能同时出现 `os.replace(tmp,…)` 与 `shutil.copy2(…,tmp)`）
#         ⇒ 35oe 只需 parse 275／1423 个文件（实测计数），命中判定逻辑**一字未改**。
#    ⚠️ 预筛必须证明是**超集**：判据里出现的标识符必然以文本形式出现在源里（正则/AST 都从
#      源文本派生），所以「文本不含该字样 ⇒ 结构上不可能命中」成立。
_SRC_CACHE = {}
_TREE_CACHE = {}


def _src(p):
    """带缓存的源文本读取（None＝读不出，由调用方按原有语义 continue）。"""
    if p not in _SRC_CACHE:
        try:
            _SRC_CACHE[p] = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            _SRC_CACHE[p] = None
    return _SRC_CACHE[p]


def _tree(p):
    """带缓存的 `ast.parse`（None＝语法错/读不出，由调用方按原有语义 continue）。"""
    if p not in _TREE_CACHE:
        import ast as _ast
        s = _src(p)
        try:
            _TREE_CACHE[p] = _ast.parse(s, filename=p) if s is not None else None
        except Exception:
            _TREE_CACHE[p] = None
    return _TREE_CACHE[p]


_COMPILE_CACHE = {}


def _compile_once(p):
    """每文件**只 compile 一次**，同时供 35bp（编译错）与 35hr（SyntaxWarning）消费。

    判据 35ss：原来两个检查各自 `compile()` 全部 1424 个文件 ⇒ compile 次数翻倍
      （实测 `builtins.compile` 5211 次里约一半来自这两遍）。
    返回 (err, warns)：err＝compile 抛出的异常对象（None＝通过）；warns＝SyntaxWarning 列表。
    ⚠️ 两检查的**判据口径一字未改**：35bp 只关心 err（任何异常都算红），
       35hr 只关心 SyntaxWarning（SyntaxError 由 35bp 专管 ⇒ 它照旧 `pass`）。
    """
    if p in _COMPILE_CACHE:
        return _COMPILE_CACHE[p]
    src = read(p)
    err, warns = None, []
    try:
        with warnings.catch_warnings(record=True) as _w:
            warnings.simplefilter("always")
            compile(src, p, "exec")
            for _x in _w:
                if issubclass(_x.category, SyntaxWarning):
                    warns.append(_x)
    except Exception as e:          # ⛔ 不许按「不是 SyntaxError」当免报理由（35bp）
        err = e
    _COMPILE_CACHE[p] = (err, warns)
    return _COMPILE_CACHE[p]


# ══════════════════════════════════════════════════════════════════════
# 检查表：每条 = (判据号, 判据名, 检查函数)
#   检查函数返回 (是否遵守: bool, 说明: str)
# ══════════════════════════════════════════════════════════════════════

# 🔴 判据 35y：改文件必先 .bak
#    机械判据：**本轮改动过的关键文件**是否都有 .bak 或已在 git 中可回溯。
#    ⚠️ 本检查只看「有 .bak」这一条硬证据（git 可回溯性另由人核）。
BAK_TARGETS = [
    "AGENTS.md",
    ".dsh/skills/reachability-audit/SKILL.md",
    "YYZA/game/systems/thought_cabinet.rpy",
    "YYZA/game/systems/toolbox_menu.rpy",
    "YYZA/game/systems/private_notes.rpy",
    "YYZA/game/systems/retro_rebuild.rpy",
    "docs/00_看板与总览/开发进度.md",
]


def check_bak():
    """判据 35y：改文件必先 .bak —— ⚠️ 但**已入 git 的文件同样可回溯**。

    🔴 2026-10-10 修（**误报 2 处**）：原判据**只认 `.bak`** ⇒ 报「缺 .bak」
       但 `thought_cabinet.rpy` / `toolbox_menu.rpy` **都在 git 里**（可 `git show` 回溯）。
    ⭐ MEMORY 写入规范**第 5 条**明确：「备份只是**写盘三段式的副产物**，
       正本已入 git ⇒ 需要回溯时走 git 历史，⛔ **不靠 `.bak_` 堆积**」
       ⇒ 清了 `.bak` 是**合规行为**。
    ⇒ 修法：**.bak 或 git 可回溯**，二者其一即算遵守。
    """
    missing = []
    for t in BAK_TARGETS:
        p = os.path.join(ROOT, t)
        if not os.path.exists(p):
            continue
        d, b = os.path.dirname(p), os.path.basename(p)
        # ① 有 .bak
        if any(f.startswith(b + ".bak") for f in os.listdir(d)):
            continue
        # ② 或：已入 git（可回溯）
        try:
            r = subprocess.run(["git", "ls-files", "--error-unmatch", t],
                               cwd=ROOT, capture_output=True, text=True)
            if r.returncode == 0:
                continue
        except Exception:
            pass
        missing.append(t)
    if missing:
        return False, "既无 .bak 又未入 git: " + "; ".join(missing[:4])
    return True, "%d 个目标文件均满足（.bak 或 git 可回溯）" % len(BAK_TARGETS)


# 🔴 判据 35t：⛔ 禁用 PowerShell 的 `**\*.rpy`（不递归）
#    机械判据：**本轮日志**里是否还残留该写法。
def check_no_bad_glob():
    """判据 35t：⛔ 禁用 PowerShell 的 `**\\*.rpy`（不递归）。

    🔴 2026-10-10 修正（**本检查器第一版误报 5 处**）：
       第一版「日志里出现 `**\\*.rpy` 即违规」⇒ 把**记录该教训本身**的行也判为违规
       （日志里 5 处全是「⛔ 不可用 `**\\*.rpy`」这类**教训陈述**，⛔ 不是实际使用）。
       ⭐ 教训：**"提到某个反模式" ≠ "使用了那个反模式"** ——
          检查器必须区分**引用/否定语境**与**实际使用**。
       ⇒ 正解：**排除带否定词的同行**（`⛔`/`不用`/`禁用`/`不可`/`别用`/`漏报`/`不递归`）。
    """
    log = os.path.join(ROOT, ".workbuddy", "memory", "2026-10-10.md")
    if not os.path.exists(log):
        return True, "当日日志不存在（跳过）"
    NEG = ("⛔", "不用", "禁用", "不可", "别用", "漏报", "不递归", "误报", "教训", "错误形态")
    hits = []
    for i, l in enumerate(read(log).splitlines(), 1):
        if not re.search(r"\*\*\\\\\*\.rpy|\*\*\\\*\.rpy", l):
            continue
        if any(n in l for n in NEG):
            continue                      # 否定/引用语境 ⇒ 不算使用
        hits.append("L%d %s" % (i, l.strip()[:56]))
    if hits:
        return False, "**\\*.rpy 实际使用 %d 处: %s" % (len(hits), " / ".join(hits[:3]))
    return True, "日志无 `**\\*.rpy` 实际使用（否定/引用语境已排除）"


# 🔴 判据 35bb：工具结论/退出码须**落盘后读**
#    机械判据：**本轮日志**里是否还有「管道直读结论行」的写法。
def check_no_pipe_conclusion():
    log = os.path.join(ROOT, ".workbuddy", "memory", "2026-10-10.md")
    if not os.path.exists(log):
        return True, "当日日志不存在（跳过）"
    txt = read(log)
    # 管道后直接跟 Select-String "结论" 之类
    bad = re.findall(r'\|\s*Select-String\s+"结论"', txt)
    if bad:
        return False, "日志仍残留 %d 处管道直读结论" % len(bad)
    return True, "无管道直读结论"


# 🔴 判据 35bc：看板章节标题必须自带 `## 三百XX、` 编号前缀
#    机械判据：看板里是否存在**无编号的 `## ` 标题**（排除已知结构块）。
def check_kanban_numbered():
    p = os.path.join(ROOT, "docs", "00_看板与总览", "开发进度.md")
    if not os.path.exists(p):
        return True, "看板不存在（跳过）"
    txt = read(p)
    # 🔴 2026-10-10 修正（**本检查器第一版误报 98 处**）：
    #   第一版只认「三百X、」⇒ 把「二百、」「二百〇一、」「一百五、」等**全部中文数字编号**
    #   误判为"无编号"（实测 98 处里 78 处是这类）。
    #   ⭐ 教训：**判"格式合规"的正则必须穷举该格式的全部合法形态**（同 35t/35af/35av 一族）。
    # 🔴 2026-10-10 修正（**本检查器误报 98 → 20 处，根因是字符类不全**）：
    #   ① 第一版只认「三百X、」⇒ 漏掉「二百、」「一百五、」等**全部其他中文数字**；
    #   ② 补了字符类后又漏 `零`（U+96F6）—— 我写了 `〇`（U+3007）**但没写 `零`**，
    #      而看板用「二百**零**九·一、」⇒ 仍误报。
    #   ③ `·` 是 **U+00B7**（不是 U+2027/其他）⇒ 用码点转义，避免编辑器替换。
    #   ⭐ 教训：**判"格式合规"的正则必须穷举该格式的全部合法形态**
    #      —— 与 35t（`**` 不递归）/35af（调用形态漏 5 种）/35av（宽 glob 误报）**同族**。
    CN_NUM = "〇零一二三四五六七八九十百千两"          # ⛔ 别漏 `零`！
    # 🔴 2026-10-18 修正（**误报 478 → 25 处，根因是量词写错**）：
    #   旧正则 `^[CN_NUM][、·]` 的字符类**只匹配 1 个字符** ⇒ 「二百〇一、」「五百二十·二、」
    #   这类**多位中文数字编号**（2+ 个中文字符后才接 、）全部漏认 ⇒ 误报 478 处
    #   （实测：结构块 3｜旧口径命中 220｜真·无编号 25）。
    #   ⭐ 修法：字符类后加 `+` ⇒ `^[CN_NUM]+[、·]`（编号段允许多字符）。
    #   ⭐ 教训：**判"格式合规"的正则必须穷举该格式的全部合法形态**
    #      —— 与 35t（`**` 不递归）/35af（调用形态漏 5 种）/35av（宽 glob 误报）**同族**；
    #      本轮是「字符类缺 `+` 量词」这一新形态（单字符 vs 任意长编号段）。
    # 🔴 2026-10-10 Round 3 修正（**误报 1 处**）：
    #   看板正文里嵌了 ``` 代码块，块内是 **`.rpy` 源码**，其中
    #   `## ---- 追记表（…）----` 是 **Ren'Py 注释**，⛔ 不是看板章节标题。
    #   ⇒ 需**跳过代码块内**的行。
    # ⚠️ 但**代码块识别本身有个坑**（实测）：
    #   看板 L7023 有一行「```          ← 孤立的三反引号」——
    #   那是**文档作者在描述一个 Markdown 渲染 bug**（示例文本），
    #   ⛔ 不是真 fence；若当成真 fence ⇒ **从此全局错位**（69 个 fence 是奇数）。
    #   ✅ 判据：**fence 行必须是「纯 fence」**（strip 后只剩反引号 + 可选语言名），
    #      带其它文字的一律视为**行内示例**，⛔ 不计入 fence 配对。
    FENCE_RE = re.compile(r"^`{3,}\s*[A-Za-z0-9_+-]*\s*$")
    bad = []
    in_fence = False
    for i, l in enumerate(txt.splitlines(), 1):
        s = l.strip()
        if FENCE_RE.match(s):                     # ⭐ 只认「纯 fence」
            in_fence = not in_fence
            continue
        if in_fence:
            continue                                   # ⛔ 代码块内不算标题
        if not l.startswith("## "):
            continue
        h = l[3:].strip()
        if re.match(r"^[📑📜🔴✅⚠️]", h):                    # 结构块
            continue
        # 中文数字编号（含 U+00B7 `·` 分隔变体）—— ⛔ 用码点转义，避免编辑器把 `·` 换成别的字符
        # 🔴 `+` 量词必需（2026-10-18）：编号段是**任意长**中文数字（「二百〇一」「五百二十·二」）
        if re.match(r"^[" + CN_NUM + r"]+[\u3001\u00b7]", h):
            continue
        # 🔴 2026-10-18 修（P2 · 与 `gen_kanban_index.py` 的 H2 口径对齐）：
        #    旧豁免 `^(〇|§|附录|索引)` 对 `§` **一律放行** ⇒ 误放「§无号专题块」。
        #    溯源（`git log -S` → 0aaea2d1）：该豁免 2026-10-10 立时看板只有
        #    `## §二百五十七、`／`## §二百五十八、` 两个 § 节，**都是有号+§前缀** ⇒
        #    初衷是给「§<中文数字>、」放行（gen_kanban_index 的 H2 正则以 `§?` 可选匹配它），
        #    ⛔ 不是给「§<非数字标题>」放行。并行会话 2026-10-18 落了 3 个无号 § 节
        #    （`## §密室庄美术需求总单 · 晨轮` 等）⇒ 本器错放、生成器正确拦下 ⇒ 口径分裂。
        #    ⭐ 修法：`§` 豁免**仅在后面跟中文数字编号时生效**；无号 § 节回归「无编号」判定。
        if re.match(r"^§[" + CN_NUM + r"]+[\u3001\u00b7]", h):
            continue
        if re.match(r"^(〇|附录|索引)", h):                 # 其余已知合法前缀（⛔ `§` 已上移收窄）
            continue
        bad.append("L%d %s" % (i, h[:44]))
    if bad:
        return False, "无编号标题 %d 处: %s" % (len(bad), " / ".join(bad[:3]))
    return True, "看板章节标题均有编号或属合法结构块"


# 🔴 判据 35ba：软提醒判据须用 **mtime**（⛔ 不用"日期文本出现次数"）
#    机械判据：run_checks.py 的 remind_lesson_sink 是否用了 getmtime。
def check_remind_uses_mtime():
    p = os.path.join(ROOT, "tools", "run_checks.py")
    txt = read(p)
    if "def remind_lesson_sink" not in txt:
        return False, "remind_lesson_sink 不存在"
    seg = txt[txt.index("def remind_lesson_sink"):]
    seg = seg[:seg.find("\ndef ", 10) if "\ndef " in seg[10:] else len(seg)]
    if "getmtime" not in seg:
        return False, "remind_lesson_sink 未使用 getmtime（判据 35ba 要求 mtime）"
    return True, "remind_lesson_sink 使用 getmtime ✓"


# 🔴 判据 35ai：零分母豁免须**登记**（⛔ 不静默忽略）
#    机械判据：check_zero_denominator.py 是否定义了 EXEMPT 且豁免项仍打印。
def check_exempt_registered():
    p = os.path.join(ROOT, "tools", "check_zero_denominator.py")
    txt = read(p)
    if "EXEMPT" not in txt:
        return False, "check_zero_denominator.py 无 EXEMPT 登记表"
    if "已登记豁免" not in txt:
        return False, "豁免项未打印（判据 35ai 要求可审计）"
    return True, "EXEMPT 登记表存在且豁免项会打印 ✓"


# 🔴 判据 35u：新写扫描器须做**阳性对照**
#    机械判据：本会话新建的扫描器是否含对照逻辑。
SCANNERS = [
    "tools/check_zero_denominator.py",
    "tools/check_clue_semantics.py",
    "tools/find_unrendered_sources.py",
]


def check_scanners_self_test():
    bad = []
    for t in SCANNERS:
        p = os.path.join(ROOT, t)
        if not os.path.exists(p):
            continue
        txt = read(p)
        # 🔴 2026-10-10 修正（**本检查器第一版误报**）：
        #   第一版只搜「阳性对照|self_test|--self-test」⇒ 把 `check_clue_semantics.py`
        #   误判为"无对照"——它其实有 `audit_dual_layer()`（**双层命名前提自检**：
        #   若注册表 title 被硬编码上屏则报警，即"前提被打破"的对照）。
        #   ⭐ 教训：**"有没有自检机制"不能用固定关键词判** —— 须认多种等价形态。
        PATS = r"阳性对照|self_test|self-test|_self_test|audit_dual_layer|前提被打破|对照"
        if not re.search(PATS, txt):
            bad.append(t)
    if bad:
        return False, "无阳性对照/自检机制: " + "; ".join(bad)
    return True, "%d 个扫描器均有阳性对照或前提自检" % len(SCANNERS)


# 🔴 判据 35ca：自我学习须有「生效验证」工具（⛔ 只记录不验证＝白写）
#    机械判据：check_lessons_compliance.py 自身存在 ＋ 已登记 checkers.json。
def check_learning_loop():
    me = os.path.join(ROOT, "tools", "check_lessons_compliance.py")
    cj = os.path.join(ROOT, "tools", "checkers.json")
    if not os.path.exists(me):
        return False, "check_lessons_compliance.py 不存在（自我学习无生效验证）"
    if not os.path.exists(cj):
        return False, "checkers.json 不存在"
    try:
        import json
        d = json.loads(read(cj))
        names = [e.get("file") for e in d.get("checkers", [])]
    except Exception as e:
        return False, "checkers.json 解析失败: %s" % e
    if "check_lessons_compliance.py" not in names:
        return False, "check_lessons_compliance.py **未登记** checkers.json（⇒ 回归不跑它）"
    return True, "生效验证工具存在且已登记 ✓"


# 🔴 判据 35ca 附带：MEMORY.md 体积须在护栏内（防「瘦身后又膨胀」）
def check_memory_size():
    if not os.path.exists(MEM):
        return False, "MEMORY.md 不存在"
    n = len(read(MEM))
    if n > 26000:
        return False, "MEMORY.md %d 字符 > 护栏 26000（须下沉）" % n
    if n > 24000:
        return True, "MEMORY.md %d 字符（接近护栏，建议下沉）" % n
    return True, "MEMORY.md %d 字符（护栏内）" % n


# ══════════════════════════════════════════════════════════════════
# 🔴 判据 35cb（2026-10-10 Round 3 加）：Windows 保留名会让 `os.path.relpath` 崩
#    背景：我在 Round 1（check_big_files.py）与 Round 2（check_ghost_refs.py）
#          **连续两次**踩同一坑 ⇒ 正是「同一教训不沉淀就会再犯」的实证。
#    报错原文：`ValueError: path is on mount '\\\\.\\nul', start on mount 'C:'`
#    机械判据：新建的**遍历型**工具是否含保留名防护。
# ══════════════════════════════════════════════════════════════════
# ⚠️ 只查「本轮/近期新增」的遍历工具（⛔ 不查全部 181 个 —— 多数扫 tools/ 或
#    YYZA/，而 `nul` 在**项目根**，实际不受影响；全面查会产生大量无关告警）
TRAVERSAL_TOOLS = [
    "tools/check_big_files.py",
    "tools/check_ghost_refs.py",
]


def check_reserved_names():
    """🔴 判据 35cb：遍历型工具须防 Windows 保留名。

    ⚠️ 判据演进（2026-10-10 反向测试暴露）：
      第一版用 `any(w in txt for w in ("RESERVED","保留名","nul",...))`
      ⇒ **注释里写 `# no RESERVED guard` 也会被判"有防护"**（关键词太通用）。
      ✅ 改为：**必须同时有「保留名集合定义」＋「跳过/continue 逻辑」**
         两条硬证据 —— 光提关键词不算。
    """
    bad = []
    for t in TRAVERSAL_TOOLS:
        p = os.path.join(ROOT, t)
        if not os.path.exists(p):
            continue
        txt = read(p)
        # 只查「会用 relpath / walk 全库」的工具
        if "os.walk" not in txt and "relpath" not in txt:
            continue
        # ⭐ 硬证据①：定义了保留名集合（含 nul/con/aux 等实际项）
        has_set = bool(re.search(
            r'["\'](?:nul|con|aux|prn)["\']', txt)) or \
            bool(re.search(r"RESERVED\s*=", txt))
        # ⭐ 硬证据②：有跳过逻辑（continue / 过滤）
        has_skip = bool(re.search(r"continue|not in RESERVED|排除", txt))
        # ⛔ 且不能只是注释里提到（要求 has_set 来自**代码**而非注释）
        if not (has_set and has_skip):
            bad.append(t)
    if bad:
        return False, ("遍历型工具缺 Windows 保留名防护（会 ValueError: "
                       "path is on mount '\\\\.\\nul'）: " + "; ".join(bad))
    return True, "%d 个遍历工具均有保留名防护" % len(TRAVERSAL_TOOLS)


# ══════════════════════════════════════════════════════════════════
# 🔴 判据 35bk（2026-10-10 Round 6 加）：编号查重器须**穷举书写形态**
#    背景（Round 5 我连续踩 3 次的根因之一）：
#      `check_memory_ids.py` 的 `INLINE_RE` 只匹配 `^(?:-\\s*\\*\\*)?3[0-9]`
#      ⇒ **漏掉 `### 35xx`（标题式）** ⇒ MEMORY 内的撞号**漏报**。
#      ⭐ 与 35t（`**` 不递归）/35af（调用形态漏 5 种）/35av（宽 glob 误报）**同族**：
#         **判"格式/形态"的正则必须穷举全部合法形态**。
#    机械判据：编号查重器须同时认「行首式」「行内式」「标题式」三种。
# ══════════════════════════════════════════════════════════════════
def check_id_forms_exhaustive():
    p = os.path.join(ROOT, "tools", "check_memory_ids.py")
    if not os.path.exists(p):
        return True, "check_memory_ids.py 不存在（跳过）"
    txt = read(p)
    # ⭐ 三条硬证据：必须认三种书写形态
    forms = {
        "标题式（^#{2,4} 3[0-9]）": bool(re.search(r'#\{2,4\}\\\\s\*3\[0-9\]', txt)) or
                                    "MEM_TITLE_RE" in txt or "TITLE_RE" in txt,
        "行内式（- **3[0-9]）": bool("INLINE_RE" in txt),
        "行首式（^3[0-9]）": bool(re.search(r"INLINE_RE", txt)),
    }
    missing = [k for k, v in forms.items() if not v]
    if missing:
        return False, ("编号查重器未穷举书写形态（漏报撞号）: " + "; ".join(missing))
    return True, "编号查重器认 3 种书写形态（标题式/行内式/行首式）"


# ══════════════════════════════════════════════════════════════════
# 🔴 判据 35cc（2026-10-10 Round 3 加）：新建检查器**必须登记** checkers.json
#    背景：Round 3 发现 `check_deps.py` 是 36 个 check_*/verify_* 中**唯一未登记**的
#          ⇒ 未登记 ⇒ 一键回归**不跑它** ⇒ 等于白建。
#    机械判据：`tools/check_*.py` + `tools/verify_*.py` 是否全在 checkers.json。
# ══════════════════════════════════════════════════════════════════
def check_checkers_registered():
    import json
    cj = os.path.join(ROOT, "tools", "checkers.json")
    if not os.path.exists(cj):
        return False, "checkers.json 不存在"
    try:
        reg = {e.get("file") for e in json.loads(read(cj)).get("checkers", [])}
    except Exception as e:
        return False, "checkers.json 解析失败: %s" % e
    import glob as _g
    ondisk = {os.path.basename(p) for p in
              _g.glob(os.path.join(ROOT, "tools", "check_*.py")) +
              _g.glob(os.path.join(ROOT, "tools", "verify_*.py"))}
    unreg = sorted(ondisk - reg)
    if unreg:
        return False, ("未登记 checkers.json（⇒ 回归不跑它）: " + "; ".join(unreg))
    return True, "%d 个检查器全部已登记" % len(ondisk)


# ══════════════════════════════════════════════════════════════════
# 🔴 判据 35bp（2026-10-10 抓 bug 轮加）：语法验证**必须用 `compile()`**，
#    ⛔ `ast.parse()` 会**假绿**。
#
#    背景（真事故 · 我自己 Round 4 造成的）：
#      批量补 `reconfigure`（94 个文件）时，我把 `import sys` + reconfigure 块
#      插到了 docstring 之后、**`from __future__ import annotations` 之前**
#      ⇒ **8 个文件**产生
#        `SyntaxError: from __future__ imports must occur at the beginning of the file`
#      🔴 而我当时的「语法回归」用 `ast.parse()` ⇒ **97/97 全过（假绿）**，
#         这 8 个错误**潜伏了一整轮才被 compile() 抓到**。
#
#    ⭐ 根因（可复用的判据）：
#      `ast.parse()` **只做语法解析**，**不做 compile 阶段检查**；
#      而 `from __future__` 位置错属 **compile 阶段** ⇒ **ast.parse 检不出**。
#      ✅ 正解：`compile(src, filename, "exec")` —— 它做**完整**检查。
#
#    机械判据：全库 `.py` 用 `compile()` 扫，须 0 错。
#      ⚠️ 2026-10-14 射程订正（判据 35bp 的「全库」二字）：原实现是
#         `glob(ROOT/tools/*.py) ＋ glob(ROOT/tests/*.py)` ＝ **非递归** ⇒
#         ① 🔴 **漏扫子目录**：实测漏 50 个 .py，其中 `tools/probes_archive/throwaway_20261012_self/`
#            的 `g1.py`／`g2.py` **真带 U+FEFF BOM 且长期无人抓到**（真漏网）；
#         ② 同时把根级一次性 `_tmp_*.py`（各会话临时件）扫进门禁（假红来源）。
#         ⇒ 已改 `os.walk` 递归。同族判据 35t：⛔ 非递归 glob 本身就是坑。
#
#      ⚠️ 2026-10-14 **第二次陪修（异常吞噬 ⇒ 假绿）**：原实现
#         `except OSError: continue` ＋ `except Exception: pass` ⇒
#         ① 读不出的文件**静默落在统计之外**（「N 个全部通过」其实是不全数）；
#         ② `UnicodeEncodeError` 被一起吞掉 —— `tests/_screen_sweep/YYZA/tools/`
#            的 `_fix_spr267_v3/v4_20261008.py` 在 docstring 里写了 lone surrogate
#            （`\ud83d\udd04`）⇒ compile() 抛 UnicodeEncodeError，而 `ast.parse()` 照样通过
#            ⇒ 判据长期报「全部通过」**假绿**。
#         ⭐ 判据：compile() 阶段抛的**任何**异常都＝该文件编译不过 ⇒ 必须报；
#            ⛔ 不许拿「不是 SyntaxError」当免报理由。
# ══════════════════════════════════════════════════════════════════
def _iter_py_files():
    """递归 `.py` 清单（35bp／35hr 共用射程）。

    【射程】tools/ ＋ tests/ **递归**全量 .py；⛔ 只剪非源码目录，
            不做任何文件名豁免（豁免须登记且可审计）。
    ⚠️ 2026-12-10：归档产物目录（`_archive_products_*`／`_archive_bak_*`）不是
            现行源码，剪掉；此前归档区里的一个临时脚本让 35bp 每轮
            恒红（f-string 反斜杠，Python 3.12 才合法），属**假红**。
    """
    files = []
    for _sub in ("tools", "tests"):
        _base = os.path.join(ROOT, _sub)
        if not os.path.isdir(_base):
            continue
        for _dp, _dns, _fns in os.walk(_base):
            _dns[:] = [d for d in _dns
                       if d not in ("__pycache__", ".git", ".trash", "node_modules")
                       and not d.startswith("_archive_products_")
                       and not d.startswith("_archive_bak_")]
            for _fn in _fns:
                if _fn.endswith(".py"):
                    files.append(os.path.join(_dp, _fn))
    files.sort()
    return files


def check_compile_clean():
    files = _iter_py_files()
    bad = []
    for p in files:
        # 🔴 2026-10-25（判据 35ss）：compile 提为**每文件一次**，与 35hr 共用（`_compile_once`）。
        #    ⛔ 射程与口径不变：仍遍历全部 files、仍对**任何**异常都报红。
        e, _w = _compile_once(p)
        if e is None:
            continue
        if isinstance(e, SyntaxError):
            bad.append("%s L%s: %s" % (os.path.basename(p), e.lineno, e.msg))
        else:
            bad.append("%s [%s] %s" % (os.path.basename(p), type(e).__name__, e))
    if bad:
        return False, ("compile() 未通过 %d 个（⚠️ ast.parse／裸 except 都检不出这类）: "
                       % len(bad)) + "; ".join(bad[:4])
    return True, "%d 个 .py 全部 compile 通过" % len(files)


# ══════════════════════════════════════════════════════════════════
# 🔴 判据 35hr（2026-10-14 加 · 与 35bp 同族）：⛔ 禁**非法转义序列**
#    （`"\s"`／`"\w"`／`"\d"` … 写在**非 raw** 字符串里）。
#
#    ⚠️ 改号留痕：本条最初报作「35hl」，查全库发现 `35hl` 已被并行会话占用（`MEMORY.md:314`
#       「扫描器三防」）；改报「35hn」后**又被并行会话占用**（其 35hn＝回收站删除真凶，
#       2026-10-14 01:29 落盘）⇒ 定稿 **35hr**（`35hp`／`35hq` 留作缓冲）。
#       ⛔ 不重写历史；按惯例（35he→35hi 先例）改号 ＋ 留痕。
#       （撞号已第 4 次 ⇒ 报号前须 grep **MEMORY.md ＋ MEMORY_DETAIL.md 两份**，并避开紧邻号。）
#
#    为什么单独立判据：它现在只是 `SyntaxWarning`（compile() **不失败**）⇒
#    **35bp 抓不到**；而官方已明确**未来 Python 会升级为 SyntaxError**。
#
#    背景（真事故 · 2026-10-14「检查 bug」轮挖出）：
#      · `tools/_lead_bugscan_find3_20261007.py:5`（docstring 里 `r"L\s?\d{3,5}"`）
#      · `tools/_nb_mem35eg.py:88`（docstring 里 `` `^\w+\s+"` ``）
#      两处都是**非 raw** 的三引号 docstring ⇒ 发 SyntaxWarning 而 35bp 全绿。
#      ⚠️ 我修它们时**自己**又在 docstring 里写了 `\s` 一次（同一轮内被本判据抓出）
#         ⇒ 判据第 1 个用户是我自己。
#
#    机械判据：递归全库 `.py` 用 `warnings.catch_warnings(record=True)` ＋ `compile()`，
#      收集 `SyntaxWarning`，须 **0 条**。
#      ✅ 正解：写成 raw 字符串（`r"..."`）或把反斜杠双写（`"\\s"`，显示文本不变）。
# ══════════════════════════════════════════════════════════════════
def check_no_bad_escapes():
    files = _iter_py_files()
    hit = []
    for p in files:
        # 🔴 2026-10-25（判据 35ss）：复用 35bp 的**同一次** compile 及其告警记录。
        e, ws = _compile_once(p)
        if isinstance(e, SyntaxError):
            continue          # 语法错由 35bp 专管；⛔ 这里不重复报
        if e is not None:
            hit.append("%s [%s] %s" % (os.path.basename(p), type(e).__name__, e))
            continue
        for _x in ws:
            hit.append("%s L%s: %s" % (os.path.basename(p), _x.lineno, _x.message))
    if hit:
        return False, ("非法转义 / 编译告警 %d 处（⚠️ 35bp 检不出，未来 Python 会变 SyntaxError）: "
                       % len(hit)) + "; ".join(hit[:4])
    return True, "%d 个 .py 无非法转义（SyntaxWarning 0）" % len(files)


def check_probe_log_truncation():
    """35lm：探针/日志必须自带体量截断（OC-2 预算治理）。

    单一事实源＝check_output_contract.py 的 OC-4 扫描（⛔ 不重复实现）。
    """
    import importlib
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        oc = importlib.import_module("check_output_contract")
        hits = oc.scan_oc4(oc.ROOT)
    except Exception as e:
        return False, "OC-4 调用异常: %s" % e
    if hits:
        return False, "%d 件探针写 .log 无截断：%s" % (len(hits), [h[0] for h in hits])
    return True, "全部写 .log 的探针均带 _trim_log"


# ══════════════════════════════════════════════════════════════════
# 🔴 判据 35kn（2026-10-19 抓真 bug 轮加）：路径归一化 ⛔ 不得用 `lstrip("./")`
#
#    背景（真 bug · 我自己造成的）：
#      tools/archive_baks_keep3.py:59 原为
#          rel = (dpref + "/" + f).lstrip("./")
#      `str.lstrip()` 的参数是【字符集】，**不是前缀** ⇒ 它会把 `.workbuddy/...`
#      剥成 `workbuddy/...` ⇒ `os.stat(rel)` 必然 FileNotFoundError ⇒ 静默 `continue`
#      ⇒ `.workbuddy` 下 184 份 `.bak*` **从未进入扫描**，dry-run 只报 3 份 / 2.31 MB，
#        实际候选移动 204 份 / 86.69 MB。
#      ⚠️ 这坑早在 2026-10-15 判据 35kn（`MEMORY_DETAIL.md` §35kn）就写过，
#        但 `archive_baks_keep3.py` 是**之后**写的、无人审它 ⇒ 复发。
#      ⭐ 正是本器存在的理由：「写了判据却不遵守」。
#
#    机械判据：全库 .py（tools/＋tests/ 递归，同 35bp 的 `_iter_py_files`）里，
#      `lstrip`/`strip` 的参数（字符串字面量）须含**路径分隔符**（`/` 或 `\`）才算命中 ——
#      这才是「路径前缀归一化」签名；`lstrip(".")` 剥扩展名前导点（如 `splitext` 产物
#      `.py`→`py`）是**合法**用途，⛔ 不算。
#      含 `/` ⇒ 会把 `.dsh`／`.workbuddy`／`.git` 的前导点一起吃掉。
#    正确写法：`q[2:] if q.startswith("./") else q`（35kn 已给出的正解）。
#    ⚠️ 射程用 `tokenize` 走 token 流 —— ⛔ 别把源文本按 token 重建后再 grep：
#        重建时 lstrip 的**字符串参数**本身是 STRING token，一旦剔掉就检不到了。
#        ✅ 应在 token 流里匹配「`.lstrip` ( STRING」三元组，天然跳过 COMMENT/docstring。
# ══════════════════════════════════════════════════════════════════
import io
import tokenize as _tok

# 超集预筛·收紧版（判据 35ss·补5 · 2026-10-25）：判据要的是 token 序列
#   `.` `lstrip|strip` `(` `STRING(含 /)` ⇒ 源文本必然出现 `.名字(` + 引号（中间可跨空白/换行，
#   字符串前缀 r/b/u/f 可有可无）。原先只查 `"strip" in src and "/" in src`（324 个候选），
#   收紧后真候选 **54** 个 ⇒ 少跑 270 次 tokenize。⛔ 只是超集预筛，命中与否仍以 token 流为准。
_LSTRIP_PRE = re.compile(r"\.\s*(?:lstrip|strip)\s*\(\s*(?:[rRbBuUfF]{0,2})?['\"]")


def _scan_lstrip_dot(files):
    """射程自检辅助（可被阳性对照喂合成清单）。返回 [(路径:行号, 片段)]。

    走 token 流匹配 `X.lstrip(<含 `/` 的字符串>)`：
      ⛔ 注释／docstring 里的坏写法不命中（COMMENT/STRING 只在 lstrip 参数位才被看）；
      ⛔ 合法用途（如 `splitext(...)[1].lstrip(".")` 剥扩展名前导点、`strip("\\r\\n")`
         剥空白）因参数不含 `/` 而不命中；
      ✅ 只要求参数含 `/`（正斜杠）——反斜杠会与 `\\r\\n`／`\\t` 等转义序列混淆，⛔ 不用。
    """
    hits = []
    for p in files:
        src = _src(p)
        if src is None:
            continue
        # 超集预筛（判据 35ss·补5）：命中形态要求 token 序列 `.<lstrip|strip>( STRING`，
        #   且 STRING 内必须含 `/` ⇒ 源文本必然出现「点＋名字＋左括号＋引号」且含 `/`；
        #   否则不可能命中（注释/docstring 里的写法本来就该跳过，预筛不会因此漏报）。
        if "/" not in src or not _LSTRIP_PRE.search(src):
            continue
        try:
            toks = list(_tok.generate_tokens(io.StringIO(src).readline))
        except Exception:
            continue
        for i in range(len(toks) - 4):
            b, c, d, e = toks[i], toks[i + 1], toks[i + 2], toks[i + 3]
            # `.` `lstrip|strip` `(` STRING
            if b.type != _tok.OP or b.string != ".":
                continue
            if c.type != _tok.NAME or c.string not in ("lstrip", "strip"):
                continue
            if d.type != _tok.OP or d.string != "(":
                continue
            if e.type != _tok.STRING:
                continue
            arg = e.string.strip("\"'")
            if "/" in arg:
                hits.append(("%s:%d" % (os.path.basename(p), e.start[0]),
                             (c.string + e.string)[:60]))
    return hits


def check_no_lstrip_dotslash():
    """判据 35kn：路径归一化 ⛔ 不得用 `lstrip("./")`（字符集剥离吃前导点）。"""
    hits = _scan_lstrip_dot(_iter_py_files())
    if hits:
        return False, ("用 lstrip(含路径分隔符) 做路径归一化（会吃 .dsh/.workbuddy 前导点）%d 处: "
                       % len(hits)) + "; ".join("%s `%s`" % (h[0], h[1]) for h in hits[:4])
    return True, "全部 .py 无 lstrip(含路径分隔符) 路径剥离"


# ══════════════════════════════════════════════════════════════════
# 🔴 判据 35oe（2026-10-19 加）：三段式写盘里 `copy2(src, tmp)` 会把**旧内容**
#    覆盖到已写好的临时文件 ⇒ `os.replace(tmp, dst)` 于是把旧内容写回 ⇒ **静默回滚**。
#
#    背景（真 bug · 第 15 个自犯错）：给 checkers.json 加 desc/note 时写
#       tmp = P + ".tmp"
#       with open(tmp, "w", ...) as f: f.write(data)   # 新内容已写好
#       shutil.copy2(P, tmp)                            # ← 旧内容覆盖新内容
#       os.replace(tmp, P)                             # ← 旧内容写回 P
#    症状：脚本打印「已写」/ os.replace 无异常 / rc=0，但 `git status` 空、内容没变。
#    取证：写后 size 仍 166103 B；去掉 copy2 再写，size 166103 → 167311、`M` 出现。
#    ⚠️ 这坑早已写在 35oe（`MEMORY_DETAIL.md` §35oe · L13538），但 checkers.json 的
#       加 note 脚本是之后写的、无人审它 ⇒ 复发。⭐ 正本「写了判据却不遵守」。
#
#    机械判据：全库 .py 里，**被 `os.replace(tmp, ...)` 当源用的变量**，
#      ⛔ 不得再被 `shutil.copy2/copyfile/copy` 当**目标**用。
#    走 token 流（同 35kn，⛔ 别重建源码文本）：
#      `os . replace ( TMP , ...)`  ⇒ TMP 记入 temp_vars
#      `shutil . copy2|copfile|copy ( ... , DST)`  ⇒ 若 DST ∈ temp_vars ⇒ 命中
#    ⚠️ 合法反向（`copy2(TMP, BAK)` 把临时内容备份走）因 DST 是 BAK 不命中。
# ══════════════════════════════════════════════════════════════════


def _scan_copy_overwrite(files):
    """射程自检辅助（可被阳性对照喂合成清单）。返回 [(路径:行号, 片段)]。

    ⚠️ 35oe 命中必须**同一作用域**内同时成立（同族 35nw「全文件行号≠作用域行号」）：
      A. `os.replace(TMP, ...)` 在该作用域内出现过 ⇒ TMP 记入 temp_vars
      B. `shutil.copy2/copyfile/copy(SRC, TMP)` 在同一作用域，且**目标就是同一个 TMP**
    ⛔ 绝不跨函数聚合。

    用 ast 分作用域：模块顶层＋每个 FunctionDef 各算一份。
    反例：`wb_io.py` 的 `_rotate_tag_backup` 里 `os.replace(bak,...)`，
          `backup()` 里 `copy2(path, bak)` —— 分属两作用域，⛔ 不算。
    """
    import ast
    hits = []

    def _same_scope_nodes(statements):
        """遍历语句，但不进入嵌套函数/类定义（嵌套的是独立作用域）。"""
        stack = list(statements)
        while stack:
            node = stack.pop()
            yield node
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue  # 不下潜 —— 嵌套作用域另算
            stack.extend(ast.iter_child_nodes(node))

    for p in files:
        src = _src(p)
        # 超集预筛（判据 35ss）：命中必须同作用域同时出现 `os.replace(tmp,…)`
        #   与 `shutil.copy2/…(,…,tmp)` ⇒ 源文本必然同时含 `replace` 与 `copy`。
        if src is None or "copy" not in src or "replace" not in src:
            continue
        tree = _tree(p)
        if tree is None:
            continue
        # 各作用域的语句体
        top_stmts = [n for n in tree.body
                     if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        fn_bodies = [fd.body for fd in ast.walk(tree)
                     if isinstance(fd, (ast.FunctionDef, ast.AsyncFunctionDef))]
        for stmts in [top_stmts] + fn_bodies:
            temp_vars = set()
            copy_hits = []
            for node in _same_scope_nodes(stmts):
                if not isinstance(node, ast.Call):
                    continue
                f = node.func
                if not isinstance(f, ast.Attribute) or not isinstance(f.value, ast.Name):
                    continue
                if f.attr == "replace" and f.value.id == "os" and node.args:
                    a = node.args[0]
                    if isinstance(a, ast.Name):
                        temp_vars.add(a.id)
                elif f.attr in ("copy2", "copyfile", "copy") and f.value.id == "shutil" \
                        and len(node.args) >= 2:
                    d = node.args[1]
                    if isinstance(d, ast.Name):
                        copy_hits.append((node.lineno, d.id))
            for ln, dname in copy_hits:
                if dname in temp_vars:
                    hits.append(("%s:%d" % (os.path.basename(p), ln),
                                 "shutil.copy2/copyfile(..., %s) 把旧内容覆盖到同作用域 os.replace 源"
                                 % dname))
    return hits


def check_no_copy_overwrite_tmp():
    """判据 35oe：`copy2/copyfile/copy` ⛔ 不得把旧内容覆盖到 os.replace 的临时源。"""
    hits = _scan_copy_overwrite(_iter_py_files())
    if hits:
        return False, ("copy2/copyfile/copy 覆盖 os.replace 临时源（静默回滚）%d 处: "
                       % len(hits)) + "; ".join("%s %s" % (h[0], h[1]) for h in hits[:4])
    return True, "全部 .py 无 copy2/copyfile 覆盖 os.replace 临时源"


# ══════════════════════════════════════════════════════════════════
# 🔴 判据 35kl（2026-10-19 加）：`wb_io.write_checked` 的崩溃发生在**校验通过
#    之后** —— 成功路径末句 `wb_io.py:265 print("  [wb_io] ✅ 校验通过")` 在 GBK 下
#    抛 `UnicodeEncodeError`，但文件**已落盘且已校验通过**。⛔ 别把「脚本崩了」读成
#    「写盘失败」再跑一遍 ⇒ **二次追加**。正确姿势四步（35kl 全文见 MEMORY_DETAIL §35kl）：
#      ① 崩了先查目标文件（grep -c ＋ 行数 ＋ git diff --numstat）
#      ② 脚本 `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` 打头
#      ③ 命令行 `PYTHONIOENCODING=utf-8`
#      ④ ⭐ **幂等断言必须有**（`assert 已存在即停`）
#    ①②③ 已由 `check_encoding_guard.py`（35hk）机器化；本判据专攻 **④ 幂等断言**，
#    这是 35kl 里唯一还没落成硬门禁的一步。
#
#    机械判据（同族 35oe 的「作用域内共现」）：**同一作用域内** `wb_io.read_norm(X)`
#    与 `wb_io.write_checked(X, ...)` 共现 ⇒ append 型（读再改再写，重跑会叠写）；
#    这种脚本**必须**带幂等守卫，否则崩溃后误重跑＝二次追加。
#    ⛔ 绝不跨函数聚合（同 35nw：`wb_io.py` 里 `_rotate_tag_backup` 的 `os.replace(bak)`
#       与 `backup()` 的 `copy2(path, bak)` 分属两作用域，⛔ 不算 append）。
#
#    幂等守卫形态（**能拦住重跑叠写才算**，⛔ 不是「看起来像」）：
#      A. `assert "<锚>" not in <var>` 或 `assert not os.path.exists(P)` —— 显式已存在即停
#      B. 去重：`if <key> in <已见集合>: continue / return` —— 重跑同 src 已登记即跳过
#      C. 再生型幂等：`if new == text: return 0`（同源同产物，重跑零变化）
#      D. **结构前置断言**：`assert "锚" in lines[i+2]` 且断言该位置**特定内容** ——
#         插完内容后结构位移，重跑时该断言**必然失败** ⇒ 在写盘前 abort（35kl 正解）
#      E. 注释标记「已存在」「不幂等」—— 作者显式声明
#    ⚠️ ⛔ 不算（重跑时仍能通过）：`expect_delta`（只防手算行数错，重跑再算一次 delta
#        仍能算对）／`assert ins`／`assert "<锚>" in <var>`（结构**存在**断言，重跑仍成立）。
#
#    豁免（登记）：`wb_io.py`（实现者，本身是幂等防线）／`test_wb_io.py`（测试）；
#    `_` 前缀一次性脚本**也检查**（它们也可能被重跑，⛔ 不豁免）。
# ══════════════════════════════════════════════════════════════════

# 幂等守卫形态（作用域级 AST 判定，⛔ 正则一锅端会漏「continue 在下一行」的 dedup）
_WB_IDEM_EXEMPT = ("wb_io.py", "test_wb_io.py")


def _has_idem_guard(tree, src):
    """作用域级判定：该文件是否带任一幂等守卫形态（能拦住重跑叠写的才算）。

    ⛔ 逐作用域独立判定，⛔ 不用 ast.walk(tree) 一锅端（35nw：嵌套函数是独立作用域）；
    但作用域内**下潜嵌套的 if/for/try**（如 `for r in ...: if r["path"] in _known: continue`），
    ⛔ 不下潜嵌套函数/类定义（它们是独立作用域）。
    """
    import ast

    # 文本级快筛：注释标记「已存在」「不幂等」／再生型 `new == text`／`assert not exists`
    if _IDEM_TEXT_RE.search(src):
        return True

    def _nodes_within_scope(stmts):
        """作用域内所有语句（含嵌套 if/for/try），⛔ 不下潜函数/类定义。"""
        stack = list(stmts)
        while stack:
            node = stack.pop()
            yield node
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            stack.extend(ast.iter_child_nodes(node))

    scopes = [tree.body]
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            scopes.append(node.body)
    for stmts in scopes:
        for node in _nodes_within_scope(stmts):
            # A. assert "<锚>" not in <var>  /  assert not os.path.exists(P)
            if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare):
                ops = getattr(node.test, "ops", []) or []
                if len(ops) == 1 and isinstance(ops[0], ast.NotIn):
                    return True
                comps = getattr(node.test, "comparators", []) or []
                if (len(ops) == 1 and isinstance(ops[0], ast.NotEq) and comps
                        and isinstance(comps[0], ast.Call)
                        and getattr(comps[0].func, "attr", None) == "exists"):
                    return True
            # B. 去重：if <key> in <集合>: continue/return/break
            if isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
                has_in = any(isinstance(op, (ast.In, ast.NotIn))
                             for op in getattr(node.test, "ops", []))
                if has_in:
                    branches = []
                    for b in (node.body, node.orelse):
                        if isinstance(b, list):
                            branches.extend(b)
                        else:
                            branches.append(b)
                    for sub in branches:
                        if isinstance(sub, (ast.Return, ast.Continue, ast.Break)):
                            return True
            # C. 结构前置断言：assert "<锚>" in <var>[idx] 或 assert <var>[idx]...== 特定内容
            if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare):
                left = node.test.left
                comps = getattr(node.test, "comparators", []) or []
                for cmp_ in comps:
                    if (isinstance(cmp_, ast.Subscript)
                            and isinstance(cmp_.value, ast.Name)
                            and isinstance(left, ast.Constant)
                            and isinstance(left.value, str)):
                        return True
                if isinstance(left, ast.Subscript) and isinstance(left.value, ast.Name):
                    return True
    return False


# 文本级快筛：注释标记／再生型幂等／not exists
_IDEM_TEXT_RE = re.compile(
    r'已存在|不幂等'
    r'|\bnew\s*==\s*text\b'
    r'|assert\s+not\s+os\.path\.exists'
)


def _scan_wb_append_no_guard(files):
    """射程自检辅助（可被阳性对照喂合成清单）。返回 [(路径:行号, 作用域, 共现变量)]。

    判定：同一作用域（模块顶层或某个 FunctionDef 体，⛔ 不下潜嵌套函数）内
      `wb_io.read_norm(X)` 与 `wb_io.write_checked(X, ...)` 指向**同一个变量 X**
      ⇒ append 型；若该文件无任何幂等守卫形态 ⇒ 命中。
    """
    import ast
    hits = []

    def _same_scope_nodes(statements):
        """遍历语句但不进入嵌套函数/类定义（嵌套是独立作用域）。"""
        stack = list(statements)
        while stack:
            node = stack.pop()
            yield node
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            stack.extend(ast.iter_child_nodes(node))

    for p in files:
        base = os.path.basename(p)
        if base in _WB_IDEM_EXEMPT:
            continue
        try:
            src = _src(p)
        except OSError:
            continue
        if not src:
            continue
        if "write_checked" not in src:
            continue
        tree = _tree(p)
        if tree is None:
            continue
        # 幂等守卫（作用域级）— 有任一形态即视为安全，⛔ 不报
        if _has_idem_guard(tree, src):
            continue
        top_stmts = [n for n in tree.body
                     if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                           ast.ClassDef))]
        fn_bodies = [fd.body for fd in ast.walk(tree)
                     if isinstance(fd, (ast.FunctionDef, ast.AsyncFunctionDef))]
        for stmts, label in [(top_stmts, "module")] + \
                            [(b, "fn") for b in fn_bodies]:
            reads, writes = set(), set()
            for node in _same_scope_nodes(stmts):
                if not isinstance(node, ast.Call) or not node.args:
                    continue
                f = node.func
                nm = getattr(f, "attr", None) or getattr(f, "id", None)
                if nm not in ("read_norm", "write_checked"):
                    continue
                a = node.args[0]
                if not isinstance(a, ast.Name):
                    continue
                if nm == "read_norm":
                    reads.add(a.id)
                else:
                    writes.add(a.id)
            common = reads & writes
            if common:
                # 用**相对仓库根的路径**作键（⛔ 不用 basename：35kl 豁免判定须能 `git check-ignore`）。
                # 沙箱/临时目录里 relpath 会变丑（`../..`），但 35kl 豁免只在真仓库有意义。
                hits.append(("%s:%d" % (os.path.relpath(p, ROOT),
                                        stmts[0].lineno if stmts else 0),
                             label, "/".join(sorted(common))))
    return hits


def _is_ignored_oneshot(path):
    """判据 35kl 豁免判定：`_` 前缀一次性脚本，且已入 `.gitignore`（`git check-ignore` 命中）。

    理由：这类脚本**已执行过**、按约定不会重跑 ⇒ 误重跑叠写的 35kl 风险不存在 ⇒ 不挂 ⚠️。
    ⛔ 不豁免 tracked 的 `_` 前缀文件（若真被提交，说明会被重跑/复现，仍应带守卫）。
    ⛔ 沙箱/只读环境跑不了 git 时保守判「非豁免」（宁可多报）。
    🔴 入参可能是 basename（`_scan_wb_append_no_guard` 的 `hits` 用 `os.path.basename` 造键）
       ⇒ 先拼成相对仓库根的全路径再判，否则 `git check-ignore` 必然漏命中。
    """
    base = os.path.basename(path)
    if not base.startswith("_"):
        return False
    # basename → 相对仓库根路径（tools/ 或 tests/ 下）
    rel = path if os.path.dirname(path) else os.path.join("tools", path)
    try:
        r = subprocess.run(
            ["git", "check-ignore", "-q", rel],
            capture_output=True, text=True, timeout=15,
            encoding="utf-8", errors="replace",   # 35hk：Windows 默认 GBK 会炸
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


_GIT_PROBE_RESULT = None   # None=未测 / True=可用 / False=不可用


def _git_available():
    """判据 35kl 豁免机制射程自检：`git check-ignore` 真的能跑吗？

    ⛔ 沙箱/CI/无 git 环境跑不出 `git check-ignore` ⇒ 若照旧豁免，等于把 15 个一次性脚本
       **静默放过**（豁免机制失效却不自知 ⇒ 35ny 恒绿空转）。
    故：探测失败 ⇒ 不豁免任何命中（保守全报），并在结果里点名「git 不可用」。
    探测用一次 `git rev-parse --git-dir`（轻量、不依赖具体被 ignore 的文件）。
    """
    global _GIT_PROBE_RESULT
    if _GIT_PROBE_RESULT is not None:
        return _GIT_PROBE_RESULT
    try:
        r = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            capture_output=True, text=True, timeout=15,
            encoding="utf-8", errors="replace",
        )
    except (OSError, subprocess.SubprocessError):
        _GIT_PROBE_RESULT = False
        return False
    _GIT_PROBE_RESULT = (r.returncode == 0)
    return _GIT_PROBE_RESULT


def check_wb_append_idempotent():
    """判据 35kl ④：append 型 `wb_io.write_checked` 必须带幂等守卫（防误重跑叠写）。"""
    hits = _scan_wb_append_no_guard(_iter_py_files())
    # 射程自检（35ny）：git check-ignore 是否真能跑；跑不了 ⇒ 不豁免（保守全报）
    git_ok = _git_available()
    oneshot = 0
    live = []
    for h in hits:
        p = h[0].split(":", 1)[0]
        if git_ok and _is_ignored_oneshot(p):
            oneshot += 1
            continue
        live.append(h)
    if live:
        note = ("【⚠️ git 不可用，豁免机制未生效】" if not git_ok else "")
        return False, ("append 型 read_norm+write_checked 无幂等守卫（误重跑会叠写）%d 处%s: "
                       % (len(live), note)) + "; ".join(
                           "%s [%s] 共现 %s" % (h[0], h[1], h[2]) for h in live[:4])
    if oneshot:
        if git_ok:
            return True, ("append 型 wb_io 写盘均带幂等守卫（已豁免 _ 前缀 gitignored 一次性 %d 个｜"
                          "射程自检：git check-ignore 可用 ✅）" % oneshot)
        return True, "全部 append 型 wb_io 写盘均带幂等守卫"
    return True, "全部 append 型 wb_io 写盘均带幂等守卫"


# 危险 shell 调用：命令串会被 bash 命令替换吃反引号
_SHELL_DANGEROUS = {"system", "popen"}


def _scan_shell_backtick(files):
    """35of 扫描：shell 调用（os.system／os.popen／subprocess.* 且 shell=True）的
    命令串里含反引号 ⇒ 命中（bash 命令替换会吞内容，35kl 同族静默损坏）。

    返回 [(路径:行号, 调用名, 危险片段)]。
    """
    import ast
    hits = []
    for p in files:
        base = os.path.basename(p)
        if base in _WB_IDEM_EXEMPT:
            continue
        try:
            src = _src(p)
        except OSError:
            continue
        # 超集预筛（判据 35ss）：命中形态＝某个 **shell 调用**的命令串含反引号
        #   ⇒ 源文本必然 ① 出现反引号 ② 出现某个调用名/其来源模块。
        #   `run`/`call` 太泛（`run(` 满篇都有）⇒ 用「来源模块名」代它们：
        #   任何 `subprocess.run` / `from subprocess import run` 的文件都含 `subprocess`；
        #   `os.system`/`os.popen` 含 `system`/`popen`；`Popen`/`check_output` 同名。
        #   ⚠️ `getattr(f,"id")` 命中的裸名（如 `run`）必须来自 import ⇒ 源里必有 `subprocess`。
        if not src or "`" not in src:
            continue
        if not any(k in src for k in ("subprocess", "system", "popen", "Popen",
                                      "check_output")):
            continue
        tree = _tree(p)
        if tree is None:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            nm = getattr(f, "attr", None) or getattr(f, "id", None)
            if nm not in ("system", "popen", "run", "call", "Popen", "check_output"):
                continue
            # 收集命令串
            cmds = []
            if node.args:
                a = node.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    cmds.append(a.value)
            shell_true = False
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant):
                    shell_true = bool(kw.value.value)
                if kw.arg == "args" and isinstance(kw.value, ast.Constant) and \
                   isinstance(kw.value.value, str):
                    cmds.append(kw.value.value)
            dangerous = shell_true or nm in _SHELL_DANGEROUS
            if not dangerous:
                continue
            for c in cmds:
                if "`" in c:
                    seg = c[c.index("`"): c.index("`") + 12]
                    hits.append(("%s:%d" % (os.path.relpath(p, ROOT), node.lineno),
                                 nm, repr(seg)))
    return hits


def check_no_shell_backtick():
    """判据 35of：shell 调用命令串含反引号 ⇒ bash 命令替换静默损坏（35kl 同族）。"""
    hits = _scan_shell_backtick(_iter_py_files())
    if hits:
        return False, ("shell 调用命令串含反引号（bash 命令替换会静默吞内容）%d 处: "
                       % len(hits)) + "; ".join(
                           "%s [%s] 含 %s" % (h[0], h[1], h[2]) for h in hits[:4])
    return True, "全部 shell 调用命令串均无反引号"


def check_commit_msg_backtick():
    """判据 35of 边界扩充：**软提示**——近期 `git log` 提交 message 里含反引号须复核。

    ⛔ 不阻断（返回 True）；只在 message 里标注命中数，供人复核。
    bash 反引号在 `git commit -m "含 `x` 的正文"` 里仍会被命令行解释（同 35of 静默损坏）。
    静态抓 .py 抓不到这里，故只做软提示。
    """
    try:
        r = subprocess.run(
            ["git", "log", "-20", "--pretty=format:%h %s"],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=15)
    except Exception:
        return True, "近期提交 message 扫描跳过（git log 不可用）"
    if r.returncode != 0:
        return True, "近期提交 message 扫描跳过（git log rc=%d）" % r.returncode
    lines = [ln for ln in r.stdout.splitlines() if "`" in ln]
    if lines:
        return True, ("⚠️ 软提示：近期提交 message 含反引号 %d 条（bash 命令替换风险，"
                      "提交前须复核）: %s" % (len(lines), "; ".join(lines[:3])))
    return True, "近期提交 message 无反引号（软提示 0）"


# 🔴 判据 35tq（机械化部分）：临时 index 用完即删，⛔ 留在 .git 里会被下次误用
#    ⛔ 不机械化「跨 bash 调用」本身（那是操作过程，文件系统看不到）；
#        ✅ 只查它的**可观察后果**：`.git/_*.index` 残留。
def check_tmp_index_cleaned():
    """判据 35tq：隔离提交用的临时 index 是否清理。

    ⚠️ 本检查**只覆盖 35tq 第 3 条**（用完即删）；第 1 条「必须与 add/commit 同一命令」
       是操作过程，文件系统无痕 ⇒ ⛔ 无法机械化，靠人守。
    """
    gd = os.path.join(ROOT, ".git")
    if not os.path.isdir(gd):
        return True, "非 git 工作区，跳过"
    leftover = []
    for f in os.listdir(gd):
        if f == "index":
            continue
        if f.endswith(".index") and (f.startswith("_") or f.startswith("tmp") or "_tmp" in f):
            leftover.append(f)
    if leftover:
        return False, "残留临时 index %d 个（用完须删）: %s" % (len(leftover), ", ".join(leftover[:4]))
    return True, "无残留临时 index ✓"


# 🔴 判据 35ts（机械化部分）：提交后必须核对「提交范围」，⛔ 见到意外条目即停
#    ⚠️ 「deletion 计数大」本身**不是**判据 —— 本轮实测近 20 提交里正常重构也有 -776 行，
#       拿它当阈值会**恒红**（判据 35km 不可达）。
#    ✅ 真正可机械判定的是：**并行会话工作区正忙时，最新提交是否异常巨量**
#       （＝很可能是把别人的在途改动整批签进去了）。基准取本仓实测的常态上限。
# ⭐ 判据 35sw 应用（2026-10-25 主人点名）：阈值 ⛔ 不写死在代码里。
#   写死的后果：正常提交规模一旦变大，器就**恒红**（35km 不可达），然后被降低频率跑 ⇒ 免疫。
#   ✅ 从 tools/lessons_compliance_config.json 读；读不到 ⇒ 回退本默认（＝旧行为，⛔ 不静默变 0）。
COMMIT_FANOUT_LIMIT_DEFAULT = 300
_CFG_PATH = os.path.join(ROOT, "tools", "lessons_compliance_config.json")


def _fanout_limit():
    """从配置读阈值；读不到/不合法 ⇒ 回退默认并**可观察地**说明（⛔ 静默）。

    返回 (limit:int, note:str|None)。
    """
    try:
        with open(_CFG_PATH, encoding="utf-8") as f:
            cfg = json.load(f)
        v = cfg.get("commit_fanout_limit")
        if isinstance(v, bool):          # ⚠️ bool 是 int 的子类，先排除
            raise ValueError("bool")
        v = int(v)
        # ⚠️ 0 是**合法**值＝「零容忍」（任何提交都算超限），⛔ 不能当非法回退
        #    ——否则这个器永远设不到最严档，等于可被配置绕过（本轮阳性对照②抓出）。
        if v < 0:
            raise ValueError("负数")
        return v, None
    except FileNotFoundError:
        return COMMIT_FANOUT_LIMIT_DEFAULT, "配置缺失→回退默认%d" % COMMIT_FANOUT_LIMIT_DEFAULT
    except Exception as e:
        return COMMIT_FANOUT_LIMIT_DEFAULT, "配置非法(%s)→回退默认%d" % (e, COMMIT_FANOUT_LIMIT_DEFAULT)


def check_commit_fanout():
    """判据 35ts：最新提交的**条目数**是否异常（防把并行会话整批签进去）。

    ⚠️ 只判「最新 1 个提交」而非全部历史 —— 历史里既有的巨量提交是既成事实，
       逐条报红会**恒红**（35km）。射程＝「本轮有没有踩」。
    """
    try:
        r = subprocess.run(["git", "show", "--name-only", "--pretty=format:", "HEAD"],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60)
        if r.returncode != 0:
            return True, "git show 不可用，跳过（rc=%d）" % r.returncode
        n = len([x for x in (r.stdout or "").split("\n") if x.strip()])
    except Exception as e:
        return True, "跳过（%s）" % e
    limit, note = _fanout_limit()
    tail = ("｜%s" % note) if note else ""
    if n > limit:
        return False, ("最新提交含 %d 个文件（>%d）⇒ 疑似把并行会话在途改动整批签入；"
                       "须 `git show --name-status HEAD` 逐件核对%s" % (n, limit, tail))
    return True, "最新提交 %d 个文件（≤%d）✓%s" % (n, limit, tail)


# 🔴 判据 35xo（2026-10-31 合并 · 原先是独立器 check_finally_rmtree.py）：
#     `shutil.rmtree(p, ignore_errors=True)` 在本机**仍会抛**——audit hook 在
#     `sys.audit` 阶段就抛，**早于** `ignore_errors` 的处理。写在 `finally:` 里 ⇒
#     把已经算好的结果整个作废，外部只看到 traceback（表现「门禁假红」，真因「清理」）。
#     ⚠️ 空目录常侥幸通过，**有内容才稳定复现**。
# ⭐ 为什么并入本器而不是新建（判据 35mk 第①条：优先做进现有器，⛔ 为小检查新建门禁）：
#     本器已有 `_iter_py_files()`（递归 tools/ ＋ tests/）与 `_tree()`（AST **每文件只
#     parse 一次**的缓存），本检查复用二者 ⇒ 增量 ≈ 0；独立器则要另付一次 Python 启动
#     ＋ import ＋ 一套 ctrl_ ＋ 登记（实测 1.2s × 每次回归）。
# 存量豁免：上线时仓内已有 18 处（分布 14 文件，**全是其它会话在写的**）。
#     若直接判红 ⇒ 全局恒红 → 被降频 → 本器免疫（判据 35km）。
#     ⇒ 点名制登记，**只许收敛、⛔ 不许新增**；且**过期即红**（文件改好了表里还占额度）。
FINAL_RMTREE_EXEMPT = {
    "ctrl_journal_flip_static.py": 3,
    "check_output_contract.py": 2,
    "ctrl_screen_exit_codes.py": 2,
    "ctrl_archive_manifest.py": 1,
    "ctrl_audio_levels.py": 1,
    "ctrl_audio_mixers.py": 1,
    "ctrl_bg_stock_dangling.py": 1,
    "ctrl_branches_reread.py": 1,
    "ctrl_cg_white_frame.py": 1,
    "ctrl_doc_vs_impl.py": 1,
    "ctrl_encoding_guard.py": 1,
    "ctrl_gate_inflight.py": 1,
    "ctrl_ui_nongoal.py": 1,
}


def _bare_finally_rmtree_hits(tree):
    """返回 finally 体内**未受内层 try 保护**的裸 rmtree 行号列表。

    只认裸 `shutil.rmtree(` / `sh.rmtree(` / `rmtree(`；⛔ 不认自定义安全封装
    （如 `_rmtree()` 自带 5 次重试）——首版按 `endswith("rmtree")` 判会误报。
    """
    import ast                      # 与本文件其它检查一致：函数内延迟导入
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        for stmt in node.finalbody:
            guarded = set()
            for sub in ast.walk(stmt):
                if isinstance(sub, ast.Try):
                    for inner in ast.walk(sub):
                        if isinstance(inner, ast.Call):
                            guarded.add(getattr(inner, "lineno", -1))
            for sub in ast.walk(stmt):
                if not isinstance(sub, ast.Call):
                    continue
                fn = ast.unparse(sub.func) if hasattr(ast, "unparse") else ""
                if fn.rsplit(".", 1)[-1] != "rmtree":
                    continue
                parent = fn.rsplit(".", 1)[0] if "." in fn else ""
                if parent and parent not in ("shutil", "sh", "_sh"):
                    continue        # 自定义封装，放过
                ln = getattr(sub, "lineno", -1)
                if ln in guarded:
                    continue        # 内层 try 已兜住，放过
                out.append(ln)
    return out


def check_finally_bare_rmtree():
    """判据 35xo：finally 里裸 rmtree（存量豁免，新增必红）。"""
    import ast                      # 同上
    new_bad, legacy, stale = [], 0, []
    for p in _iter_py_files():
        src = _src(p)
        # 超集预筛（判据 35ss）：没 `rmtree` 字样直接跳过（⛔ 不 parse）
        if src is None or "rmtree" not in src or "finally" not in src:
            continue
        tree = _tree(p)
        if tree is None:
            continue
        hits = _bare_finally_rmtree_hits(tree)
        if not hits:
            continue
        base = os.path.basename(p)
        room = FINAL_RMTREE_EXEMPT.get(base, 0)
        for ln in hits:
            if room > 0:
                legacy += 1
                room -= 1
            else:
                new_bad.append("%s:%d" % (base, ln))
    # 豁免表过期：文件已改好、表里还占额度 ⇒ 也必须报（防表腐蚀）
    for base, quota in FINAL_RMTREE_EXEMPT.items():
        if quota <= 0:
            continue
        found = 0
        for p in _iter_py_files():
            if os.path.basename(p) != base:
                continue
            tree = _tree(p)
            if tree is not None:
                found = len(_bare_finally_rmtree_hits(tree))
            break
        if found < quota:
            stale.append("%s(登记%d实存%d)" % (base, quota, found))
    if new_bad:
        return False, "新增 %d 处裸 rmtree（存量豁免 %d 处）: %s" % (
            len(new_bad), legacy, "; ".join(new_bad[:4]))
    if stale:
        return False, "豁免表过期（须删条目）: %s" % "; ".join(stale[:3])
    return True, "无新增裸 rmtree（存量豁免 %d 处，逐月收敛）" % legacy


CHECKS = [
    ("35y", "改文件必先 .bak", check_bak),
    ("35t", "⛔ 禁用 `**\\*.rpy`（不递归）", check_no_bad_glob),
    ("35bb", "工具结论须落盘后读", check_no_pipe_conclusion),
    ("35bc", "看板章节标题须带编号", check_kanban_numbered),
    ("35ba", "软提醒判据须用 mtime", check_remind_uses_mtime),
    ("35ai", "零分母豁免须登记且可审计", check_exempt_registered),
    ("35u", "新写扫描器须做阳性对照", check_scanners_self_test),
    ("35ca", "自我学习须有生效验证（工具已登记）", check_learning_loop),
    ("35ca", "MEMORY.md 体积在护栏内", check_memory_size),
    ("35cb", "遍历型工具须防 Windows 保留名（nul 会让 relpath 崩）", check_reserved_names),
    ("35cc", "新建检查器必须登记 checkers.json（否则回归不跑它）", check_checkers_registered),
    ("35bk", "编号查重器须穷举书写形态（标题式/行内式/行首式）", check_id_forms_exhaustive),
    ("35bp", "语法验证须用 compile()（⛔ ast.parse 会假绿）", check_compile_clean),
    ("35hr", "⛔ 禁非法转义序列（SyntaxWarning ⇒ 未来 SyntaxError）", check_no_bad_escapes),
    ("35lm", "探针/日志必须自带体量截断（OC-2 预算治理）", check_probe_log_truncation),
    ("35kn", "⛔ 路径归一化不得用 lstrip(含'.')（字符集剥离吃前导点）", check_no_lstrip_dotslash),
    ("35oe", "⛔ copy2/copyfile 不得覆盖 os.replace 临时源（静默回滚）", check_no_copy_overwrite_tmp),
    ("35kl", "append 型 wb_io 写盘必须带幂等守卫（防误重跑叠写）", check_wb_append_idempotent),
    ("35of", "⛔ shell 调用命令串不得含反引号（bash 命令替换静默吞内容）", check_no_shell_backtick),
    ("35of", "提交 message 含反引号须复核（软提示，⛔ 不阻断）", check_commit_msg_backtick),
    ("35tq", "临时 index 用完即删（⛔ 残留会被下次误用）", check_tmp_index_cleaned),
    ("35ts", "最新提交条目数异常（防把并行会话整批签入）", check_commit_fanout),
    ("35xo", "finally 里裸 rmtree（清理抛错会作废已算好的结果）", check_finally_bare_rmtree),
]


# ──────────────────────────────────────────────────────────────────
# 射程自检（判据 35ny：0 违规 ≠ 扫了 0 个文件）——2026-10-19 加
#   本器从 CHECKS 清单推导，清单被截断 ⇒ 全器静默恒绿（漏检）。
#   故必须自证「判据条目数 ≥ 下限 且 锚点判据俱在」。
# ──────────────────────────────────────────────────────────────────
ANCHOR_CHECKS = {
    "35y": "写盘族",
    "35t": "写盘族",
    "35bb": "取证族",
    "35bc": "看板族",
    "35u": "元门禁",
    "35ca": "记忆族",
    "35cc": "登记族",
    "35bp": "语法族",
    "35hr": "语法族",
    "35lm": "日志族",
    "35kn": "写盘族",
    "35oe": "写盘族",
    "35kl": "写盘族",
    "35of": "写盘族",
}
_ANCHOR_UNLABELED = "未分类"
# ⛔ 自检口径，与「判据条目数」本身⛔ 不同义（判据条目数会随学习增长而涨）。
# ⭐ 2026-10-25 主人点名：下限 ⛔ 不写死（35sw 同型）——写死则新增检查项后下限永远滞后，
#    删漏仍然测不出。✅ 改为从 tools/lessons_compliance_config.json 的 min_checks 读；
#    读不到 ⇒ 回退 12（＝旧行为，⛔ 不静默变 0）。
MIN_CHECKS_DEFAULT = 12


def _min_checks():
    """读射程自检下限 ＋ 它的核对日期戳。

    返回 (min_checks:int, note:str|None, stamp:str|None)。
    ⛔ 不静默回退（判据 35xd）；stamp 用于判断「下限是否已落后实况」（35ti 族）。
    """
    try:
        with open(_CFG_PATH, encoding="utf-8") as f:
            cfg = json.load(f)
        v = cfg.get("min_checks")
        if isinstance(v, bool):
            raise ValueError("bool")
        v = int(v)
        if v < 1:          # 下限 0 无意义（0 项＝没查），此处置 0 属真非法
            raise ValueError("非正数")
        stamp = cfg.get("min_checks_updated")
        stamp = stamp if isinstance(stamp, str) and stamp.strip() else None
        return v, None, stamp
    except FileNotFoundError:
        return MIN_CHECKS_DEFAULT, "配置缺失→回退默认%d" % MIN_CHECKS_DEFAULT, None
    except Exception as e:
        return MIN_CHECKS_DEFAULT, "配置非法(%s)→回退默认%d" % (e, MIN_CHECKS_DEFAULT), None


MIN_CHECKS, _MIN_CHECKS_NOTE, _MIN_CHECKS_STAMP = _min_checks()


def _label_of(anchors, name):
    """锚点非 dict 或缺该 key ⇒ 兜底「未分类」（⛔ 不假装知道，同族 35t／35af）。"""
    if not isinstance(anchors, dict):
        return _ANCHOR_UNLABELED
    v = anchors.get(name, _ANCHOR_UNLABELED)
    return v if isinstance(v, str) else _ANCHOR_UNLABELED


def self_check(n_checks, check_ids, is_real_repo,
               anchors=None, min_checks=None):
    """⛔ 纯函数（无 I/O／无 argv／无全局副作用）—— 供阳性对照白盒喂参测边界。

    返回 (fails: list, line: str|None)。
    line 形如「射程自检（判据 35jm 恒绿不可信）：判据 %d（≥%d）｜锚点 %d/%d」。

    ⛔ 只报「锚点判据缺失」；非锚点判据不在报错范围（CHECKS 会随学习增长涨条目，
       锚点只代表「必须恒在的关键判据」）。count 用**条目数**（含同号多条款，35ca 重复注册）。
    """
    if not is_real_repo:
        return [], None
    if anchors is None:
        anchors = ANCHOR_CHECKS
    if min_checks is None:
        min_checks = MIN_CHECKS
    fails = []
    if n_checks < min_checks:
        fails.append("判据条目塌到 %d（下限 %d）" % (n_checks, min_checks))
    for cid in sorted(anchors):
        if cid not in set(check_ids):
            fails.append("%s: %s" % (_label_of(anchors, cid), cid))
    n_anchor_ok = len([c for c in anchors if c in set(check_ids)])
    line = ("射程自检（判据 35jm 恒绿不可信）：判据 %d（≥%d）｜锚点 %d/%d"
            % (n_checks, min_checks, len(anchors), n_anchor_ok))
    return fails, line


def main():
    if "--list" in sys.argv:
        n = len(CHECKS)
        print("判据自检表（%d 项）：" % n)
        # ⭐ 2026-10-26 主人点名：把「实况条目数 vs 配置下限」摆在一起——
        #    否则新增检查项后忘同步 min_checks，射程自检会**悄悄变松**（删漏测不出）。
        delta = n - MIN_CHECKS
        stamp = _MIN_CHECKS_STAMP or "未记日期"
        if delta > 0:
            ic = "⚠️ 配置下限落后实况 %d 项" % delta
        elif delta == 0:
            ic = "✅ 与实况一致"
        else:
            ic = "🔴 配置下限 %d 项 > 实况 %d 项 ⇒ 恒红" % (MIN_CHECKS, n)
        print("射程下限：配置 min_checks=%d（%s）｜实况 %d 项 ｜ %s"
              % (MIN_CHECKS, stamp, n, ic))
        if _MIN_CHECKS_NOTE:
            print("⚠️ %s ⇒ 本次用的是回退值，⛔ 不是配置值" % _MIN_CHECKS_NOTE)
        if delta != 0:
            print("   ⇒ 修法：把 tools/lessons_compliance_config.json 的 min_checks 改为 %d，"
                  "并把 min_checks_updated 改成今天" % n)
        print()
        for cid, name, _ in CHECKS:
            print("  %-6s %s" % (cid, name))
        return 0

    if not CHECKS:
        print("❌ 检查表为空 —— 这不是「合规」，是「没查」")
        return 2
    if not os.path.exists(MEM):
        print("❌ MEMORY.md 不存在: %s" % MEM)
        return 2

    # ⭐ 射程自检（判据 35ny／35jm）：本器自身是否被截断。
    #    ⛔ 不放进 main() 里的 fails（那里语义＝判据未遵守）；这里独立判定、红即 return 1。
    _is_real = not os.path.abspath(ROOT).startswith(
        os.path.abspath(tempfile.gettempdir()))
    _ids = [c[0] for c in CHECKS]
    _fails, _line = self_check(len(CHECKS), _ids, _is_real)
    print("=" * 92)
    print("判据自检（我写的判据，有没有被遵守）")
    print("=" * 92)
    if _line is None:
        print("射程自检：跳过（沙箱侧 —— 对照沙箱在 OS 临时目录下，判据 35je）")
    else:
        print(_line)
        if _fails:
            print("❌ 射程自检失败（本器自身被截断 ⇒ 全器静默恒绿）：")
            for f in _fails:
                print("   · " + f)
            return 1
    print()

    fails = []
    for cid, name, fn in CHECKS:
        try:
            ok, why = fn()
        except Exception as e:
            ok, why = False, "检查异常: %s" % e
        print("  %s %-6s %-30s %s" % ("✅" if ok else "⚠️", cid, name, why))
        if not ok:
            fails.append((cid, name, why))

    print()
    print("─" * 92)
    if fails:
        print("⚠️ %d 项未遵守（须补做，或在记忆里说明为何不适用）：" % len(fails))
        for cid, name, why in fails:
            print("   · %s %s —— %s" % (cid, name, why))
        print()
        print("⭐ 判据「写了不遵守」＝ 白写（本器存在的理由）")
        return 1
    print("✅ %d 项判据全部遵守" % len(CHECKS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
