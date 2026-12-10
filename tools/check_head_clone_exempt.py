#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_head_clone_exempt.py —— 新克隆门禁豁免表的**到期检查**（日常档，判据 35wb·补）。

背景（2026-10-27 · 主人 m01383 ③）：
    `tools/head_clone_exempt.json` 里的 `inflight` 条目带 `expires`，语义是
    「别人的修复还没提交 ⇒ 到期仍红就当作未登记」。但这个到期判定**只写在
    `check_head_clone_green.py` 里**，而它是 `tier=slow`（日常/收尾都不跑）
    ⇒ 实测结论：**`expires` 形同虚设**，没人会在 slow 档跑之前想起它。

本器＝把「到期」这件事搬到**秒级、日常档**：只读 JSON、不建克隆、不碰 git，
所以 0.1~0.2s 就能跑，天天跑也不会喊疼。

⛔ 与 `check_head_clone_green.py` 的分工（两者都要在）
    · 本器（日常档）＝**表本身是否还合法/是否过期**：字段、class、expires、重复。
    · 它器（slow 档）＝**克隆里的红是否都被这张表解释**（真跑 11,525 文件的 worktree）。
    只留本器 ⇒ 有登记但红得更多了也没人知道；只留它器 ⇒ 表格腐坏没人知道。

退出码
    0 = 全部条目合法且无一过期（临近到期会给提醒，不判红）
    1 = 有违规：过期／字段缺失／class 非法／重复 gate／理由太短
    2 = 表格不存在或 JSON 解析失败（结构坏了，⛔ 不能当 0）
    3 = ENV（本器不需要·保留位）

用法
    python tools/check_head_clone_exempt.py
    python tools/check_head_clone_exempt.py --today 2026-12-01   # 复现「到期」用（对照件就用它）
    python tools/check_head_clone_exempt.py --data <临时表.json>
