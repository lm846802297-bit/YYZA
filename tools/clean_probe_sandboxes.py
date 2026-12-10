# -*- coding: utf-8 -*-
"""tools/clean_probe_sandboxes.py —— 清理真机探针克隆沙箱（2026-10-29 新建 · 2026-10-30 改）。

## 为什么需要它

真机探针（`tests/_*_probe.py`）用 `shutil.copytree` 把整个主项目克隆到 `tests/_<名>/`
才能在沙箱里跑 Ren'Py。**每跑一次留一个副本**，本项目实测已积到：
- `tests/_lakeboat_v2_probe*` 15 个（2026-10-29 调试时产生的，全是时间戳命名）
  ＝ **22.92 GB**（2026-10-30 实测，主人 m00039 命清理）

且 Ren'Py 运行会在副本的 `YYZA/game/cache/` 写 `shaders.txt`（`\\r\\r` 双重转换），
虽然已由 `check_eol_corruption` 的排除规则跳过，但**磁盘占用真实存在**。

## ⭐ 2026-10-30 改动：固定名沙箱**默认受保护**（判据：⛔ 别把调试产物当垃圾删）

取证结论（2026-10-30 逐个读 `tests/*.py`）：
- 现行探针约定＝**「固定一个沙箱名 + 每次开跑前 `shutil.rmtree` 复用」**
  （`_iwin_probe.py:791`、`_screen_sweep_probe.py:345`、`_lakeboat_v2_probe.py:154-167` 等 13 处）。
- ⇒ 沙箱名分两类：
  - **时间戳副本**（`_x_probe_014038`）＝ 旧版「每轮造一个目录」留下的垃圾 ⇒ 该删；
  - **固定名沙箱**（`_x_probe_fixed` / `_x_probe`）＝ 探针**当前正在用**的那一份
    ⇒ 里常有**人工要看的产物**（例：`tests/_storage_shot_fixed/shot.png`）
    ⇒ ⛔ **默认不删**，要删得显式 `--include-fixed`。

改动前本脚本把固定名沙箱**永远**放进清理计划（`flat` 分支）⇒
`--apply --keep 1` 会连人工产物一起吃掉。⇒ 现改为：**默认只清时间戳副本**。

## 安全边界（⛔ 三条硬约束）

1. **只删目录，⛔ 不删 `.py`**：本脚本的目标是 `<dir>` 形态的克隆副本，
   探针脚本本身（`_xxx_probe.py`）**永不触碰**。
2. **只匹配 `tests/_*probe*` / `tests/_*sweep*` 且必须是目录**，
   ⛔ 不写宽 glob，⛔ 不进 `YYZA/`、`docs/`、`tools/`。
3. **默认干跑**：不加 `--apply` 只打印清单与体积，⛔ 不删任何东西。

## 用法

    python tools/clean_probe_sandboxes.py                  # 干跑：列出将被清理的时间戳副本
    python tools/clean_probe_sandboxes.py --keep 1          # 每族保留最新 1 个时间戳副本
    python tools/clean_probe_sandboxes.py --include-fixed    # 干跑，且把固定名沙箱也算进清理计划
    python tools/clean_probe_sandboxes.py --apply           # 真正删除（只删时间戳副本）
    python tools/clean_probe_sandboxes.py --apply --keep 1
    python tools/clean_probe_sandboxes.py --no-sizes         # 跳过体积统计（快，⛔ 干跑时体量信息缺失）

⚠️ 本机运行时保护可能拒绝删除「刚被对话引用过」的目录（`CHAT_REFERENCE_PROTECTED`），
此时脚本会**如实报告哪些没删掉**，⛔ 不静默吞掉、⛔ 不重试绕过。

配套门禁：`tools/check_probe_sandboxes.py`（同族至多 1 份；⛔ 判定只看份数不看体积）。
"""
from __future__ import annotations

import argparse
import os
import re
import sys

# 🔴 35nn：UTF-8 护栏早于任何非 GBK 输出
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
TESTS = os.path.join(PROJ, "tests")
sys.path.insert(0, HERE)

# 🔴 判据 35tw：桌面端 audit hook 会打断**裸** `shutil.rmtree`
#    （`ignore_errors=True` 也兜不住）⇒ 删除一律走 safe_rmtree。
from safe_rmtree import rmtree_safe  # noqa: E402

# 只匹配 tests/ 下形如 _xxx_probe[_<时间戳>] / _xxx_sweep 的**目录**
PAT = re.compile(r"^_[A-Za-z0-9_]*?(probe|sweep)[A-Za-z0-9_]*$")

