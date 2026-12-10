#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：解答卡字段键一致性门禁 check_solution_card_keys.py（判据 35ek/35fh/35ko）。

对照内容：把消费侧 `hypothesis_system.rpy` 里**一处** `_card.get("fam", "")`
改回历史 bug 形态 `_card.get("family", "")`
⇒ 门禁应发现「读的键 `family` 生成器不产出」⇒ rc 由 0 变 1。

⛔ 差分式（判据 35ft）：基线在沙箱内即时取，⛔ 不写死 base_rc=0
   —— 这样即使基线某天被弄脏，本对照也比的是「注入前后的 Δ」而非绝对值。
"""
import io
import os
import re
import subprocess
import sys
import tempfile

# 🔴 35hk：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统控制台编码
#    （中文 Windows = cp936/GBK），门禁里的 ✅/⛔ 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GATE = "check_solution_card_keys.py"
SYS_REL = os.path.join("YYZA", "game", "systems", "hypothesis_system.rpy")
CARDS_REL = os.path.join("YYZA", "game", "data", "solution_cards.rpy")

# 注入锚点：hs_mirror_get（:1890）里那两行——
#   单行形态 `_fam = _card.get("fam", "")` 在文件里出现 3 次（:392/:1655/:1890），
#   ⛔ 只匹配缩进 8 空格的那行仍不唯一（12 空格的行包含它作为子串）
#   ⇒ 锚点必须**带上紧跟的下一行** `        if not _case:` 且按**整行**锚定（re.M 的 ^…$）。
OLD_RE = re.compile(r'(?m)^        _fam = _card\.get\("fam", ""\)\n        if not _case:$')
NEW = '        _fam = _card.get("family", "")\n        if not _case:'


def _build_sandbox(dst):
    """把两个目标文件按相对路径复制进沙箱（门禁按 ROOT 上溯定位 ⇒ 沙箱内即沙箱副本）。"""
    for rel in (SYS_REL, CARDS_REL):
        src = os.path.join(ROOT, rel)
        out = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        io.open(out, "wb").write(io.open(src, "rb").read())
    # 门禁脚本本身也复制进去（它按 __file__ 上溯 ROOT）
    io.open(os.path.join(dst, "tools", GATE), "wb").write(
        io.open(os.path.join(HERE, GATE), "rb").read())


def _run(dst):
    p = subprocess.run([sys.executable, os.path.join(dst, "tools", GATE)],
                       cwd=dst, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    with tempfile.TemporaryDirectory(prefix="ctrl_cardkeys_") as tmp:
        dst = os.path.join(tmp, "repo")
        os.makedirs(os.path.join(dst, "tools"))
        _build_sandbox(dst)

        base_rc, base_out = _run(dst)
        print("[基线] rc=%s" % base_rc)

        # 注入：把 fam 改回 family
        sys_path = os.path.join(dst, SYS_REL)
        text = io.open(sys_path, encoding="utf-8").read()
        if len(OLD_RE.findall(text)) != 1:
            print("❌ 锚点不唯一/不存在（count=%d）⇒ 对照空转，⛔ 这不是通过"
                  % len(OLD_RE.findall(text)))
            return 2
        io.open(sys_path, "w", encoding="utf-8", newline="").write(OLD_RE.sub(NEW, text))

        mut_rc, mut_out = _run(dst)
        print("[注入后] rc=%s" % mut_rc)
        for line in mut_out.splitlines():
            if line.startswith("❌"):
                print("   " + line)

        print("-" * 70)
        ok = (mut_rc - base_rc) >= 1 and "family" in mut_out
        if ok:
            print("✅ 对照成立：注入 `family` 后 rc 由 %s 变为 %s（Δ=+%d），门禁能红"
                  % (base_rc, mut_rc, mut_rc - base_rc))
            return 0
        print("❌ 对照失效：base_rc=%s mut_rc=%s —— ⛔ 门禁打不红＝恒绿摆设"
              % (base_rc, mut_rc))
        print(mut_out[-800:])
        return 1


if __name__ == "__main__":
    sys.exit(main())
