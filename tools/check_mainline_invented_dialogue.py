# -*- coding: utf-8 -*-
"""主线「自造人物台词」筛查器（判据 35em · 2026-10-11 主人裁定 m01429／m01722）。
（⚠️ 首行原写 35el 系笔误：**35el** 是另一条判据「修『接线』缺陷必顺链查下游」，本器本体＝**35em**
  （见 `MEMORY_DETAIL.md:7044`）。2026-10-12 订正，同时更新本文档 §六 门禁关系表。）

## 为什么有这台器
主人 m01429：「为什么这种没有出现在原作中的对话会被加上，如果不是独立的分支剧情
独立结局剧情，不要乱加对话」⇒ **主线（非分支、非结局、非机制）不得写原作没有的
*内容层* 台词**。m01722 补充口径：「**因为玩家的选择结果出现的对话**或许可以留存
下来，但是要看下是否需要修改」。

## 判据（七层豁免，每层都要计数打印 —— ⛔ 不静默）
候选＝ 行内**人物台词**（`speaker "…"`）且同时满足：
  · 属**主线**（文件在 `YYZA/game/script/`，文件与当前 label 均不匹配分支/结局/机制形态）
  · **措辞层无据**：归一化后与 `脚本/原作/有翼之暗.md` 的**最长公共子串 ≤4**，
    且 **8-gram 零命中**（⇒ 不是原文的措辞改写，也不共享任何长片段）
  · 归一化长度 ≥12 字（短句不可判，E5）
  · 未被以下任一豁免层命中：
      E1 在 `# [回响BEG] … # [回响END]` 块内（分支下游回响 ⇒ 分支剧情，允许）
      E2 在**任何 enclosing 条件块内**（`if/elif/else/menu/while/for`）——
         ⇒ 含分支变量、`getattr(store,…)`、`style_*()`、`act_count()`、`has(...)`、
           `persistent.*`、态度回响等，全部是**玩家选择/行动/风格的后果** ⇒ 按 m01722 可留存
      E3 label 命中机制形态（`l1_…l6_`／`esc_`／`rc_`／`week*`／`node_n*`／`cognitive_filter` 等）
      E4 label 命中分支/结局/编号叙事形态（`branch|ending|n1_…n4_|retro|rejoin|epilogue|
         wrong|fail|dead|bad|killed|miss|accept_ending|e[1-7]_o`）⇒ 分支·结局剧本，允许自造
      E5 文案是**内心独白**（以全角 `（` 开头）⇒ 推理链／伪解投放／元机制独白，
         属设计内表达 ⇒ 另行**人工**核查（35em 附录），本器只计数
      E6 措辞层**有据或属改写**（三层判据，任一命中即豁免；计数合并打印）：
         ① **整句精确命中**（2026-10-12 修·原作短引文盲区）：归一化后字面量 **≥6 字**且
            **逐字出现在原作正文里**（`norm(text) in norm(原作)`）⇒ 有据。
            修前该判据缺位：12 字窗（8-gram／MCS）对 **≤11 字**的原作逐字引文**永远无法作证**
            ⇒ 这类短引文一律被误判成自造。⚠️ 修前它们多数只是被 `len < HC_MIN` **静默跳过**
            （既不计数也不判）——本层把它们**显式计入 E6**（⛔ 不静默）。
         ② **8-gram 命中或 MCS > MCS_MAX**（原有窗口判据，语义未变）
         ③ **有界 difflib 相似度兜底**（2026-10-12 修·改写引文盲区）：① ② 均失败后，用
            **稀有 6-gram 枢轴**从原作句库取候选句（枢轴命中句数 ≤ `PIVOT_MAX`、候选集 ≤ `CAND_MAX`），
            再对候选句做 `difflib.SequenceMatcher` 归一化相似度 ⇒ ≥ `SIM_MIN` 判「有据（改写）」。
            ⛔ 不做全库两两比对（有界：候选集小、只在①②皆失败时才跑）。
      E7 已在允许清单 `tools/mainline_dialogue_allowlist.json` 逐条登记（file+line+text 三键匹配）
      E8 **menu 选项行**（2026-10-12 修·`"key":` 口径）：形如 `"选项":`／`"选项" if 条件:` 的行
        **不是台词** ⇒ 行内跳过（判据＝行尾锚定 `MENU_OPT`，见 §形态判据）。

## 范围声明（⛔ 有意不覆盖，勿当漏报）
· **独白／旁白**（裸 `"…"` 行）⛔ 不纳入：那是改编重写与推理独白的本体，MCS 无据属预期；
  其中「新增物理事实」类（如镜面上的指痕）须**人工**核查 ⇒ 见 35em 附录与「组间场景叙述」清单。
· 分支／结局剧本、密室庄（E6）、`systems/`·`screens/`·`data/` 机制层 ⛔ 不判（口径 A 允许自造）。

## 退出码
0 ＝ 无新候选（允许清单外零命中）｜1 ＝ 有候选（REVIEW，须逐条裁定）｜2 ＝ 扫描面异常（0 条台词）

用法：
  python tools/check_mainline_invented_dialogue.py            # 判定
  python tools/check_mainline_invented_dialogue.py --list 60  # 另列候选全文
  python tools/check_mainline_invented_dialogue.py --narration # 附：独白/旁白计数（仅统计，不入候选）
"""
import difflib
import io
import json
import os
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, 'YYZA', 'game')
ORIG = os.path.join(ROOT, '脚本', '原作', '有翼之暗.md')
ALLOW = os.path.join(ROOT, 'tools', 'mainline_dialogue_allowlist.json')
HC_MIN = 12
MCS_MAX = 4
# ---- 2026-10-12 新增（三条盲区）：整句精确命中 ＋ 有界 difflib 改写兜底 ----
VERB_MIN = 6        # 整句精确命中的最短归一化长度（≥6 字且逐字见于原作 ⇒ 有据）
PIVOT_N = 6         # 兜底用枢轴 n-gram 长度
PIVOT_MAX = 50      # 枢轴的「稀有」阈值：命中句数 > 此值 ⇒ 不作枢轴
CAND_MAX = 8        # 单条台词最多取多少个原作候选句（有界，⛔ 不爆）
SIM_MIN = 0.70      # 归一化相似度阈值（标定：已知改写句 0.768 过；0 假「有据」）

