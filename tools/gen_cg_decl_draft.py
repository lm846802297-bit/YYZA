#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_cg_decl_draft.py —— 为「无章节标记」的 CG 生成登记注释草案（**只写草案，⛔ 不改任何生产文件**）

为什么要有这个工具
----------------------------------------------------------------------------
2026-10-30 统计：剧本中被引用的 CG 有 224 个，但 `images.rpy` 里**只有 49 条带章节标记**。
`check_cg_decl_consistency.py` 只认带标记的条目 ⇒ 覆盖率仅 22%，
剩下 175 条的「图名 ↔ 画面」仍完全靠人记。

本工具把「补标记」这件事**降级为审阅**：自动生成每条草案
（`cg 名 | 建议标记 | 首个挂点 | 该挂点之后的原文 | 现有注释`），
人只需**逐条点头或改**，不必从零查。

⛔ 本工具**只输出草案文件**，绝不写 images.rpy / images_cg.rpy。
   把自动推断的标记直接写进唯一事实源，正是 2026-10-29 那类事故的来源。

草案怎么来的（每条都给依据，不猜）
----------------------------------------------------------------------------
· **建议标记**：取该 CG 全部挂点中**最早出现**的那一处的 `chapter_title_intro` / `label`；
  若多个挂点分属不同标记 ⇒ 在「备注」列写出全部，供人判断是否「跨章复用」。
· **首挂点原文**：挂点行之后的第一条台词/旁白（这才是该图的直接说明）。
· **现有注释**：声明处行内 + 上方紧邻注释（供人判断是否已有语义描述）。

用法
----------------------------------------------------------------------------
  python tools/gen_cg_decl_draft.py                # 写到 tools/_cg_decl_draft_<日期>.md
  python tools/gen_cg_decl_draft.py --csv          # 同时出一份 csv 便于批量编辑
  python tools/gen_cg_decl_draft.py --limit 20     # 只出前 N 条（先看格式）

退出码：0 正常；2 数据源缺失。
"""
import os
import re
import sys
import glob
import datetime          # 文件名日期用 today()，⛔ 不硬编码
from collections import Counter, OrderedDict

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(HERE, "YYZA", "game")
CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def cn2int(s):
    if s.startswith("十"):
        return 10 + (CN.get(s[1], 0) if len(s) > 1 else 0)
    if "十" in s:
        a, b = s.split("十", 1)
        return CN.get(a, 0) * 10 + (CN.get(b, 0) if b else 0)
    return CN.get(s)


def parse_marker(text):
    if not text:
        return None
    m = re.search(r"第([一二三四五六七八九十]+)(章|日)", text)
    if m:
        return (m.group(2), cn2int(m.group(1)))
    if re.search(r"尾声", text):
        return ("尾声", 0)
    if re.search(r"序章|序 ·|序·", text):
        return ("序", 0)
    return None


def fmt(mk):
    if mk is None:
        return "（无）"
    k, n = mk
    return k if k in ("序", "尾声") else "%s%d" % (k, n)


def marker_at(path, lineno, cache={}):
    if path not in cache:
        try:
            cache[path] = open(path, encoding="utf-8").read().split("\n")
        except OSError:
            cache[path] = None
    lines = cache[path]
    if lines is None:
        return None
    for i in range(min(lineno, len(lines)) - 1, -1, -1):
        m = re.search(r'chapter_title_intro\(\s*["\']([^"\']+)["\']', lines[i])
        if m:
            mk = parse_marker(m.group(1))
            if mk:
                return mk
        m2 = re.search(r"label\s+nohu_ch(\d+)_", lines[i])
        if m2:
            return ("章", int(m2.group(1)))
    return None


def marker_by_filename(path):
    """⚠️ 兜底推断：仅当文件内**没有** chapter_title_intro、也没有可用的 label 时使用。

    依据＝本项目主线文件的命名约定（实测）：
        d0_/d0b_ → 第0日（序）   d1_/d1b_ → 第1日   d2_…d8_ → 第N日
        n3_/n4_  → N 案第 N 幕（独立于「日」体系，故不复用）
    ⛔ 这是**推断**，不是事实：草案表里必须标 `（推断）`，由人复核后才可写库。
    """
    base = os.path.basename(path)
    m = re.match(r'd(\d+)b?_', base)
    if m:
        return ('日', int(m.group(1)))
    m2 = re.match(r'n(\d+)_', base)
    if m2:
        return ('N案', int(m2.group(1)))
    if base.startswith('epilogue'):
        return ('尾声', 0)
    if base.startswith('manor'):
        return ('密室庄', 0)
    return None


def first_line_after(lines, idx, span=8):
    for l in lines[idx:idx + span]:
        s = l.strip()
        if s.startswith('"') and len(s) > 4:
            return s.strip('"')[:110]
    return ""


def collect_hooks():
    occ = OrderedDict()
    files = []
    for dp, _dn, fns in os.walk(os.path.join(GAME, "script")):
        for fn in fns:
            if fn.endswith(".rpy"):
                files.append(os.path.join(dp, fn))
    for fn in os.listdir(GAME):
        if fn.endswith(".rpy"):
            files.append(os.path.join(GAME, fn))
    for p in sorted(files):
        try:
            lines = open(p, encoding="utf-8").read().split("\n")
        except OSError:
            continue
        for i, l in enumerate(lines):
            m = re.match(r"""\s*(?:scene|show)\s+(?:expression\s+)?["']?(cg_[a-z0-9_]+)""", l)
            if m:
                mk = marker_at(p, i + 1)
                inferred = False
                if mk is None:
                    mk = marker_by_filename(p)
                    inferred = mk is not None
                occ.setdefault(m.group(1), []).append(
                    (mk, os.path.basename(p), i + 1,
                     first_line_after(lines, i + 1), inferred))
    return occ


