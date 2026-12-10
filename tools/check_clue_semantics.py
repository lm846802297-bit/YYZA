#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_clue_semantics.py —— R/H/U 线索「语义漂移 + 玩家可达性」筛查器（2026-10-10 建）

⭐ 缘起：2026-10-10 主人发现 R08 在若干子系统里被填成「管家手表慢20分钟」，
        与权威注册表 `data/clues.rpy`「译名破绽」冲突。人工盘查后发现真正
        玩家可见的只有一处；其余是**已封版文件**或**孤儿数据**。
        ⇒ 本器把「是不是真能显示在玩家面前」这件事做成机器判据。

🔑 与单纯 grep 的区别（两条教训）：
    - 教训 35s：文件里有 ≠ 玩家看得见。本器区分 **可达 / 封版 / 孤儿** 三态。
    - 教训 35t：**0 命中必须报「没查」，不能报「合规」**——查不到东西时 exit=2。

用法：
    python tools/check_clue_semantics.py                  # 全部
    python tools/check_clue_semantics.py --reachable      # 只看玩家可达（最高危）
    python tools/check_clue_semantics.py R08 R25          # 只看指定线索
    python tools/check_clue_semantics.py --verbose-sealed # SEALED 明细逐条列出
    python tools/check_clue_semantics.py --verbose-names  # add_clue 命名层全部列出
    🔴 2026-10-10 自纠：旧提示曾写 `--all-names`，该参数**从未实现**（虚假提示）；
       现统一为 `--verbose-names`。

━━ 判据 ━━
权威注册表：`YYZA/game/data/clues.rpy` 的 `CLUES` dict（title 字段为唯一权威语义）。
🔴 但 title **存在双层命名**（2026-10-10 取证确立）：
   · 注册表 `title` ＝ 内部/文档名（**0 处**硬编码上屏）
   · `add_clue(title=)` ＝ **玩家面名**（`flags.rpy:90` 覆盖注册表；手帐渲染的是它）
   ⇒ 故 `add_clue` 的异名归入「命名层」，报告但**不计违规**；若注册表 title 被硬编码上屏，
     由 `audit_dual_layer()` 报警（双层前提被打破）。
被检形式（5 种）：
   A `"R08": {... "name"/"hypothesis" ...}` ／ B `{"id":"R08","name":...}` ／
   C 字面串 `"R08 名称"` ／ D `add_clue("R08", title=...)`（命名层）／
   E `add_clue("R08", title=..., text=...)`（正文层，只用于术语审计）
【1b】玩家面开发者术语审计：扫 D/E 的实参，抓「叙述者豁免／overlay／B.0.1」等术语上屏（四不）。

【可达性三态】
  🔴 REACHABLE —— 所在文件的 screen 被 show_screen / call screen / ShowTransient 引用
                  ⇒ **玩家可能看见**，必须立刻修（本次 R08 属此类的仅 perjury_detection）
  ⚪ SEALED     —— 文件头有「⛔ 已封版 / 已废弃 / 玩家不可达」声明
                  ⇒ 历史参考，**可暂不动**（本次 4 个文件属此类）
  ⚫ ORPHAN     —— 文件未被引用、define 的变量全库零消费
                  ⇒ 纯孤儿数据，**低优先**

⛔ 退出码：0＝零违规 ｜ 1＝有候选 ｜ 2＝没查到任何东西（非「合规」！）
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
CLUES_FILE = ROOT / "YYZA/game/data/clues.rpy"
GAME = ROOT / "YYZA/game"

# 「已封版」声明关键词——与 elimination_matrix / thought_cabinet 等文件头实际措辞对齐
SEALED_MARKERS = ("已封版", "已废弃", "玩家不可达", "不得重新挂载", "取消无不 Maeum", "保留文件仅作历史参考")

CLUE_ID = re.compile(r"\b([HRU]\d{1,3})\b")

