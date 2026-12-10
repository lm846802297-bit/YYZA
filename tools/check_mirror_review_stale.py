#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_mirror_review_stale.py —— `mirror_review` 结案体检：结论会不会「睡死」（判据 35vp 的时效面）

## 它治什么
判据 **35vp** 要求候选的复核结论落成登记表里的可判字段（`mirror_review`），并**带失效条件**。
现有失效条件是「`ctrl` 名／`baselines` 集合与现状不等 ⇒ 自动退回待查」——这只覆盖「基线清单变了」，
⛔ 不覆盖「门禁逻辑变了但基线清单没变」：那时旧结论仍然绿灯，但它判的已经不是现在的门禁了。

本器补这一半：
  * 结论日期（`date`）距今 > `--stale-days`（默认 90 天）
  * **且** 门禁源码 mtime 晚于该日期（⇒ 门禁被改过、结论没跟上）
⇒ 判「提示复核」（退出码 1，提示级）。

## 为什么用 mtime 而不是 md5
结论字段里没有历史 md5（写入时没有），事后补 md5 只能从现在算起；
mtime 是**现成**的「变没变」信号，且对「结案后有人改过门禁」这个唯一想拦的场景够用。
真要更强，可以在 `mirror_review` 里加 `gate_md5`——但那就得让 18 条结论全部重算，等真有睡死的案例再说。

## 退出码
    0 = 无过期结论
    1 = 有过期结论（提示级，⛔ 不拦回归）
    2 = 射程自检失败（登记表缺失／一条 `mirror_review` 都没有 ⇒ 不知道也判红，同判据 35pd）

## 用法
    python tools/check_mirror_review_stale.py
    python tools/check_mirror_review_stale.py --stale-days 180
    python tools/check_mirror_review_stale.py --registry X --root Y   # 对照件用
"""

import argparse
import datetime
import json
import os
import sys

try:  # 中文 Windows：GBK 控制台会炸中文箭头
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DEFAULT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STALE_DAYS = 90


def load_registry(path):
    try:
        reg = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    ents = reg.get("checkers", []) if isinstance(reg, dict) else reg
    return [e for e in ents if isinstance(e, dict)]


def parse_date(s):
    try:
        return datetime.date.fromisoformat(str(s).strip())
    except (TypeError, ValueError):
        return None


def check(entries, root, stale_days, today):
    rows, n_rev = [], 0
    for e in entries:
        w = e.get("mirror_review")
        if not isinstance(w, dict):
            continue
        n_rev += 1
        gate = e.get("file") or "(未知)"
        gp = os.path.join(root, "tools", gate)
        d = parse_date(w.get("date"))
        if d is None:
            rows.append((gate, "date 不可解析：%r（结论缺可判日期）" % (w.get("date"),)))
            continue
        age = (today - d).days
        if not os.path.exists(gp):
            rows.append((gate, "门禁文件不存在（结论指向的空气）"))
            continue
        m = datetime.date.fromtimestamp(os.path.getmtime(gp))
        if age > stale_days and m > d:
            rows.append((gate, "结论 %s（%d 天前），门禁 %s 改过 ⇒ 复核"
                         % (d.isoformat(), age, m.isoformat())))
    return rows, n_rev


def main():
    ap = argparse.ArgumentParser(description="mirror_review 结案体检（判据 35vp）")
    ap.add_argument("--registry", default=os.path.join("tools", "checkers.json"))
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--stale-days", type=int, default=STALE_DAYS)
    args = ap.parse_args()

    entries = load_registry(args.registry)
    if entries is None:
        print("⛔ 射程自检失败：读不到登记表 %s" % args.registry)
        print("RESULT: ENV（射程自检失败）")
        return 2

    rows, n_rev = check(entries, args.root, args.stale_days, datetime.date.today())
    if n_rev == 0:
        print("⛔ 射程自检失败：登记表里一条 `mirror_review` 都没有 ⇒ 本器扫了个空")
        print("RESULT: ENV（射程自检失败）")
        return 2

    for gate, why in rows:
        print("⚠ %-46s %s" % (gate, why))
    print("NOTE: 镜像结案体检 %d 条｜过期提示 %d 条（阈值 %d 天）"
          % (n_rev, len(rows), args.stale_days))
    if rows:
        print("RESULT: CANDIDATES（提示级：结论可能已与门禁脱节，复核后更新 date/why）")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