# ---------------------------------------------------------------- 原作索引
def norm(s):
    return re.sub(r'[^\u4e00-\u9fff\u3040-\u30ffA-Za-z0-9]', '', s)

if not os.path.exists(ORIG):
    print('❌ 原作正文不在场：%s' % ORIG)
    sys.exit(2)
_orig_raw = io.open(ORIG, encoding='utf-8').read()
_orig = norm(_orig_raw)
G8 = set(_orig[i:i + 8] for i in range(len(_orig) - 7))
G4POS = {}
for _i in range(len(_orig) - 3):
    G4POS.setdefault(_orig[_i:_i + 4], []).append(_i)


def has8(k):
    return any(k[i:i + 8] in G8 for i in range(len(k) - 7))


def mcs_len(text):
    """与原作的最长公共子串长度（4-gram 播种 + 向右延伸）。"""
    k = norm(text)
    if len(k) < 4:
        return 0
    best = 0
    for i in range(len(k) - 3):
        for pos in G4POS.get(k[i:i + 4], ())[:16]:
            j = 0
            while (i + j < len(k) and pos + j < len(_orig) and k[i + j] == _orig[pos + j]):
                j += 1
            if j > best:
                best = j
                if best >= HC_MIN:      # 早停：已确证有据
                    return best
    return best


# ------------------------------------------------- 2026-10-12 新增：改写兜底索引
# 原作**句单元**（以行为单位；⚠️ 原作本身一行＝一个引号段/一段正文，故行即句）。
_SENTS = [s for s in (norm(l) for l in _orig_raw.split('\n')) if 6 <= len(s) <= 200]
# 6-gram → 句号集（枢轴索引）
PIVOT = {}
for _si, _s in enumerate(_SENTS):
    for _i in range(len(_s) - (PIVOT_N - 1)):
        PIVOT.setdefault(_s[_i:_i + PIVOT_N], set()).add(_si)


