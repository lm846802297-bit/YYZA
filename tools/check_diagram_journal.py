#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_diagram_journal.py —— 图解解锁与手帐可见性（2026-12-15）

背景：`unlock_diagram(id)` 对不在 `DIAGRAM_DATA` 里的 id 直接 `return False`（静默）；
而手帐列表 `diagram_ids_for_journal()` 原先**手抄 9 个键**——2026-12-15 实测
`nohu_cinnabar_cycle` 已在剧本 `unlock_diagram`，却永远不出现在手帐（同族 bug）。

本器查三类：
  A 解锁 id：全库 `unlock_diagram("…")` 必须在 DIAGRAM_DATA 里；
  B 图片：每条 `image` / `thumbnail` 声明的文件必须存在；
  C 手帐兜底：`diagram_ids_for_journal()` 必须遍历 `store.DIAGRAM_DATA`
    （新增图解不必手抄名单；⛔ 防止退回硬编码而让新图解静默消失）。

rc=0 通过 ｜ rc=1 有候选 ｜ rc=2 解析失败（数据 <8 条 ⇒ 不可信）。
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
SRC = os.path.join(GAME, "systems", "diagram_system.rpy")


def block(name, txt):
    i = txt.index(name + " = {")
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
    if not os.path.exists(SRC):
        print("⛔ 找不到 %s" % SRC)
        return 2
    txt = io.open(SRC, encoding="utf-8").read()
    blk = block("DIAGRAM_DATA", txt)
    if blk is None:
        print("⛔ DIAGRAM_DATA 解析失败")
        return 2

    data = {}
    for line in blk.splitlines():
        m = re.match(r'\s*"([a-z0-9_]+)"\s*:\s*\{', line)
        if m:
            data[m.group(1)] = []
    # 逐条收集 image / thumbnail（按当前条目归并）
    cur = None
    for line in blk.splitlines():
        m = re.match(r'\s*"([a-z0-9_]+)"\s*:\s*\{', line)
        if m:
            cur = m.group(1)
        for key, val in re.findall(r'"(image|thumbnail)"\s*:\s*"([^"]+)"', line):
            if cur:
                data[cur].append(val)
    if len(data) < 8:
        print("⛔ DIAGRAM_DATA 只解析到 %d 条（<8）⇒ 解析口径不可信" % len(data))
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
                for did in re.findall(r'unlock_diagram\(\s*["\']([^"\']+)["\']', line):
                    calls.setdefault(did, []).append("%s:%d" % (rel, n))

    miss = {k: v for k, v in calls.items() if k not in data}
    badfiles = []
    for k, imgs in data.items():
        for rel in imgs:
            if not os.path.exists(os.path.join(GAME, rel)):
                badfiles.append((k, rel))

    m = re.search(r"def diagram_ids_for_journal\(\):(.*?)(?m:^    def )", txt, re.S)
    body = m.group(1) if m else ""
    # ⛔ 文档串/注释里也会出现 DIAGRAM_DATA，先剥掉再判，避免假通过（判据 35mi 同族）
    body = re.sub(r'""".*?"""', "", body, flags=re.S)
    body = re.sub(r"'''.*?'''", "", body, flags=re.S)
    body = "\n".join(l for l in body.splitlines() if not l.lstrip().startswith("#"))
    fallback = "store.DIAGRAM_DATA" in body or re.search(r"\bDIAGRAM_DATA\b", body)

    print("扫描：图解 %d 条 ｜ 解锁点 %d 处（%d 个 id）｜ 手帐兜底=%s"
          % (len(data), sum(len(v) for v in calls.values()), len(calls), "有" if fallback else "无"))
    if not (miss or badfiles or not fallback):
        print("✅ 图解一致（解锁 id 全在表、图片存在、手帐遍历数据表）")
        return 0
    for k, v in sorted(miss.items()):
        print("❌ [A] 未登记的 unlock_diagram：%s ← %s" % (k, ", ".join(v[:3])))
    for k, rel in badfiles:
        print("❌ [B] 图解文件不存在：%s → %s" % (k, rel))
    if not fallback:
        print("❌ [C] diagram_ids_for_journal() 未遍历 store.DIAGRAM_DATA：新增图解会静默不出现在手帐")
    print("合计 %d 处候选" % (len(miss) + len(badfiles) + (0 if fallback else 1)))
    return 1


if __name__ == "__main__":
    sys.exit(main())