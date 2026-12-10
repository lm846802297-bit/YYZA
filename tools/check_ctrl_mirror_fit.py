#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_ctrl_mirror_fit.py —— 门禁：全库扫描型门禁 ⟷ 对照镜像面错配体检
（判据 35pa 机器化 · 2026-10-21 立）

## 为什么需要它

`ctrl_python_undefined.py` **长期假红**，根因与「门禁判据写错」无关，而是：

    门禁 `os.walk(GAME)` 全库扫描（先收集全库定义集，再判「引用未定义」）
    而对照只镜像 2 个文件
    ⇒ 沙箱里「已定义 store 名」从 4773 塌到 285
    ⇒ 冒出 11 个假候选 ⇒ **基线 rc≠0** ⇒ 驱动器在「基线不干净」处提前 return
    ⇒ 对照**从未真正执行过**（连注入段、连 md5 断言都走不到）

这类失效**完全静默**：门禁本身是好的，只是对照跑在一个「缺了半张地图」的沙箱里。

## 判据（三者同时成立才是风险组合）

    ① 门禁先收集全库定义集（`collect_defined()` 一类），再判「引用未定义」
    ② 对照镜像面小（<50 个文件）且不是动态全库枚举
    ③ 对照**没有**声明 `base_rc=None`（即非差分式）

⭐ ③ 是关键豁免：差分式对照（判据 35mi）判的是「基线 → 注入后 的 Δ」，
基线脏**不算失败** ⇒ 定义基数塌陷只会让基线变脏、**不会让对照误判**。
实证（2026-10-21）：3 个「镜像面小 + 收集定义集」的 ctrl 全部 `base_rc=None`、基线干净；
唯一没声明的 `ctrl_python_undefined` 就是长期假红那个。

## 退出码（门禁语义 · 2026-10-21 由 screen 升 gate）

    0 = 无疑似组合（绿）
    1 = 有疑似组合 **或** 镜像面无法解析（**判红**）
        ⛔ 升 gate 的关键决定：别把「不知道」读成「没问题」（判据 35pd；
           同 35ny 一族 —— rc=0 必须真的查过且干净，而不是「没查出来」）
    2 = 射程自检失败（扫到的 ctrl / 门禁数量塌到不合理，本器不可信）

升 gate 前的实测（2026-10-21）：24 对配对 **全绿**，UNKNOWN 计 **0**
（此前报告的「14 对读不出 FILES」是把「镜像面无法解析（6 个，但门禁不收集定义集 ⇒ 已 OK）」
误当成 UNKNOWN 评级）⇒ 门禁化**零误红**；而 rc=1 的两种情形都是**可修的具体问题**
（改对照：动态全库枚举 / 差分式 base_rc=None；或让它可判定），不是噪声。

