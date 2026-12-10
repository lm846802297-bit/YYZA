#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_gate_inflight.py —— `tools/gate_inflight.py` 的阳性对照（判据 35wl·补3）

为什么需要它：`gate_inflight.py` 是**判据库**（不是门禁本体），它住在
`check_bak_rotate_safe.py`／`check_my_text_style.py`／`check_lint.py` 三个门禁的判据路径上。
一旦它把「在途」判宽了，三条门禁会**同时**变绿而没人发现 ⇒ 必须有一处只测它的对照。

三层（⛔ 全部是「双向」的：能降级，也必须能判红）：
  层1 `--selftest` 端到端：rc=0 且含 `SELFTEST PASS`，且必须能看到
      「45 分钟 ⇒ 仍硬判」与「窗口=0 ⇒ 刚写的也硬判」两行（⛔ 缺一行就是单向假绿）
  层2 纯函数注入：`resolve_minutes` 六例（未设／非法／负数⇒基线；正数⇒窗口；**0⇒关闭**）、
      `is_probe` 命名五例、`partition` 反向钉（clean 与 stale 都必须进 hard）
  层3 真机：`git_dirty()` 取得到且当前工程**确实有脏文件**（取不到＝None，⛔ 不是空字典）；
      拿一个**已跟踪且工作区干净**的文件判 `clean`（⛔ 不许拿脏文件当「干净样例」）

退出码：0＝三层全绿 ｜ 1＝任一层红
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")

import gate_inflight as G  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GATE = os.path.join(HERE, "gate_inflight.py")

FAILS = []


def ck(name, ok, detail=""):
    print("  %s %-46s %s" % ("✅" if ok else "❌", name, detail))
    if not ok:
        FAILS.append(name)
    return ok


