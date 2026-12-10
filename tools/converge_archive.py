#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""converge_archive.py —— 归档区收敛器：同内容去重 ＋ 同宿主代数封顶（2026-10-27）

为什么要有它
------------
2026-10-27 一天里人工做了三批「按内容去重」（cgmap 1098 份、MEMORY_DETAIL 20 份、
wm_game_state 352 份、台账 151 份 ＝ 1621 份 / 82.77 MB），瓶颈不在删，而在
**每次都要人手算 distinct 内容**。本器把这件事固化成一条命令，规则三条：

  R1 同内容：同宿主 ＋ 同 md5 ⇒ 只留 mtime 最新 1 份（其余移入 .trash，可逆）。
  R2 代数封顶：同宿主按 distinct 内容取最新 N 代；更老的 distinct 也移入 .trash。
  R3 分级 N：活文档 N=8（版本史价值高）／普通备份 N=3／状态缓存（*.json）N=1。

安全性（判据 35li／35sm）
------------------------
  · 射程**固定**只扫 `tools/_archive_bak_*`（⛔ 不扫全仓、⛔ 不碰 `_archive_products_*`）。
  · ⛔ 永不 `os.remove`：一律 `os.replace` 进 `.trash/archive_converged_<日期>/`。
  · 默认 **dry-run**；`--apply` 才动文件，动完逐项读回大小核对（判据 35hz 自检）。
  · `--check` 只报「超 N 代的组数」，供收尾回归用（rc=0 无超限／rc=1 有超限）。

用法
----
    python tools/converge_archive.py                # dry-run 报表
    python tools/converge_archive.py --top 30       # 报表行数
    python tools/converge_archive.py --apply        # 真的移动（进 .trash）
    python tools/converge_archive.py --check        # 只判「有没有超 N 代」⇒ rc
