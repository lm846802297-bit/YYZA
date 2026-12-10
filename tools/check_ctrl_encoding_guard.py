# -*- coding: utf-8 -*-
"""tools/check_ctrl_encoding_guard.py ——「新建 ctrl_*.py 必须带编码护栏」机器检查（判据 35nn 机器化）。

检查逻辑：
  扫 tools/ctrl_*.py，每个文件必须在 import 段后、首个 print/write 前含
  `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` 与
  `sys.stderr.reconfigure(encoding="utf-8", errors="replace")`（try/except 允许）。

  这等价于 `tools/check_encoding_guard.py` 的「核 B」针对 ctrl_* 的子集，
  但作为独立门禁入 `game-bug-hunt` 三件套文本 ⇒ 可被「三件套」文本引用，
  且配套阳性对照证明自己能红。

退出码：0 = 全部达标 ｜ 1 = 有缺失（候选，需人工） ｜ 2 = 环境缺失
"""
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")

CTRL_PAT = re.compile(r"^ctrl_[a-z0-9_]+\.py$")

# 编码护栏判据：全文必须同时含 stdout 与 stderr reconfigure
STDOUT_RE = re.compile(r'sys\.stdout\.reconfigure\s*\(\s*encoding\s*=\s*["\']utf-8["\']\s*,\s*errors\s*=\s*["\']replace["\']\s*\)')
STDERR_RE = re.compile(r'sys\.stderr\.reconfigure\s*\(\s*encoding\s*=\s*["\']utf-8["\']\s*,\s*errors\s*=\s*["\']replace["\']\s*\)')


def has_guard(code):
    """返回 (has_stdout, has_stderr)"""
    has_out = bool(STDOUT_RE.search(code))
    has_err = bool(STDERR_RE.search(code))
    return has_out, has_err


def main():
    if not os.path.isdir(TOOLS):
        print(f"!! 目录不存在: {TOOLS}")
        return 2

    ctrl_files = [f for f in os.listdir(TOOLS) if CTRL_PAT.match(f)]
    print(f"扫描 {len(ctrl_files)} 个 ctrl_*.py")

    violators = []
    for fn in sorted(ctrl_files):
        path = os.path.join(TOOLS, fn)
        text = open(path, encoding="utf-8", errors="replace").read()
        has_out, has_err = has_guard(text)
        if not (has_out and has_err):
            violators.append((fn, has_out, has_err))

    if violators:
        print(f"\n❌ 缺编码护栏：{len(violators)} 个")
        for fn, ho, he in violators:
            miss = []
            if not ho:
                miss.append("stdout")
            if not he:
                miss.append("stderr")
            print(f"  {fn}：缺 {', '.join(miss)}")
        return 1

    print(f"\n✅ 全部 {len(ctrl_files)} 个 ctrl_*.py 均含完整编码护栏")
    return 0


if __name__ == "__main__":
    sys.exit(main())