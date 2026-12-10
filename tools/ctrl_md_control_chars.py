# -*- coding: utf-8 -*-
r"""ctrl_md_control_chars.py —— 门禁 check_md_control_chars.py 的**阳性对照**（沙箱）

为什么要它：`check_md_control_chars.py` 若因编码／路径／正则漂移而**恒绿**，`run_checks` 里看不出差别
（判据 35ek／35gs：恒绿只有阳性对照能抓）。本驱动器在**沙箱副本**里注入已知控制符，
验证门禁真能报红；⛔ 绝不触碰真实 `.dsh/skills/**`、`AGENTS.md`、`MEMORY*.md`（判据 35fw）。

用法：python tools/ctrl_md_control_chars.py   （rc=0 ⇒ 对照成立）
退出码：0＝对照成立；1＝**门禁失灵**（阳性未触发＝恒绿 bug）
"""
import os
import sys

os.environ.setdefault("PYTHONIOENCODING", "utf-8")      # 判据 35hk（本器 spawn python）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control                 # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "check_md_control_chars.py"
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mirror_files():
    """⛔ 不硬编码 skill 名单——门禁的扫描面下限 MIN_FILES=15，只镜像一个会触发「扫描面异常」⇒ 基线被自己弄脏。
    故镜像**全部** SKILL.md（每份几十 KB，成本可忽略）＋ AGENTS.md。"""
    d = os.path.join(PROJ, ".dsh", "skills")
    out = []
    for name in sorted(os.listdir(d)):
        rel = ".dsh/skills/%s/SKILL.md" % name
        if os.path.isfile(os.path.join(PROJ, rel)):
            out.append(rel)
    out.append("AGENTS.md")
    return out


def main():
    files = mirror_files()
    target = ".dsh/skills/game-bug-hunt/SKILL.md"
    assert target in files, "注入目标不在镜像清单里 ⇒ 放弃（防假绿）"
    print("阳性对照：门禁 %s ｜ 镜像 %d 个输入｜注入＝在 SKILL.md 副本文末加一行含 0x1D 的正文" % (GATE, len(files)))
    rc = run_control(
        gate=GATE,
        files=files,
        injections=[{"rel": target,
                     "append": "\n实证产出 \x1dhy 控制符化石（阳性对照注入，仅沙箱）\n"}],
        expect=["控制符 0x1D", "RESULT: FAIL"],   # 门禁实际打印的文本子串（⛔ 不按行号，判据 35es②）
        base_rc=None,                            # 差分式：基线可能被并行会话的真化石弄脏
        mut_rc_delta=1,
        note="判据 35gs：控制符毁掉判据号与正则 ⇒ 门禁本身必须被注入验证；真实工程文件一字未动",
    )
    sys.exit(rc)


if __name__ == "__main__":
    main()
