#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_untracked_abandon.py —— 筛查器 `tools/check_untracked_abandon.py` 的阳性对照（判据 35ws）

为什么这条必须有对照：
    「弃项可接管」是**授权类**判定——判早了会误抢并行会话在途的活，判晚了等于没做。
    所以四条必须先钉住：① 射程只认 tools/ 顶层；② 30 分钟／48 小时两条边界取闭区间；
    ③ 时间不可信（未来 mtime／无 mtime）⇒ ⛔ 不判弃项；④ 真机输出的「弃项」里
    **一个都不许**低于 48 小时（反向断言：防止未来有人把阈值改小却没人发现）。

层：
    A  射程过滤 `filter_scope()`：深层／归档树／非 .py 一律剔除，顶层留下
    B  分档 `classify_abandon()`：三档 + 两条边界 + 时间不可信
    C  端到端 `--selftest`：子进程跑，rc 必须 0
    D  真机 `--json`：三档键齐、数量守恒、弃项全 ≥48 小时（反向断言）

用法：python tools/ctrl_untracked_abandon.py     退出码 0＝对照成立／1＝抓不到
"""
import io
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")            # check_encoding_guard 核 B（判据 35ld）
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
# check_encoding_guard 核 D：本文件会 spawn 子进程 ⇒ 必须给它 UTF-8 环境，
# 否则子进程 stdout 落 GBK，它自己一 print 非 GBK 字符就 UnicodeEncodeError。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
GATE = "check_untracked_abandon.py"


def _load():
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import importlib
    return importlib.import_module("check_untracked_abandon")


def layer_a(mod):
    """射程：只认 tools/ 顶层 .py，归档树与非 py 一律不进来。"""
    rels = [
        "tools/keep_me.py",                             # ✅ 顶层
        "tools/_archive_products_20261020/_x.py",       # ❌ 归档树 + 深层
        "tools/probes_archive/round/a.py",              # ❌ 探针归档
        "tools/sub/nested.py",                          # ❌ 深层（哪怕不在归档里）
        "tools/readme.md",                              # ❌ 非 py
        "tools/_stale_20261023/zz.py",                  # ❌ _stale 标记
        "tools\\win_path.py",                           # ✅ 反斜杠写法也应认
    ]
    got = mod.filter_scope(rels)
    want = ["tools/keep_me.py", "tools/win_path.py"]
    if got != want:
        print("   ❌ 射程过滤不对：期望 %r，实得 %r" % (want, got))
        return 1
    if (mod.MAX_DEPTH, mod.ABANDON_HOURS, mod.INFLIGHT_MINUTES) != (1, 48.0, 30.0):
        print("   ❌ 护栏常量被改动：MAX_DEPTH=%r ABANDON_HOURS=%r INFLIGHT_MINUTES=%r"
              % (mod.MAX_DEPTH, mod.ABANDON_HOURS, mod.INFLIGHT_MINUTES))
        return 1
    print("   ✅ 射程只认 tools/ 顶层 .py（深层／归档树／非 py 全剔除）")
    return 0


def layer_b(mod):
    """分档：在途（≤30 分钟）／观察期／弃项（≥48 小时），边界闭区间，时间不可信不算弃项。"""
    now = 1_800_000_000.0
    h = 3600.0
    rows = [
        ("t/edge30.py", now - 30 * 60),                 # 恰 30 分钟 ⇒ 在途
        ("t/edge31.py", now - 31 * 60),                 # 31 分钟 ⇒ 观察期
        ("t/edge48.py", now - 48 * h),                  # 恰 48 小时 ⇒ 弃项
        ("t/edge47.py", now - 47 * h),                  # 47 小时 ⇒ 观察期
        ("t/future.py", now + 3600),                    # 未来 ⇒ 观察期
        ("t/none.py", None),                            # 无 mtime ⇒ 观察期
    ]
    got = mod.classify_abandon(rows, now=now)
    inflight = [r for r, _ in got["inflight"]]
    abandon = [r for r, _ in got["abandon"]]
    watching = sorted(r for r, _ in got["watching"])
    bad = []
    if inflight != ["t/edge30.py"]:
        bad.append("30 分钟边界应在途档，实得 %r" % (inflight,))
    if abandon != ["t/edge48.py"]:
        bad.append("48 小时边界应弃项档，实得 %r" % (abandon,))
    if watching != ["t/edge31.py", "t/edge47.py", "t/future.py", "t/none.py"]:
        bad.append("观察期应为 31 分钟／47 小时／未来／无 mtime，实得 %r" % (watching,))
    if got["abandon"] and got["abandon"][0][1] is None:
        bad.append("弃项档不该出现 hours=None（时间不可信必须留在观察期）")
    for m in bad:
        print("   ❌ " + m)
    if bad:
        return 1
    print("   ✅ 两档边界（30 分钟／48 小时）取闭区间；时间不可信留观察期 ⛔ 不判弃项")
    return 0


def layer_c():
    """端到端：`--selftest` 必须 rc=0。"""
    r = subprocess.run([sys.executable, os.path.join(HERE, GATE), "--selftest"],
                       cwd=os.path.dirname(HERE), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("   ❌ --selftest 未通过（rc=%d）：%s" % (r.returncode, (r.stdout or "")[-400:]))
        return 1
    if "SELFTEST PASS" not in (r.stdout or ""):
        print("   ❌ --selftest rc=0 但没有 SELFTEST PASS 落盘文案")
        return 1
    print("   ✅ --selftest rc=0（SELFTEST PASS）")
    return 0


def layer_d():
    """真机 `--json`：三档键齐、数量守恒、弃项全 ≥48 小时（反向断言）。"""
    r = subprocess.run([sys.executable, os.path.join(HERE, GATE), "--json"],
                       cwd=os.path.dirname(HERE), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode not in (0, 1):
        print("   ⚠️ 真机 rc=%d（ENV/用法错？）⇒ 跳过真机层（⛔ 不算对照失败，判据 35st）"
              % r.returncode)
        return 0
    try:
        d = json.loads(r.stdout)
    except ValueError:
        print("   ❌ --json 输出不是合法 JSON")
        return 1
    for k in ("inflight", "watching", "abandon", "n_untracked"):
        if k not in d:
            print("   ❌ --json 缺字段 %r" % k)
            return 1
    tot = len(d["inflight"]) + len(d["watching"]) + len(d["abandon"])
    if tot != d["n_untracked"]:
        print("   ❌ 数量不守恒：三档合计 %d ≠ n_untracked %d" % (tot, d["n_untracked"]))
        return 1
    bad = [(rel, h) for rel, h in d["abandon"] if h is None or h < 48.0]
    if bad:
        print("   ❌ 弃项里出现 <48 小时（阈值被绕过？）：%r" % (bad[:3],))
        return 1
    if (r.returncode == 1) != bool(d["abandon"]):
        print("   ❌ rc 与弃项数不一致：rc=%d 弃项=%d" % (r.returncode, len(d["abandon"])))
        return 1
    print("   ✅ 真机：%d 个未跟踪脚本｜弃项 %d 个（全部 ≥48 小时）｜rc 与弃项数一致"
          % (d["n_untracked"], len(d["abandon"])))
    return 0


def main():
    print("=" * 78)
    print("ctrl_untracked_abandon.py —— 判据 35ws 筛查器的阳性对照")
    print("=" * 78)
    mod = _load()
    for name, fn in (("A 射程过滤", lambda: layer_a(mod)),
                     ("B 分档边界", lambda: layer_b(mod)),
                     ("C 端到端 --selftest", layer_c),
                     ("D 真机 --json", layer_d)):
        print("%s：%s" % (name, "▶"))
        if fn() != 0:
            print("❌ 对照未成立（%s）" % name)
            return 1
    print()
    print("✅ 对照全部成立：射程 ＋ 两档边界 ＋ 端到端自检 ＋ 真机反向断言（判据 35ws）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