def verbatim_hit(k):
    """整句精确命中：归一化字面量 ≥VERB_MIN 且**逐字**出现在原作正文里。

    ⭐ 为什么需要它（盲区一·原作短引文）：12 字窗（8-gram／MCS）要求共享 ≥8 连字，
    对 ≤11 字的原作**逐字引文**永远作证不了 ⇒ 短引文会被当成自造。
    本条只看「整句是否原样存在」，与窗长无关。
    """
    return len(k) >= VERB_MIN and k in _orig


def rewrite_ratio(k):
    """有界 difflib 兜底：只对「稀有 6-gram 枢轴」命中的少量原作句算归一化相似度。

    ⛔ 有界＝① 枢轴必须稀有（命中句数 ≤PIVOT_MAX）② 候选句 ≤CAND_MAX（取满即停）。
    返回 (归一化相似度, 候选句数)；无候选时 (0.0, 0)。
    """
    cands = []
    seen = set()
    for i in range(len(k) - (PIVOT_N - 1)):
        hits = PIVOT.get(k[i:i + PIVOT_N])
        if not hits or len(hits) > PIVOT_MAX:
            continue
        for si in hits:
            if si not in seen:
                seen.add(si)
                cands.append(si)
                if len(cands) >= CAND_MAX:
                    break
        if len(cands) >= CAND_MAX:
            break
    if not cands:
        return 0.0, 0
    sm = difflib.SequenceMatcher()
    sm.set_seq2(k)
    best = 0.0
    for si in cands:
        sm.set_seq1(_SENTS[si])
        r = sm.ratio()
        if r > best:
            best = r
    return best, len(cands)


def has_evidence(k):
    """措辞层是否**有据**（E6 三层判据：整句精确命中 → 8-gram/MCS 窗 → difflib 兜底）。

    ⚠️ 返回值语义仍与旧版兼容：命中 ⇒ 哨兵 99（⛔ 别写反，首版写成 0 曾误报 1291 条）；
    未命中 ⇒ 与原作的最长公共子串长度（≤MCS_MAX 才算「无据」）。
    """
    if verbatim_hit(k):                 # ① 整句精确命中（短引文）
        return 99
    if has8(k):                         # ② 8-gram 窗
        return 99
    m = mcs_len(k)
    if m > MCS_MAX:                     # ② MCS 窗
        return m
    r, n = rewrite_ratio(k)             # ③ 有界 difflib 改写兜底（仅①②皆失败才跑）
    if n and r >= SIM_MIN:
        return 99
    return m

# ---------------------------------------------------------------- 形态判据
LINE = re.compile(r'^(\s*)(?:([A-Za-z_][\w.]*)\s+)?[\'"](.+?)[\'"]\s*(?:#.*)?$')
UI_HEAD = re.compile(
    r'^\s*(text|textbutton|imagebutton|label|centered|tooltip|style|add|bar|vbar|grid|hbox|vbox|'
    r'frame|window|viewport|use|nvl|show|hide|play|stop|scene|call|jump|if|elif|else|while|for|'
    r'return|menu|python|init|transform|define|default|screen|image|layeredimage|at|with|on|key|'
    r'timer|input|button|side|fixed|img|hotspot|draggable|mousearea|drag|solid|animation)\b')
LABEL = re.compile(r'^label\s+(\w+)\s*:', re.M)
EXCL_LABEL = re.compile(r'(branch|ending|outro|n1_|n2_|n3_|n4_|retro|rejoin|epilogue|wrong|fail|dead|'
                        r'bad|killed|miss|accept_ending|e[1-7]_o)', re.I)