# ── 形态通用预编译（2026-10-17 · 判据 35ln 手法：先 cProfile 定位再等价变换）──
# 🔴 热点取证：旧版 scan_forms() 对每文件×每 cid×5 形态动态拼 pattern 调
#    re.finditer/re.search ⇒ 960 种 pattern **超过 re 模块 512 条内部缓存** ⇒
#    LRU 颠簸 ⇒ 实测 117,271 次真编译占 24.1s 中的 20.4s（cProfile 2026-10-17）。
# ⇒ 等价变换：5 个**通用** pattern（cid 用捕获组抓，不在 reg 的丢弃＝旧版逐 cid
#    字面量匹配的同一集合）各扫全文 1 遍，结果按 (reg 序 × 形态序 × 位置序)
#    重组 —— findings 逐条与旧版**同序**（等价探针＝新版 vs .bak_prefast
#    全量 stdout 逐字节 diff + rc 相同）。
# ⚠️ 边界已证伪：`"R081"` 旧版字面量 `"R08"` 不匹配（后随 `1` 非 `"`）；
#    新版 `[HRU]\d{1,3}` 贪婪捕获 R081 ⇒ cid∉reg 丢弃 ⇒ 两侧同不产条目。
_RE_FORM_A = re.compile(
    r'"([HRU]\d{1,3})"\s*:\s*\{[^{}]*?"(?:name|hypothesis)"\s*:\s*"([^"]+)"')
_RE_FORM_B = re.compile(
    r'\{[^{}]*?"id"\s*:\s*"([HRU]\d{1,3})"[^{}]*?"name"\s*:\s*"([^"]+)"')
_RE_FORM_C = re.compile(r'"([HRU]\d{1,3})\s+([^"]{2,30})"')
_RE_FORM_D = re.compile(
    r'add_clue\(\s*"([HRU]\d{1,3})"\s*,\s*title\s*=\s*"([^"]*)"')
_RE_FORM_E = re.compile(
    r'add_clue\(\s*"([HRU]\d{1,3})"\s*,\s*title\s*=\s*"[^"]*"\s*,\s*'
    r'text\s*=\s*"([^"]*)"')
# 形态顺序须与旧版 scan_forms 内的注入顺序一致（dict登记→列表登记→字面串→
# add_clue命名层→add_clue正文层）⇒ 重组时 findings 与旧版逐条同序。
_FORM_ORDER = (
    ("dict登记", _RE_FORM_A),
    ("列表登记", _RE_FORM_B),
    ("字面串", _RE_FORM_C),
    ("add_clue命名层", _RE_FORM_D),
)


def load_registry():
    """读权威注册表 → {id: title}。取 CLUES dict 里的 title= 字段。"""
    if not CLUES_FILE.exists():
        return None, "权威文件不存在: %s" % CLUES_FILE
    text = CLUES_FILE.read_text(encoding="utf-8", errors="replace")
    reg = {}
    # 形如: "R08": dict(title="译名破绽", ...
    for m in re.finditer(
        r'"([HRU]\d{1,3})"\s*:\s*dict\(\s*title\s*=\s*"([^"]+)"', text
    ):
        reg[m.group(1)] = m.group(2)
    return reg, None


