#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照（沙箱）：tools/check_style_axes.py

判据命中目标：③「③D5 麦卡托差分（主动轴）」的 FAIL 行
    —— 注入＝**删掉** `script/d5_makkato.rpy` 里那行被记账的台词
       `        makkato "你问得太多了，香月君。"`（实测全文唯一）
       ⇒ 第 ~150 行 `ck("③D5 麦卡托差分（主动轴）", "你问得太多了" in d5 and "你几乎不问" in d5)`
          失配 ⇒ 门禁打印 `FAIL ③D5 麦卡托差分（主动轴） | …` 且 `ok != len(C)` ⇒ rc=1。
    ⭐ 该门禁是**按文本键记账**的回响门禁（`你问得太多了` 被两处判据共 3 个键引用）
       ⇒ 删被记账的台词行即命中（⛔ 不断言退出码，只看 FAIL 标题文本）。
    ⛔ 只改沙箱副本；真实工程文件不动。

🔴 输入镜像的坑（首版基线直接 FileNotFoundError）：
    该门禁第 12 行 `rd(rel) = io.open(os.path.join(G, rel))`，而**调用处传的是反斜杠相对路径**
    （`rd(r"systems\\action_system.rpy")`）。驱动器 `run_control(files=…)` 只会
    `os.path.join(sb, rel)` 建目录 ⇒ 若 `rel` 用**正斜杠**，沙箱里落成
    `…/YYZA/game/systems/action_system.rpy`，而门禁按反斜杠读 ⇒ 找不到。
    ✅ 正解：驱动器的 `files` 照旧传正斜杠（供它建目录/自检），另在沙箱根**自行补一份
       反斜杠命名的镜像文件**（见 `_mirror_backslash`）。⛔ 不改驱动器、⛔ 不改门禁。
"""
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control, sandbox_base  # noqa: E402
# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

GATE = "check_style_axes.py"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 🔴 判据 35je（2026-10-15）：沙箱在 OS 临时目录下（safe-delete 批量守卫白名单），
#    ⛔ 不在项目内 —— 项目内 rmtree 会被护栏按「本工具调用删除数 ≥50」拦成 SystemExit(1)。
SB = os.path.join(sandbox_base(ROOT), GATE.replace(".py", ""))

D5 = "YYZA/game/script/d5_makkato.rpy"
DEL_LINE = '        makkato "你问得太多了，香月君。"'

FILES = [
    "YYZA/game/systems/action_system.rpy",
    "YYZA/game/script/d5_makkato.rpy",
    "YYZA/game/script/d7_church.rpy",
    "YYZA/game/script/epilogue.rpy",
    "YYZA/game/script/d6_kagamigi.rpy",
    "YYZA/game/script/d3_amine.rpy",
    "YYZA/game/script/d4_sizuma.rpy",
    "YYZA/game/script/manor.rpy",
    "YYZA/game/script/d1_arrival.rpy",
    "YYZA/game/script/d1b_ch3.rpy",
    "YYZA/game/script/d2_encounter.rpy",
    "YYZA/game/script/d8_l4_reveal.rpy",
    "YYZA/game/screens/action_review.rpy",
    "YYZA/game/systems/notebook_3d.rpy",
]

# 删「台词行 + 换行」整行（锚点实测全文唯一）
INJECTIONS = [{"rel": D5, "old": DEL_LINE + "\n", "new": ""}]

EXPECT = ["FAIL ③D5 麦卡托差分（主动轴）"]


def _preclean():
    p = SB
    for _ in range(5):
        shutil.rmtree(p, ignore_errors=True)
        if not os.path.exists(p):
            return True
        time.sleep(0.4)
    print("\U0001f534 残留沙箱无法清理：%s" % p)
    return False


def _mirror_backslash():
    """门禁用**反斜杠**相对路径读盘 ⇒ 在沙箱根补一份「反斜杠命名」的镜像。

    做法：对每个 `a/b/c.rpy` 在沙箱里建目录 `a/b/` 并写文件 `a/b/c.rpy`
    （加一份 `a/b\\c.rpy` 形态的副本，使 `os.path.join(G, 'a\\\\b\\\\c.rpy')` 也能读到）。
    """
    n = 0
    for rel in FILES:
        src = os.path.join(ROOT, rel.replace("/", os.sep))
        bs_rel = rel.replace("/", "\\")
        dst = os.path.join(SB, bs_rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        n += 1
    return n


if __name__ == "__main__":
    if not _preclean():
        sys.exit(1)
    print("\u2139\ufe0f  预镜像（反斜杠形态）%d 个输入 ⇒ %s" % (_mirror_backslash(), SB))
    try:
        _rc = run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                          expect=EXPECT, mut_rc=None,
                          note="删除被记账的 D5 差分台词行")
    except (PermissionError, FileNotFoundError, OSError) as _e:
        print("\U0001f534 驱动器抛异常：%s" % _e)
        _rc = 1
    if _rc != 0:
        # 诊断模式（仅在对照未成立时触发）：驱动器已清沙箱 ⇒ 重铺一份再直接跑门禁，
        # 打印**完整** traceback（驱动器只印末 4 行、且每行截 110 字）。
        import subprocess
        shutil.rmtree(SB, ignore_errors=True)
        os.makedirs(os.path.join(SB, "tools"), exist_ok=True)
        shutil.copy2(os.path.join(ROOT, "tools", GATE), os.path.join(SB, "tools", GATE))
        _mirror_backslash()
        r = subprocess.run([sys.executable, os.path.join(SB, "tools", GATE)],
                           cwd=SB, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        print("---- 沙箱内直接重跑 rc=%s ----" % r.returncode)
        print((r.stdout or "")[-1500:])
        print((r.stderr or "")[-1500:])
        shutil.rmtree(SB, ignore_errors=True)
    sys.exit(_rc)