# 🔴 2026-10-14 批 1 接线：补 `nohu`（《鸦》DLC 文件族）。
#   ⭐ 为什么必须补：DLC 正文按施工图 §4.5 拆成**每批一个文件**
#     `script/nohu_ch<起>-<止>.rpy`（批 1 = `nohu_ch00-01.rpy`），该名不含
#     `ending`／`branch` 等既有词 ⇒ 首次接线时本器把 DLC 正文当**主线**扫，
#     当场报 34 条「主线自造台词」候选（实为独立内容的合法台词，判据 m01429）。
#   ⛔ 射程自证：`script/` 下文件名含 `nohu` 者**只有** `nohu_ch00-01.rpy` 与
#     `nohu_ending_main.rpy`（实测 2026-10-14），⛔ 无主线文件被误豁免。
EXCL_FILE = re.compile(r'(branch|ending|outro|epilogue|manor|rejoin|retro|_n[1-4]_|world_break|nohu)',
                       re.I)
MECH_LABEL = re.compile(r'^(l[1-6]_|rc_|esc_|week[0-9]|node_n|_spk|player_speech|cognitive_filter|'
                        r'layer_visual|graduation|permanent_mysteries|character_silhouette|'
                        r'reasoning_chain)')
CTRL = re.compile(r'^\s*(if|elif|else|menu|while|for)\b')
# ---- 2026-10-12 新增（盲区三·`"key":` 口径）：menu 选项行 ⇒ ⛔ 不是台词 ----
# ⭐ 行尾锚定：必须「引号收尾 ＋ 可选 if 条件 ＋ 冒号收尾」才算 menu 选项。
#    ⛔ 不锚定会把 `"key": value` 的**字典字面量行**当成台词；⛔ 也会把
#    `"选项" if 条件:` 误判成「引号内文案＝选项」之外的形态。本案＝**本就等价锚定**
#    （LINE 的 `[\'"]\s*(?:#.*)?$` 已隐含行尾锚定；实测 script/ 390 行 menu 形态全部
#    命中本正则）⇒ 本行为**显式化＋去歧义**，⛔ 非语义变更（详见 2026-10-12 回报）。
MENU_OPT = re.compile(r'^"[^"]*"\s*(?:if .*?)?\s*:\s*$')
ECHO_BEG = '[回响BEG]'
ECHO_END = '[回响END]'


def _strip_inline_comment(raw):
    """剥掉行尾注释（⛔ 只处理引号外的 #，避免误伤文案里的 # ）。"""
    q = None
    for i, ch in enumerate(raw):
        if q:
            if ch == q:
                q = None
        elif ch in '"\'':
            q = ch
        elif ch == '#':
            return raw[:i]
    return raw