"""
import argparse
import datetime
import io
import json
import os
import sys

# check_encoding_guard 核 B（判据 35ld）：本器要打印 ✅／🔴 等非 GBK 字符 ⇒ 必须显式 UTF-8，
# 否则 Windows 控制台（GBK）下 UnicodeEncodeError，而"只在本机崩"是最难发现的那类失效。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                         # noqa: BLE001
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA = os.path.join(ROOT, "tools", "head_clone_exempt.json")

# 与 head_clone_green 保持一致（class 只认这三类，判据 35wb 的三分归因）
CLASSES = ("untracked-input", "inflight", "env")
MIN_REASON = 10          # 理由至少 10 字：写不出「为什么克隆里必然红」的登记＝没有价值
SOON_DAYS = 7            # 距到期 ≤7 天 ⇒ 提醒（不判红）


def load(path):
    """读豁免表；返回 (data, err)。err 非空 ⇒ 调用方给 rc=2。"""
    if not os.path.exists(path):
        return None, "豁免表不存在：%s" % path
    try:
        with io.open(path, encoding="utf-8") as f:
            return json.load(f), None
    except Exception as e:                                    # noqa: BLE001
        return None, "豁免表 JSON 解析失败：%s" % e


def norm_entries(data):
    """取出条目列表（兼容 {'exemptions': [...]} 与裸 list）；返回 (list, err)。"""
    if isinstance(data, list):
        return data, None
    if isinstance(data, dict):
        for k in ("exemptions", "entries", "items"):
            v = data.get(k)
            if isinstance(v, list):
                return v, None
    return None, "豁免表结构不认识：既不是 list，也没有 exemptions/entries/items 列表"


def audit(entries, today):
    """纯函数：返回 (violations, warnings, stats)。

    violations = [(gate, 说明)]（判红）；warnings = [(gate, 说明)]（只提醒）。
    today 为 datetime.date ⇒ 本函数无副作用、可被对照件反复喂样本（判据 35vi 的做法）。
    """
    viol, warn = [], []
    seen = {}
    n_by_class = {c: 0 for c in CLASSES}
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            viol.append(("<#%d>" % i, "条目不是对象：%r" % (e,)))
            continue
        gate = str(e.get("gate") or "").strip()
        tag = gate or ("<#%d>" % i)
        if not gate:
            viol.append((tag, "缺 `gate` 字段（要豁免哪个检查器？）"))
            continue
        if gate in seen:
            viol.append((tag, "同一 gate 重复登记（第 %d／%d 条）⇒ 只会让一张表变成两张" % (seen[gate] + 1, i + 1)))
        seen.setdefault(gate, i)

        cls = e.get("class")
        if cls not in CLASSES:
            viol.append((tag, "class=%r 不在 %s 里（判据 35wb 只认这三类）" % (cls, list(CLASSES))))
        else:
            n_by_class[cls] += 1

        reason = str(e.get("reason") or "").strip()
        if len(reason) < MIN_REASON:
            viol.append((tag, "reason 只有 %d 字（< %d）⇒ 写不出「为什么克隆里必然红」的登记没有价值"
                         % (len(reason), MIN_REASON)))
        if not str(e.get("owner") or "").strip():
            warn.append((tag, "缺 `owner`（谁在负责收口？到期后找谁）"))

        exp = e.get("expires")
        if cls == "inflight":
            if not exp:
                viol.append((tag, "`inflight` 必须带 `expires`（⛔ 无限期豁免＝洗绿，判据 35wb）"))
            else:
                try:
                    d = datetime.date(*map(int, str(exp).split("-")))
                except Exception:                             # noqa: BLE001
                    viol.append((tag, "expires=%r 不是 YYYY-MM-DD" % (exp,)))
                else:
                    left = (d - today).days
                    if left < 0:
                        viol.append((tag, "⏰ 已过期 %d 天（expires=%s）⇒ 到期仍红＝与未登记同等对待；"
                                          "要么把它修绿，要么重新裁定并更新 expires" % (-left, exp)))
                    elif left <= SOON_DAYS:
                        warn.append((tag, "距到期 %d 天（expires=%s）⇒ 该去推动收口了" % (left, exp)))
        elif exp:
            warn.append((tag, "class=%s 却写了 expires=%s（只有 inflight 需要；否则语义含糊）"
                         % (cls, exp)))

    stats = {"total": len(entries), "by_class": n_by_class,
             "expired": sum(1 for g, m in viol if "已过期" in m),
             "violations": len(viol), "warnings": len(warn)}
    return viol, warn, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description="新克隆门禁豁免表到期检查（日常档 · 判据 35wb·补）")
    ap.add_argument("--data", default=DEFAULT_DATA, help="豁免表路径（对照件用临时表）")
    ap.add_argument("--today", default=None, help="YYYY-MM-DD，覆盖『今天』（复现到期，⛔ 生产别传）")
    ap.add_argument("--json", action="store_true", help="只输出 JSON 摘要")
    args = ap.parse_args(argv)

    data, err = load(args.data)
    if err:
        print("⛔ %s" % err)
        return 2
    entries, err = norm_entries(data)
    if err:
        print("⛔ %s" % err)
        return 2

    if args.today:
        try:
            today = datetime.date(*map(int, args.today.split("-")))
        except Exception:                                     # noqa: BLE001
            print("⛔ --today 不是 YYYY-MM-DD：%r" % args.today)
            return 2
    else:
        today = datetime.date.today()

    viol, warn, stats = audit(entries, today)

    if args.json:
        print(json.dumps({"today": str(today), "stats": stats,
                          "violations": [{"gate": g, "msg": m} for g, m in viol],
                          "warnings": [{"gate": g, "msg": m} for g, m in warn]},
                         ensure_ascii=False, indent=1))
        return 1 if viol else 0

    print("新克隆门禁豁免表到期检查（日常档 · 判据 35wb·补）｜today=%s｜%s" % (today, os.path.relpath(args.data, ROOT)))
    print("=" * 100)
    for g, m in viol:
        print("🔴 违规  %-34s %s" % (g, m))
    for g, m in warn:
        print("🟡 提醒  %-34s %s" % (g, m))
    print("-" * 100)
    print("  条目 %d（inflight %d／untracked-input %d／env %d）｜违规 %d｜提醒 %d｜已过期 %d"
          % (stats["total"], stats["by_class"]["inflight"],
             stats["by_class"]["untracked-input"], stats["by_class"]["env"],
             stats["violations"], stats["warnings"], stats["expired"]))
    if viol:
        print("⛔ 豁免表不合格：过期/残缺的登记会让「HEAD 是不是绿的」重新变成猜测")
        return 1
    print("✅ 豁免表合法且无过期条目")
    return 0


if __name__ == "__main__":
    sys.exit(main())