用法：python tools/check_ctrl_mirror_fit.py [--verbose]
"""
import glob
import io
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
VERBOSE = "--verbose" in sys.argv

# ── 射程下限（判据 35ny：rc=0 ≠ 射程里还有东西）──
MIN_CTRL = 60          # 现约 102 个 ctrl_*.py，塌到 60 以下说明 glob 坏了
MIN_WALK_GATES = 20    # 现约 37 个含 os.walk 的门禁


def _read(p):
    return io.open(p, encoding="utf-8", errors="replace").read()


# ── ① 全库扫描型门禁：含 os.walk，且收集定义集 ──────────────────────
walk_gates = {}
for p in sorted(glob.glob(os.path.join(TOOLS, "check_*.py"))):
    src = _read(p)
    if not re.search(r"os\.walk\(", src):
        continue
    walk_gates[os.path.basename(p)] = {
        "collects_defined": bool(re.search(
            r"def\s+(collect_defined|collect_\w*defined|_collect_defined)", src)),
        "bytes": len(src),
    }


def _mirror_size(ctrl_src):
    """对照的镜像面规模。返回 (size, how)；-2＝动态全库枚举（充裕）。"""
    if re.search(r"FILES\s*=\s*_?\w*all_\w*\(", ctrl_src):
        return -2, "动态全库枚举"
    for pat in (r"^FILES\s*=\s*\[(.*?)\]", r"files\s*=\s*\[(.*?)\]"):
        m = re.search(pat, ctrl_src, re.S | re.M)
        if m:
            return len(re.findall(r"[\"'][^\"']+[\"']", m.group(1))), "字面量列表"
    return -1, "无法解析"


# ── ② 逐对照判定 ────────────────────────────────────────────────────
ctrl_files = sorted(glob.glob(os.path.join(TOOLS, "ctrl_*.py")))
rows = []
for p in ctrl_files:
    name = os.path.basename(p)
    src = _read(p)
    mg = re.search(r'GATE\s*=\s*"([^"]+)"', src)
    if not mg:
        continue
    gate = mg.group(1)
    if gate not in walk_gates:
        continue
    collects = walk_gates[gate]["collects_defined"]
    size, how = _mirror_size(src)
    differential = "base_rc=None" in src

    if not collects:
        verdict = "OK(门禁不收集定义集)"
    elif differential:
        verdict = "OK(差分式免疫)"
    elif size == -2:
        verdict = "OK(动态全库枚举)"
    elif size >= 50:
        verdict = "OK(镜像面充裕)"
    elif size < 0:
        verdict = "UNKNOWN(镜像面无法解析)"
    else:
        verdict = "SUSPECT(定义基数可能塌陷)"

    rows.append(dict(ctrl=name, gate=gate, size=size, how=how,
                     collects=collects, differential=differential, verdict=verdict))

suspect = [r for r in rows if r["verdict"].startswith("SUSPECT")]
unknown = [r for r in rows if r["verdict"].startswith("UNKNOWN")]

# ── ③ 射程自检（判据 35ny）──
print("全库扫描型门禁 ⟷ 对照镜像面 错配筛查（判据 35pa）")
print("  射程：ctrl_*.py = %d ｜ 含 os.walk 的 check_*.py = %d ｜ 可配对 = %d"
      % (len(ctrl_files), len(walk_gates), len(rows)))

self_fails = []
if len(ctrl_files) < MIN_CTRL:
    self_fails.append("ctrl_*.py 仅 %d 个（下限 %d）⇒ glob 可能坏掉" % (len(ctrl_files), MIN_CTRL))
if len(walk_gates) < MIN_WALK_GATES:
    self_fails.append("含 os.walk 门禁仅 %d 个（下限 %d）" % (len(walk_gates), MIN_WALK_GATES))
if not rows:
    self_fails.append("配对结果为空 ⇒ 解析逻辑可能全线失配")

if self_fails:
    print("❌ 射程自检失败（本器不可信）：")
    for f in self_fails:
        print("   " + f)
    sys.exit(2)
print("  ✅ 射程自检通过")

if VERBOSE:
    print()
    print("  %-40s %-34s %7s %-6s %-6s %s"
          % ("ctrl", "gate", "镜像面", "收集定义", "差分式", "评级"))
    for r in rows:
        print("  %-40s %-34s %7s %-8s %-6s %s"
              % (r["ctrl"], r["gate"], r["size"] if r["size"] >= 0 else r["how"],
                 "是" if r["collects"] else "否",
                 "是" if r["differential"] else "否", r["verdict"]))

print()
if suspect:
    print("⛔ 疑似错配 %d 个（需人工判读：真风险 or 已用别的方式免疫）：" % len(suspect))
    for r in suspect:
        print("   - %s → %s  镜像面 %d（%s），未声明 base_rc=None"
              % (r["ctrl"], r["gate"], r["size"], r["how"]))
    print()
    print("   修法参考（ctrl_python_undefined 的实战）：")
    print("     · 让 FILES 动态枚举全库 .rpy（照 ctrl_branch_n3_unwritten.py:53）")
    print("     · 或声明 base_rc=None 改差分式（判据 35mi）")
    print("     · 修完必须跑一次确认**基线行**干净（⛔ 别只看 rc）")
    sys.exit(1)
if unknown:
    print("⛔ 镜像面无法解析 %d 个（门禁口径：判红 —— 让它可判定或改差分式）：" % len(unknown))
    for r in unknown:
        print("   - %s → %s（%s）" % (r["ctrl"], r["gate"], r["how"]))
    sys.exit(1)

print("✅ 无疑似错配（%d 个全库扫描型对照全部通过三因子判据）" % len(rows))
sys.exit(0)
