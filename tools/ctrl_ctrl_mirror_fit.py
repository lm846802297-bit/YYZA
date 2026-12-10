#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_ctrl_mirror_fit.py —— `tools/check_ctrl_mirror_fit.py` 的阳性对照
（判据 35dh④／35ek：机器判据必须有阳性对照）

## 为什么必须做

本检查器的所有断言都是「**不**存在疑似组合」型 —— 一旦解析逻辑写错（GATE 名对不上、
FILES 正则失配、base_rc=None 检测失灵），它会**恒绿**而毫无提示。
本项目已踩过 7 次「断言恒真/恒假」的坑（判据 35dp）。

## 做法（沙箱式 · ⛔ 不碰真仓库）

把 `check_ctrl_mirror_fit.py` 复制进临时沙箱，造几个**假 ctrl + 假门禁**，逐例断言：

    A 基线（真实仓库全量副本）           ⇒ rc=0（无疑似）
    B 造「全库扫描 + 收集定义集 + 镜像面 2 + 无 base_rc」的 ctrl ⇒ rc=1 且点名它
    C 同一 ctrl 加 `base_rc=None`         ⇒ rc=0（差分式豁免生效）
    D 同一 ctrl 改成动态全库枚举 FILES     ⇒ rc=0（动态枚举豁免生效）
    E 射程塌陷（ctrl 只剩 1 个）           ⇒ rc=2（射程自检失败，不是绿）
    F 镜像面无法解析（FILES 是函数调用）    ⇒ rc=1（2026-10-21 升 gate 后即判红，判据 35pd）

