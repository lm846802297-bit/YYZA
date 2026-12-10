#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_hidden_contradictions_refs.py —— 隐性矛盾「引用死 id」门禁（判据 29ey·补7）

⭐⭐ 这条门禁治的是什么（真实失效形态，⛔ 不是理论风险）：
    `YYZA/game/systems/hidden_contradictions.rpy:103` 的门控这么写：

        for clue_id in (hc.get("requires") or hc.get("required_clues") or []):
            if not has(clue_id):
                return False

    数据表 `YYZA/game/data/hidden_contradictions.rpy` 里 6 条隐性矛盾的
    `"required_clues"` 有 5 条填的是 `C_` 前缀 id，而**这些 id 在线索注册表里一条都不存在**
    （全库 grep 每个只命中 `required_clues` 那一行本身）。
    ⇒ `has("C_…")` 恒假 ⇒ `can_catch_hidden_contradiction()` 恒返回 False
    ⇒ 该矛盾**永远不可捕捉**（玩家永远拿不到那条手帐追记／奖励）。

    这就是「静默失效」最贵的一类：**数据存在、代码不报错、lint 全绿、玩家永远看不到**。
    它既不是剧本 bug 也不是语法 bug，任何现有门禁都抓不到 —— 所以必须单独成器。
    ⛔ 关键分辨：本器**不去推断「谁应该产出这个 id」**（易误报，见 task 判据 5），
       只问一个可机器判定的事实：**引用的 id 在注册表里有定义吗？**

━━ 判据（每条都进退出码：`sys.exit(1 if problems else 0)`）━━
【判据1】扫描面与字段完整性
    · 数据表必须能解析出 `define HIDDEN_CONTRADICTIONS = { … }` 这个 dict 字面量
    · 顶层条目数 ≥ 1，且 **== 块内 `"title":` 出现次数**（花括号配平切块，
      ⛔ 不用 `.*?\\n}` 这种正则——注释里就有 `"C_骨室血迹"` 之类的假字段）
    · 每条必须有非空 `"title"`、非空的 `"required_clues"` 列表
    · 任一条不成立 ⇒ 扫描面异常（宁可报错，也不许「扫到 0 条还判绿」——判据 35t）
【判据2】`required_clues` 里每个 id 必须已注册
    注册表 = `data/clues.rpy` 的 `CLUES_H／CLUES_R／CLUES_U／CLUES_ACHIEVE`
    （及同文件其它 `define CLUES* = {…}`）＋ `data/clue_combinations.rpy` 的
    `CLUE_COMBINATIONS`／`CLUES_H_NEW` 的键集。
    ⚠️ 与运行时 `unlock_clue_if_registered()`（`systems/flags.rpy:156`）查的三个真源对齐。
    🔴 **现况基线＝红 13 条**（5 条矛盾共 13 个 `C_` 死 id）。这是**已知待修数据**，
       本器按「精确名单 ＋ 行号」报出来，供数据侧修；⛔ 器不因基线红就放水。
【判据3】`unlock_clue` 必须走安全入口
    某条的 `"unlock_clue"` 若**未注册**，则剧本里对该 id 的解锁必须走
    `unlock_clue_if_registered(...)`；出现裸 `unlock_clue("该id")` 即违规
    （裸调用 ⇒ `add_clue` 落一条「标题＝原始 id、正文为空」的手帐条目
      ⇒ 玩家面直接看见 `C_xxx` 开发 id，撞红线「无开发者术语」）。
【判据4】热点引用必须存在
    `data/investigation_sites.rpy` 里 `"contradiction_id": "X"` 的 X 必须在
    `HIDDEN_CONTRADICTIONS` 键集里（现况 1 处＝`L4_bloodstain_pattern`；键名一改，
    热点就永久失效——`obs_bloodstain` 那个 2 周目热点再也不会亮）。
【判据5】⛔ 不做「有没有产出方」的推断（易误报）；本器只管上面 4 条。

━━ 用法 ━━
    python tools/check_hidden_contradictions_refs.py           # 人读报告
    python tools/check_hidden_contradictions_refs.py --json    # stdout 单对象（供机器）
退出码：0＝全绿 ｜ 1＝有违规（含扫描面异常）。