def collect_declared_names():
    """所有已声明的 cg 名 → {文件名: 现有注释}"""
    out = {}
    for fn in ("images.rpy", "images_cg.rpy", "images_cg_spr.rpy"):
        p = os.path.join(GAME, fn)
        if not os.path.exists(p):
            continue
        lines = open(p, encoding="utf-8").read().split("\n")
        for i, l in enumerate(lines):
            m = re.match(r'^\s*(?:image\s+)?["\']?(cg_[a-z0-9_]+)["\']?\s*(?:=\s*"([^"]*)")?,?\s*(?:#\s*(.*))?$', l)
            if not m:
                continue
            name = m.group(1)
            inline = (m.group(3) or "").strip()
            ups = []
            j = i - 1
            # 上方注释只取 2 行、每行截 70 字：草案表要能一眼扫过，
            # 长沿革（如 cg_nohu_body 的订正史）会把整行撑爆。
            while j >= 0 and lines[j].strip().startswith("#") and len(ups) < 2:
                ups.append(lines[j].strip().lstrip("#").strip())
                j -= 1
            note = " ｜ ".join([inline] + [u[:70] for u in ups if u])[:150]
            out.setdefault(name, (fn, note))
    return out


def has_marker(note):
    return parse_marker(note) is not None


def main():
    argv = sys.argv[1:]
    want_csv = "--csv" in argv
    limit = None
    if "--limit" in argv:
        try:
            limit = int(argv[argv.index("--limit") + 1])
        except (IndexError, ValueError):
            pass

    hooks = collect_hooks()
    declared = collect_declared_names()
    print("剧本引用 cg: %d ｜ 已声明: %d" % (len(hooks), len(declared)))

    rows = []
    for name, occ in hooks.items():
        if name not in declared:
            continue
        fn, note = declared[name]
        if has_marker(note):
            continue                      # 已有标记的，检查器已覆盖，不重复列
        # 建议标记 = 最早出现的挂点
        occ_sorted = sorted(occ, key=lambda t: (t[1], t[2]))
        first = occ_sorted[0]
        marks = []
        for mk, _f, _ln, _t, _inf in occ_sorted:
            if mk:
                tag = fmt(mk) + ("（推断）" if _inf else "")
                if tag not in marks:
                    marks.append(tag)
        rows.append({
            "name": name,
            "decl_file": fn,
            "suggest": fmt(first[0]) + ("（推断）" if first[4] else ""),
            "all_marks": "／".join(marks) if marks else "（无）",
            "first_at": "%s:%d" % (first[1], first[2]),
            "first_text": first[3],
            "hooks": len(occ),
            "note": note,
        })

    rows.sort(key=lambda r: (r["decl_file"], r["name"]))
    if limit:
        rows = rows[:limit]

    today = datetime.date.today().strftime("%Y%m%d")   # ⛔ 不硬编码：跨天会写错文件名
    out_md = os.path.join(HERE, "tools", "_cg_decl_draft_%s.md" % today)
    lines = [
        "# CG 登记注释草案（自动生成 · ⛔ 仅供审阅，未写入任何生产文件）",
        "",
        "> 生成于 `tools/gen_cg_decl_draft.py`。共 **%d** 条" % len(rows),
        "> 用途：给 `images.rpy` 里**无章节标记**的 CG 补注释，使 `check_cg_decl_consistency.py` 能覆盖。",
        "",
        "## 怎么用",
        "",
        "1. 逐条看「建议标记」与「首挂点原文」是否对得上画面；",
        "2. 对得上的直接采纳；对不上的 —是**标记错**还是**挂点错**— 记在备注里；",
        "3. 「全部挂点标记」列若出现多个，判断是「跨章复用」还是「挂错了一处」。",
        "",
        "⛔ 本文件不会自动写库。补注释请人工/批量脚本另做，并跑 `check_cg_decl_consistency.py` 复核。",
        "",
        "| # | CG 名 | 声明于 | 建议标记 | 全部挂点标记 | 首挂点 | 首挂点原文 | 现有注释 |",
        "|---:|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(rows, 1):
        def esc(s):
            return (s or "").replace("|", "\\|").replace("\n", " ")
        lines.append("| %d | `%s` | %s | **%s** | %s | %s | %s | %s |" % (
            i, r["name"], r["decl_file"], r["suggest"], r["all_marks"],
            r["first_at"], esc(r["first_text"]), esc(r["note"])))

    _md_text = "\n".join(lines) + "\n"
    open(out_md, "w", encoding="utf-8", newline="\n").write(_md_text)

    # ---- 写后自检（判据 35hz/35ia：⛔ 写完不看等于没写）----
    _back = open(out_md, encoding="utf-8").read()
    _ok = True
    if _back != _md_text:
        print("❌ 写后复核失败：落盘内容与内存不一致")
        _ok = False
    if len(_back) < 200:
        print("❌ 写后复核失败：产物过短（%d 字节）" % len(_back))
        _ok = False
    if "| %d |" % len(rows) not in _back:
        print("❌ 写后复核失败：末行编号 %d 未出现在产物中" % len(rows))
        _ok = False
    if not _ok:
        return 1
    print("✅ 写后复核通过（%d 条 / %d 字节）" % (len(rows), len(_back)))
    print("草案已写入: %s（%d 条）" % (os.path.relpath(out_md, HERE), len(rows)))

    # ---- 分两批落盘（2026-10-31）：实测 / 推断 ----
    # 理由：用户已指出「先采纳实测、推断需人工过一遍」。
    # 拆成两个文件后，采纳时可以**按文件整批处理**，不会误把推断值一起写库。
    def _emit(sub_rows, suffix, title_desc):
        if not sub_rows:
            print("（%s 批次为空，跳过）" % title_desc)
            return None

        def esc2(s):
            return (s or "").replace("|", "\\|").replace("\n", " ")

        head = [
            "# CG 登记注释草案 · %s（%d 条）" % (title_desc, len(sub_rows)),
            "",
            "> 生成于 `tools/gen_cg_decl_draft.py`。⛔ **仅供审阅，未写入任何生产文件**。",
            "> 完整草案见 `_cg_decl_draft_%s.md`；本文件是其**子集**。" % today,
            "",
        ]
        if suffix == "inferred":
            head += [
                "## ⚠️ 本批全部为「推断」值，必须人工复核",
                "",
                "这些 CG 的挂点所在文件**自身没有 `chapter_title_intro`**"
                "（多为分支剧，由主文件 `call` 进入），",
                "标记是按**文件命名约定**推断的（`d1_`/`d1b_`→第1日、`n3_`→N案第3幕、`manor_`→密室庄）。",
                "",
                "⇒ ⛔ **不得直接批量写库**。请逐条对照画面与原文确认后再采纳；",
                "   若与判断不符，请记为「挂点错」而非「标记错」，单独处理。",
                "",
            ]
        else:
            head += [
                "## 本批为「实测」值",
                "",
                "标记来自挂点所在位置**之前最近的** `label nohu_chNN_*` 或 "
                "`chapter_title_intro`，可直接采信。",
                "⚠️ 采纳前仍建议扫一眼「首挂点原文」与「现有注释」是否与画面相符"
                "——标记对不代表画面描述也对（2026-10-29 的事故就是注释写了错场景）。",
                "",
            ]
        head += [
            "| # | CG 名 | 声明于 | 建议标记 | 全部挂点标记 | 首挂点 | 首挂点原文 | 现有注释 |",
            "|---:|---|---|---|---|---|---|---|",
        ]
        for i, r in enumerate(sub_rows, 1):
            head.append("| %d | `%s` | %s | **%s** | %s | %s | %s | %s |" % (
                i, r["name"], r["decl_file"], r["suggest"], r["all_marks"],
                r["first_at"], esc2(r["first_text"]), esc2(r["note"])))

        text = "\n".join(head) + "\n"
        path = os.path.join(HERE, "tools", "_cg_decl_draft_%s_%s.md" % (today, suffix))
        open(path, "w", encoding="utf-8", newline="\n").write(text)

        # 写后复核（同主文件的判据）
        back = open(path, encoding="utf-8").read()
        if back != text or len(back) < 150 or ("| %d |" % len(sub_rows)) not in back:
            print("❌ 子集写后复核失败：%s" % os.path.relpath(path, HERE))
            return path
        print("✅ %s 子集：%s（%d 条 / %d 字节）" % (
            title_desc, os.path.relpath(path, HERE), len(sub_rows), len(back)))
        return path

    real_rows = [r for r in rows if "（推断）" not in r["suggest"]]
    infer_rows = [r for r in rows if "（推断）" in r["suggest"]]
    _emit(real_rows, "measured", "实测批")
    _emit(infer_rows, "inferred", "推断批")
    print("分批：实测 %d 条 ／ 推断 %d 条" % (len(real_rows), len(infer_rows)))

    if want_csv:
        import csv
        out_csv = os.path.join(HERE, "tools", "_cg_decl_draft_%s.csv" % today)
        with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["name"])
            w.writeheader()
            for r in rows:
                w.writerow(r)
        print("CSV 已写入: %s" % os.path.relpath(out_csv, HERE))

    # 体系分布读数
    c = Counter(r["suggest"] for r in rows)
    print("建议标记分布（前 10）: %s" % "／".join("%s×%d" % kv for kv in c.most_common(10)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
