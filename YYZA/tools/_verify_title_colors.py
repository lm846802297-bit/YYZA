# -*- coding: utf-8 -*-
"""一次性驱动：mm 模式真机验证标题界面按钮颜色（2026-09-18 v3 定稿）。

要点：
  1. 探针 _ui_shot_probe.rpy 的 _OUT_DIR 是【项目根 tools\】而非 YYZA\tools\。
  2. YYZA_SHOT_MODE 必须在启动子进程【之前】写入 env。
  3. 子进程 stdout 捕获。
  4. ⚠ 不做窗口 SetForegroundWindow：实测拉前台后游戏帧循环冻结、探针截图全超时
     （02:59 轮复现）。hover 像素验证受此环境限制放弃，hover 交互机制以 09-16
     真机 4 项 PASS + 本轮 gui token 直读（hover_color=#f3e2bc）为证。

跑完打印：三张截图稳定状态 + 探针日志尾部（含 gui token 直读值）。
"""
import os
import time
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent  # 项目根（副本）
PROJ = ROOT / "YYZA"
TOOLS = ROOT / "tools"  # ← 探针真实输出目录（root tools）
RENPY = Path(r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe")

SHOT1 = TOOLS / "_shot_mm.png"
SHOT2 = TOOLS / "_shot_mm2.png"
SHOT_HOVER = TOOLS / "_shot_mm_hover.png"
LOG = TOOLS / "_shot_probe.log"

for f in (SHOT1, SHOT2, SHOT_HOVER, LOG):
    if f.exists():
        f.unlink()
print("旧证据已清")


def wait_stable(p, timeout):
    t0 = time.time()
    last = -1
    stable = 0
    while time.time() - t0 < timeout:
        if p.exists():
            sz = p.stat().st_size
            if sz == last and sz > 0:
                stable += 1
                if stable >= 3:
                    return True
            else:
                stable = 0
                last = sz
        time.sleep(0.5)
    return False


env = os.environ.copy()
env["YYZA_SHOT_MODE"] = "mm"  # 启动前设置

print("启动引擎（mm 模式）...")
LOG_STDOUT = Path(__file__).with_name("_verify_title_colors.stdout.log")
_stdout_fh = open(LOG_STDOUT, "w", encoding="utf-8")
proc = subprocess.Popen(
    [str(RENPY), str(PROJ), "run"],
    cwd=str(PROJ),
    env=env,
    stdout=_stdout_fh,
    stderr=subprocess.STDOUT,
    text=True,
    encoding="utf-8",
    errors="replace",
)
try:
    ok1 = wait_stable(SHOT1, 150)
    ok2 = wait_stable(SHOT2, 60) if not ok1 else True
    okh = wait_stable(SHOT_HOVER, 60)
    print(f"shot1={ok1}  shot2={ok2}  hover={okh}")
    time.sleep(3)
finally:
    proc.terminate()
    time.sleep(2)
    try:
        _stdout_fh.close()
        out = LOG_STDOUT.read_text(encoding="utf-8", errors="replace") if LOG_STDOUT.exists() else ""
        tail = "\n".join(out.splitlines()[-8:]) if out.strip() else "(stdout 空)"
    except Exception as e:
        tail = f"(stdout 读取失败 {e!r})"
    print("--- 引擎 stdout 尾部 ---")
    print(tail)

print()
print("--- 探针日志尾部（gui token 直读） ---")
if LOG.exists():
    for line in LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]:
        print(line)
else:
    print("(无 _shot_probe.log)")