⛔ **绝不用 emoji 参与退出码计算**：本仓踩过「`"叉号" in out` 计 rc ⇒ 器自毒」的坑
（文案一改，器就恒绿或恒红）。本器 rc 只看 `problems` 列表；报告里的标记只是给人看的，
且**刻意不使用叉号 emoji**（只用 ✅／🔴／⚠️），避免与「按记号计 rc」的旧坑再撞车。
"""
import argparse
import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "YYZA/game"
DATA_HC = GAME / "data/hidden_contradictions.rpy"
DATA_SITES = GAME / "data/investigation_sites.rpy"
REGISTRY_FILES = (
    GAME / "data/clues.rpy",
    GAME / "data/clue_combinations.rpy",
)

# 只要「define CLUES* = {…}」/「define CLUE_COMBINATIONS = {…}」这种**字面量** dict；
# `define CLUES = dict(list(...) ...)` 是组装式、不是字面量 ⇒ 正则天然不匹配（无需特判）。
REG_DICT_HEAD = re.compile(
    r"^define\s+(CLUES[A-Z_]*|CLUE_COMBINATIONS)\s*=\s*\{", re.M)

HC_HEAD = re.compile(r"^define\s+HIDDEN_CONTRADICTIONS\s*=\s*\{", re.M)

SITE_REF = re.compile(r'"contradiction_id"\s*:\s*"([^"]*)"')

RULE_ORDER = ("扫描面", "判据1", "判据2", "判据3", "判据4")


# ══════════════════════════════════════════════════════════════════════════
# 文本工具：全部结构解析都走「掩码后的文本」——注释被抹成等长空格 ⇒
#   ⛔ 注释里出现的 `"required_clues": [...]`（数据表 :73-81 就有一整段）不会被当成字段，
#   且**长度不变 ⇒ 偏移量可原地换算回原文件行号**（报告要给出行号，必须可靠）。
# ══════════════════════════════════════════════════════════════════════════
def read_text(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except (OSError, UnicodeDecodeError):
        return None


def mask_comments(text):
    """把 `#` 到行尾的注释内容替换成空格（长度不变、换行保留、字符串内不动）。"""
    out = list(text)
    i, n = 0, len(text)
    quote = None
    while i < n:
        c = text[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c in ('"', "'"):
            quote = c
            i += 1
            continue
        if c == "#":
            while i < n and text[i] != "\n":
                out[i] = " "
                i += 1
            continue
        i += 1
    return "".join(out)


def match_brace(text, open_idx):
    """花括号配平：返回与 open_idx 处 `{` 配对的 `}` 下标；失败 -1。"""
    depth = 0
    i, n = open_idx, len(text)
    quote = None
    while i < n:
        c = text[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c in ('"', "'"):
            quote = c
            i += 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def line_of(text, off):
    return text.count("\n", 0, max(0, off)) + 1


def iter_entries(masked, start, end):
    """在 dict 内层区间里切出**顶层条目**，产出 (key, key_off, open_idx, close_idx)。

    顶层条目的形态是 `"key": { … }`：深度 0 处遇到的第一个 `{` 起，到配平回到 0 止。
    ⛔ 必须配平：条目体里有 `required_clues: [...]` 与注释假字段，正则截断会串条。
    """
    i = start
    depth = 0
    quote = None
    last_str = None
    last_off = None
    entry_open = None
    entry_key = None
    entry_key_off = None
    while i < end:
        c = masked[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c in ('"', "'"):
            q = c
            j = i + 1
            buf = []
            while j < end:
                ch = masked[j]
                if ch == "\\":
                    if j + 1 < end:
                        buf.append(masked[j + 1])
                    j += 2
                    continue
                if ch == q:
                    break
                buf.append(ch)
                j += 1
            if depth == 0:
                last_str = "".join(buf)
                last_off = i
            i = j + 1
            continue
        if c == "{":
            if depth == 0:
                entry_open = i
                entry_key = last_str
                entry_key_off = last_off
            depth += 1
            i += 1
            continue
        if c == "}":
            depth -= 1
            if depth == 0 and entry_open is not None:
                yield (entry_key, entry_key_off, entry_open, i)
                entry_open = None
                entry_key = None
                entry_key_off = None
            i += 1
            continue
        i += 1


def top_level_keys(masked, start, end):
    """dict 内层区间的**顶层字符串键**（深度 0 且后随 `:`）⇒ [(key, off)]。

    深度把 `{} () []` 一起计入：`dict(title=...)`、列表、内层 dict 里的键都跳过。
    """
    keys = []
    i, depth = start, 0
    while i < end:
        c = masked[i]
        if c in ('"', "'"):
            q = c
            j = i + 1
            buf = []
            while j < end:
                ch = masked[j]
                if ch == "\\":
                    if j + 1 < end:
                        buf.append(masked[j + 1])
                    j += 2
                    continue
                if ch == q:
                    break
                buf.append(ch)
                j += 1
            val = "".join(buf)
            if depth == 0:
                k = j + 1
                while k < end and masked[k] in " \t\r\n":
                    k += 1
                if k < end and masked[k] == ":":
                    keys.append((val, i))
            i = j + 1
            continue
        if c in "{([":
            depth += 1
        elif c in "})]":
            depth -= 1
        i += 1
    return keys


# ══════════════════════════════════════════════════════════════════════════
# 解析：注册表 / 数据表 / 热点表
# ══════════════════════════════════════════════════════════════════════════
def parse_registry():
    """→ (ids: dict[id] = 来源 dict 名, per_dict: dict[名] = 键数, missing: [缺文件])"""
    ids, per_dict, missing = {}, {}, []
    for p in REGISTRY_FILES:
        text = read_text(p)
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        if text is None:
            missing.append(rel)
            continue
        masked = mask_comments(text)
        for m in REG_DICT_HEAD.finditer(masked):
            name = m.group(1)
            o = m.end() - 1                      # 指向 `{`
            c = match_brace(masked, o)
            if c < 0:
                missing.append("%s 的 %s 花括号不配平" % (rel, name))
                continue
            keys = top_level_keys(masked, o + 1, c)
            per_dict[name] = len(keys)
            for k, _off in keys:
                ids.setdefault(k, name)
    return ids, per_dict, missing


def parse_data_table():
    """→ dict(entries=[…], title_count=int, error=str|None, path_ok=bool)"""
    text = read_text(DATA_HC)
    if text is None:
        return {"path_ok": False, "entries": [], "title_count": 0,
                "error": "数据表不存在：%s" % DATA_HC.relative_to(ROOT)}
    masked = mask_comments(text)
    m = HC_HEAD.search(masked)
    if not m:
        return {"path_ok": True, "entries": [], "title_count": 0,
                "error": '未找到 `define HIDDEN_CONTRADICTIONS = {` 定义'}
    o = m.end() - 1
    c = match_brace(masked, o)
    if c < 0:
        return {"path_ok": True, "entries": [], "title_count": 0,
                "error": "HIDDEN_CONTRADICTIONS 花括号不配平"}
    entries = []
    for key, key_off, a, b in iter_entries(masked, o + 1, c):
        body = masked[a:b + 1]
        base_line = line_of(text, a)
        ent = {
            "id": key or "<无键>",
            "line": line_of(text, key_off if key_off is not None else a),
            "title": None, "title_line": None,
            "required": [], "required_line": None, "required_decl": False,
            "unlock_clue": None, "unlock_line": None,
        }
        mt = re.search(r'"title"\s*:\s*"([^"]*)"', body)
        if mt:
            ent["title"] = mt.group(1)
            ent["title_line"] = line_of(text, a + mt.start(1))
        elif re.search(r'"title"\s*:', body):
            ent["title_line"] = line_of(text, a + body.index('"title"'))
        mr = re.search(r'"required_clues"\s*:\s*\[([^\]]*)\]', body)
        if mr:
            ent["required_decl"] = True
            ent["required_line"] = line_of(text, a + mr.start())
            rbase = a + mr.start(1)
            for mm in re.finditer(r'"([^"]*)"', mr.group(1)):
                ent["required"].append(
                    (mm.group(1), line_of(text, rbase + mm.start(1))))
        elif re.search(r'"required_clues"\s*:', body):
            ent["required_decl"] = True
            ent["required_line"] = line_of(text, a + body.index('"required_clues"'))
        mu = re.search(r'"unlock_clue"\s*:\s*"([^"]*)"', body)
        if mu:
            ent["unlock_clue"] = mu.group(1)
            ent["unlock_line"] = line_of(text, a + mu.start(1))
        ent["_base_line"] = base_line
        entries.append(ent)
    inner = masked[o + 1:c]
    title_count = len(re.findall(r'"title"\s*:', inner))
    return {"path_ok": True, "entries": entries, "title_count": title_count,
            "error": None, "line": line_of(text, o)}


def parse_site_refs():
    text = read_text(DATA_SITES)
    rel = str(DATA_SITES.relative_to(ROOT)).replace("\\", "/")
    if text is None:
        return None, rel, 0
    masked = mask_comments(text)
    refs = [(mm.group(1), line_of(text, mm.start(1)))
            for mm in SITE_REF.finditer(masked)]
    return refs, rel, len(refs)


# 裸 `unlock_clue("id")`：⛔ 不能匹配 `unlock_clue_if_registered(`（`_` 紧随其后），
# 也不能匹配 `def unlock_clue(cid, …)`（无引号实参）。
def scan_bare_unlock(cids):
    hits, scanned = [], 0
    if not cids:
        return hits, scanned
    pats = {cid: re.compile(
        r'(?<![\w.])unlock_clue\(\s*["\']%s["\']\s*\)' % re.escape(cid))
        for cid in sorted(cids)}
    for p in sorted(GAME.rglob("*.rpy")):
        text = read_text(p)
        if text is None:
            continue
        scanned += 1
        masked = mask_comments(text)
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        for cid, pat in pats.items():
            for m in pat.finditer(masked):
                hits.append((cid, rel, line_of(text, m.start())))
    return hits, scanned


# ══════════════════════════════════════════════════════════════════════════
# 主流程
# ══════════════════════════════════════════════════════════════════════════
def audit():
    """跑四条判据 → (problems, ctx)。problems = [{group,label,msg}]。"""
    problems = []

    def add(group, label, msg):
        problems.append({"group": group, "label": label, "msg": msg})

    # ── 判据1：扫描面 + 字段完整性 ────────────────────────────────────────
    table = parse_data_table()
    entries = table["entries"]
    if not table["path_ok"]:
        add("扫描面", "扫描面·数据表缺失", table["error"] or "")
    elif table["error"]:
        add("扫描面", "扫描面·数据表解析失败", table["error"])

    title_count = table["title_count"]
    if table["path_ok"] and not table["error"]:
        if not entries:
            add("扫描面", "扫描面·条目为空",
                'HIDDEN_CONTRADICTIONS 解析到 0 条顶层条目 ⇒ 这不是「合规」，是「没查」（判据 35t）')
        elif len(entries) != title_count:
            add("判据1", "判据1·计数对账",
                '顶层条目 %d 条 ≠ 块内 `"title":` %d 处（花括号配平切块与字段计数不一致 ⇒ 扫描面可疑）'
                % (len(entries), title_count))

    for ent in entries:
        if not (ent["title"] or "").strip():
            add("判据1", "判据1·title 缺失或为空",
                "%s @%s:%s" % (ent["id"],
                               str(DATA_HC.relative_to(ROOT)).replace("\\", "/"),
                               ent["title_line"] or ent["line"]))
        if not ent["required"]:
            add("判据1", "判据1·required_clues 缺失或为空",
                "%s @%s:%s" % (ent["id"],
                               str(DATA_HC.relative_to(ROOT)).replace("\\", "/"),
                               ent["required_line"] or ent["line"]))

    # ── 判据2：required_clues 必须已注册 ──────────────────────────────────
    reg_ids, per_dict, reg_missing = parse_registry()
    if not reg_ids:
        add("扫描面", "扫描面·注册表为空",
            "线索注册表解析到 0 个 id ⇒ 判据2 没有参照系（⛔ 不许判绿）：%s"
            % "、".join(reg_missing or [p.name for p in REGISTRY_FILES]))
    for miss in reg_missing:
        if reg_ids:
            add("扫描面", "扫描面·注册表文件异常", miss)

    dead_ids = []      # [(矛盾 id, 线索 id, 行号)]
    unregistered_unlocks = []   # [(矛盾 id, unlock id, 行号)]
    for ent in entries:
        for cid, ln in ent["required"]:
            if cid not in reg_ids:
                dead_ids.append((ent["id"], cid, ln))
                add("判据2", "判据2·required_clues 未注册",
                    "%s ← %s @%s:%s（注册表查无此 id）"
                    % (ent["id"], cid,
                       str(DATA_HC.relative_to(ROOT)).replace("\\", "/"), ln))
        if ent["unlock_clue"] and ent["unlock_clue"] not in reg_ids:
            unregistered_unlocks.append(
                (ent["id"], ent["unlock_clue"], ent["unlock_line"]))

    # ── 判据3：未注册的 unlock_clue 必须走安全入口 ───────────────────────
    bare_hits, scanned_files = scan_bare_unlock(
        [u[1] for u in unregistered_unlocks])
    for cid, rel, ln in bare_hits:
        owner = next((u[0] for u in unregistered_unlocks if u[1] == cid), "?")
        add("判据3", "判据3·裸 unlock_clue 调用",
            "%s ← %s @%s:%s（该 id 未注册 ⇒ 应改 unlock_clue_if_registered）"
            % (owner, cid, rel, ln))

    # ── 判据4：热点引用必须存在 ──────────────────────────────────────────
    refs, sites_rel, n_refs = parse_site_refs()
    if refs is None:
        add("扫描面", "扫描面·热点表缺失", "热点表不存在：%s" % sites_rel)
        refs = []
    hc_keys = {e["id"] for e in entries}
    for x, ln in refs:
        if x not in hc_keys:
            add("判据4", "判据4·热点引用不存在",
                "%s @%s:%s（HIDDEN_CONTRADICTIONS 无此键）" % (x, sites_rel, ln))

    ctx = {
        "entries": entries,
        "title_count": title_count,
        "registry_size": len(reg_ids),
        "per_dict": per_dict,
        "reg_missing": reg_missing,
        "dead_ids": dead_ids,
        "unregistered_unlocks": unregistered_unlocks,
        "bare_hits": bare_hits,
        "scanned_files": scanned_files,
        "site_refs": refs,
        "sites_rel": sites_rel,
        "sites_total": n_refs,
        "data_rel": str(DATA_HC.relative_to(ROOT)).replace("\\", "/"),
    }
    return problems, ctx


def build_report(problems, ctx):
    by_group = {g: [p for p in problems if p["group"] == g] for g in RULE_ORDER}
    lines = []
    lines.append("=" * 78)
    lines.append("隐性矛盾引用门禁（判据 29ey·补7）—— 引用死 id ⇒ 该矛盾永远不可捕捉")
    lines.append("=" * 78)
    lines.append("【扫描面】")
    lines.append("  数据表  %s  顶层条目 %d 条 ｜ 块内 `\"title\":` %d 处 %s"
                 % (ctx["data_rel"], len(ctx["entries"]), ctx["title_count"],
                    "✅" if len(ctx["entries"]) >= 1
                    and len(ctx["entries"]) == ctx["title_count"] else "🔴"))
    reg_desc = "、".join("%s=%d" % (k, v)
                         for k, v in sorted(ctx["per_dict"].items()))
    lines.append("  注册表  已注册 id %d 个（%s）%s"
                 % (ctx["registry_size"], reg_desc or "无",
                    "✅" if ctx["registry_size"] else "🔴"))
    lines.append("  热点表  %s  引用 `\"contradiction_id\"` %d 处"
                 % (ctx["sites_rel"], ctx["sites_total"]))
    lines.append("")

    titles = {
        "判据1": "【判据1】扫描面与字段完整性（条目计数对账 ｜ title 非空 ｜ required_clues 非空）",
        "判据2": "【判据2】required_clues 必须已注册（死 id ⇒ 该矛盾永远不可捕捉）",
        "判据3": "【判据3】未注册的 unlock_clue 必须走安全入口 unlock_clue_if_registered",
        "判据4": "【判据4】热点 contradiction_id 必须存在于 HIDDEN_CONTRADICTIONS",
    }
    n_unlock = len([e for e in ctx["entries"] if e["unlock_clue"]])
    n_unreg_unlock = len(ctx["unregistered_unlocks"])
    if n_unreg_unlock:
        msg3 = ("  ✅ %d 条 unlock_clue 中有 %d 条未注册，但剧本里**零裸调用**"
                "（已全部走 unlock_clue_if_registered，扫了 %d 个 .rpy）"
                % (n_unlock, n_unreg_unlock, ctx["scanned_files"]))
    else:
        msg3 = "  ✅ %d 条 unlock_clue 均已注册 ⇒ 无裸调用风险（不必改安全入口）" % n_unlock
    ok_msgs = {
        "判据1": "  ✅ %d 条全部合格（title 非空 ｜ required_clues 非空列表 ｜ 计数对账一致）"
                 % len(ctx["entries"]),
        "判据2": "  ✅ %d 条矛盾的 required_clues 全部已注册" % len(ctx["entries"]),
        "判据3": msg3,
        "判据4": "  ✅ %d 处引用全部存在" % ctx["sites_total"],
    }
    for g in ("判据1", "判据2", "判据3", "判据4"):
        lines.append(titles[g])
        items = by_group[g]
        if items:
            lines.append("  🔴 %d 处：" % len(items))
            for p in items:
                lines.append("  FAIL [%s] %s" % (p["label"], p["msg"]))
        else:
            if g == "判据3" and not ctx["scanned_files"]:
                lines.append("  ✅ 无未注册的 unlock_clue ⇒ 判据3 无扫描对象（正确跳过打下标："
                             "仅在出现未注册 id 时才全库扫裸调用）")
            else:
                lines.append(ok_msgs[g])
        lines.append("")

    if by_group["扫描面"]:
        lines.append("【扫描面异常】")
        for p in by_group["扫描面"]:
            lines.append("  FAIL [%s] %s" % (p["label"], p["msg"]))
        lines.append("")

    if ctx["dead_ids"]:
        lines.append("提示：以上 id 无注册 ⇒ 该矛盾不可捕捉"
                     "（`can_catch_hidden_contradiction` 的 `has(clue_id)` 对它们恒假，"
                     "玩家永远触发不了这条隐性矛盾）。")
        lines.append("      ⛔ 本器不推断「谁应该产出这些 id」——只报「注册表里没有」这一事实。")
    else:
        lines.append("提示：全部 required_clues 均已注册 ⇒ 每条隐性矛盾的门控都有满足路径。")

    lines.append("─" * 78)
    counts = " ".join("%s=%d" % (g, len(by_group[g])) for g in RULE_ORDER)
    lines.append("SUMMARY: RED=%d %s" % (len(problems), counts))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="隐性矛盾引用死 id 门禁（判据 29ey·补7）")
    ap.add_argument("--json", action="store_true",
                    help="只输出单个 JSON 对象（供机器消费）")
    args = ap.parse_args(argv)

    problems, ctx = audit()
    if args.json:
        by_group = {}
        for p in problems:
            by_group[p["group"]] = by_group.get(p["group"], 0) + 1
        sys.stdout.write(json.dumps({
            "ok": not problems,
            "red": len(problems),
            "by_rule": {g: by_group.get(g, 0) for g in RULE_ORDER},
            "entries": [e["id"] for e in ctx["entries"]],
            "title_count": ctx["title_count"],
            "registry_size": ctx["registry_size"],
            "registry_dicts": ctx["per_dict"],
            "dead_ids": [{"contradiction": a, "clue": b, "line": c}
                         for a, b, c in ctx["dead_ids"]],
            "unregistered_unlock_clues": [{"contradiction": a, "clue": b, "line": c}
                                          for a, b, c in ctx["unregistered_unlocks"]],
            "bare_unlock_hits": [{"clue": a, "file": b, "line": c}
                                 for a, b, c in ctx["bare_hits"]],
            "site_refs": [{"contradiction": a, "line": b} for a, b in ctx["site_refs"]],
            "problems": problems,
        }, ensure_ascii=False, indent=2) + "\n")
    else:
        sys.stdout.write(build_report(problems, ctx) + "\n")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
