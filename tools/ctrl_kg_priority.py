# -*- coding: utf-8 -*-
"""ctrl_kg_priority.py —— `tools/check_kg_priority.py` 的阳性对照（2026-10-15 新建）

对照手法（⛔ 不碰真实工程文件）：把两个输入（KG 数据表 ＋ 阈值来源探针）镜像进沙箱，
在沙箱内把 `KG_makkato_009` 的 `"priority": 60` 改回 **41**（＝本轮 `f5f59f4d` 修掉的那个
真缺陷形态）⇒ 门禁必须由「无违规」变红且点名该 id。

🔴 EOL 坑（2026-10-15 实证）：`brain_knowledge.rpy` 是 **CRLF**（1527 个 CRLF／0 裸 LF），
   注入串若用 `\n` 写成三行块 ⇒ 沙箱副本命中 **0** 次（对照直接报「锚点命中 0 次」）。
   故此处 EOL 由真实文件运行时探测，并在注入前**自断言锚点恰好 1 次**。

判据：**差分式**（base_rc=None ＋ mut_rc_delta=1 ＋ base_allow_fail=True）——
并行会话随时可能在真实表里新增/修掉 `<下限` 条目，绝对 rc 会让对照「基线不干净」假红。

用法：python tools/ctrl_kg_priority.py
退出码：0 ＝ 对照成立。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # 判据 35hk：spawn 子进程须显式 UTF-8
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = "check_kg_priority.py"
KG = "YYZA/game/systems/ai_brain/brain_knowledge.rpy"
PROBE = "tests/_iwin_probe.py"

A_NOTE = '"locked_note": "（麦卡托转动着拐杖，没有立刻回答。）",'   # 全表唯一锚点
A_INS = '"insert": "before_discipline",'
A_PRI = '"priority": 60,'


def build():
    """按**真实文件的行尾**构造注入串（⛔ 别硬写 LF）。返回 (old, new)；自断言失败给 (None, None)。"""
    raw = open(os.path.join(ROOT, KG), "rb").read()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8")
    old = eol.join([A_NOTE, "            " + A_INS, "            " + A_PRI])
    new = old.replace(A_PRI, '"priority": 41,')
    n = text.count(old)
    print("  锚点自断言：%s 命中 %d 次（须 1；eol=%r）" % ("OK" if n == 1 else "🔴", n, eol))
    if n != 1:
        return None, None
    return old, new


def main():
    old, new = build()
    if old is None:
        return 1
    rc1 = run_control(
        GATE,
        files=[KG, PROBE],
        injections=[{"rel": KG, "old": old, "new": new, "count": 1}],
        expect=["RESULT: FAIL", "id=KG_makkato_009 priority=41 < 50"],
        base_rc=None, mut_rc_delta=1, base_allow_fail=True,
        note="注入 KG_makkato_009 priority 60→41（本轮真缺陷形态）⇒ 门禁须点名该 id 并变红",
    )

    # 🔴 2026-10-26（判据 29ey·补 · 普查 §三·4／§三·5）：
    #   ① 把某条的 `"priority"` 键名写坏 ⇒ 该条**永不参与下限检查**（旧器静默漏检一整条）
    #      ⇒ 新判据「id 数 ≠ priority 数」必须红。
    rc2 = run_control(
        GATE,
        files=[KG, PROBE],
        injections=[{"rel": KG, "old": old,
                     "new": old.replace(A_PRI, '"prio": 60,'), "count": 1}],
        expect=["id 数（101）≠ priority 数（100）"],
        base_rc=None, mut_rc_delta=1, base_allow_fail=True,
        note="键名写坏（priority→prio）⇒ 新判据「id 数 == priority 数」须红",
    )

    #   ② 某条 id **形态**写坏（三位号少一位）⇒ `scan_text` 的「最近上文 id」归属仍能抓到它，
    #      但形态判据必须红。
    #      ⚠️ 2026-10-26 实测辨析：若把 id 写成**含连字符**（`KG-makkato-009`），`ID_RE`
    #      （`[A-Za-z0-9_]+`）干脆抓不到它 ⇒ 先触发的是「id 数 ≠ priority 数」那条；
    #      ⇒ 「形态」与「字符集」是**两条互补判据**，本注入专测形态那一条。
    rc3 = run_control(
        GATE,
        files=[KG, PROBE],
        injections=[{"rel": KG, "old": '"id": "KG_makkato_009"',
                     "new": '"id": "KG_makkato_9"', "count": 1}],
        expect=["id 形态不合 `KG_<组>_<三位号>`"],
        base_rc=None, mut_rc_delta=1, base_allow_fail=True,
        note="id 形态写坏（三位号→一位）⇒ 新判据「id 形态合规」须红",
    )
    return rc1 or rc2 or rc3


if __name__ == "__main__":
    sys.exit(main())