def scan_file(path, rel):
    """返回 (台词候选元数据列表, 统计 dict)。"""
    text = io.open(path, encoding='utf-8', errors='replace').read()
    raw_lines = text.split('\n')
    labs = LABEL.findall(text)
    starts = [m.start() for m in LABEL.finditer(text)]
    offs = [0]
    for x in raw_lines:
        offs.append(offs[-1] + len(x) + 1)
    st = {'lines': 0, 'lines_narration': 0, 'menu_opt': 0, 'short_unjudged': 0, 'short_evid': 0}
    out = []
    # 回响块区间
    echo = []
    inb = False
    for i, l in enumerate(raw_lines, 1):
        if ECHO_BEG in l:
            inb = True
            s = i
        if ECHO_END in l and inb:
            echo.append((s, i))
            inb = False
    # enclosing 控制块（缩进栈）
    stack = []
    for i, raw in enumerate(raw_lines, 1):
        if not raw.strip() or raw.lstrip().startswith('#'):
            continue
        body = _strip_inline_comment(raw)
        if not body.strip():
            continue
        ind = len(body) - len(body.lstrip())
        if CTRL.match(body):
            while stack and stack[-1] >= ind:
                stack.pop()
            stack.append(ind)
            continue
        while stack and stack[-1] >= ind:
            stack.pop()
        gated = bool(stack)
        cur = ''
        for k, a in enumerate(starts):
            if a < offs[i - 1]:
                cur = labs[k]
        # 盲区三（2026-10-12）：menu 选项行（行尾锚定 `^"[^"]*"\s*(?:if .*?)?\s*:\s*$`）。
        #   实测：`"（继续）":` 这类行**连 LINE 都不命中**（LINE 的引号后必须是空白/注释），
        #   ⇒ 旧版整行被 `if not m: continue` 静默丢掉；而 `"选项" if 条件:` 又会被 LINE
        #   当成「裸引号独白」（speaker is None）计入**旁白**（真实误分类）。
        #   ⇒ 本判据必须在 LINE 之前拦下，并单独计数 E8（⛔ 不静默）。
        if MENU_OPT.match(body.strip()):
            st['menu_opt'] += 1
            continue
        m = LINE.match(body)
        if not m:
            continue
        if UI_HEAD.match(body):
            continue
        speaker, txt = m.group(2), m.group(3)
        if speaker is None:
            st['lines_narration'] += 1
            continue
        if not txt.strip():
            continue
        k = norm(txt)
        if len(k) < HC_MIN:
            # ⚠️ 短台词（<HC_MIN）：**窗判据不可用**（HC_MIN 之下 8-gram 无从命中）
            #    ⇒ 旧版在此静默跳过；2026-10-12 起，凡「整句精确命中」或「difflib 兜底」
            #    可作证者**显式计入 E6**，其余记入「窗判据不可判」计数（⛔ 不静默）。
            st['lines'] += 1
            if has_evidence(k) == 99:
                st['short_evid'] += 1
            else:
                st['short_unjudged'] += 1
            continue
        st['lines'] += 1
        out.append({
            'rel': rel, 'line': i, 'label': cur, 'speaker': speaker, 'text': txt,
            'in_echo': any(a <= i <= b for a, b in echo), 'gated': gated,
            'mech': bool(MECH_LABEL.match(cur or '')),
            'exlab': bool(EXCL_LABEL.search(cur or '')),
            'inner': txt.lstrip().startswith('（'),
            # ⚠️ 语义：orig ＝ 与原作的最长公共子串；有据 ⇒ 哨兵 99。
            #    ⛔ 首版写成 `0 if has8(k) else …`（= 把「有据」记成 0），而筛选按
            #    `orig > MCS_MAX ⇒ 有据` 判 ⇒ **有据行全被当成候选**，首跑误报 1291 条，
            #    真值应为 35 条。由 `python -c` 单点复算（`has8('难道不是一开始就没有的吗')=True`）抓出。
            'orig': has_evidence(k),
        })
    return out, st

# ---------------------------------------------------------------- 允许清单
def load_allow():
    if not os.path.exists(ALLOW):
        return []
    d = json.load(io.open(ALLOW, encoding='utf-8'))
    return d.get('entries', [])