用法：python tools/ctrl_ctrl_mirror_fit.py   （0＝对照成立）
"""
import io
import os
import re
import shutil
import subprocess
import sys
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rm
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(ROOT, "tools", "check_ctrl_mirror_fit.py")

# 假门禁：含 os.walk + collect_defined ⇒ 满足因子①
FAKE_GATE = '''"""fake gate for mirror-fit control"""
import os
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree
def collect_defined():
    out = set()
    for dp, dn, fn in os.walk("GAME"):
        pass
    return out
'''

# 假 ctrl 模板：GATE 指向假门禁，FILES 字面量 2 个 ⇒ 满足因子②
FAKE_CTRL = '''from ctrl_gate_common import run_control
GATE = "check_fake_walk.py"
FILES = ["YYZA/game/a.rpy", "YYZA/game/b.rpy"]
INJECTIONS = [{"rel": "YYZA/game/a.rpy", "old": "x", "new": "y"}]
EXPECT = ["boom"]
if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT))
'''


def build_sandbox(populate_real=True):
    """造沙箱：tools/ 下放检查器 + （可选）真实仓库的 ctrl/check 快照。"""
    sb = tempfile.mkdtemp(prefix="mirrorfit_")
    os.makedirs(os.path.join(sb, "tools"))
    shutil.copy2(CHECKER, os.path.join(sb, "tools", "check_ctrl_mirror_fit.py"))
    if populate_real:
        # 只复制 check_*.py / ctrl_*.py 的**文本**（够射程自检通过）
        for pat in ("check_*.py", "ctrl_*.py"):
            for p in glob_glob(os.path.join(ROOT, "tools"), pat):
                try:
                    shutil.copy2(p, os.path.join(sb, "tools", os.path.basename(p)))
                except Exception:
                    pass
    return sb


def glob_glob(d, pat):
    import glob
    return glob.glob(os.path.join(d, pat))


def run(sb, *args):
    r = subprocess.run([sys.executable,
                        os.path.join(sb, "tools", "check_ctrl_mirror_fit.py"), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       cwd=sb, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, (r.stdout or "") + (r.stderr or "")


print("=" * 96)
print("阳性对照：check_ctrl_mirror_fit.py")
print("=" * 96)

results = []


def case(label, expect_rc, sb, must_contain=None, forbidden=None):
    rc, out = run(sb, "--verbose")
    ok = (rc == expect_rc)
    if must_contain and ok:
        ok = must_contain in out
    if forbidden and ok:
        ok = forbidden not in out
    results.append((label, expect_rc, rc, ok, out))
    print("%s %-52s 期望 rc=%s 实得 %s" %
          ("PASS" if ok else "FAIL", label, expect_rc, rc))
    if not ok:
        for l in out.splitlines()[:8]:
            print("      " + l.strip()[:110])
    cleanup_safe(sb)
# ── A 基线：真实仓库全量副本 ⇒ rc=0 ──
sb = build_sandbox()
case("A 基线（真实全量副本）", 0, sb, must_contain="无疑似错配")

# ── B 造错配 ctrl ⇒ rc=1 且点名 ──
sb = build_sandbox()
io.open(os.path.join(sb, "tools", "check_fake_walk.py"), "w", encoding="utf-8").write(FAKE_GATE)
io.open(os.path.join(sb, "tools", "ctrl_fake_bad.py"), "w", encoding="utf-8").write(FAKE_CTRL)
case("B 全库扫描+收集定义+镜像2+无 base_rc ⇒ 高危", 1, sb,
     must_contain="ctrl_fake_bad.py")

# ── C 同 ctrl 加 base_rc=None ⇒ 差分式豁免 ⇒ rc=0 ──
sb = build_sandbox()
io.open(os.path.join(sb, "tools", "check_fake_walk.py"), "w", encoding="utf-8").write(FAKE_GATE)
io.open(os.path.join(sb, "tools", "ctrl_fake_bad.py"), "w", encoding="utf-8").write(
    FAKE_CTRL.replace("expect=EXPECT", "expect=EXPECT, base_rc=None"))
case("C 同 ctrl + base_rc=None ⇒ 差分式免疫", 0, sb,
     forbidden="ctrl_fake_bad.py →")

# ── D 同 ctrl 改动态全库枚举 ⇒ rc=0 ──
sb = build_sandbox()
io.open(os.path.join(sb, "tools", "check_fake_walk.py"), "w", encoding="utf-8").write(FAKE_GATE)
io.open(os.path.join(sb, "tools", "ctrl_fake_bad.py"), "w", encoding="utf-8").write(
    "def _all_rpy():\n    return []\n\n" + FAKE_CTRL.replace(
        'FILES = ["YYZA/game/a.rpy", "YYZA/game/b.rpy"]', "FILES = _all_rpy()"))
case("D 同 ctrl 改 _all_rpy() ⇒ 动态全库豁免", 0, sb,
     forbidden="ctrl_fake_bad.py →")

# ── F 镜像面无法解析 ⇒ rc=1（升 gate 后即判红；判据 35pd）──
sb = build_sandbox()
io.open(os.path.join(sb, "tools", "check_fake_walk.py"), "w", encoding="utf-8").write(FAKE_GATE)
io.open(os.path.join(sb, "tools", "ctrl_fake_unknown.py"), "w", encoding="utf-8").write(
    FAKE_CTRL.replace('FILES = ["YYZA/game/a.rpy", "YYZA/game/b.rpy"]',
                      "def _mirror():\n    return []\n\nFILES = _mirror()"))
case("F 镜像面无法解析（FILES = _mirror()）⇒ 判红", 1, sb,
     must_contain="ctrl_fake_unknown.py")

# ── E 射程塌陷 ⇒ rc=2（不是绿）──
sb = build_sandbox(populate_real=False)
case("E 射程塌陷（只有 1 个 ctrl）⇒ 射程自检失败", 2, sb,
     must_contain="射程自检失败")

print()
ok_n = sum(1 for _, _, _, ok, _ in results if ok)
print("=" * 96)
_allok = ok_n == len(results)
print("%s 阳性对照总结：%d/%d 符合期望"
      % ("PASS" if _allok else "FAIL", ok_n, len(results)))
print("=" * 96)
sys.exit(0 if _allok else 1)
