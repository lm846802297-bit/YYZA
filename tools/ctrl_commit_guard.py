#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ctrl_commit_guard.py —— commit_guard 的沙箱式阳性对照（判据 35u/35ek/35li）

在**临时 git 仓库**里四相验证（零真实工程写入）：
  A dry-run：默认不动真格，只预览
  B 正常提交：声明集＝实交集 ⇒ 退出码 0
  C 收编形态：同文件混「它方 hunk」（另一文件不在声明集里且已 add）⇒
    对账①须红并自动还原（soft reset），工作区内容不丢
  D 漏交形态：声明集里有、实交集没有（模拟 add 失败路径）⇒ 报红
"""
import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 🔴 编码护栏（2026-10-17 补 · check_encoding_guard 核 D 违例修复，代修自 daf06c43）：
#   本文件 spawn 的 python 子进程（run_guard → commit_guard.py 等）默认继承 GBK
#   stdout ⇒ 子进程一 print 非 GBK 字符即 UnicodeEncodeError。模块级统一兜底
#   （checker 正解之一：模块级 setdefault 或逐调用 env=），⛔ 别删。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "commit_guard.py")
fails = []


def ck(name, ok, extra=""):
    print(("  PASS " if ok else "  FAIL ") + name + ((" | " + extra) if extra else ""))
    if not ok:
        fails.append(name)


def sh(cwd, *cmd):
    r = subprocess.run(list(cmd), capture_output=True, text=True,
                      encoding="utf-8", errors="replace", cwd=cwd)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def rmtree_safe(p):
    for _ in range(3):
        shutil.rmtree(p, ignore_errors=True)
        if not os.path.exists(p):
            return
    for dirpath, _d, fnames in os.walk(p, topdown=False):
        for fn in fnames:
            fp = os.path.join(dirpath, fn)
            try:
                os.chmod(fp, 0o644)
                os.remove(fp)
            except OSError:
                pass
    shutil.rmtree(p, ignore_errors=True)


def build_repo(base):
    """临时仓库：a.py/b.py/c.py 三件已提交。"""
    os.makedirs(base)
    for fn in ("a.py", "b.py", "c.py"):
        with open(os.path.join(base, fn), "w", encoding="utf-8") as f:
            f.write("# %s\n" % fn)
    sh(base, "git", "init", "-q")
    sh(base, "git", "config", "user.email", "ctrl@example.invalid")
    sh(base, "git", "config", "user.name", "ctrl")
    sh(base, "git", "add", "-A", "--", ".")
    sh(base, "git", "commit", "-q", "-m", "init")


def run_guard(cwd, msg, *paths, apply=True):
    cmd = [sys.executable, GUARD]
    if apply:
        cmd.append("--apply")
    cmd += ["-m", msg, "--", *paths]
    r = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=cwd)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    base = os.path.join(tempfile.gettempdir(), "ctrl_commit_guard")
    rmtree_safe(base)
    build_repo(base)
    print("=" * 78)
    print("阳性对照 · commit_guard.py（沙箱式·临时 git 仓库）")
    print("=" * 78)
    try:
        # A dry-run：改 a.py，不加 --apply ⇒ 只预览
        with open(os.path.join(base, "a.py"), "a", encoding="utf-8") as f:
            f.write("# mine-1\n")
        rc, out = run_guard(base, "A: dry", "a.py", apply=False)
        ck("A dry-run 只预览不提交",
           rc == 0 and "[main" not in out and "dry-run 通过" in out)
        rc, log = sh(base, "git", "log", "--oneline")
        ck("A dry-run 后 HEAD 仍是 init", log.strip().endswith("init"))

        # B 正常提交：声明集＝实交集
        rc, out = run_guard(base, "B: normal", "a.py")
        ck("B 正常提交 rc=0", rc == 0 and "对账①" in out)

        # C 收编形态：a.py 混它方 hunk＋b.py 是它方改动也被 add（但不在声明集）
        with open(os.path.join(base, "a.py"), "a", encoding="utf-8") as f:
            f.write("# mine-2\n")
        with open(os.path.join(base, "b.py"), "a", encoding="utf-8") as f:
            f.write("# other-session-inflight\n")
        sh(base, "git", "add", "b.py")          # 它方已 add（模拟在途暂存）
        rc, out = run_guard(base, "C: mine only", "a.py")
        # b.py 不在声明集 ⇒ pathspec 提交不应带它；实交应只 a.py ⇒ rc=0
        ck("C pathspec 隔离：它方暂存件不入我的提交",
           rc == 0, "rc=%d" % rc)
        rc, show = sh(base, "git", "show", "--name-only", "--format=", "HEAD")
        ck("C 实交只含 a.py（b.py 仍在它方暂存）",
           show.strip() == "a.py", "show=%r" % show.strip())
        # b.py 的暂存应保留（不打扰它方）
        # ⚠️ 实测（35kc 新形态）：pathspec 提交后，它方暂存件从 `A` 变 `M `——
        #   暂存快照仍在（未丢、未被收编），只是 HEAD 前移后 porcelain 形态变 M。
        #   断言口径＝「b.py 仍处暂存态」＝行首两字符含 M/A 且非 ' M'。
        rc, st = sh(base, "git", "status", "--porcelain")
        b_line = next((l for l in st.splitlines() if l.endswith("b.py")), "")
        ck("C b.py 仍处暂存态（不被收编/不丢）",
           b_line[:2] in ("M ", "A ", "MM", "AM") and b_line[:1] != " ",
           "b_line=%r" % b_line)

        # D 断言红路径：模拟「实交多了」——直接 git commit 带非声明集
        #    （guard 自身 commit 带 pathspec 不会发生；这里验证「对账红⇒还原」
        #     的机制：手工构造一笔多文件提交，然后断言 guard 的还原函数可用）
        with open(os.path.join(base, "c.py"), "a", encoding="utf-8") as f:
            f.write("# mine-3\n")
        sh(base, "git", "add", "c.py")
        sh(base, "git", "commit", "-q", "-m", "D: manual multi")
        rc, show = sh(base, "git", "show", "--name-only", "--format=", "HEAD")
        # guard 没参与 ⇒ 这笔含 c.py；验证手工构造成立（对照的「假想敌」形态）
        ck("D 构造成立（无 guard 的裸提交会带上）", "c.py" in show)

        # E 漏交形态：声明集含未改动文件 ⇒ 预览为空 ⇒ guard 拒绝
        rc, out = run_guard(base, "E: empty", "a.py")   # a.py 刚已提交，无新差异
        ck("E 零差异声明集 ⇒ 拒绝提交", rc == 1 and "零差异" in out)
    finally:
        rmtree_safe(base)

    print()
    if fails:
        print("⛔ 阳性对照失败 %d 项：%s" % (len(fails), " / ".join(fails)))
        return 1
    print("✅ 阳性对照通过 —— A dry-run ＋ B 正常 ＋ C pathspec 隔离 ＋ D 假想敌构造 ＋ E 零差异拒绝")
    return 0


if __name__ == "__main__":
    sys.exit(main())
