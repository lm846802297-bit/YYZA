# -*- coding: utf-8 -*-
"""tools/check_probe_sandboxes.py —— 真机探针沙箱「同族堆积」门禁（2026-10-30）。

## 治什么（实证，⛔ 不是理论风险）

真机探针（`tests/_*_probe.py`）用 `shutil.copytree` 把整个项目克隆到 `tests/_<名>/`
才能在沙箱里跑 Ren'Py。**每跑一次留一个副本 ≈ 1.53 GB**。

- 2026-10-29 调试 `lakeboat_v2` 时旧实现「每轮一个时间戳沙箱」⇒ 留下
  `_lakeboat_v2_probe_014038…_015521` 共 14 个 ＋ `_lakeboat_v2_probe_fixed`
  ＋ `_lakeboat_v2_probe` ⇒ **22.92 GB**（2026-10-30 实测，主人 m00039 命清理）。
- 教训：**靠人记得 ≈ 没做**（同判据 35vh·补 归档收口）。

## 判据（唯一一条硬规则，不带体积阈值）

**同一个探针族，`tests/` 下至多 1 个沙箱目录。**

- 族 key ＝ 目录名去掉**尾部变体后缀**（完整口径表见 `_TS` 上方注释）：
  `_lakeboat_v2_probe_014038` / `_lakeboat_v2_probe_fixed` / `_lakeboat_v2_probe`
  三者**同族** ⇒ 出现 ≥2 个即判红。
  ⭐ 2026-10-31 扩表（判据 35zn §三「已知盲区」）：加 `_stale_HHMMSS` ——
  `tests/_p0_recheck_probe.py:78` 用 `os.replace(RT, RT + "_stale_" + HHMMSS)`
  把上轮沙箱改名为 `_p0_recheck_stale_120000` ⇒ 旧口径既非 `_fixed` 也非纯 6 位尾
  ⇒ 落进 `_p0_recheck_stale` 族 ⇒ 与 `_p0_recheck` **不同族** ⇒ 门禁看不见这类堆积。
  ⇒ 现 `_p0_recheck_stale_120000` 归回 `_p0_recheck` 族（尾部**一次性剥到底**）。
- ⛔ **不用「总字节阈值」当判据**：15 个不同探针各留 1 份共 ~23 GB 属**合法常态**
  （每个探针都能保留自己的副本供调试），设大盘阈值只会造出两种假红／假绿。
  堆积的特征是**同族多份**，不是总量大。
- 份数是判据；体积**只作 INFO**（见下）。

## ⭐ 体积统计默认**不做**（2026-10-30 实测改的）

一次 `du` 要走完整个沙箱树：单个沙箱 ≈ 50k 文件 ≈ 1.3s；「15 个探针各留 1 份」
的合法常态 ⇒ 默认统计一次要 **≈20s** ⇒ 把它塞进**每日回归档**＝白烧时间。

⇒ 本门禁的判定只依赖**目录计数**（`os.scandir` 一层，毫秒级）；
   体积统计改为 **显式 `--sizes` 才做**（人工排查时用）。
   ⛔ 清理体积请用 `python tools/clean_probe_sandboxes.py`（干跑即打印体积）。

## 退出码语义（判据 35pe/35pd）

    rc=0 ＝ 无同族堆积（**含 0 个沙箱**——探针很久没跑是合法常态）
    rc=1 ＝ 有族超限（逐条点名：族 / 多余哪些）
    rc=2 ＝ 扫描面不可信（`tests/` 不存在或列不出来；判据 35ny）

⚠️ **0 违规 ≠ 扫了 0 个东西**：本器即使 rc=0 也打印「枚举到的 `tests/` 目录数」，
   防 PAT 写错把自己变成恒绿（判据 35ny 的落地形态）。

## 用法

    python tools/check_probe_sandboxes.py                # 默认扫仓库 tests/（计数级·秒级）
    python tools/check_probe_sandboxes.py --sizes        # 额外统计每族体积（人工排查用）
    python tools/check_probe_sandboxes.py --root D:\\tmp\\fixture
    python tools/check_probe_sandboxes.py --per-family 1 # 改容忍份数（默认 1）

配套阳性对照：`tools/ctrl_probe_sandboxes.py`（11 例，实测 11/11）。
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time

# 🔴 35nn：stdout/stderr UTF-8 护栏**必须早于任何非 GBK 输出**
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
DEFAULT_ROOT = os.path.join(PROJ, "tests")

# ── 族 key 的尾部变体口径表（⛔ 三个文件必须**逐字一致**，判据 35zn 第 ④ 条）──
#   变体 ①  `_\d{6}`       纯 6 位时间戳尾（`_lakeboat_v2_probe_014038`）
#   变体 ②  `_fixed`       固定名沙箱尾（`_lakeboat_v2_probe_fixed`）
#   变体 ③  `_stale_\d{6}` 改名残留尾（`_p0_recheck_stale_120000`，判据 35zn §三 盲区）
#
# ⛔ 为什么是「**字面量白名单**」而不是通用 `_[^_]+_\d{6}` / `_\w+_\d{6}`：
#   实测（2026-10-31，真实 tests/ + 合成矩阵）——通用形态会**吃光整串**：
#     re.sub(r"(?:_\w+)?_\d{6}$", "", "_p0_recheck_stale_120000") ⇒ ''（空串！）
#     re.sub(r"_\w+_\d{6}$",      "", "_p0_recheck_stale_120000") ⇒ ''（空串！）
#   根因：`\w` **含下划线** ⇒ 变体段跨过 `_p0_recheck` 一路吃到 `stale_120000`
#   ⇒ 族 key 变成空串 ⇒ **所有沙箱并成一族** ⇒ 大面积假红（且 `real_incident`
#   夹具会从「多余 14 个」塌成「多余 12 个 ＋ 1 个」⇒ 打坏既有对照）。
#   即使把标记词收紧成小写 `[a-z]{2,12}`，仍会误并真实基名：
#     `_lakeboat_v2_probe_014038` ⇒ 族 `_lakeboat_v2`（把 `_lakeboat_v2_probe` 劈开）
#     `_rt_confront_010101` ⇒ 族 `_rt`（与 `_rt`／`_rt_diagnostic` 撞族）
#   ⇒ 结论：**只认已实证会出现的字面量标记词**（当前仅 `stale`）；
#     新形态出现时再加一行（⛔ 不预先放宽，判据 35zn §三）。
#
# ⛔ 为什么**不会误并**真实名（逐条核对，2026-10-31 实测）：
#   · `_rt_d5`                ⇒ 尾部 `d5` 非 6 位数字、不在白名单 ⇒ 不动 ✅
#   · `_storage_shot_fixed`   ⇒ 变体 ②（本就同族，非本次新增） ✅
#   · `_tips_probe_rt`        ⇒ `rt` 非 6 位数字 ⇒ 不动 ✅
#   · `_tips_probe_rt_20261031_020543` ⇒ 尾是 `_020543`（变体 ①）⇒ 剥成
#     `_tips_probe_rt_20261031`（**与旧口径逐字一致** ⇒ 不产生新并族） ✅
#   · `__pycache__`／`results`／`saves`／`tools` ⇒ 根本进不了沙箱候选集
#     （`NOT_SANDBOX` 排除 `__pycache__`；其余无 `_` 前缀） ✅
#   · 白名单词 `stale` 本身在真实基名里**不出现**（实测 23 个探针基名无一含
#     `stale`）⇒ 变体 ③ 只可能吃掉探针自己造的改名残留 ✅
#
# 剥除语义＝**从尾部一次性剥到底**：`re.sub` 只替换**最左**的一处匹配 ⇒
# `_p0_recheck_stale_120000` 整段（`_stale_120000`）被剥掉 ⇒ 族 `_p0_recheck`。
_TS = re.compile(r"(?:_fixed|_\d{6}|_stale_\d{6})$")

# 明显不是沙箱的目录名（⛔ 宽口径误伤的唯一例外表，逐条写理由）
NOT_SANDBOX = {
    "__pycache__": "Python 字节码缓存，不是项目克隆",
}


def family_of(name):
    """目录名 → 探针族 key（`_x_probe_014038` / `_x_probe_fixed` / `_x_probe` 同族）。

    ⭐ 变体 ③（`_stale_HHMMSS`）与 `_x_probe` **同族**（判据 35zn §三 盲区修复）。
    ⛔ 口径表见 `_TS` 上方注释（为什么用字面量白名单、为什么不会误并真实名）。
    """
    return _TS.sub("", name)


def du(path):
    """目录字节数（st 失败跳过；⛔ 不抛）。⛔ 只在 `--sizes` 时才调用（成本高）。"""
    total = 0
    for dp, dns, fns in os.walk(path):
        for fn in fns:
            try:
                total += os.path.getsize(os.path.join(dp, fn))
            except OSError:
                pass
        # 不在非沙箱目录里白白走（理论上不会出现，防御性）
        dns[:] = [d for d in dns if d not in NOT_SANDBOX]
    return total


def scan(root):
    """返回 (全部目录数, 沙箱候选列表[{'name','path','family'}]）。

    ⚠️ 「全部目录数」＝枚举到的 `tests/` 下**目录**总数（含非沙箱），
       用于证明扫描面非空（⛔ 别把 0 沙箱当「没扫」）。
    ⚠️ 只做**一层**枚举（⛔ 不递归）——递归成本随沙箱体积线性增长，
       而判定只需要「每个族有几份」。
    """
    names = sorted(os.listdir(root))
    dirs, cands = 0, []
    for name in names:
        p = os.path.join(root, name)
        if not os.path.isdir(p):
            continue
        dirs += 1
        if name in NOT_SANDBOX or name.startswith("."):
            continue
        if not name.startswith("_"):
            continue          # 沙箱一律 `_` 前缀（探针 .py 的约定）
        cands.append({"name": name, "path": p, "family": family_of(name)})
    return dirs, cands


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=DEFAULT_ROOT, help="被扫目录（默认仓库 tests/）")
    ap.add_argument("--per-family", type=int, default=1,
                    help="每族容忍份数（默认 1）")
    ap.add_argument("--sizes", action="store_true",
                    help="额外统计每族体积（⛔ 慢：一次 du 走完整个沙箱树）")
    args = ap.parse_args(argv)
    if args.per_family < 1:
        print("⛔ 参数错误：--per-family 须 ≥1（0 会把「一份都不许留」当判据）")
        return 2

    root = os.path.abspath(args.root)
    print("=" * 78)
    print("探针沙箱同族堆积门禁 ｜ root=%s ｜ 每族容忍 %d 份"
          % (root, args.per_family))
    print("=" * 78)

    if not os.path.isdir(root):
        print("⛔ 扫描面不可信：目录不存在 ⇒ rc=2（判据 35ny，⛔ 不许当绿）")
        return 2
    try:
        n_dirs, cands = scan(root)
    except OSError as e:
        print("⛔ 扫描面不可信：列目录失败 %r ⇒ rc=2" % (e,))
        return 2

    fams = {}
    for c in cands:
        fams.setdefault(c["family"], []).append(c)

    over = {f: v for f, v in fams.items() if len(v) > args.per_family}

    print("枚举：目录 %d 个 ｜ 沙箱候选 %d 个 ｜ 探针族 %d 个"
          % (n_dirs, len(cands), len(fams)))

    if cands:
        print("\n各族现状：")
        for f in sorted(fams):
            items = sorted(fams[f], key=lambda x: os.path.getmtime(x["path"]),
                           reverse=True)
            flag = "❌" if f in over else "✓"
            line = "  %s %-34s %d 份" % (flag, f, len(items))
            if args.sizes:
                gb = sum(du(i["path"]) for i in items) / 1024 ** 3
                line += "  %.2f GB" % gb
            print(line)
            if f in over:
                for i in items:
                    extra = ""
                    if args.sizes:
                        extra = "  %.2f GB" % (du(i["path"]) / 1024 ** 3)
                    print("       · %-40s mtime=%s%s"
                          % (i["name"],
                             time.strftime("%Y-%m-%d %H:%M",
                                           time.localtime(os.path.getmtime(i["path"]))),
                             extra))

    if args.sizes:
        total_bytes = sum(du(c["path"]) for c in cands)
        print("\n沙箱累计 %.2f GB（⛔ 仅 INFO：多探针各留一份属合法常态，不判红）"
              % (total_bytes / 1024 ** 3))
    else:
        print("\n体积未统计（⛔ 判定只看份数；体积请用 --sizes 或 "
              "python tools/clean_probe_sandboxes.py 干跑）")

    print("")
    if over:
        print("RESULT: FAIL（%d 个族超限，每族容忍 %d 份）" % (len(over), args.per_family))
        print("  族 / 多余目录：")
        for f in sorted(over):
            extras = sorted(over[f], key=lambda x: os.path.getmtime(x["path"]),
                            reverse=True)[args.per_family:]
            print("   · %-32s 多余 %d 个：%s"
                  % (f, len(extras), "、".join(e["name"] for e in extras)))
        print("  ⇒ 清理：python tools/clean_probe_sandboxes.py --apply --keep 1"
              "（默认干跑；⛔ 不删 .py 探针脚本；⛔ 固定名沙箱默认受保护）")
        print("  ⇒ 根因：探针须「固定一个沙箱名 + 每次开跑前 rmtree 复用」，"
              "⛔ 不要每轮造一个时间戳目录")
        print("=" * 78)
        return 1

    print("RESULT: PASS（无同族堆积：%d 个沙箱，%d 个族，每族均 ≤%d 份）"
          % (len(cands), len(fams), args.per_family))
    if not cands:
        print("  说明：当前 0 个沙箱属合法常态（探针未运行）；本行由上面「枚举目录 %d 个」证明扫到了真目录"
              % n_dirs)
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