"""
import argparse
import collections
import datetime
import hashlib
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
TRASH_ROOT = os.path.join(ROOT, ".trash")

# R3 分级代数上限（同名宿主按 distinct 内容保留的「代」数）
N_ACTIVE = 2          # 活文档：2026-10-29 由 8 降到 2（主人 m01359 第③条）
#   理由：活文档本身在 git 里（`.workbuddy/memory/MEMORY*.md`、`docs/…/开发进度.md` 均已跟踪），
#   归档里的 `.bak` 只是「写盘三段式」的历史快照，⛔ 不是唯一副本；cap=8 时 189 组里
#   `开发进度.md` 独占 9 份／20.6 MB、`MEMORY_DETAIL.md` 8 份／11.5 MB ⇒ 与审计价值不成比例。
#   实测（2026-10-29）：8→2 只多回收约 18 MB，⛔ 不是「一次清空」；要更狠须另测。
N_PLAIN = 3           # 普通备份
N_STATE = 1           # 状态缓存：只留最新
ACTIVE_HOSTS = frozenset((
    "MEMORY_DETAIL.md", "MEMORY.md", "开发进度.md", "AGENTS.md",
    "文档地图_20260918.md", "检查器登记表_20261022.md",
))
STATE_SUFFIXES = (".json",)

AREA_PREFIX = "_archive_bak_"     # 射程：只这里（⛔ 不含 _archive_products_）


def host_of(name):
    """`foo.md.bak_35ab` ⇒ `foo.md`；无 `.bak` 的原样返回。"""
    i = name.find(".bak")
    return name[:i] if i > 0 else name


def cap_of(host):
    """R3：该宿主的代数上限。"""
    if host in ACTIVE_HOSTS:
        return N_ACTIVE, "活文档"
    if host.endswith(STATE_SUFFIXES):
        return N_STATE, "状态缓存"
    return N_PLAIN, "普通备份"


def md5_of(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def scan_areas(tools_dir=None):
    if tools_dir is None:
        tools_dir = TOOLS
    """⇒ {host: [abspath, ...]}，只爬 `_archive_bak_*`。"""
    groups = collections.defaultdict(list)
    if not os.path.isdir(tools_dir):
        return groups
    for area in sorted(os.listdir(tools_dir)):
        if not area.startswith(AREA_PREFIX):
            continue
        for dirpath, _dirnames, filenames in os.walk(os.path.join(tools_dir, area)):
            for fn in filenames:
                if ".bak" not in fn:
                    continue
                groups[host_of(fn)].append(os.path.join(dirpath, fn))
    return groups


def plan_group(paths, cap):
    """⇒ (keep, move)：keep 按「同内容留最新」＋「distinct 只留最新 cap 代」。

    两轮筛：先按 md5 分组取每组最新 1 份（R1），再把这些代表按 mtime 倒序取前 cap 份（R2）。
    """
    by_hash = collections.defaultdict(list)
    for p in paths:
        by_hash[md5_of(p)].append(p)
    reps = []
    for _h, ps in by_hash.items():
        ps.sort(key=os.path.getmtime, reverse=True)
        reps.append(ps[0])
    reps.sort(key=os.path.getmtime, reverse=True)
    keep = reps[:cap]
    keep_set = set(keep)
    move = [p for p in paths if p not in keep_set]
    return keep, move


def build_plan(groups, top=None):
    """⇒ [(reclaim_bytes, host, files, distinct, cap, label, keep, move)]，按可回收降序。"""
    rows = []
    for host, paths in groups.items():
        if len(paths) < 2:
            continue
        cap, label = cap_of(host)
        distinct = len({md5_of(p) for p in paths})
        keep, move = plan_group(paths, cap)
        if not move:
            continue
        reclaim = sum(os.path.getsize(p) for p in move)
        rows.append((reclaim, host, len(paths), distinct, cap, label, keep, move))
    rows.sort(reverse=True)
    return rows[:top] if top else rows


def _unique_target(dirpath, name):
    dst = os.path.join(dirpath, name)
    i = 1
    while os.path.exists(dst):
        dst = os.path.join(dirpath, "%s_%d" % (name, i))
        i += 1
    return dst


def apply_plan(rows, trash_dir):
    """执行移动＋逐项读回核对（判据 35hz：写完必须看）。⇒ (moved, freed, bad)"""
    os.makedirs(trash_dir, exist_ok=True)
    moved = freed = 0
    bad = []
    for _reclaim, _host, _n, _d, _cap, _label, _keep, move in rows:
        for src in move:
            size = os.path.getsize(src)
            dst = _unique_target(trash_dir, os.path.basename(src))
            os.replace(src, dst)
            if not os.path.exists(dst) or os.path.getsize(dst) != size:
                bad.append((src, dst))
                continue
            moved += 1
            freed += size
    return moved, freed, bad


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真的移动进 .trash（默认 dry-run）")
    ap.add_argument("--check", action="store_true", help="只判有没有超 N 代 ⇒ rc=0/1")
    ap.add_argument("--top", type=int, default=15, help="报表显示行数")
    args = ap.parse_args(argv)

    print("=" * 78)
    print("归档区收敛器（converge_archive）｜射程 tools/%s* ｜N=%d/%d/%d"
          % (AREA_PREFIX, N_ACTIVE, N_PLAIN, N_STATE))
    print("=" * 78)

    groups = scan_areas()
    rows = build_plan(groups)
    if args.check:
        print("超 N 代的组：%d 组" % len(rows))
        for reclaim, host, n, d, cap, label, _keep, move in rows[:8]:
            print("  · %s ｜ %d 份／%d 种内容／上限 %d ｜ 可回收 %.2f MB"
                  % (host, n, d, cap, reclaim / 1048576.0))
        return 1 if rows else 0

    total_files = sum(len(r[7]) for r in rows)
    total_reclaim = sum(r[0] for r in rows)
    print("超限组 %d 组 ｜ 待移动 %d 份 ｜ 可回收 %.2f MB" % (
        len(rows), total_files, total_reclaim / 1048576.0))
    print("\n%-9s %-6s %-6s %-5s %-9s %s" % ("reclaim", "files", "distinct", "cap", "class", "host"))
    for reclaim, host, n, d, cap, label, _keep, _move in rows[:args.top]:
        print("%8.2fM %6d %7d %5d %-9s %s" % (
            reclaim / 1048576.0, n, d, cap, label, host))

    if not args.apply:
        print("\n--dry：未移动任何文件（加 --apply 执行；目标 .trash/archive_converged_<日期>）")
        return 0

    stamp = datetime.date.today().strftime("%Y%m%d")
    trash_dir = os.path.join(TRASH_ROOT, "archive_converged_%s" % stamp)
    moved, freed, bad = apply_plan(rows, trash_dir)
    print("\n✅ 已移动 %d 份 → %s（回收 %.2f MB，核对失败 %d）"
          % (moved, os.path.relpath(trash_dir, ROOT).replace("\\", "/"), freed / 1048576.0, len(bad)))
    for src, dst in bad[:5]:
        print("  ❌ 核对失败 %s → %s" % (src, dst))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
