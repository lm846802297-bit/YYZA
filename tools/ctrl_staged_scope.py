# -*- coding: utf-8 -*-
"""check_staged_scope.py 的阳性对照（判据 35u · 2026-10-30 建）

口径（⛔ 与 35vd「自造夹具、基线恒干净」一致）：
  · 层1 白盒直调 `classify()`：正向 4 例（删40增0⇒hard／删30增10⇒hard／D⇒warn／删10增2⇒warn）
    ＋负向 4 例（等量改写/净增/注释 ⇒ none）＋边界（25/24/12/13、allow、WHITELIST、二进制）
    ＋selftest 直调；**每例都断言命中确实被产出**（⛔ 35u：注入静默失败＝假绿）。
  · 层2 端到端：临时 git 沙箱造「旧版覆盖新版」⇒ `main_scan([])` 必须 rc=1 且点名；
    `--allow` 放行 ⇒ rc=0；暂存区清空 ⇒ rc=0。⛔ 不碰真实仓库（patch globals()["ROOT"]）。
  · 层3 真机只读：`cmd_replay()` 回放 4 个真实事故提交（2 阳 2 阴），断言 rc=0。

退出码：0=全对／1=有断言挂。
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import check_staged_scope as M  # noqa: E402

FAILS = []


def check(label, cond, detail=""):
    print("  %s %-46s %s" % ("✅" if cond else "🔴", label, detail if not cond else ""))
    if not cond:
        FAILS.append(label)
    return cond


def _swallow(root_dir, argv):
    """把 main_scan 的输出捕获下来，并临时把 ROOT 指到沙箱。"""
    buf = io.StringIO()
    old = M.__dict__["ROOT"]
    M.__dict__["ROOT"] = root_dir
    try:
        with contextlib.redirect_stdout(buf):
            rc = M.main_scan(argv)
        return rc, buf.getvalue()
    finally:
        M.__dict__["ROOT"] = old


# ────────────────────────────────────────────────────────────────────────────
# 层1：classify 白盒
# ────────────────────────────────────────────────────────────────────────────
def layer1():
    print("层1｜classify 白盒（判据 35u：命中必须真的被产出）")

    def cl(a, d, st="M", path="x/y.rpy", binary=False, allow=frozenset()):
        gd = M.__dict__
        old = gd.get("exists_in_worktree")
        gd["exists_in_worktree"] = (lambda p: True)
        try:
            return M.classify([(a, d, path, binary)], {path: st}, set(allow))
        finally:
            if old is not None:
                gd["exists_in_worktree"] = old

    def bucket(label, a, d, st="M", path="x/y.rpy", binary=False, allow=frozenset()):
        hard, warn = cl(a, d, st, path, binary, allow)
        got = "hard" if hard else ("warn" if warn else "none")
        return got, hard, warn

    # 正向 4 例
    g1, hard, warn = bucket("删40/增0（HARD 阈值内）", 0, 40)
    check("   · 删40 ⇒ hard 且点名", g1 == "hard" and hard[0][0] == "x/y.rpy")
    g2, hard, warn = bucket("删30/增10（比例>0.5）", 10, 30)
    check("   · 删30 ⇒ hard", g2 == "hard" and bool(hard))
    g3, hard, warn = bucket("整文件删除（暂存 D）", 0, 20, st="D")
    check("   · D ⇒ warn 不进 hard", g3 == "warn" and not hard)
    g4, hard, warn = bucket("删10/增2（净删除且文件仍存）", 2, 10)
    check("   · 净删除 ⇒ warn", g4 == "warn" and not hard)

    # 负向 4 例
    g5, _, _ = bucket("增212/删4（真实干净改动）", 212, 4)
    g6, _, _ = bucket("增57/删0", 57, 0)
    g7, _, _ = bucket("改一行注释（1增1删）", 1, 1)
    g8, _, _ = bucket("删20/增20（等量改写）", 20, 20)
    check("   · 负向四例全 none", g5 == g6 == g7 == g8 == "none",
          "got=%s" % [g5, g6, g7, g8])

    # 边界
    _, h, w = bucket("删25/增0 ⇒ hard（阈值线）", 0, 25)
    check("   · 删25 ⇒ hard", bool(h))
    _, h, w = bucket("删24/增0 ⇒ warn（次判据）", 0, 24)
    check("   · 删24 ⇒ warn 不落 hard", bool(w) and not h)
    _, h, w = bucket("删12/增13（等量）⇒ none", 13, 12)
    check("   · 删12/增13 等量放行", not h and not w)

    # allow / WHITELIST / 二进制
    _, h, w = bucket("--allow 命中 ⇒ 跳过", 0, 40, allow=frozenset({"x/y.rpy"}))
    check("   · allow 跳过", not h and not w)
    _, h, w = bucket("WHITELIST_PAT 命中 ⇒ 跳过", 0, 40,
                     path=".workbuddy/memory/MEMORY_DETAIL.md")
    check("   · WHITELIST 跳过", not h and not w)
    _, h, w = bucket("二进制行 ⇒ 跳过", 0, 0, binary=True)
    check("   · 二进制跳过", not h and not w)

    with contextlib.redirect_stdout(io.StringIO()):
        ok_selftest = M.main_scan(["--selftest"])
    check("   · 自证 selftest() rc=0", ok_selftest == 0, "rc=%r" % ok_selftest)
    return not FAILS


# ────────────────────────────────────────────────────────────────────────────
# 层2：临时 git 沙箱端到端
# ────────────────────────────────────────────────────────────────────────────
def layer2():
    print("层2｜临时 git 沙箱端到端（⛔ 不碰真实仓库）")
    tmp = tempfile.mkdtemp(prefix="_ctrl_scope_")
    env = dict(os.environ)
    env.update(GIT_AUTHOR_NAME="t", GIT_COMMITTER_NAME="t",
               GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_EMAIL="t@t")

    def g(args):
        r = subprocess.run(["git"] + args, cwd=tmp, capture_output=True, env=env)
        return r.returncode, r.stdout.decode("utf-8", "replace")

    f = os.path.join(tmp, "scene.rpy")
    with io.open(f, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join("line%d" % i for i in range(1, 61)) + "\n")
    g(["init", "-q"])
    g(["add", "scene.rpy"])
    g(["commit", "-q", "-m", "c1"])

    # 阳性：删 40 行 + 暂存（旧版覆盖新版的形态）
    with io.open(f, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join("line%d" % i for i in range(1, 21)) + "\n")
    g(["add", "scene.rpy"])

    rc, out = _swallow(tmp, [])
    check("   · 大段删除 ⇒ rc=1 且点名 scene.rpy",
          rc == 1 and "scene.rpy" in out and "🔴" in out,
          "rc=%r out=%r" % (rc, out[:80]))

    # --allow 放行
    rc2, _ = _swallow(tmp, ["--allow", "scene.rpy"])
    check("   · --allow 放行 ⇒ rc=0", rc2 == 0, "rc=%r" % rc2)

    # 暂存区清空 ⇒ rc=0（先把文件还原回 60 行，否则 diff 仍在）
    with io.open(f, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join("line%d" % i for i in range(1, 61)) + "\n")
    g(["reset", "-q", "HEAD", "scene.rpy"])
    g(["add", "scene.rpy"])
    rc3, out3 = _swallow(tmp, [])
    check("   · 暂存区干净 ⇒ rc=0", rc3 == 0, "rc=%r" % rc3)

    shutil.rmtree(tmp, ignore_errors=True)
    return not FAILS


def main():
    print("=" * 78)
    print("ctrl_staged_scope.py 阳性对照（判据 35u）")
    print("=" * 78)
    ok1 = layer1()
    ok2 = layer2()
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        rc_replay = M.cmd_replay()
    check("层3｜cmd_replay 真机回放 4 例 rc=0", rc_replay == 0, "rc=%r" % rc_replay)
    print("-" * 78)
    if FAILS:
        print("🔴 对照不成立 %d 条：" % len(FAILS))
        for f in FAILS:
            print("   · %s" % f)
        return 1
    print("✅ 对照成立（classify 12 例 ＋ 沙箱端到端 3 例 ＋ 真机回放 rc=0）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
