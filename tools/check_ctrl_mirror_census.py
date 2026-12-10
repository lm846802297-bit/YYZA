#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_ctrl_mirror_census.py —— `ctrl_*.py` 镜像清单普查（判据 35vl 的常规化 · 2026-10-27 立）

## 它治什么
判据 **35vl**：门禁若读「基线／白名单／豁免表」，它的阳性对照必须把那份输入一起镜像进沙箱，
否则沙箱里基线＝空 ⇒ 已豁免的历史项全被算成「新增」⇒ 对照假红（实证：`ctrl_kanban_index.py` rc=34）。

本器把这条规则做成常规扫描：对每个「门禁 ↔ 对照」配对，比对
  * 门禁源码里出现的基线类字面量（`.json/.md/.txt/.csv/.jsonl/.ini/.yaml/.yml`，解析成真实路径）
  * 对照 `files=[…]` / `FILES` / `MIRROR` / `INPUTS` 声明的镜像清单
差集即「缺镜像」**候选**。

## 🔴 判据 35vm：候选 ≠ 缺陷
静态差集只能产出候选，⛔ 不能直接当缺陷清单交付 —— 缺镜像是否**实际致病**只认实跑：
    python tools/check_ctrl_mirror_census.py --run
`--run` 会逐个实跑候选对照，只有「rc≠0」的才留下（实证：一轮 18 对候选、实跑后真缺陷 0）。

## 🟢 已裁定无害（`mirror_review`，2026-10-27 加）
静态候选**不是**缺陷，逐个复核过之后应在**门禁条目**上留结论：
    "mirror_review": {"verdict": "harmless", "ctrl": "ctrl_x.py", "baselines": ["tools/y.json"],
                      "date": "2026-10-27", "evidence": "实跑 rc=0 …", "why": "为什么不致病"}
本器只在 **ctrl 名 ＋ 基线集合完全相等**时认这条豁免 ⇒ 门禁以后多读一份基线，集合不等会自动
退回「待查」（⛔ 不是橡皮图章）。结论落门禁条目而非对照条目：对照件大多未登记（176 条里仅 17 条 `ctrl_*`）。

## 退出码
    0 = 无**待查**候选（可全部已裁定无害；或 `--run` 过滤后无真缺陷）
    1 = 有待查候选（`--run` 时＝有实跑红的对照）
    2 = 射程自检失败（`tools/checkers.json` 缺失／解析不出任何配对 ⇒ 不知道也判红，同判据 35pd）

## 用法
    python tools/check_ctrl_mirror_census.py            # 静态普查（快）
    python tools/check_ctrl_mirror_census.py --run      # 静态 ＋ 实跑过滤（慢，约 1-2 分钟）
    python tools/check_ctrl_mirror_census.py --verbose  # 逐对打印镜像清单
    python tools/check_ctrl_mirror_census.py --run --only ctrl_a.py,ctrl_b.py
        # 判据 35lt·补9·补（2026-11-02 · 主人 m06202①）：**只实跑指定的对照**。
        # 元门禁 `check_gate_controls.py` 的 ⑤a 交叉参考只需要「红 ∩ 候选」那几个对照的
        # rc —— 全量 `--run` 会把 8 个候选全跑一遍（实测约 25s），而其中 7 个秒绿。
        # `--only` 把 `--run` 的实跑面收窄到真正需要的那几个（5s 量级）。
        # ⛔ 只认 ctrl 文件名（如 `ctrl_kanban_index.py`）；不在待查名单里的名字会点名
        # 报出来（⛔ 不静默忽略 —— 静默忽略＝猜，判据 35u）。
