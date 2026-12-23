#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_player_text_render.py —— 卡面上屏后「残句/研发记号」筛查器（2026-12-14 新增）

【为什么需要它】
`hs_player_text` / `hs_player_title` 只在**显示层**清洗卡库文案（数据层保留研发分类）。
清洗规则一改就可能漏：2026-12-14 实测就漏过 `未裁定`、`标注待定（下一批查证）`、
`（的全部证据…）`、`——的「最大受益者」`、`k = 2 甲类` 等——它们**只有上屏后才看得见**。

本器不复刻清洗逻辑，而是把 `hypothesis_system.rpy` 里的两个函数、
`solution_proofs.rpy` 里的证明清洗函数**原样取出来执行**（去缩进后 exec），
再对全部可见卡与 67 条 proof 的 title/summary/rebuttals/steps/公理/推导等字段
逐条「模拟上屏」；其中可驳回卡（与 `hs_can_reject` 同口径：有 drive/rebuttals、
非 HS_SUPPORT_ONLY、非不可证伪、proof kind 非开放类）清洗后的 rebuttals
另过 STRICT 残句模式（2026-12-17 第十五批补），避免支撑卡永不展示的反证被误扫。
并扫 21 条推理链（REASONING_CHAINS）的提示/结论/步骤/证明文本
（证明字段走 reasoning_chain_ui.rpy 的 rc_player_chain_proof_text），卡面附字段
nature/proposer 与 10 条 pattern_line（走 pattern_theatre.rpy 的 pt_player_line），
P 卡演出标题/行（按 pattern_theatre.rpy 的 PATTERN_ORDER 显式覆盖，含隐藏卡边缘）
与演出 screen 固定文案 literal（pattern_theatre.rpy 的 text/textbutton 字面量），
全仓 screens/ 与 systems/ 的 text/textbutton 固定文案（pattern_theatre.rpy 除外，单独计），
以及 44 条回访追记（AP_REVISITED_NOTES 43 条＋P-P3 特例，走 hypothesis_system.rpy
的 hs_revisited_note 真函数模拟 revisited 态），
最后按可疑模式扫残句。清洗规则改了，本器自动跟着变（单一事实源）。

【判据】
  PT-1 括号/破折号残句：`（` 紧跟 `的`、`——` 紧跟 `的`、空括号；
       摘要/标题另查：连接词或冒号后悬空括号（`与（…`/`：（…`/`＝（…`）、
       「它是的／它把的／为什么的」等删号残句、带空括号、碎编号、研发口径。
  PT-2 裸露编号：`[A-Z]{1,3}\\d{2,}`（卡号/Flag）、`L\\d{2,}`（原作行号）、`DayN`、`§N`、`MOT-`。
  PT-3 研发口径：上游 / 判据 / 实装 / 投放 / 待补 / 待核 / 待审计。
  PT-4 英文占位：apparatus / pending / TODO / TBD。
  PT-5 数学/变量记号：`k =`、`≥`、`≤`、`⇔`。
  PT-6 标点病：行首标点、连续标点。
  PT-7 结构残：括号不配对（`（` 数 ≠ `）` 数）、句末悬空（以「，」「：」「、」收尾）。

退出码：0=零候选｜1=有候选（人工复核）｜2=扫描面异常（函数取不到/卡数<350/追记<40/全仓 UI 文案面塌）。

