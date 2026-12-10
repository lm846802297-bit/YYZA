# -*- coding: utf-8 -*-
"""
ctrl_branch_expand2.py —— check_branch_expand2 的阳性对照。

往真实剧本注入 3 类违规再还原，验证检查器真会红（判据 35ek：注入未命中≠门禁查过）：
  A 删掉 register_bad_end("<id>") 记账 → ②红（抽 D1）
  B 删 ENDING_BAD_LINE 的 "<id>" 条目 → ③文案红（抽 D2）
  C 文案塞出戏词「结局」→ ④红（抽 D3僵局）
自愈：每次运行开头先按 journal 字节还原（SIGKILL 拦不住下一轮自愈，判据 35uq）。
"""
import io
import os

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
import re
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")
P_END = os.path.join(G, "script", "endings.rpy")
CHK = os.path.join(ROOT, "tools", "check_branch_expand2.py")


def rd(p):
    with io.open(p, "rb") as f:
        return f.read()


def wr(p, b):
    with io.open(p, "wb") as f:
        f.write(b)


def run_chk():
    r = subprocess.run([sys.executable, CHK], capture_output=True, encoding="utf-8", errors="replace")
    return (r.stdout or "") + (r.stderr or "")


# 注入样本：(剧本相对路径, 剧本字节, endings 字节或 None)
SAMPLES = [
    ("A删记账-D1", os.path.join(G, "script", "d1_branch_arrive.rpy"),
     lambda b: b.replace(b'register_bad_end("d1_arrive_threshold")', b'pass  # INJECT_A')),
    ("B删文案-D2", None,
     lambda b: re.sub(rb'\s*"d2_morning_empty":\s*_p\("""[^"]*"""\),', b"", b, count=1)),
    ("C出戏词-D3僵局", None,
     lambda b: b.replace("那段话没有人接下去".encode("utf-8"), "那段话没有人接下去。结局达成。".encode("utf-8"), 1)),
]


def main():
    end_bytes = rd(P_END)
    d1_path = os.path.join(G, "script", "d1_branch_arrive.rpy")
    d1_bytes = rd(d1_path)
    fails = []

    def restore():
        wr(P_END, end_bytes)
        wr(d1_path, d1_bytes)

    restore()

    # A 删记账
    try:
        wr(d1_path, SAMPLES[0][2](d1_bytes))
        out = run_chk()
        if "②d1_arrive_threshold 走 register_bad_end" not in out or "FAIL" not in out:
            fails.append("A 删记账未被抓")
    finally:
        restore()

    # B 删文案
    try:
        wr(P_END, SAMPLES[1][2](end_bytes))
        out = run_chk()
        if "③d2_morning_empty 文案在 ENDING_BAD_LINE" not in out or "FAIL" not in out:
            fails.append("B 删文案未被抓")
    finally:
        restore()

    # C 出戏词
    try:
        wr(P_END, SAMPLES[2][2](end_bytes))
        out = run_chk()
        if "④d3_deadlock_stuck 文案守宪法" not in out or "FAIL" not in out:
            fails.append("C 出戏词未被抓")
    finally:
        restore()

    # 还原核验
    if rd(P_END) != end_bytes or rd(d1_path) != d1_bytes:
        fails.append("还原失败（字节不一致）")

    if fails:
        print("对照未全命中：%s" % fails)
        return 1
    print("对照成立：三类注入均被 check_branch_expand2 抓到，且已还原（字节一致）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