"""

import argparse
import json
import os
import re
import subprocess
import sys

try:  # 中文 Windows：stdout/stderr 默认 GBK，箭头/中文标点会炸
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    os.environ.setdefault("PYTHONUTF8", "1")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOLS = HERE
REGISTRY = os.path.join(TOOLS, "checkers.json")

BASE_EXT = (".json", ".md", ".txt", ".csv", ".jsonl", ".ini", ".yaml", ".yml")
SKIP_DIRS = ("YYZA/game/audio/", "YYZA/game/images/", "YYZA/game/movie/")
MIRROR_KEYS = ("files", "FILES", "MIRROR", "MIRRORS", "mirror", "INPUTS")
MIN_PAIRS = 30            # 射程自检：少于这么多配对 ⇒ 解析多半坏了


def read(p):
    try:
        return open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def ctrl_for(gate_file):
    """与 check_gate_controls.ctrl_for 同规则（判据 35uy）：check_X.py → ctrl_X.py。"""
    stem = os.path.splitext(os.path.basename(gate_file))[0]
    if stem.startswith("check_"):
        stem = stem[len("check_"):]
    return "ctrl_%s.py" % stem


def resolve(lit):
    """把门禁里的字面量解析成仓库内真实路径（存在者优先）。"""
    for cand in (lit, os.path.join(TOOLS, lit), os.path.join(ROOT, lit)):
        if os.path.exists(cand):
            return os.path.relpath(os.path.abspath(cand), ROOT).replace("\\", "/")
    return None


def gate_baselines(src):
    out = {}
    for m in re.finditer(r'["\']([\w./\-]+\.(?:json|md|txt|csv|jsonl|ini|yaml|yml))["\']', src):
        lit = m.group(1).replace("\\", "/")
        if lit.startswith(("http://", "https://")) or any(lit.startswith(d) for d in SKIP_DIRS):
            continue
        p = resolve(lit)
        if p:
            out[p] = lit
    return out


def mirrored(src):
    out = set()
    for key in MIRROR_KEYS:
        for m in re.finditer(key + r"\s*=\s*[\(\[]([^\)\]]*)[\)\]]", src, re.S):
            for s in re.findall(r'["\']([^"\']+)["\']', m.group(1)):
                out.add(s.replace("\\", "/"))
    return out


def pairs():
    """(门禁绝对路径, 对照绝对路径) —— 只取 kind=gate/screen 且对照真实存在的。"""
    try:
        reg = json.load(open(REGISTRY, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    entries = reg.get("checkers", []) if isinstance(reg, dict) else reg
    out = []
    for e in entries:
        if not isinstance(e, dict):
            continue
        f = e.get("file") or ""
        if not f.startswith("check_"):
            continue
        gp = os.path.join(TOOLS, f)
        ctrl = os.path.join(TOOLS, ctrl_for(f))   # ⚠️ checkers.json 的 file 是裸文件名（相对 tools/）
        if os.path.exists(gp) and os.path.exists(ctrl):
            out.append((gp, ctrl))
    return out


def waivers():
    """门禁文件名 → 它的 `mirror_review` 结论（2026-10-27：把口头结论变成可判字段）。"""
    try:
        reg = json.load(open(REGISTRY, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    entries = reg.get("checkers", []) if isinstance(reg, dict) else reg
    out = {}
    for e in entries:
        if isinstance(e, dict) and isinstance(e.get("mirror_review"), dict):
            out[e.get("file") or ""] = e["mirror_review"]
    return out


def waived(row, wv):
    """豁免生效的**唯一**判据：verdict=harmless ＋ ctrl 名相符 ＋ 基线集合完全相等。"""
    w = wv.get(row["gate"])
    if not isinstance(w, dict) or w.get("verdict") != "harmless":
        return None
    if w.get("ctrl") != row["ctrl"]:
        return None
    if sorted(str(b) for b in w.get("baselines") or []) != sorted(row["missing"]):
        return None
    return w


def census(verbose=False):
    ps = pairs()
    if ps is None:
        print("⛔ 射程自检失败：读不到登记表 %s" % REGISTRY)
        return 2, []
    if len(ps) < MIN_PAIRS:
        print("⛔ 射程自检失败：配对仅 %d 个（< %d）⇒ 解析多半坏了" % (len(ps), MIN_PAIRS))
        return 2, []

    wv = waivers()
    rows, reviewed = [], []
    for gp, cp in ps:
        need = gate_baselines(read(gp))
        have = mirrored(read(cp))
        have_base = {os.path.basename(h) for h in have}
        missing = sorted(p for p in need if os.path.basename(p) not in have_base)
        if verbose and (need or have):
            print("· %-42s 引用基线 %d ｜ 镜像 %d"
                  % (os.path.basename(gp), len(need), len(have)))
        if missing:
            r = {"gate": os.path.basename(gp), "ctrl": os.path.basename(cp),
                 "mirrored": sorted(have), "missing": missing}
            w = waived(r, wv)
            if w:
                r["review"] = w
                reviewed.append(r)
            else:
                rows.append(r)

    print("配对 %d 对｜疑似缺镜像 %d 对（已裁定无害 %d 对 ｜ **待查 %d 对**）（判据 35vl）"
          % (len(ps), len(rows) + len(reviewed), len(reviewed), len(rows)))
    if reviewed:
        print("  （已裁定无害的逐条结论在 checkers.json 的 `mirror_review` 字段里）")
        for r in reviewed:
            short = (r["review"].get("why") or "")[:46]
            print("   ✅ %-40s %s" % (r["gate"], short))
    for r in rows:
        print("─ %s" % r["gate"])
        print("   对照 %s｜已镜像 %d 个%s"
              % (r["ctrl"], len(r["mirrored"]),
                 ("（" + ", ".join(r["mirrored"][:3]) + "…）") if r["mirrored"] else "（无声明）"))
        for p in r["missing"]:
            print("   ⚠ 门禁引用但对照未镜像： %s" % p)
        w = wv.get(r["gate"])
        if isinstance(w, dict) and w.get("verdict") == "harmless":
            print("   ℹ 已有 mirror_review 但与现状不符（ctrl 或基线集合变了）⇒ 仍算待查")
    return (1 if rows else 0), rows


def empirical(rows):
    """判据 35vm：候选清单必须过「实跑过滤」。只留实跑 rc≠0 的。"""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    print("\n【实跑过滤 · 判据 35vm】逐个跑候选对照…")
    bad = []
    for r in rows:
        path = os.path.join(TOOLS, r["ctrl"])
        try:
            p = subprocess.run([sys.executable, path], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=240, env=env)
            rc, out = p.returncode, (p.stdout or "") + (p.stderr or "")
        except subprocess.TimeoutExpired:
            rc, out = "TO", "超时"
        tail = [l.strip() for l in out.splitlines() if l.strip()]
        concl = (tail[-1] if tail else "")[:70]
        mark = "🔴" if rc != 0 else "✅"
        print("   %s %-38s rc=%-3s %s" % (mark, r["ctrl"], rc, concl))
        if rc != 0:
            bad.append(r)
    print("\n实跑过滤结果：候选 %d → 真缺陷 %d" % (len(rows), len(bad)))
    return bad


def main():
    ap = argparse.ArgumentParser(description="ctrl_*.py 镜像清单普查（判据 35vl／35vm）")
    ap.add_argument("--run", action="store_true", help="附实跑过滤（判据 35vm，慢）")
    ap.add_argument("--verbose", action="store_true", help="逐对打印镜像清单")
    ap.add_argument("--only", default=None,
                    help="判据 35lt·补9·补（主人 m06202①）：只保留这些对照（逗号分隔的 ctrl 文件名），"
                         "再做静态展示与实跑过滤")
    args = ap.parse_args()

    rc, rows = census(args.verbose)
    if rc == 2:
        print("RESULT: ENV（射程自检失败）")
        return 2

    # 判据 35lt·补9·补（2026-11-02 · 主人 m06202①）：把候选收窄到调用方真正需要的那些。
    # ⛔ **点名**不在待查名单里的名字（不静默忽略）：静默忽略 ＝ 猜 ⇒ 假绿（判据 35u）。
    if args.only:
        _want = {n.strip() for n in args.only.split(",") if n.strip()}
        _kept = [r for r in rows if r["ctrl"] in _want]
        _miss = sorted(_want - {r["ctrl"] for r in _kept})
        if _miss:
            print("ℹ️ --only 里有 %d 个不在待查名单里：%s" % (len(_miss), "、".join(_miss)))
        rows = _kept
        print("ℹ️ --only 收窄：待查候选 %d 个（判据 35lt·补9·补）" % len(rows))
        if not rows:
            print("✅ --only 指定的对照都不在待查名单里 ⇒ 无需实跑（判据 35lt·补9·补）")
            _note_rows = 0
            print("NOTE: 镜像普查 %d 对｜已裁定无害 %d｜待查 %d"
                  % (len(pairs() or []), len(waivers()), _note_rows))
            print("RESULT: PASS")
            return 0

    # 📝 汇总行（2026-10-27 加）：`run_checks.py --quiet` 会把末两行里以 `NOTE:` 开头的行
    #   收进「📝 备注」块 —— 让「18 对已结案」这个事实在摘要里与「本来就没候选」区分开（判据 35vp）。
    _n_pairs = len(pairs() or [])
    _n_rev = len(waivers())

    def _note():
        print("NOTE: 镜像普查 %d 对｜已裁定无害 %d｜待查 %d" % (_n_pairs, _n_rev, len(rows)))

    if rows and args.run:
        bad = empirical(rows)
        if not bad:
            print("✅ 候选全部实跑绿 ⇒ 当前无致病缺陷（判据 35vm：候选≠缺陷，不代改）")
            print("RESULT: PASS")
            return 0
        _note()
        print("RESULT: SUSPECT（%d 个对照实跑红）" % len(bad))
        return 1
    if rows:
        _note()
        print("RESULT: CANDIDATES（提示级；加 --run 做实跑过滤，判据 35vm）")
        return 1
    n_rev = len(waivers())
    if n_rev:
        print("✅ 无待查候选（%d 对已裁定无害，结论在 checkers.json 的 `mirror_review` 字段；判据 35vl／35vm）"
              % n_rev)
    _note()          # ⚠ 必须在末两行内（run_checks.py:156 只取末两行）⇒ 印在 RESULT 之前
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