【阳性对照】tools/ctrl_player_text_render.py —— 注入一条残句必红、还原后必绿。
"""
import builtins
import io
import os
import re
import sys
import textwrap
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SYSTEM = Path(os.environ.get("PTR_SYSTEM") or (ROOT / "YYZA" / "game" / "systems" / "hypothesis_system.rpy"))
CARDS = Path(os.environ.get("PTR_CARDS") or (ROOT / "YYZA" / "game" / "data" / "solution_cards.rpy"))
PROOFS = Path(os.environ.get("PTR_PROOFS") or (ROOT / "YYZA" / "game" / "data" / "solution_proofs.rpy"))
CHAINS = Path(os.environ.get("PTR_CHAINS") or (ROOT / "YYZA" / "game" / "data" / "reasoning_chains.rpy"))
RC_UI = Path(os.environ.get("PTR_RC_UI") or (ROOT / "YYZA" / "game" / "screens" / "reasoning_chain_ui.rpy"))
PATTERN_THEATRE = Path(os.environ.get("PTR_PATTERN_THEATRE") or (ROOT / "YYZA" / "game" / "systems" / "pattern_theatre.rpy"))
SCREENS_DIR = ROOT / "YYZA" / "game" / "screens"
SYSTEMS_DIR = ROOT / "YYZA" / "game" / "systems"

MIN_CARDS = 350
MIN_PROOFS = 60
MIN_CHAINS = 20
MIN_PATTERN_LINES = 10
MIN_PATTERN_ORDER = 10
MIN_PATTERN_STATIC = 12
MIN_SCREEN_FILES = 90
MIN_SCREEN_COPY = 1200
MIN_REVISITED_NOTES = 40
MIN_REJECTABLE_CARDS = 120
MIN_REBUTTAL_FIELDS = 150

PATTERNS = [
    (r"（\s*的", "括号残句"),
    (r"(——|—)\s*的", "破折号残句"),
    (r"（）", "空括号"),
    (r"[A-Z]{1,3}\d{2,}", "裸露编号"),
    (r"L\d{2,}", "原作行号"),
    (r"Day\s*\d", "DayN"),
    (r"§\s*\d", "节号"),
    (r"MOT-?\d|RF-?\d", "内部代号"),
    (r"上游|判据|实装|投放|待补|待核|待审计", "研发口径"),
    (r"apparatus|pending|TODO|TBD", "英文占位"),
    (r"\bk\s*=", "变量记号"),
    (r"[≥≤⇔]", "数学记号"),
    (r"^[。，、；]", "行首标点"),
    (r"[，。、；]{2,}", "重复标点"),
]
COMPILED = [(re.compile(p), name) for p, name in PATTERNS]

PROOF_PATTERNS = [
    (r"A-P-[A-Z]+\d+", "内部解答ID"),
    (r"\bF\d{1,2}\b", "内部线索号"),
    (r"\b[GT]\s*[-－]?\d{2,}\b", "内部谱系号"),
    (r"\bk\s*=", "变量记号"),
    (r"Day\s*\d+", "DayN"),
    (r"is_step|classified|NeverAdjudicated|falsification_pending|pending_attribution", "开发字段"),
    (r"TODO|TBD|pending|unfalsifiable|falsification_pending|refuted|boundary", "英文状态码"),
    (r"（\s*[：:；;，,、]|\(\s*[：:；;，,、]", "括号残句"),
]
PROOF_COMPILED = [(re.compile(p), name) for p, name in PROOF_PATTERNS]

# 2026-12-16 F03 第五轮：摘要/标题里删号后常见的断句残括号与残句。
# 只用于 title/summary；反证只在可驳回卡上屏，2026-12-17 第十五批起另按
# hs_can_reject 同口径筛出可驳回卡，对其清洗后的 rebuttals 也套 STRICT。
STRICT_PATTERNS = [
    (r"[：:＝是与同和为把将被对在从向及或]\s*（", "断句残括号"),
    (r"它把的|它是的|为什么的|把的|[（(]\s*的", "断句残句"),
    (r"（\s*）|（\s+[^）]*）", "空/带空括号"),
    (r"与-[a-zA-Z]|与关系是竞争", "碎编号"),
    (r"不得入库|P 家族|M-\d+|补可证伪|不可判断性表|不可判定性表|设计意图|文本内不可判定|不可证伪[：:]", "研发口径"),
    (r"咬合|动机侧|回指|下一批查|意象出处|无任何层采用|无层采用|不得让答|原作行号", "F03 残留工艺词"),
]
STRICT_COMPILED = [(re.compile(p), name) for p, name in STRICT_PATTERNS]
# 2026-12-16 F03 第六轮：证明/推理链文本的残句模式（避开「参与（」「相同（」这类正常词）。
PROOF_STRICT_PATTERNS = [
    (r"(?<![相共参不])[与同和及或]\s*（", "断句残括号"),
    (r"它是的|它把的|为什么的|把的|[（(]\s*的", "断句残句"),
    (r"（\s*）|（\s+[^）]*）", "空/带空括号"),
    (r"与-[a-zA-Z]|与关系是竞争", "碎编号"),
    (r"不得入库|P 家族|M-\d+|补可证伪|不可判断性表|不可判定性表|设计意图|文本内不可判定|不可证伪[：:]", "研发口径"),
]
PROOF_STRICT_COMPILED = [(re.compile(p), name) for p, name in PROOF_STRICT_PATTERNS]
# 2026-12-16 F03 第十轮：全仓 screen 固定文案有大量「标签：」型文本（如「依据：」后接独立
# text 节点），句末冒号不按「句末悬空」报；「方向（不是结论）」这类正常词不按断句残括号报。
SCREEN_STRICT_PATTERNS = [
    (r"(?:[：:＝是与同和为把将被对在从及或]|(?<!方)向)\s*（", "断句残括号"),
    (r"它把的|它是的|为什么的|把的|[（(]\s*的", "断句残句"),
    (r"（\s*）|（\s+[^）]*）", "空/带空括号"),
    (r"与-[a-zA-Z]|与关系是竞争", "碎编号"),
    (r"不得入库|P 家族|M-\d+", "研发口径"),
]
SCREEN_STRICT_COMPILED = [(re.compile(p), name) for p, name in SCREEN_STRICT_PATTERNS]
SCREEN_LITERAL_RE = re.compile(r'^\s*(?:text|textbutton)\s+"((?:[^"\\]|\\.)*)"')
PROOF_FUNCS = (
    "solution_proof_qed",
    "solution_proof_scrub_ids",
    "solution_proof_player_conclusion",
    "solution_proof_player_text",
    "solution_proof_player_step",
)


def _extract_func(src, name):
    start = src.find("    def %s(" % name)
    if start < 0:
        return None
    lines = src[start:].splitlines(keepends=True)
    chunk = [lines[0]]
    for line in lines[1:]:
        if line.strip() and (len(line) - len(line.lstrip(" "))) <= 4:
            break
        chunk.append(line)
    return textwrap.dedent("".join(chunk))


def _load_funcs():
    if not SYSTEM.exists():
        return None
    src = SYSTEM.read_text(encoding="utf-8")
    parts = {}
    func_names = (
        "_hs_player_text_uncached",
        "_hs_player_text_cached",
        "hs_player_text",
        "hs_player_title",
        "hs_proposer",
        "hs_short_nature",
    )
    for name in func_names:
        code = _extract_func(src, name)
        if not code:
            return None
        parts[name] = code
    ns = {"re": re}
    for name in func_names:
        try:
            exec(compile(parts[name], "<%s>" % name, "exec"), ns)
        except Exception as exc:  # noqa: BLE001 - 解析失败必须判红，⛔ 不给跳过留后门
            print("⛔ 函数抽取/编译失败 %s: %r" % (name, exc))
            return None
    return ns


def _status_hidden(status):
    """与 hs_visible 同口径（QA213/214）：只认 status 分类标记，备注里的 ⛔ 不算。"""
    st = str(status or "").lstrip()
    return (st.startswith("⛔") or "⛔不投放" in st or "⛔已回退" in st
            or "pending" in st or "not_implemented" in st)


def _load_support_only():
    """从 hypothesis_system.rpy 解析 HS_SUPPORT_ONLY 集合（与运行时同源）。"""
    if not SYSTEM.exists():
        return None
    src = SYSTEM.read_text(encoding="utf-8")
    m = re.search(r"HS_SUPPORT_ONLY\s*=\s*frozenset\(\((.*?)\)\)", src, re.S)
    if not m:
        return None
    return set(re.findall(r'"([^"]+)"', m.group(1)))


def _proof_kind_for_card(proofs, sid):
    """与 solution_proof(sid) 同口径：AP-X→A-X，AP-→A-P-，其余原样。"""
    if sid.startswith("AP-X"):
        pid = "A-" + sid[3:]
    elif sid.startswith("AP-"):
        pid = "A-P-" + sid[3:]
    else:
        pid = sid
    return str((proofs.get(pid) or {}).get("kind", ""))


def _load_pattern_line_func(player_text):
    """抽 pattern_theatre.rpy 的 pt_player_line（排除演出用清洗；pt 依赖 hs_player_text）。"""
    if not PATTERN_THEATRE.exists():
        return None
    code = _extract_func(PATTERN_THEATRE.read_text(encoding="utf-8"), "pt_player_line")
    if not code:
        return None
    ns = {"re": re, "hs_player_text": player_text}
    try:
        exec(compile(code, "<pt_player_line>", "exec"), ns)
    except Exception:  # noqa: BLE001
        return None
    return ns.get("pt_player_line")


def _load_pattern_meta():
    """从 pattern_theatre.rpy 解析 PATTERN_ORDER（演出卡顺序）与 screen 固定文案字面量。"""
    if not PATTERN_THEATRE.exists():
        return None, None
    src = PATTERN_THEATRE.read_text(encoding="utf-8")
    m = re.search(r"PATTERN_ORDER\s*=\s*\[(.*?)\]", src, re.S)
    if not m:
        return None, None
    order = [x.replace('\\"', '"') for x in re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))]
    static = []
    for line in src.splitlines():
        mm = re.match(r'^\s*(?:text|textbutton)\s+"((?:[^"\\]|\\.)*)"', line)
        if mm:
            static.append(mm.group(1).replace('\\"', '"'))
    return order, static


def _iter_screen_static():
    """扫 YYZA/game/{screens,systems}/*.rpy 的 text/textbutton 固定字面量（pattern_theatre 除外）。"""
    files = []
    for d in (SCREENS_DIR, SYSTEMS_DIR):
        if d.exists():
            files.extend(sorted(d.glob("*.rpy")))
    extra = os.environ.get("PTR_SCREEN_EXTRA")
    if extra:
        ep = Path(extra)
        if ep.exists():
            files.append(ep)
    pt_res = PATTERN_THEATRE.resolve() if PATTERN_THEATRE.exists() else None
    entries = []
    files_n = 0
    for f in files:
        try:
            if pt_res is not None and f.resolve() == pt_res:
                continue
        except OSError:
            pass
        try:
            txt = f.read_text(encoding="utf-8")
        except OSError:
            continue
        got = 0
        for lineno, line in enumerate(txt.splitlines(), 1):
            mm = SCREEN_LITERAL_RE.match(line)
            if not mm:
                continue
            s = mm.group(1).replace('\\"', '"')
            if not s.strip():
                continue
            entries.append((f.name, lineno, s))
            got += 1
        if got:
            files_n += 1
    return files_n, len(entries), entries


def _load_revisited_funcs():
    """解析 AP_REVISITED_NOTES 并抽取 hs_revisited_note 真函数（模拟 revisited 态）。"""
    if not SYSTEM.exists():
        return None, None
    src = SYSTEM.read_text(encoding="utf-8")
    marker_pos = src.find("AP_REVISITED_NOTES = {")
    if marker_pos < 0:
        return None, None
    brace = src.find("{", marker_pos)
    if brace < 0:
        return None, None
    depth = 0
    end = -1
    in_string = None
    escaped = False
    for i in range(brace, len(src)):
        ch = src[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_string:
                in_string = None
            continue
        if ch in ('"', "'"):
            in_string = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end < 0:
        return None, None
    safe_builtins = {
        name: getattr(builtins, name)
        for name in ("dict", "list", "tuple", "str", "int", "float", "bool")
        if hasattr(builtins, name)
    }
    try:
        notes = eval(src[brace:end], {"__builtins__": safe_builtins}, {})
    except Exception:  # noqa: BLE001 - 扫描面异常必须判红
        return None, None
    code = _extract_func(src, "hs_revisited_note")
    if not code:
        return notes, None
    ns = {"AP_REVISITED_NOTES": notes, "hs_exclusion_state": lambda sid: "revisited"}
    try:
        exec(compile(code, "<hs_revisited_note>", "exec"), ns)
    except Exception:  # noqa: BLE001
        return notes, None
    return notes, ns.get("hs_revisited_note")


def _load_proof_funcs():
    if not PROOFS.exists():
        return None, None
    src = PROOFS.read_text(encoding="utf-8")
    marker = "define SOLUTION_PROOFS ="
    marker_pos = src.find(marker)
    if marker_pos < 0:
        return None, None
    brace = src.find("{", marker_pos)
    if brace < 0:
        return None, None
    depth = 0
    end = -1
    in_string = None
    escaped = False
    for i in range(brace, len(src)):
        ch = src[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_string:
                in_string = None
            continue
        if ch in ('"', "'"):
            in_string = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end < 0:
        return None, None
    safe_builtins = {
        name: getattr(builtins, name)
        for name in ("dict", "list", "tuple", "str", "int", "float", "bool")
        if hasattr(builtins, name)
    }
    try:
        proofs = eval(src[brace:end], {"__builtins__": safe_builtins}, {})
    except Exception:  # noqa: BLE001 - 扫描面异常必须判红
        return None, None

    ns = {"re": re, "SOLUTION_PROOFS": proofs, "SOLUTION_CARDS": {}}
    for name in PROOF_FUNCS:
        code = _extract_func(src, name)
        if not code:
            return proofs, None
        try:
            exec(compile(code, "<%s>" % name, "exec"), ns)
        except Exception:  # noqa: BLE001
            return proofs, None
    return proofs, ns


def _load_chains_funcs(proof_ns):
    """解析 REASONING_CHAINS 并抽取 reasoning_chain_ui 的证明文本清洗函数。"""
    if not CHAINS.exists() or not RC_UI.exists() or proof_ns is None:
        return None, None
    src = CHAINS.read_text(encoding="utf-8")
    marker = "default REASONING_CHAINS ="
    marker_pos = src.find(marker)
    if marker_pos < 0:
        return None, None
    brace = src.find("{", marker_pos)
    if brace < 0:
        return None, None
    depth = 0
    end = -1
    in_string = None
    escaped = False
    for i in range(brace, len(src)):
        ch = src[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_string:
                in_string = None
            continue
        if ch in ('"', "'"):
            in_string = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end < 0:
        return None, None
    safe_builtins = {
        name: getattr(builtins, name)
        for name in ("dict", "list", "tuple", "str", "int", "float", "bool")
        if hasattr(builtins, name)
    }
    try:
        chains = eval(src[brace:end], {"__builtins__": safe_builtins}, {})
    except Exception:  # noqa: BLE001 - 扫描面异常必须判红
        return None, None
    ui_src = RC_UI.read_text(encoding="utf-8")
    code = _extract_func(ui_src, "rc_player_chain_proof_text")
    if not code:
        return chains, None
    ns = {"re": re, "solution_proof_player_text": proof_ns["solution_proof_player_text"]}
    try:
        exec(compile(code, "<rc_player_chain_proof_text>", "exec"), ns)
    except Exception:  # noqa: BLE001
        return chains, None
    return chains, ns


def _iter_cards(text):
    # 2026-12-16：原正则只认「X-Y」形态，漏掉 U1-P-01~03 与 P-P5（P5-b）4 张卡。
    starts = [(m.start(), m.group(1)) for m in re.finditer(r'"([^"]+)": dict\(case=', text)]
    for i, (pos, sid) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else len(text)
        yield sid, text[pos:end]


def _get(seg, key):
    m = re.search(key + r'="((?:[^"\\]|\\.)*)"', seg)
    return m.group(1).replace('\\"', '"') if m else ""


def _get_list(seg, key):
    m = re.search(key + r'=\[(.*?)\]', seg, re.S)
    if not m:
        return []
    return [x.replace('\\"', '"') for x in re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))]


def main():
    ns = _load_funcs()
    if ns is None:
        print("⛔ 扫描面异常：取不到 hs_player_text / hs_player_title（%s）" % SYSTEM)
        return 2
    player_text = ns["hs_player_text"]
    player_title = ns["hs_player_title"]

    if not CARDS.exists():
        print("⛔ 扫描面异常：卡库不存在 %s" % CARDS)
        return 2
    text = CARDS.read_text(encoding="utf-8")
    cards = list(_iter_cards(text))
    if len(cards) < MIN_CARDS:
        print("⛔ 扫描面异常：只解析到 %d 张卡（下限 %d）" % (len(cards), MIN_CARDS))
        return 2

    item_pt = _load_pattern_line_func(ns["hs_player_text"])
    if item_pt is None:
        print("⛔ 扫描面异常：取不到 pattern_theatre.rpy 的 pt_player_line（%s）" % PATTERN_THEATRE)
        return 2
    pattern_order, pattern_static = _load_pattern_meta()
    if pattern_order is None or pattern_static is None:
        print("⛔ 扫描面异常：取不到 pattern_theatre.rpy 的 PATTERN_ORDER 或固定文案（%s）" % PATTERN_THEATRE)
        return 2
    if len(pattern_order) < MIN_PATTERN_ORDER:
        print("⛔ 扫描面异常：PATTERN_ORDER 只解析到 %d 张（下限 %d）" % (len(pattern_order), MIN_PATTERN_ORDER))
        return 2
    if len(pattern_static) < MIN_PATTERN_STATIC:
        print("⛔ 扫描面异常：只解析到 %d 条演出固定文案（下限 %d）" % (len(pattern_static), MIN_PATTERN_STATIC))
        return 2
    card_map = dict(cards)
    candidates = []
    hidden = 0
    pattern_lines = 0
    for sid, seg in cards:
        # 与 hs_visible 同口径：⛔／pending／not_implemented 的卡玩家永远看不到，
        # 它们身上的研发占位不算候选（判据同源，⛔ 另立一套可见性）。
        _status = _get(seg, "status")
        if _status_hidden(_status):
            hidden += 1
            continue
        fields = [("title", player_title(_get(seg, "title"))),
                  ("summary", player_text(_get(seg, "summary"))),
                  ("nature", ns["hs_short_nature"](_get(seg, "nature"))),
                  ("proposer", ns["hs_proposer"](_get(seg, "proposer")))]
        _pat = _get(seg, "pattern_line")
        if _pat:
            pattern_lines += 1
            fields.append(("pattern_line", item_pt(_pat)))
        for i, rb in enumerate(_get_list(seg, "rebuttals"), 1):
            fields.append(("rebuttal%d" % i, player_text(rb)))
        for field, out in fields:
            if not out:
                continue
            if out.count("（") != out.count("）"):
                candidates.append((sid, field, "括号不配对", out[:110]))
                continue
            if out.rstrip()[-1:] in ("，", "：", "、", "；"):
                candidates.append((sid, field, "句末悬空", out[:110]))
                continue
            matched = False
            for rx, label in COMPILED:
                if rx.search(out):
                    candidates.append((sid, field, label, out[:110]))
                    matched = True
                    break
            if matched:
                continue
            if field in ("title", "summary", "pattern_line"):
                for rx, label in STRICT_COMPILED:
                    if rx.search(out):
                        candidates.append((sid, field, label, out[:110]))
                        break

    if pattern_lines < MIN_PATTERN_LINES:
        print("⛔ 扫描面异常：只扫到 %d 条 pattern_line（下限 %d）" % (pattern_lines, MIN_PATTERN_LINES))
        return 2

    # Pattern 剧场按 PATTERN_ORDER 直接取卡（不看 hs_visible）——显式覆盖演出标题与行，
    # 防「P 卡被标隐藏但剧场仍播 ⇒ 卡库循环跳过」的漏扫；同时以 hs_player_title 为单一来源。
    pattern_title_fields = 0
    for sid in pattern_order:
        seg = card_map.get(sid)
        if seg is None:
            candidates.append((sid, "pattern_title", "演出卡缺失", ""))
            continue
        if not _get(seg, "pattern_line").strip():
            candidates.append((sid, "pattern_line", "演出缺行", ""))
            continue
        out_title = player_title(_get(seg, "title"))
        out_line = item_pt(_get(seg, "pattern_line"))
        for field, out in (("pattern_title", out_title), ("pattern_line_theatre", out_line)):
            if not out:
                candidates.append((sid, field, "演出文本为空", ""))
                continue
            pattern_title_fields += 1
            if out.count("（") != out.count("）"):
                candidates.append((sid, field, "括号不配对", out[:110]))
                continue
            if out.rstrip()[-1:] in ("，", "：", "、", "；"):
                candidates.append((sid, field, "句末悬空", out[:110]))
                continue
            for rx, label in COMPILED + STRICT_COMPILED:
                if rx.search(out):
                    candidates.append((sid, field, label, out[:110]))
                    break

    # pattern_theatre.rpy 的 screen 固定文案（text/textbutton 字面量）直接上屏，不走清洗函数。
    pattern_static_fields = 0
    for i, out in enumerate(pattern_static):
        if not out.strip():
            continue
        pattern_static_fields += 1
        if out.count("（") != out.count("）"):
            candidates.append(("PT_STATIC", "static_%d" % i, "括号不配对", out[:110]))
            continue
        if out.rstrip()[-1:] in ("，", "：", "、", "；"):
            candidates.append(("PT_STATIC", "static_%d" % i, "句末悬空", out[:110]))
            continue
        for rx, label in COMPILED + STRICT_COMPILED:
            if rx.search(out):
                candidates.append(("PT_STATIC", "static_%d" % i, label, out[:110]))
                break

    # 全仓 screens/ 与 systems/ 的 text/textbutton 固定文案（pattern_theatre 已在上面单列）。
    # 标签型「依据：」允许以冒号收尾；其余模式同通用＋screen 专用 strict（避开「方向（」误报）。
    screen_files_n, screen_copy_n, screen_entries = _iter_screen_static()
    if screen_files_n < MIN_SCREEN_FILES or screen_copy_n < MIN_SCREEN_COPY:
        print("⛔ 扫描面异常：全仓 UI 固定文案只扫到 %d 个文件／%d 条（下限 %d／%d）"
              % (screen_files_n, screen_copy_n, MIN_SCREEN_FILES, MIN_SCREEN_COPY))
        return 2
    screen_static_fields = 0
    for fname, lineno, out in screen_entries:
        if not out.strip():
            continue
        screen_static_fields += 1
        loc = "%s:%d" % (fname, lineno)
        if out.count("（") != out.count("）"):
            candidates.append(("SCREEN_STATIC", loc, "括号不配对", out[:110]))
            continue
        if out.rstrip()[-1:] in ("，", "、", "；"):
            candidates.append(("SCREEN_STATIC", loc, "句末悬空", out[:110]))
            continue
        for rx, label in COMPILED + SCREEN_STRICT_COMPILED:
            if rx.search(out):
                candidates.append(("SCREEN_STATIC", loc, label, out[:110]))
                break

    notes, note_fn = _load_revisited_funcs()
    if notes is None or note_fn is None:
        print("⛔ 扫描面异常：取不到 AP_REVISITED_NOTES 或 hs_revisited_note（%s）" % SYSTEM)
        return 2
    if len(notes) < MIN_REVISITED_NOTES:
        print("⛔ 扫描面异常：只解析到 %d 条回访追记（下限 %d）" % (len(notes), MIN_REVISITED_NOTES))
        return 2
    revisited_fields = 0
    rev_sids = sorted(notes)
    if "P-P3" not in rev_sids:
        rev_sids.append("P-P3")
    for sid in rev_sids:
        out = note_fn(sid)
        if not out:
            candidates.append((sid, "revisited_note", "追记缺失", ""))
            continue
        revisited_fields += 1
        if out.count("（") != out.count("）"):
            candidates.append((sid, "revisited_note", "括号不配对", out[:110]))
            continue
        if out.rstrip()[-1:] in ("，", "：", "、", "；"):
            candidates.append((sid, "revisited_note", "句末悬空", out[:110]))
            continue
        for rx, label in COMPILED + STRICT_COMPILED:
            if rx.search(out):
                candidates.append((sid, "revisited_note", label, out[:110]))
                break

    proofs, proof_ns = _load_proof_funcs()
    if proofs is None or proof_ns is None:
        print("⛔ 扫描面异常：取不到 proof 数据或清洗函数（%s）" % PROOFS)
        return 2
    if len(proofs) < MIN_PROOFS:
        print("⛔ 扫描面异常：只解析到 %d 条 proof（下限 %d）" % (len(proofs), MIN_PROOFS))
        return 2

    # 2026-12-17 第十五批：可驳回卡的反证会真实展示，但 ⛔ 不能把所有卡的反证都套 STRICT
    # （HS_SUPPORT_ONLY 等支撑卡永不展示反证，会引入无关候选）。按 hs_can_reject 同口径
    # 精确筛选后，对清洗后的 rebuttals 另过 STRICT 残句模式。
    support_only = _load_support_only()
    if support_only is None:
        print("⛔ 扫描面异常：解析不到 HS_SUPPORT_ONLY（%s）" % SYSTEM)
        return 2
    rejectable_cards = 0
    rebuttal_fields = 0
    for sid, seg in cards:
        _status = _get(seg, "status")
        if _status_hidden(_status):
            continue
        raw_rbs = _get_list(seg, "rebuttals")
        if not (_get_list(seg, "drive") and raw_rbs):
            continue
        if "不可证伪" in _get(seg, "nature") or sid in support_only:
            continue
        if _proof_kind_for_card(proofs, sid) in ("open", "unfalsifiable", "pending", "boundary", "fact"):
            continue
        _raw = [r.strip() for r in raw_rbs if r.strip()]
        if _raw and all(any(mark in r for mark in ("设计内豁免", "不可证伪")) for r in _raw):
            continue
        rejectable_cards += 1
        for i, rb in enumerate(raw_rbs, 1):
            out = player_text(rb)
            if not out.strip():
                continue
            rebuttal_fields += 1
            for rx, label in STRICT_COMPILED:
                if rx.search(out):
                    candidates.append((sid, "rebuttal%d" % i, label, out[:110]))
                    break
    if rejectable_cards < MIN_REJECTABLE_CARDS or rebuttal_fields < MIN_REBUTTAL_FIELDS:
        print("⛔ 扫描面异常：可驳回卡只扫到 %d 张／反证字段 %d 个（下限 %d／%d）"
              % (rejectable_cards, rebuttal_fields, MIN_REJECTABLE_CARDS, MIN_REBUTTAL_FIELDS))
        return 2

    proof_fields = 0
    for pid in sorted(proofs):
        pf = proofs[pid]
        fields = [
            ("title", proof_ns["solution_proof_player_step"](pf.get("title", ""))),
            ("conclusion", proof_ns["solution_proof_player_conclusion"](pf)),
        ]
        for key in ("axioms", "derivation"):
            for i, value in enumerate(pf.get(key, []) or []):
                fields.append(("%s%d" % (key, i), proof_ns["solution_proof_player_text"](value)))
        for i, value in enumerate(pf.get("steps", []) or []):
            fields.append(("steps%d" % i, proof_ns["solution_proof_player_step"](value)))
        for key, value in (pf.get("symbols", {}) or {}).items():
            fields.append(("symbol_%s" % key, proof_ns["solution_proof_player_text"](value)))

        for field, out in fields:
            if not out:
                continue
            proof_fields += 1
            if out.count("（") != out.count("）"):
                candidates.append((pid, field, "括号不配对", out[:110]))
                continue
            if out.count("■") > 1:
                candidates.append((pid, field, "证毕符重复", out[:110]))
                continue
            if out.rstrip()[-1:] in ("，", "：", "、", "；"):
                candidates.append((pid, field, "句末悬空", out[:110]))
                continue
            for rx, label in COMPILED + PROOF_COMPILED + PROOF_STRICT_COMPILED:
                if rx.search(out):
                    candidates.append((pid, field, label, out[:110]))
                    break

    chains, chain_ns = _load_chains_funcs(proof_ns)
    if chains is None or chain_ns is None:
        print("⛔ 扫描面异常：取不到推理链数据或证明清洗函数（%s / %s）" % (CHAINS, RC_UI))
        return 2
    if len(chains) < MIN_CHAINS:
        print("⛔ 扫描面异常：只解析到 %d 条推理链（下限 %d）" % (len(chains), MIN_CHAINS))
        return 2
    chain_fields = 0
    for cid in sorted(chains):
        cfg = chains[cid] or {}
        _name = str(cfg.get("name", "") or "")
        plain_fields = [("name", _name)]
        _hint = cfg.get("conclusion_hint") or cfg.get("hint") or ""
        plain_fields.append(("hint", player_text(_hint)))
        plain_fields.append(("conclusion", player_text(cfg.get("conclusion", ""))))
        for i, value in enumerate(cfg.get("steps", []) or []):
            plain_fields.append(("steps%d" % i, player_text(value)))
        for field, out in plain_fields:
            if not out:
                continue
            chain_fields += 1
            if out.count("（") != out.count("）"):
                candidates.append((cid, field, "括号不配对", out[:110]))
                continue
            if out.rstrip()[-1:] in ("，", "：", "、", "；"):
                candidates.append((cid, field, "句末悬空", out[:110]))
                continue
            for rx, label in COMPILED + STRICT_COMPILED:
                if rx.search(out):
                    candidates.append((cid, field, label, out[:110]))
                    break
        pf = cfg.get("proof", {}) or {}
        if not pf:
            continue
        _syms = pf.get("symbols", {}) or {}
        proof_fields_rc = [("proof_conclusion", proof_ns["solution_proof_player_conclusion"](pf))]
        for key, value in _syms.items():
            proof_fields_rc.append(("symbol_%s" % key, chain_ns["rc_player_chain_proof_text"](value, _syms)))
        for key in ("axioms", "derivation"):
            for i, value in enumerate(pf.get(key, []) or []):
                proof_fields_rc.append(("%s%d" % (key, i), chain_ns["rc_player_chain_proof_text"](value, _syms)))
        for field, out in proof_fields_rc:
            if not out:
                continue
            chain_fields += 1
            if out.count("（") != out.count("）"):
                candidates.append((cid, field, "括号不配对", out[:110]))
                continue
            if out.count("■") > 1:
                candidates.append((cid, field, "证毕符重复", out[:110]))
                continue
            if out.rstrip()[-1:] in ("，", "：", "、", "；"):
                candidates.append((cid, field, "句末悬空", out[:110]))
                continue
            for rx, label in COMPILED + PROOF_COMPILED + PROOF_STRICT_COMPILED:
                if rx.search(out):
                    candidates.append((cid, field, label, out[:110]))
                    break

    print("=" * 78)
    print("check_player_text_render —— 卡面/证明上屏后残句与研发记号")
    print("扫描面: 卡数 %d（可见 %d／隐藏 %d）｜ 可驳回卡 %d／反证字段 %d｜ pattern_line %d 条｜ 演出标题/行 %d 字段｜ 演出固定文案 %d 条｜ 全仓 UI 固定文案 %d 条／%d 文件｜ 回访追记 %d 条｜ proof %d 条／文本字段 %d 个｜ 推理链 %d 条／文本字段 %d 个｜ 函数抽取 OK"
          % (len(cards), len(cards) - hidden, hidden, rejectable_cards, rebuttal_fields, pattern_lines, pattern_title_fields, pattern_static_fields, screen_static_fields, screen_files_n, revisited_fields, len(proofs), proof_fields, len(chains), chain_fields))
    print("=" * 78)
    if not candidates:
        print("✅ 零候选：卡面（含 nature/proposer/pattern_line）、Pattern 演出标题/固定文案、全仓 UI 固定文案、回访追记、证明与推理链上屏文本无残句、无研发记号")
        return 0

    print("🔍 候选 %d 条（人工复核；⛔ 不等于已确认缺陷）:" % len(candidates))
    for sid, field, label, snippet in candidates[:25]:
        print("   [%s] %s · %s ｜ %s" % (label, sid, field, snippet))
    if len(candidates) > 25:
        print("   … 其余 %d 条略（--all 可打印全部）" % (len(candidates) - 25))
    if "--all" in sys.argv:
        for sid, field, label, snippet in candidates[25:]:
            print("   [%s] %s · %s ｜ %s" % (label, sid, field, snippet))
    return 1


if __name__ == "__main__":
    sys.exit(main())