def layer1():
    print()
    print("层1 · 端到端 --selftest（双向：新鲜⇒降级 ／ 45 分钟⇒仍硬判 ／ 窗口0⇒一律硬判）")
    r = subprocess.run([sys.executable, GATE, "--selftest"], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    ck("rc=0", r.returncode == 0, "rc=%d" % r.returncode)
    ck("含 SELFTEST PASS", "SELFTEST PASS" in out)
    ck("含反向钉「45 分钟 ⇒ stale」", "45 分钟" in out and "stale" in out)
    ck("含「窗口=0 ⇒ 刚写的也硬判」", "窗口=0" in out)
    if FAILS:
        for line in out.strip().split("\n")[-8:]:
            print("     %s" % line[:104])


def layer2():
    print()
    print("层2 · 纯函数注入（环境语义／命名约定／partition 反向钉）")
    # resolve_minutes：未设／非法／负数 ⇒ 基线 30；正数 ⇒ 窗口；0 ⇒ 关闭
    cases = [
        ("未设 ⇒ 基线 30", G.resolve_minutes({}, 30.0), 30.0),
        ("非法 ⇒ 基线 30", G.resolve_minutes({G.ENV_MINUTES: "abc"}, 30.0), 30.0),
        ("负数 ⇒ 基线 30", G.resolve_minutes({G.ENV_MINUTES: "-5"}, 30.0), 30.0),
        ("空串 ⇒ 基线 30", G.resolve_minutes({G.ENV_MINUTES: "  "}, 30.0), 30.0),
        ("正数 60 ⇒ 60", G.resolve_minutes({G.ENV_MINUTES: "60"}, 30.0), 60.0),
        ("🔴 0 ⇒ 关闭（返回 0.0，⛔ 不是回落）", G.resolve_minutes({G.ENV_MINUTES: "0"}, 30.0), 0.0),
    ]
    for name, got, want in cases:
        ck(name, abs(float(got) - float(want)) < 1e-9, "got=%s want=%s" % (got, want))
    # is_probe：探针命名
    for rel, want in [("game/script/_pt_x.rpy", True), ("game/_pt_rounds_probe.rpy", True),
                      ("game/script/a_probe.rpy", True), ("game/script/_pt_x.rpy.bak_cg7", False),
                      ("game/script/_pt_x.rpyc", False), ("game/script/normal.rpy", False)]:
        ck("is_probe(%s) ⇒ %s" % (rel, want), bool(G.is_probe(rel)) == want)
    # partition 反向钉：clean 与 stale 都必须进 hard
    import tempfile
    import time
    tmp = tempfile.mkdtemp(prefix="gi_ctrl_")
    try:
        d = os.path.join(tmp, "game", "script")
        os.makedirs(d)
        fresh = os.path.join(d, "_pt_fresh.rpy")
        old = os.path.join(d, "old.rpy")
        plain = os.path.join(d, "plain.rpy")
        for p in (fresh, old, plain):
            with open(p, "w", encoding="utf-8", newline="\n") as fh:
                fh.write('"甲"\n')
        past = time.time() - 45 * 60
        os.utime(old, (past, past))
        dirty = {"game/script/old.rpy": " M", "game/script/plain.rpy": " M"}
        rows = [("game/script/_pt_fresh.rpy", 1), ("game/script/old.rpy", 2),
                ("game/script/plain.rpy", 3)]
        infl, hard = G.partition(rows, lambda r: r[0], root=tmp, minutes=30, dirty=dirty)
        # 新鲜探针 ＋ 脏但新鲜 ⇒ 共 2 条在途；45 分钟那条必进 hard
        ck("partition：新鲜探针 ＋ 脏新鲜 ⇒ 2 条在途",
           sorted(r[0][0] for r in infl) == ["game/script/_pt_fresh.rpy", "game/script/plain.rpy"],
           "inflight=%d" % len(infl))
        ck("partition：🔴 过窗(45 分钟) ⇒ 进 hard（非豁免）",
           "game/script/old.rpy" in [r[0] for r in hard])
        ck("partition：🔴 脏但新鲜 ⇒ inflight",
           "game/script/plain.rpy" in [r[0][0] for r in infl])
        # 窗口关掉 ⇒ 全进 hard
        infl0, hard0 = G.partition(rows, lambda r: r[0], root=tmp, minutes=0, dirty=dirty)
        ck("🔴 窗口=0 ⇒ 一条都不许降级", len(infl0) == 0 and len(hard0) == 3,
           "inflight=%d hard=%d" % (len(infl0), len(hard0)))
        # 不脏且非探针 ⇒ clean（进 hard）
        infl1, hard1 = G.partition([("game/script/plain.rpy", 1)], lambda r: r[0],
                                   root=tmp, minutes=30, dirty={}, now=time.time())
        ck("不脏非探针 ⇒ clean（进 hard）", len(infl1) == 0 and len(hard1) == 1)
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


def layer3():
    print()
    print("层3 · 真机（git_dirty 取得到＋脏/净样例各一）")
    d = G.git_dirty(refresh=True)
    ck("git_dirty() 不是 None（取不到＝⛔ 不许当空字典）", d is not None,
       "dirty 条目 %d" % (len(d) if d else -1))
    ck("当前工程确实有脏文件（否则本层无意义）", bool(d))
    # 一个「已跟踪且工作区干净」的取样：从 git ls-files 里挑不在 dirty 里的
    #  ⚠️ 别写死 gate_inflight.py —— 它进本提交前还是 `??`（未跟踪 ⇒ ls-files 空），
    #     写死会得到「rel=」的空断言（本轮实测踩过）。
    rel = ""
    try:
        ls = subprocess.run(["git", "-C", ROOT, "ls-files", "--", "tools/*.py"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
        for cand in (ls.stdout or "").split("\n"):
            cand = cand.strip().replace("\\", "/")
            if cand and cand not in (d or {}):
                rel = cand
                break
    except Exception:
        rel = ""
    state = G.inflight_state(rel, root=ROOT, dirty=d, minutes=30)[0] if rel else "-"
    ck("已跟踪且工作区干净的文件 ⇒ 判 clean", bool(rel) and state == "clean",
       "rel=%s state=%s" % (rel, state))


def main():
    print("=" * 78)
    print("gate_inflight.py 阳性对照（在途窗口 helper ｜判据 35wl·补3）")
    print("=" * 78)
    layer1()
    layer2()
    layer3()
    print()
    if FAILS:
        print("🔴 层红 %d 条：%s" % (len(FAILS), ", ".join(FAILS)))
        return 1
    print("✅ 三层全绿（端到端 ＋ 纯函数双向 ＋ 真机）")
    return 0


if __name__ == "__main__":
    sys.exit(main())