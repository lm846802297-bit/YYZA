#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_jump_label_define.py —— `tools/check_jump_label_define.py` 的沙箱式阳性对照（判据 35fg）

⭐ 来历（2026-10-12）：`check_jump_label_define.py` 是**并行会话新登记**的门禁
   （四维度：①`jump`/`call` 引用的 label 是否存在 ②`label` 重复定义 ③`define` 重复定义
   ④tracked 脚本静态引用仅由未跟踪/被忽略文件定义的 label），
   登记后元门禁 `check_gate_controls.py` 报「有门禁无对照」（gate 66 ｜ 已覆盖 65 ｜ missing 1）
   ⇒ 本对照由 Lead 补做，令「全表覆盖」无缺口。

对照设计（只改沙箱/临时副本，⛔ 不碰真实工程）：
   ⚠️ **基线干净是本对照成立的前提**——本门禁会**全局**扫 `YYZA/game/**`，若镜像
      `script/d0_detective.rpy` 这类含跨文件 `jump`/`call` 的文件，沙箱里那些目标 label
      不存在 ⇒ 基线自带 2 条候选、rc=1（实测：`call "d0_prologue_point"`／`jump "ch1_arrive"`）。
   ⇒ ① 用 `ctrl_gate_common.run_control` 镜像 **`YYZA/game/script/week_intro_hints.rpy`**
      （40 行，纯 `label`＋`centered`＋`pause`＋`return`，**零 `jump`/`call`/`define`** ⇒ 沙箱基线天然 rc=0）。
      在副本尾追加 6 行，一次点亮维度①②③：
        · 维度① `jump ctrl_missing_label_zz`（沙箱内无该 label 定义）
        · 维度② `label ctrl_dup_label_zz:` ×2（同名 label 定义两次）
        · 维度③ `define ctrl_dup_define_zz = 1` ×2（同名 define 两次）
      ⚠️ 注入用**独一无二的 `ctrl_` 前缀**，避免与真实工程任何既有名字撞名而污染基线判定。
      ② 维度④ 需要真实 git 索引，另在 OS 临时目录 `git init` 一个最小仓库：
      `YYZA/game/main.rpy` 已跟踪、`YYZA/game/_ctrl_probe_only_zz.rpy` 被 `.gitignore` 忽略；
      基线（main 无 jump）rc=0，改写 main 为 `jump ctrl_probe_only_label_zz` 后 rc=1 且命中
      `④ untracked-def`（目标 label 在全库存在、仅未跟踪文件定义）。临时仓库自动删除。

退出码：0＝两段对照均成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败
"""
import os
import shutil
import subprocess
import sys
import tempfile

os.environ.setdefault("PYTHONIOENCODING", "utf-8")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = "check_jump_label_define.py"
TARGET = "YYZA/game/script/week_intro_hints.rpy"

INJECT = (
    "\n"
    "label ctrl_dup_label_zz:\n"
    "    jump ctrl_missing_label_zz\n"
    "label ctrl_dup_label_zz:\n"
    "    return\n"
    "define ctrl_dup_define_zz = 1\n"
    "define ctrl_dup_define_zz = 2\n"
)


def _find_git():
    exe = shutil.which("git")
    if exe:
        return exe
    for cand in (r"C:\Program Files\Git\cmd\git.exe", r"C:\Program Files\Git\bin\git.exe"):
        if os.path.isfile(cand):
            return cand
    return None


def _run_git(git, cwd, *args):
    return subprocess.run([git] + list(args), cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=30)


def run_untracked_ref_control():
    """维度④阳性对照：真实临时 git 仓库，tracked 文件跳向仅未跟踪文件定义的 label。"""
    git = _find_git()
    if not git:
        print("🔴 维度④对照无法运行：找不到 git")
        return 1

    with tempfile.TemporaryDirectory(prefix="yyza_jump_ctrl_") as td:
        os.makedirs(os.path.join(td, "tools"))
        os.makedirs(os.path.join(td, "YYZA", "game"))
        shutil.copy2(os.path.join(ROOT, "tools", GATE),
                     os.path.join(td, "tools", GATE))
        with open(os.path.join(td, ".gitignore"), "w", encoding="utf-8", newline="\n") as f:
            f.write("YYZA/game/_*.rpy\n")
        main_p = os.path.join(td, "YYZA", "game", "main.rpy")
        with open(main_p, "w", encoding="utf-8", newline="\n") as f:
            f.write("label ctrl_main_entry_zz:\n    return\n")
        with open(os.path.join(td, "YYZA", "game", "_ctrl_probe_only_zz.rpy"),
                  "w", encoding="utf-8", newline="\n") as f:
            f.write("label ctrl_probe_only_label_zz:\n    return\n")

        init = _run_git(git, td, "init", "-q")
        if init.returncode != 0:
            print("🔴 维度④对照：git init 失败：%s" % (init.stderr or "").strip()[:160])
            return 1
        add = _run_git(git, td, "add", ".gitignore", "YYZA/game/main.rpy")
        if add.returncode != 0:
            print("🔴 维度④对照：git add 失败：%s" % (add.stderr or "").strip()[:160])
            return 1

        base = subprocess.run([sys.executable, os.path.join(td, "tools", GATE)],
                              cwd=td, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=60)
        base_out = (base.stdout or "") + (base.stderr or "")
        print("=" * 92)
        print("维度④阳性对照（临时 git 仓库）：tracked main.rpy 无 jump 时基线 rc=%d" % base.returncode)
        print("=" * 92)
        if base.returncode != 0 or "维度④已检查" not in base_out:
            print("🔴 维度④基线不干净：%s" % base_out.strip()[-300:])
            return 1
        print("◈ 基线（无 jump）：rc=0 且维度④实际执行 ✅")

        with open(main_p, "w", encoding="utf-8", newline="\n") as f:
            f.write("label ctrl_main_entry_zz:\n"
                    "    jump ctrl_probe_only_label_zz\n")
        got = subprocess.run([sys.executable, os.path.join(td, "tools", GATE)],
                             cwd=td, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=60)
        out = (got.stdout or "") + (got.stderr or "")
        hit = ("④ untracked-def" in out
               and "ctrl_probe_only_label_zz" in out
               and "_ctrl_probe_only_zz.rpy" in out
               and "仅定义在未跟踪/被忽略文件" in out)
        print("① 注入 tracked jump → 仅未跟踪文件定义的 label：rc=%d ｜ 命中维度④=%s"
              % (got.returncode, "✅" if hit else "🔴"))
        if got.returncode != 1 or not hit:
            print("🔴 维度④对照不成立：%s" % out.strip()[-400:])
            return 1
        print("✅ 维度④对照成立（临时仓库已清理）")
        return 0


rc = run_control(
    gate=GATE,
    files=[TARGET],
    injections=[{"rel": TARGET, "append": INJECT}],
    expect=[
        "① jump-call",           # 维度①：`jump "ctrl_missing_label_zz" 未找到对应 label 定义`
        "② label-dup",           # 维度②：`label "ctrl_dup_label_zz" 被多次定义`
        "③ define-dup",          # 维度③：`define "ctrl_dup_define_zz" 被多次定义`
    ],
    note="镜像一个既有 script 文件；尾追加「跳不存在的 label ＋ 同名 label ×2 ＋ 同名 define ×2」"
         "⇒ 维度①②③ 各一亮；另跑维度④临时 git 仓库对照",

    base_rc=None, mut_rc_delta=1, base_allow_fail=True,)
if rc != 0:
    sys.exit(rc)
sys.exit(run_untracked_ref_control())
