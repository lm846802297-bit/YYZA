#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_cg_catalog.py —— CG 图鉴三表一致性（2026-12-15）

背景：2026-12-15 审计发现 `unlock_cg("cg_xxx")` 对未入册的 id 是**静默无效**——
`unlock_cg` 先判 `if cg_id in CG_CATALOG`，不在就什么也不做。实测 12 张已 `scene` 上屏的
1920×1080 剧情 CG 因此永远进不了图鉴；另有 1 处把背景当 CG 解锁。

本器查四类：
  A 解锁 id：剧本/系统里所有 `unlock_cg("…")` 必须在 CG_CATALOG 或 CG_ID_ALIASES 里；
  B 图片文件：CG_CATALOG 每条声明的文件名必须在 YYZA/game/images/cg/ 下存在；
  C 别名：CG_ID_ALIASES 的每个目标必须在 CG_CATALOG 里；
  D 章节页签：CG_CATALOG 每条的章节必须在 CG_CHAPTERS 里，否则只能从「全部」看到
    （2026-12-15 查出 `cg_e7_reveal_record` 的「结局」与 `cg_anastasia_corner_figure` 的「终局」不在白名单）。

⛔ 不判「目录条目有没有 unlock 引用」——那是**有意留灰**（如牢房系列按主人裁定锁画廊），
   以及「素材已备、挂点待接」的待办，属内容决策，不是引用错误。

rc=0 通过 ｜ rc=1 有候选（列明细）｜ rc=2 解析失败（目录 <200 条 ⇒ 不可信）。
沙箱：设 YYZA_CHECK_ROOT 指向含 YYZA/game 的副本根。
"""
import io
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.environ.get("YYZA_CHECK_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
GAL = os.path.join(GAME, "systems", "gallery.rpy")

ENTRY = re.compile(
    r'["\']([^"\']+)["\']\s*:\s*\(\s*["\']([^"\']*)["\']\s*,\s*["\']([^"\']*)["\']\s*,\s*["\']([^"\']*)["\']')


def _block(txt, name):
    i = txt.find(name + " = {")
    if i < 0:
        return None
    j = txt.index("{", i)
    depth = 0
    for k in range(j, len(txt)):
        if txt[k] == "{":
            depth += 1
        elif txt[k] == "}":
            depth -= 1
            if depth == 0:
                return txt[j:k]
    return None


def main():
    if not os.path.exists(GAL):
        print("⛔ 找不到 %s" % GAL)
        return 2
    txt = io.open(GAL, encoding="utf-8").read()
    cb = _block(txt, "CG_CATALOG")
    ab = _block(txt, "CG_ID_ALIASES") or ""
    if cb is None:
        print("⛔ CG_CATALOG 解析失败")
        return 2

    cat = {}
    for line in cb.splitlines():
        m = ENTRY.search(line)
        if m:
            cat[m.group(1)] = (m.group(2), m.group(3), m.group(4))
    aliases = {}
    for line in ab.splitlines():
        m = re.search(r'["\']([^"\']+)["\']\s*:\s*["\']([^"\']+)["\']', line)
        if m:
            aliases[m.group(1)] = m.group(2)
    if len(cat) < 200:
        print("⛔ CG_CATALOG 只解析到 %d 条（<200）⇒ 解析口径不可信" % len(cat))
        return 2

    mch = re.search(r"CG_CHAPTERS\s*=\s*\[(.*?)\]", txt, re.S)
    chapters = re.findall(r'["\']([^"\']+)["\']', mch.group(1)) if mch else []
    if not chapters:
        print("⛔ CG_CHAPTERS 解析失败")
        return 2

    calls = {}
    for dp, _, fs in os.walk(GAME):
        for f in fs:
            if not f.endswith(".rpy") or f.startswith("_"):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, GAME)
            if "test" in rel.lower():
                continue
            for n, line in enumerate(io.open(p, encoding="utf-8", errors="replace").read().splitlines(), 1):
                if line.lstrip().startswith("#"):
                    continue
                for cid in re.findall(r'unlock_cg\(\s*["\']([^"\']+)["\']', line):
                    calls.setdefault(cid, []).append("%s:%d" % (rel, n))

    misses = {k: v for k, v in calls.items()
              if k not in cat and aliases.get(k, k) not in cat}
    img = os.path.join(GAME, "images", "cg")
    badfiles = [(k, v[2]) for k, v in cat.items() if not os.path.exists(os.path.join(img, v[2]))]
    badalias = [(a, b) for a, b in aliases.items() if b not in cat]
    badchapter = [(k, v[1]) for k, v in cat.items() if v[1] not in chapters]

    print("扫描：目录 %d 条 ｜ 解锁点 %d 处（%d 个 id）｜ 别名 %d 条 ｜ 章节 %d 个"
          % (len(cat), sum(len(v) for v in calls.values()), len(calls), len(aliases), len(chapters)))
    if not (misses or badfiles or badalias or badchapter):
        print("✅ CG 图鉴一致（解锁 id 全在册、图片文件全存在、别名目标有效、章节页签可达）")
        return 0
    for k, v in sorted(misses.items()):
        print("❌ [A] 未入册的 unlock_cg：%s ← %s" % (k, ", ".join(v[:3])))
    for k, fn in badfiles:
        print("❌ [B] 目录图片不存在：%s → images/cg/%s" % (k, fn))
    for a, b in badalias:
        print("❌ [C] 别名目标不存在：%s → %s" % (a, b))
    for k, ch in badchapter:
        print("❌ [D] 章节不在页签白名单：%s → %s（只能从「全部」看到）" % (k, ch))
    print("合计 %d 处候选" % (len(misses) + len(badfiles) + len(badalias) + len(badchapter)))
    return 1


if __name__ == "__main__":
    sys.exit(main())