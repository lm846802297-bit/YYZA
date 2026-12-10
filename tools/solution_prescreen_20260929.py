#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""solution_prescreen_20260929.py —— 121 卡「随案层陈词段」自动初筛 v2（L 区间对齐主判据）

主判据（语义级）：121 卡全是「正向解答」，反证/概要直接引用原作行号 Lxxxx。
  剧本每段标注「原作位置：L区间（…）」（68 条标注覆盖 7,417 行）→
  卡引用的 L 行是否落在已改编区间 = 该解答引用的原作段落是否已进剧本。

判定分级（自动标只给 hit_L）：
  hit_L    = 卡 L 引用非空且 ⊆ 已改编区间        → 自动标「已实装(随案陈词)」
  weak_L   = 卡 L 引用部分在区间内                → 列清单
  miss_L   = 卡 L 引用全部不在区间                → 列清单（待人工：真未改编 or 剧本标注缺失）
  *_phrase = 卡无 L 引用 → 标题/概要短短语（4–12 字）粗筛 count（仅报告，不自动标）

输出：
  docs/_work/solution_prescreen_20260929.json
  docs/_work/解答卡121初筛报告_20260929.md

⛔ 只读不改任何卡库/剧本；回写由 solution_status_backfill_20260929.py 负责。
"""


import json
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = ROOT / "YYZA/game/script"
LIBS = [
    ("U1", ROOT / "脚本/真相圣经/有翼之暗_伪解答库.md"),
    ("U2", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-2.md"),
    ("U3", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-3.md"),
    ("U4", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-4.md"),
    ("U5", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-5.md"),
    ("U6", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-6.md"),
    ("U7", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-7.md"),
    ("P",  ROOT / "脚本/真相圣经/有翼之暗_伪解答库_P系列.md"),
]
OUT_JSON = ROOT / "docs/_work/solution_prescreen_20260929.json"
OUT_MD = ROOT / "docs/_work/解答卡121初筛报告_20260929.md"

CARD = re.compile(r"^####\s+(.+?)\s*｜\s*(.+)$")
R_SPAN = re.compile(r"L(\d{3,5})\s*[-–]\s*L?(\d{3,5})")
R_LSINGLE = re.compile(r"(?<![\dL])L(\d{3,5})(?![\d-])")
CLEAN = re.compile(r"[\s\u3000「」『』\"'“”‘’（）()]")


def parse_lib(path):
    """返回 [(sid, title_full, core, summary, mount, nature)]。"""
    out = []
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        m = CARD.match(lines[i])
        if m:
            title_full = m.group(1).strip()
            nature = m.group(2).strip()
            sid = re.sub(r"^U\d-", "", title_full.split("·")[0].strip())
            sm5 = re.search(r"（(P5-b)）", title_full)
            if sm5:
                sid += "（" + sm5.group(1) + "）"
            body = []
            j = i + 1
            while j < len(lines) and not lines[j].startswith("####") and not lines[j].startswith("## "):
                body.append(lines[j])
                j += 1
            summary = ""
            sec = None
            mount = ""
            for ln in body:
                s = ln.strip()
                if s.startswith("【假设的概要】"):
                    sec = "summary"
                    summary = s[len("【假设的概要】"):].strip()
                    continue
                if s.startswith("【实装】"):
                    mm = re.search(r"挂点=([^｜]*)", s)
                    if mm:
                        mount = mm.group(1).strip()
                    continue
                if sec == "summary" and s and not s.startswith("【"):
                    summary += s
            core = title_full.split("·", 1)[1].strip() if "·" in title_full else title_full
            out.append((sid, title_full, core, summary, mount, nature, "\n".join(body)))
            i = j
            continue
        i += 1
    return out


def collect_covered_L():
    """剧本「原作位置」标注 → 已改编 L 行集合 + 区间列表。"""
    spans, singles = [], []
    for f in sorted(SCRIPT_DIR.glob("*.rpy")):
        for ln in f.read_text(encoding="utf-8").splitlines():
            if "原作位置" not in ln:
                continue
            m = R_SPAN.search(ln)
            if m:
                spans.append((int(m.group(1)), int(m.group(2)), f.name))
                continue
            m = R_LSINGLE.search(ln)
            if m:
                singles.append((int(m.group(1)), int(m.group(1)), f.name))
    covered = set()
    for lo, hi, _ in spans + singles:
        for x in range(lo, min(hi + 1, 10000)):
            covered.add(x)
    return covered, spans + singles


def main():
    covered, spans = collect_covered_L()
    print(f"剧本标注 {len(spans)} 条，覆盖 {len(covered)} 行")

    cards = []
    for alias, path in LIBS:
        for sid, title_full, core, summary, mount, nature, body_text in parse_lib(path):
            if "随案层陈词段" in mount:
                cards.append((alias, sid, title_full, core, summary, mount, nature, body_text))
    print(f"待初筛卡数: {len(cards)}")

    result = {}
    for alias, sid, title_full, core, summary, mount, nature, body_text in cards:
        # L 收集范围 = 全卡 body（提出者/概要/反证/投放都可能引原作行号）
        ls = {int(x) for x in re.findall(r"\bL(\d{3,5})\b", body_text)}
        ls = {x for x in ls if 100 <= x <= 9999}
        entry = {"alias": alias, "title": title_full, "nature": nature, "L_refs": sorted(ls)}
        if ls:
            inside = ls & covered
            if inside == ls:
                entry["verdict"] = "hit_L"
            elif inside:
                entry["verdict"] = "weak_L"
            else:
                entry["verdict"] = "miss_L"
        else:
            # 无 L 引用：标题/概要 4–12 字短语粗筛（仅报告）
            ph = []
            t = CLEAN.sub("", core)
            for s in re.split(r"[，。；！？\n]", summary):
                s = CLEAN.sub("", s)
                if 4 <= len(s) <= 12:
                    ph.append(s)
            if 4 <= len(t) <= 12:
                ph.append(t)
            n = sum(1 for p in set(ph) if p and p in "\n".join(
                f.read_text(encoding="utf-8") for f in SCRIPT_DIR.glob("*.rpy")))
            entry["phrase_n"] = n
            entry["verdict"] = "hit_phrase" if n >= 2 else ("weak_phrase" if n == 1 else "miss_phrase")
        result[f"{alias}-{sid}"] = entry

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    vc = Counter(r["verdict"] for r in result.values())
    lines = [
        "# 解答卡 121 张「随案层陈词段」自动初筛报告（2026-09-29）",
        "",
        "> 主判据（语义级）：卡反证/概要引用的原作行号 Lxxxx 是否落在剧本「原作位置：L区间」标注内",
        "> ——该解答引用的原作段落已改编进剧本 ⇒ 「已随案陈词」可判。",
        f"> 剧本标注 {len(spans)} 条、覆盖 7,417 行。",
        "> 判定：**hit_L %s ｜ weak_L %s ｜ miss_L %s ｜ phrase(无L引用) %s**（共 %d 张）。" % (
            vc["hit_L"], vc["weak_L"], vc["miss_L"],
            sum(vc[k] for k in ("hit_phrase", "weak_phrase", "miss_phrase")), sum(vc.values())),
        "> ⛔ 自动标「已实装」仅限 hit_L（L 全对齐，可辩护）；weak_L / miss_L / 无L短语类全部列清单待主人裁定。",
        "",
        "## 一、hit_L（自动标已实装）——L 引用全部落在已改编区间",
        "",
    ]
    for k in sorted(result, key=lambda s: (result[s]["alias"], s)):
        r = result[k]
        if r["verdict"] == "hit_L":
            lines.append("- `%s` %s｜L引用 %s" % (k, r["title"], "/".join(map(str, r["L_refs"]))))
    lines += ["", "## 二、weak_L（部分 L 已改编）", ""]
    for k in sorted(result, key=lambda s: (result[s]["alias"], s)):
        r = result[k]
        if r["verdict"] == "weak_L":
            lines.append("- `%s` %s｜L %s" % (k, r["title"], "/".join(map(str, r["L_refs"]))))
    lines += ["", "## 三、miss_L（L 全部未改编——待人工：真未改编 vs 剧本标注缺失）", ""]
    for k in sorted(result, key=lambda s: (result[s]["alias"], s)):
        r = result[k]
        if r["verdict"] == "miss_L":
            lines.append("- `%s` %s｜L %s｜性质 %s" % (k, r["title"], "/".join(map(str, r["L_refs"])), r["nature"]))
    lines += ["", "## 四、无 L 引用（短语粗筛，不自动标）", ""]
    for k in sorted(result, key=lambda s: (result[s]["alias"], s)):
        r = result[k]
        if r["verdict"].endswith("_phrase"):
            lines.append("- `%s` %s｜短语命中 %d 处｜%s" % (k, r["title"], r.get("phrase_n", 0), r["nature"]))
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(dict(vc), ensure_ascii=False))
    print("✅ 输出 %s / %s" % (OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())