# ---------------------------------------------------------------- 主流程
def main():
    argv = sys.argv[1:]
    listn = 40
    if '--list' in argv:
        p = argv.index('--list')
        listn = int(argv[p + 1]) if len(argv) > p + 1 else 40
    show_nar = '--narration' in argv
    # --evidence（2026-10-12 加）：另列**判为有据（E6）**的台词行 ⇒ 供阳性对照直接核验
    #   「注入的真·原作短引文/改写句确实被判有据」。⛔ 默认不打印，不改默认输出面。
    show_ev = '--evidence' in argv

    files = []
    for dp, _dn, fn in os.walk(GAME):
        for f in sorted(fn):
            if not f.endswith('.rpy') or f.startswith('_tmp'):
                continue
            rel = os.path.relpath(os.path.join(dp, f), GAME).replace('\\', '/')
            if not rel.startswith('script/'):
                continue
            if EXCL_FILE.search(f):
                continue
            files.append((os.path.join(dp, f), rel))
    if not files:
        print('❌ 扫描面为 0（未找到 script/*.rpy）')
        return 2

    ex = {'E1': 0, 'E2': 0, 'E3': 0, 'E4': 0, 'E5': 0, 'E6': 0,
          'files': 0, 'lines': 0, 'narration': 0, 'menu_opt': 0, 'short_unjudged': 0,
          'short_evid': 0}
    pool = []
    ev = []          # 判为有据（E6）的**长台词**行（仅 --evidence 时打印）
    for path, rel in files:
        rows, st = scan_file(path, rel)
        ex['files'] += 1
        ex['lines'] += st['lines']
        ex['narration'] += st['lines_narration']
        ex['menu_opt'] += st['menu_opt']
        ex['short_unjudged'] += st['short_unjudged']
        # 短台词层的「整句精确命中／difflib 兜底」作证者 ⇒ 计入 E6（⛔ 不静默）
        ex['short_evid'] += st['short_evid']
        for r in rows:
            if r['in_echo']:
                ex['E1'] += 1
                continue
            if r['gated']:
                ex['E2'] += 1
                continue
            if r['mech']:
                ex['E3'] += 1
                continue
            if r['exlab']:
                ex['E4'] += 1
                continue
            if r['inner']:
                ex['E5'] += 1
                continue
            if r['orig'] > MCS_MAX:
                ex['E6'] += 1          # 有据 / 措辞改写 ⇒ 非候选
                ev.append(r)
                continue
            pool.append(r)

    allow = load_allow()
    akey = {}
    for e in allow:
        akey.setdefault((e['file'], e['line']), []).append(e)
    cands, stale = [], []
    for r in pool:
        hit = [e for e in akey.get((r['rel'], r['line']), []) if e.get('text') == r['text']]
        if hit:
            continue
        cands.append(r)
    # 反查陈旧允许清单条目（源码已改/已移 ⇒ ⛔ 不得静默留存）
    src_cache = {}
    for e in allow:
        p = os.path.join(GAME, e['file'])
        if not os.path.exists(p):
            stale.append((e, '文件不存在'))
            continue
        if e['file'] not in src_cache:
            src_cache[e['file']] = io.open(p, encoding='utf-8', errors='replace').read().split('\n')
        ls = src_cache[e['file']]
        if not (1 <= e['line'] <= len(ls)):
            stale.append((e, '行号越界'))
            continue
        m = LINE.match(_strip_inline_comment(ls[e['line'] - 1]))
        if not m or m.group(3) != e['text']:
            stale.append((e, '该行文案已变'))

    print('══ 主线「自造人物台词」筛查（判据 35em）══')
    print('扫描：%d 个 script/*.rpy ｜ 台词行 %d ｜ 独白/旁白行 %d ｜ menu 选项行（E8·⛔ 非台词）%d%s'
          % (ex['files'], ex['lines'], ex['narration'], ex['menu_opt'],
             '' if show_nar else '（独白不入候选，见文件头范围声明）'))
    print('豁免计数：E1 回响块 %d ｜ E2 条件门控（玩家选择/行为后果）%d ｜ E3 机制 label %d '
          '｜ E4 分支·结局·编号叙事 label %d ｜ E5 内心独白（人工核查）%d ｜ E6 有据或措辞改写 %d'
          '（含短引文层 %d）'
          % (ex['E1'], ex['E2'], ex['E3'], ex['E4'], ex['E5'],
             ex['E6'] + ex['short_evid'], ex['short_evid']))
    print('   E6 三路来源：① 整句精确命中（≥%d 字短引文）② 8-gram／MCS 窗 ③ difflib 兜底'
          '（枢轴 %d-gram·稀有≤%d·候选≤%d·相似度≥%.2f）'
          % (VERB_MIN, PIVOT_N, PIVOT_MAX, CAND_MAX, SIM_MIN))
    print('   ⚠️ 短台词（<%d 字）且窗判据不可判 ⇒ %d 行（⛔ 不静默：既非候选也非有据）'
          % (HC_MIN, ex['short_unjudged']))
    pend = [e for e in allow if e.get('status') == 'pending-fix']
    print('允许清单：%d 条（已核定 %d ｜ ⚠️ 待改 %d）｜ 其中陈旧/失配 %d 条'
          % (len(allow), len(allow) - len(pend), len(pend), len(stale)))
    for e in pend:
        print('   ⚠️ 待改（已裁定·未执行）：%s:%d' % (e['file'], e['line']))
        print('      → %s' % e.get('todo', '（未写 todo）'))
    for e, why in stale:
        print('   ⚠️ 陈旧允许清单：%s:%d（%s）' % (e['file'], e['line'], why))
    print('➡ 候选（未登记的无条件主线自造台词）：%d 条' % len(cands))
    for r in cands[:listn] if listn else cands:
        print('   %s:%d [%s] %s：%s' % (r['rel'], r['line'], r['label'], r['speaker'], r['text']))
    if listn and len(cands) > listn:
        print('   …（另有 %d 条，--list N 可加长）' % (len(cands) - listn))
    if show_ev:
        # ⚠️ 只列**长台词**层的有据行；短台词层（<HC_MIN）的有据行只计数不逐行打印
        #    ⇒ 阳性对照要用它核验短句注入时，注入句必须是 ≥HC_MIN 或改用 selfcheck 复算。
        print('有据（E6·仅 --evidence 列出）：%d 行长台词' % len(ev))
        for r in ev[:listn] if listn else ev:
            print('   %s:%d [E6] %s：%s' % (r['rel'], r['line'], r['speaker'], r['text']))
        if listn and len(ev) > listn:
            print('   …（另有 %d 条，--list N 可加长）' % (len(ev) - listn))

    # 自证
    ok = []
    ok.append(('原作正文在场', os.path.getsize(ORIG) > 100000))
    ok.append(('扫描面 >0 台词', ex['lines'] > 0))
    ok.append(('允许清单每行可解析', all('file' in e and 'line' in e and 'text' in e for e in allow)))
    ok.append(('3 字短句不判（E5 之外）', mcs_len('嗯') == 0))
    # ---- 2026-10-12 三条盲区修复的自证（⛔ 防「恒真」与「修了不生效」）----
    _v = verbatim_hit(norm('神秘的才是最美的吗？'))          # 短引文（9 字）⇒ 必为有据
    _rv, _rn = rewrite_ratio(norm('另外，无论是宅邸中的地毯，还是其他种种物件，整体的色调都被统一为红色——'
                                  '在俄罗斯被誉为最美的红色。'))
    ok.append(('整句精确命中：9 字原作引文 ⇒ 有据', _v))
    ok.append(('整句精确命中：门槛生效（5 字非整句 ⇒ 不作证）',
               not verbatim_hit(norm('神秘的才是'))))
    ok.append(('difflib 兜底：原作句改写 ⇒ 相似度 ≥ 阈值', bool(_rn) and _rv >= SIM_MIN))
    ok.append(('difflib 兜底：有界（候选句 ≤ CAND_MAX）', _rn <= CAND_MAX))
    ok.append(('difflib 兜底：无据新句 ⇒ 不误判有据',
               rewrite_ratio(norm('雨点敲在伞面上，像有人在门外数着拍子，一下，又一下。'))[0] < SIM_MIN))
    ok.append(('menu 选项口径：行尾锚定命中 `"选项":`', bool(MENU_OPT.match('"去温室看看。":'))))
    ok.append(('menu 选项口径：缩进后仍命中（scan_file 先 strip）',
               bool(MENU_OPT.match('        "去温室看看。":'.strip()))))
    ok.append(('menu 选项口径：条件选项命中 `"选项" if x:`', bool(MENU_OPT.match('"去温室看看。" if x:'))))
    ok.append(('menu 选项口径：台词行 ⛔ 不误伤', not MENU_OPT.match('    kisarazu "是啊。"')))
    ok.append(('机制 label 被 E3 识别', bool(MECH_LABEL.match('esc_meta'))))
    ok.append(('分支文件被排除', bool(EXCL_FILE.search('d4_branch_snow.rpy'))))
    ok.append(('允许清单 status 取值合法',
               all(e.get('status') in ('ok', 'pending-fix') for e in allow)))
    bad = [t for t, v in ok if not v]
    for t, v in ok:
        print('   %s 自证：%s' % ('✅' if v else '❌', t))
    if bad or stale:
        return 1
    return 1 if cands else 0


if __name__ == '__main__':
    sys.exit(main())