# 族 key：去掉末尾时间戳（_014038）／固定名后缀（_fixed）／改名残留尾
#       （`_stale_HHMMSS`，判据 35zn §三 盲区）⇒ 同族
# ⚠️ 必须与 `check_probe_sandboxes.py` 的族口径**逐字一致**，否则两个器会各说各话。
#    ⛔ 为什么是字面量白名单（`_stale_`）而不是通用 `_[^_]+_\d{6}`：
#      `\w` 含下划线 ⇒ 通用形态会把整串吃光（族 key 变空串）⇒ 全并成一族 ⇒ 假红。
#      完整推导（⛔ 含实测数据）见 `check_probe_sandboxes.py` 的 `_TS` 上方注释（单一事实源）。
FAM_STRIP = re.compile(r"(?:_fixed|_\d{6}|_stale_\d{6})$")
# 时间戳副本（垃圾）vs 固定名沙箱（探针当前在用）
# ⚠️ `TS_SUFFIX` 只认**纯** 6 位尾 ⇒ `_x_probe_stale_120000` 算「时间戳副本」⇒ 可清理。
#    ⛔ 这是**有意**的：`_stale_` 目录＝探针自己改名留下的**上轮残留**（探针当前在用的
#       那份叫 `_x_probe`，不带 `_stale_`）⇒ 它正是本门禁要抓的堆积物。
#    ⛔ 固定名沙箱（`_x_probe` / `_x_probe_fixed`）**仍然默认受保护**（含人工产物）。
TS_SUFFIX = re.compile(r"_\d{6}$")


def du(d):
    total = 0
    for dp, _dn, fns in os.walk(d):
        for fn in fns:
            try:
                total += os.path.getsize(os.path.join(dp, fn))
            except OSError:
                pass
    return total


def group_key(name):
    """`_lakeboat_v2_probe_014038` / `_lakeboat_v2_probe_fixed` → `_lakeboat_v2_probe`。

    ⭐ `_p0_recheck_stale_120000` → `_p0_recheck`（与门禁同族，判据 35zn §三）。
    """
    return FAM_STRIP.sub("", name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真正删除（默认干跑）")
    ap.add_argument("--keep", type=int, default=0,
                    help="每个探针族保留最新 N 个（默认 0＝清掉该族的全部时间戳副本）")
    ap.add_argument("--include-fixed", action="store_true",
                    help="⭐ 连**固定名沙箱**（_x_probe_fixed / _x_probe）也清掉；"
                         "⛔ 默认不清——里面有探针当前正在用的副本与人工产物")
    ap.add_argument("--no-sizes", action="store_true",
                    help="跳过体积统计（⛔ 慢：一次 du 走完整个沙箱树）")
    args = ap.parse_args()

    if not os.path.isdir(TESTS):
        print("ENV：找不到 tests/ 目录")
        return 3

    cands = []
    for name in sorted(os.listdir(TESTS)):
        p = os.path.join(TESTS, name)
        if not os.path.isdir(p):
            continue                      # ⛔ 只处理目录，探针 .py 永不触碰
        if not PAT.match(name):
            continue
        stamped = bool(TS_SUFFIX.search(name))
        cands.append({"name": name, "path": p, "grp": group_key(name),
                      "stamped": stamped, "size": 0 if args.no_sizes else du(p)})

    if not cands:
        print("✅ tests/ 下没有需要清理的探针沙箱")
        return 0

    # 分组；同组内按 mtime 排序，保留最新 N 个
    groups = {}
    for c in cands:
        groups.setdefault(c["grp"], []).append(c)

    plan, kept = [], []
    for grp, items in sorted(groups.items()):
        # 默认只处理时间戳副本；固定名沙箱要显式 --include-fixed 才进计划
        pool = [c for c in items if c["stamped"] or args.include_fixed]
        pool.sort(key=lambda c: os.path.getmtime(c["path"]), reverse=True)
        plan.extend(pool[args.keep:])
        for c in items:
            if c not in plan:
                kept.append(c)

    ts_total = sum(c["size"] for c in plan)
    print("=" * 74)
    print("探针沙箱清理（%s）｜ 候选目录 %d 个 ｜ 计划清理 %d 个 ｜ 预计释放 %.1f MB"
          % ("APPLY" if args.apply else "干跑", len(cands), len(plan), ts_total / 1024 / 1024))
    if not args.include_fixed:
        print("ⓘ 固定名沙箱**默认受保护**（探针当前在用，含人工产物）"
              "；要一并清理加 --include-fixed")
    print("=" * 74)
    for c in sorted(plan, key=lambda x: -x["size"]):
        print("  · %-42s %7.2f MB  %s"
              % (c["name"], c["size"] / 1024 / 1024,
                 "（时间戳副本）" if c["stamped"] else "（固定名沙箱·--include-fixed）"))

    if kept:
        print("\n保留 %d 个：" % len(kept))
        for c in sorted(kept, key=lambda x: x["name"]):
            print("  ✓ %s%s"
                  % (c["name"],
                     "" if c["stamped"] else "（固定名沙箱·默认保护）"))

    if not plan:
        print("\n（无待清理项；⛔ 未删任何东西）")
        return 0

    if not args.apply:
        print("\n（干跑结束。确认后加 --apply 执行；⛔ 不会删除任何 .py 探针脚本）")
        return 0

    ok = fail = 0
    failed = []
    for c in plan:
        if rmtree_safe(c["path"]):
            ok += 1
        else:
            fail += 1
            failed.append((c["name"], "重试 4 次后仍存在（运行时保护）"))

    print("\n删除结果：成功 %d ｜ 失败 %d" % (ok, fail))
    if failed:
        print("⚠️ 以下目录未能删除（本机运行时保护，需手动处理）：")
        for n, e in failed:
            print("   · %-42s %s" % (n, e))
        print("   ⇒ 属环境限制，⛔ 不是脚本缺陷；可稍后手动删")
        return 2
    print("✅ 全部清理完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())