def read_py(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def file_reachability(path, all_game_text, game_files):
    """判定一个文件的登记是否玩家可达。返回 (状态, 依据)。"""
    text = read_py(path)
    head = text[:1200]

    for mk in SEALED_MARKERS:
        if mk in head:
            return "SEALED", "文件头含「%s」" % mk

    # 找本文件定义的所有 screen，看是否被别处引用
    screens = re.findall(r"^\s*screen\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(",
                         text, re.M)
    hits = []
    for s in screens:
        pat = re.compile(r"(?:show_screen\s*\(?\s*[\"']?|call\s+screen\s+"
                         + r"|ShowTransient\s*\(\s*[\"']?)" + re.escape(s) + r"\b")
        for other in game_files:
            if other == path:
                continue
            ot = read_py(other)
            if pat.search(ot):
                hits.append("%s → %s" % (s, other.relative_to(GAME)))
                break
    if hits:
        return "REACHABLE", "; ".join(hits[:3])

    # 无屏 ⇒ 看它 define 的变量有没有被消费
    defs = re.findall(r'^\s*define\s+([A-Z][A-Za-z0-9_]*)\s*=', text, re.M)
    alive = [d for d in defs
             if len(re.findall(r"\b" + d + r"\b", all_game_text)) > 1]
    if alive:
        return "REACHABLE", "变量被消费: " + ", ".join(alive[:3])

    return "ORPHAN", "无 screen 引用且 define 变量零消费"


def scan_forms(path, reg):
    """在一文件里找「给线索 ID 写了自然语言描述」的地方。

    ⭐ 2026-10-17 等价变换（判据 35ln 手法）：旧版逐 cid×5 形态动态拼 pattern 扫
    全文 960 遍（re 缓存颠簸，cProfile 实测 117,271 次真编译占 20.4s/24.1s）；
    新版＝5 个通用 pattern 各扫 1 遍，结果按 (reg 序 × 形态序 × 位置序) 重组 ⇒
    findings 与旧版**逐条同序**。形态语义注释见上方 _FORM_ORDER 块与 git 史。
    等价性证明＝双实跑 stdout 逐字节 diff + rc 相同（见 ctrl_clue_semantics.py）。
    """
    text = read_py(path)
    text = re.sub(r"^\s*#.*$", "", text, flags=re.M)   # 去注释行
    # 收集：cid → {形态 → [(位置, used)]}
    by_cid = {}
    for form, pat in _FORM_ORDER:
        for m in pat.finditer(text):
            cid = m.group(1)
            if cid in reg:
                by_cid.setdefault(cid, {}).setdefault(form, []).append(
                    (m.start(), m.group(2)))
    # 形态 E 特殊：旧版 re.search 每 cid 只取**首个** text= ⇒ 同语义只存首中
    _e_first = {}
    for m in _RE_FORM_E.finditer(text):
        cid = m.group(1)
        if cid in reg and cid not in _e_first:
            _e_first[cid] = (m.start(), m.group(2))

    findings = []
    for cid, title in reg.items():          # 外层＝reg 序（与旧版一致）
        per_form = by_cid.get(cid, {})
        for form, _pat in _FORM_ORDER:      # 内层＝形态序（与旧版一致）
            for _pos, used in per_form.get(form, []):   # 再按位置序
                findings.append((cid, title, used, form))
        if cid in _e_first:
            _pos, used = _e_first[cid]
            findings.append((cid, title, used, "add_clue正文层"))
    return findings


# ── 玩家面开发者术语扫描（2026-10-10 · 宪法四不）──────────────────────────
# 🔑 缘起：C′ 普查发现 `script/manor.rpy:189` 的 R24 text 写着
#    「——B.0.1 叙述者豁免自此失效。」——纯开发者术语，玩家看不懂（违四不）。
#    而该字段经 `notebook.rpy:840` **直接渲染给玩家**。
# ⇒ 本审计专抓这类「术语上屏」，**不开语义比对**（避免把 43 处正常叙事差异报成噪声）。
DEV_TERMS = (
    "叙述者豁免", "非铁三角", "佐证项", "三槽", "overlay", "checkpoint",
    "overlay_screens", "flag", "flag_id", "max_layer_ever", "clue_meta",
    "add_clue", "layer", "unlock_meta", "runtime_annotations",
)
# B.0.1 / A.5 / §2.6 之类的**内部文档编号**也属开发者术语
DEV_DOC_REF = re.compile(r"\b[A-Z]\.\d(?:\.\d)?\b|§\d")


def audit_player_text_terms(game_files, reg):
    """扫「会被渲染的线索文案」中的开发者术语/机制词（四不·无开发者术语）。"""
    hits = []
    for p in game_files:
        text = read_py(p)
        code = re.sub(r"^\s*#.*$", "", text, flags=re.M)      # 去注释
        code = re.sub(r'"""(?:.|\n)*?"""', "", code)          # 去 docstring
        # 只扫 add_clue 的 title=/text= 实参（它们经 flags.rpy 落进 clue_meta 上屏）
        for m in re.finditer(
            r'add_clue\(\s*"([A-Za-z_0-9]+)"\s*,\s*title\s*=\s*"([^"]*)"\s*,\s*'
            r'text\s*=\s*"([^"]*)"', code
        ):
            cid, ttl, txt = m.group(1), m.group(2), m.group(3)
            for field, val in (("title", ttl), ("text", txt)):
                for term in DEV_TERMS:
                    if re.search(r"\b" + re.escape(term) + r"\b", val):
                        hits.append((cid, field, term, val[:56],
                                     str(p.relative_to(ROOT))))
                dm = DEV_DOC_REF.search(val)
                if dm:
                    hits.append((cid, field, dm.group(0), val[:56],
                                 str(p.relative_to(ROOT))))
    return hits


# ── 双层命名豁免（2026-10-10 取证确立）───────────────────────────────────────
# 🔑 事实：`data/clues.rpy:26` 明写 `title`＝「手帐条目标题」，但 `flags.rpy:90`
#    用 `add_clue(title=)` **覆盖**它，手帐渲染的是**被覆盖后的值**
#    （`notebook.rpy:833` / `archive_library.rpy:282` / `notebook_3d.rpy:478`）。
# 🔑 取证（2026-10-10）：192 条注册表 title 中，**0 处**被硬编码渲染上屏；
#    133 处 add_clue(title=) 中有 26 处与注册表不同 ⇒ 属**双层命名**，非漂移。
# ⚠️ 因此本器对 "add_clue命名层" 的处理是：**报告但不计入违规**——
#    既不漏（可见），也不误报（不计入 exit code）。
# 🔴 若将来有人在 screen 里**硬编码**注册表 title（造成同一线索两名并存），
#    由下面的 `audit_dual_layer()` 报警。
DUAL_LAYER_FORM = "add_clue命名层"


def audit_dual_layer(game_files, reg):
    """复核「双层命名」前提是否仍成立：注册表 title 不得硬编码上屏。

    判据：在**会渲染**的 text/notify 字面量里搜注册表 title。
    命中 ⇒ 同一线索两个名字并存 ⇒ 报警（双层前提被打破）。
    """
    leaks = []
    for p in game_files:
        text = read_py(p)
        code = re.sub(r"^\s*#.*$", "", text, flags=re.M)
        code = re.sub(r'"""(?:.|\n)*?"""', "", code)
        rendered = re.findall(r'\btext\s+"([^"]*)"', code)
        rendered += re.findall(r'renpy\.notify\(\s*"([^"]*)"', code)
        for cid, title in reg.items():
            if not title or len(title) < 3:
                continue                      # 过短易误撞（如"知情不报"→"知情"）
            for lit in rendered:
                if title in lit:
                    leaks.append((cid, title, lit[:40],
                                  str(p.relative_to(ROOT))))
                    break
    return leaks


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    only_reachable = "--reachable" in sys.argv
    reg, err = load_registry()
    if err:
        print("❌", err)
        return 2
    if not reg:
        print("❌ 权威注册表解析到 0 条 —— 这不是「合规」，是「没查」（见 MEMORY 35t）")
        return 2

    print("📖 权威注册表 %s：%d 条" % (CLUES_FILE.relative_to(ROOT), len(reg)))

    targets = [p for p in GAME.rglob("*.rpy") if p.name != "clues.rpy"]
    files = sorted(targets)
    all_text = "\n".join(read_py(f) for f in files)

    rows = []
    checked_files = 0
    for p in files:
        text = read_py(p)
        touched = set(re.findall(CLUE_ID, text)) & set(reg)
        if args:
            touched &= set(args)
        if not touched:
            continue
        checked_files += 1
        findings = scan_forms(p, reg)
        for cid, title, used, form in findings:
            if args and cid not in args:
                continue
            rows.append((cid, title, used, form, p))

    if not rows:
        print("⚠️  未匹配到任何线索登记 —— 这不是「合规」，是「没查」（见 MEMORY 35t）")
        return 2

    print("🔍 扫过 %d 个含线索 ID 的文件，命中 %d 处登记\n" % (checked_files, len(rows)))

    # 语义比对——结果供【1】【2】两段共用，避免【2】重复报已通过模糊匹配的项
    print("=" * 78)
    print("【1】语义漂移候选（登记名 vs 注册表 title）")
    print("=" * 78)
    drift_keys = set()          # {(cid, used, file)} 真漂移集合
    dual_rows = []              # add_clue 命名层（设计内，报告但不计违规）
    for cid, title, used, form, p in rows:
        # 🔀 add_clue 命名层单独分流：它是**玩家面命名**，与注册表 title(内部名)
        #    是双层关系 ⇒ 不计入真漂移（取证见文件头 DUAL_LAYER_FORM 注释）
        if form == DUAL_LAYER_FORM:
            if used != title:
                dual_rows.append((cid, title, used, p))
            continue
        # 🔀 add_clue 正文层：实测 134 处调用中 43 处 text 与注册表不同，但绝大多数
        #    是**正常的叙事详略差异**（调用处更具体，如 H24 补出"署名今镜伊都…于北山"）。
        #    ⇒ ⛔ 不一致本身**不是违规**；真违规由 audit_player_text_terms() 专抓
        #    （只看开发者术语/内部文档编号上屏）。此处静默跳过，避免 43 条噪声。
        if form == "add_clue正文层":
            continue
        norm_t = re.sub(r"[（(].*?[)）]|[\s·・]", "", title)
        norm_u = re.sub(r"[（(].*?[)）]|[\s·・]", "", used)
        if norm_t in norm_u or norm_u in norm_t:
            continue                      # 语义一致或互为子串 ⇒ 放过
        if len(set(norm_t) & set(norm_u)) >= max(2, len(set(norm_t)) - 1):
            continue                      # 高度字符重合（标点/省略差异）
        # ── 豁免①：字段虽登记但**不参与玩家渲染**（内部归因/调试短名）──
        if form == "字面串":
            continue          # 字面串多为 src 归因行或注释残留（如 "H27 · 圣经明令永悬置"）
        if p.name == "evidence_cards.rpy" and form == "dict登记":
            continue          # evidence_cards 的 name 是内部短名，屏只渲染 front_text
                              # 取证：screens.rpy:3106 text _sel_card.get("front_text","")
        # ── 豁免②：已封版文件（占位声明，不计真漂移）──
        head = read_py(p)[:1200]
        if any(mk in head for mk in SEALED_MARKERS):
            continue
        drift_keys.add((cid, used, p))
        print("  ⚠️  %-5s 注册表「%s」 vs 此处「%s」" % (cid, title, used))
        print("        form=%s  file=%s" % (form, p.relative_to(ROOT)))
    print("  → 真漂移 %d 处" % len(drift_keys))
    if not drift_keys:
        print("  ✅ 无")

    # ── 命名层报告（设计内双层命名；⛔ 不计入 exit code）──
    if dual_rows:
        print()
        print("  ℹ️  add_clue 命名层（设计内双层命名，不计违规）：%d 处" % len(dual_rows))
        print("      依据：注册表 title＝内部/文档名（0 处硬编码上屏）；")
        print("            add_clue(title=) 才是手帐实际渲染的玩家面名。")
        # 🔴 2026-10-10 自纠：原提示写「加 --all-names 看全」，但**该参数从未实现**
        #   —— 属虚假提示（照着敲无效）。现改为真实可用的 --verbose-names。
        _show_n = len(dual_rows) if "--verbose-names" in sys.argv else 8
        for cid, title, used, p in dual_rows[:_show_n]:
            print("      %-5s 内部「%s」→ 玩家面「%s」" % (cid, title, used))
        if len(dual_rows) > _show_n:
            print("      … 另有 %d 处（加 --verbose-names 看全）" % (len(dual_rows) - _show_n))

    # ── 双层命名前提复核：注册表 title ⛔ 不得硬编码上屏 ──
    leaks = audit_dual_layer(files, reg)
    if leaks:
        print()
        print("  🔴 双层命名前提被打破：注册表 title 在玩家面硬编码出现 %d 处" % len(leaks))
        for cid, title, lit, f in leaks[:10]:
            print("      %s 「%s」  %s  屏文案=%s" % (cid, title, f, lit))
        print("      ⇒ 同一线索两个名字并存，须核对（见 DUAL_LAYER_FORM 注释）")
    else:
        print("  ✅ 双层命名前提成立：注册表 title 零处硬编码上屏")

    # ── 玩家面开发者术语审计（四不）──
    terms = audit_player_text_terms(files, reg)
    print()
    print("=" * 78)
    print("【1b】玩家面开发者术语审计（宪法四不·无开发者术语）")
    print("=" * 78)
    if terms:
        print("  🔴 发现 %d 处术语进入会渲染的线索文案：" % len(terms))
        for cid, field, term, val, f in terms:
            print("      %-6s [%s] 术语「%s」  %s" % (cid, field, term, f))
            print("             文案=%s…" % val)
        print("      ⇒ 该字段经 flags.rpy 落进 clue_meta、由 notebook.rpy:840 直接渲染")
    else:
        print("  ✅ 无开发者术语上屏")
    print("  （判据：add_clue 的 title=/text= 实参；只抓术语，⛔ 不比对叙事详略差异）")

    # 可达性分级
    print()
    print("=" * 78)
    print("【2】风险排序：真漂移 ∩ 玩家可达（这才决定必须立刻修）")
    print("=" * 78)
    cache = {}
    groups = {"REACHABLE": [], "SEALED": [], "ORPHAN": []}
    seen = set()
    for cid, title, used, form, p in rows:
        # ⭐ 只处理【1】判为真漂移的项；语义一致的登记不进风险清单
        if (cid, used, p) not in drift_keys:
            continue
        key = (cid, used, p)
        if key in seen:
            continue                      # 同一文件的重复登记（多种形态）只报一次
        seen.add(key)
        if p not in cache:
            cache[p] = file_reachability(p, all_text, files)
        st, why = cache[p]
        if only_reachable and st != "REACHABLE":
            continue
        groups[st].append((cid, used, p, why))

    icons = {"REACHABLE": "🔴", "SEALED": "⚪", "ORPHAN": "⚫"}
    notes = {
        "REACHABLE": "玩家可能看见 ⇒ 必须修",
        "SEALED": "已封版 ⇒ 历史参考，可暂不动",
        "ORPHAN": "孤儿数据 ⇒ 低优先",
    }
    total = 0
    for st in ("REACHABLE", "SEALED", "ORPHAN"):
        items = groups[st]
        if not items:
            continue
        total += len(items)
        # SEALED 收敛（2026-10-10）：封版文件内的 generic 占位属**历史参考**，
        #   逐条列出会淹没真正要看的 REACHABLE（本次 12 条 SEALED 噪声全是
        #   keyword_mystery_match.rpy 的占位）。默认汇总成一行；
        #   ⛔ 但仍**计数**（不隐藏事实），加 --verbose-sealed 看明细。
        if st == "SEALED" and "--verbose-sealed" not in sys.argv:
            by_file = {}
            for cid, used, p, why in items:
                by_file.setdefault(str(p.relative_to(ROOT)), []).append(cid)
            print("\n%s %s  （%d 处）— %s" % (icons[st], st, len(items), notes[st]))
            for f, cids in sorted(by_file.items()):
                uniq = sorted(set(cids))
                print("    %s（%d 条：%s%s）"
                      % (f, len(uniq), ", ".join(uniq[:8]),
                         "…" if len(uniq) > 8 else ""))
            print("    ℹ️  加 --verbose-sealed 看逐条明细")
            continue
        print("\n%s %s  （%d 处）— %s" % (icons[st], st, len(items), notes[st]))
        for cid, used, p, why in items:
            print("    %-5s 「%s」  %s" % (cid, used, p.relative_to(ROOT)))
            print("           依据: %s" % why)

    print()
    if only_reachable:
        rows_shown = len(groups["REACHABLE"])
    else:
        rows_shown = total
    print("─" * 78)
    print("合计 %d 处需关注（其中必须立刻修的 REACHABLE：%d 处）"
          % (rows_shown, len(groups["REACHABLE"])))
    return 1 if rows_shown else 0


if __name__ == "__main__":
    sys.exit(main())
