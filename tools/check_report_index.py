#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_report_index.py —— 校验《推理游戏借鉴机制总报告》章节索引的行号是否过期

判据：索引里写的行号，**必须真指向那一节的标题行**（防手工编辑后索引腐化）。

用法：
    python tools/check_report_index.py            # 只校验
    python tools/check_report_index.py --fix      # 先写后验：过期就自动调生成器重建，再复核
    python tools/check_report_index.py --quiet    # 仅一行结论
退出码：0=全部正确（含 --fix 修复后正确）/ 1=有过期条目 / 2=未找到索引块 / 3=--fix 重建后仍错

🔴 「先写后验」的由来（2026-10-29）：本器此前只报错不指路，踩过两次
「改了正文→忘了跑生成器→索引全偏」⇒ 报 136 条错却不给修复命令。现：
  · 失败时**必打印**修复命令（gen_report_index.py --write）；
  · `--fix` 直接代跑生成器并**复核一遍**，把「知道要修但没修」这类空转消掉。
"""
import io
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_TARGET = os.path.join(ROOT, "docs", "02_系统设计", "推理游戏借鉴机制总报告.md")
# 仅测试用：允许指向另一份副本（生产路径不受影响）
TARGET = os.environ.get("DSH_REPORT_INDEX_TARGET") or DEFAULT_TARGET
GEN = os.path.join(ROOT, "tools", "gen_report_index.py")
BEGIN = "<!-- REPORT-INDEX-BEGIN -->"
END = "<!-- REPORT-INDEX-END -->"

ROW = re.compile(r"^\|\s*\*{0,2}(\d+)\*{0,2}\s*\|\s*(.*?)\s*\|$")


def check(quiet=False):
    """返回 (n, bad, line_count, reason)。reason: '' / 'no-target' / 'no-block'"""
    if not os.path.exists(TARGET):
        return 0, 0, 0, "no-target"
    raw = open(TARGET, "rb").read()
    text = raw.decode("utf-8")
    lines = text.split("\r\n" if b"\r\n" in raw[:4096] else "\n")

    try:
        i0 = next(i for i, l in enumerate(lines) if BEGIN in l)
        i1 = next(i for i, l in enumerate(lines) if END in l)
    except StopIteration:
        return 0, 0, len(lines), "no-block"

    n = bad = 0
    for i in range(i0 + 1, i1):
        m = ROW.match(lines[i].strip())
        if not m:
            continue
        ln = int(m.group(1))
        title = m.group(2).strip().rstrip("⭐").strip()
        title = title.replace("**", "").strip()
        n += 1
        if ln < 1 or ln > len(lines):
            if not quiet:
                print("  ⛔ 行号越界 %d（%s）" % (ln, title[:44]))
            bad += 1
            continue
        actual = lines[ln - 1]
        if not actual.startswith("#"):
            if not quiet:
                print("  ⛔ 行 %d 不是标题行：%r" % (ln, actual[:56]))
            bad += 1
            continue
        core = title[:12]
        if core and core not in actual:
            if not quiet:
                print("  ⛔ 行 %d 标题不符：索引「%s」 vs 实际 %r" % (ln, core, actual[:56]))
            bad += 1
    return n, bad, len(lines), ""


def rebuild():
    """调生成器重建索引块（只改 BEGIN/END 之间）。返回 (ok, msg)。"""
    if not os.path.exists(GEN):
        return False, "生成器不存在：%s" % GEN
    # 🔴 子进程必须显式继承 UTF-8：否则其 stdout 落 GBK，本器再 print 非 GB 字符即炸（check_encoding_guard 抓过）
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run([sys.executable, GEN, "--write"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    tail = [l for l in (proc.stdout or "").splitlines() if l.strip()][-2:]
    ok = proc.returncode == 0 and any("已写盘" in l or "✅" in l for l in tail)
    return ok, " | ".join(tail) if tail else "rc=%d" % proc.returncode


def main(argv):
    fix = "--fix" in argv
    quiet = "--quiet" in argv

    n, bad, total, reason = check(quiet=quiet)
    if reason == "no-target":
        print("🔴 目标不存在：%s" % TARGET)
        return 2
    if reason == "no-block":
        print("🔴 未找到索引块（%s / %s）" % (BEGIN, END))
        print("💡 修复：python tools/gen_report_index.py --write")
        return 2

    fixed = False
    if bad and fix:
        print("  🔧 索引过期 %d 条 ⇒ 先写后验：调用生成器重建…" % bad)
        ok, msg = rebuild()
        print("     生成器：%s（%s）" % ("成功" if ok else "失败", msg))
        n, bad, total, reason = check(quiet=quiet)
        fixed = ok

    flag = "✅" if bad == 0 else "⛔"
    print("=" * 88)
    print("报告章节索引校验")
    print("=" * 88)
    print("  %s 校验 %d 条，错 %d 条（报告共 %d 行）%s"
          % (flag, n, bad, total, "（--fix 已自动重建）" if fixed and bad == 0 else ""))
    if bad:
        print("  💡 修复：python tools/gen_report_index.py --write"
              "（或本器加 --fix 自动重建并复核）")
        return 3 if fix else 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
