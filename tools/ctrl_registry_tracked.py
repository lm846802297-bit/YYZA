#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/ctrl_registry_tracked.py —— **阳性对照**：`tools/check_registry_tracked.py`

## 对照什么（差分式·临时 git 仓库）

真实仓库基线**自带候选**（2026-10-15 时点＝check_dialogue_speaker_defined.py 未入库）⇒
硬编码 base_rc=0 会**每天假红**（同 35ft／35gf：治对照假红在调用层，⛔ 改 base_rc=0）。
⇒ 本对照在 **OS 临时目录**下自建迷你 git 仓库（`git init`），自己控制基线干净度：

  相1 正向：登记表 + 登记件 + 配对件**全部入库** ⇒ rc=0（基线干净）
  相2 反向：登记表**追加**一条未入库条目 ⇒ Δ=+1（「登记 ≠ 入库」链路灵敏）
  相3 反向：登记件入库而其**惯例配对件** ctrl_X.py 未入库 ⇒ Δ=+1（vfx_wiring 形态）
  相4 反向：全部入库（基线归零）后，把某条的 `mirror_review.baselines` 指向**不存在的文件**
        ⇒ rc=1（MISSING 面；2026-10-29 加 · 主人 m02087 第③条。这一面相治的是
        「gate 的约束文件被搬走 ⇒ gate 从 rc=0 静默退化成 rc=2 review」那类隐形降级）

**迷你登记表条目数 < 50** ⇒ 本器显式传 `--root` 且运行路径 `min_entries=1` 放宽下限
（⛔ 真实运行不走此路径——护栏语义不变，见 check() 内注释）。

⛔ 绝不触碰真实工程文件（真实仓库零 git 调用）；沙箱用完即删。
"""
import os
import sys

# 🔴 35hk：本文件会 print ⛔／✅（GBK 编不出）⇒ 无护栏则 UnicodeEncodeError 自崩
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_registry_tracked import check, rmtree_safe  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "check_registry_tracked.py"
SBASE = os.path.join(os.environ.get("TEMP", os.path.expanduser("~/tmp")),
                     "st_ctrl_registry_tracked_%s" % str(os.getpid()))


def _run_phase(base, expect_rc, label):
    rc = check(base, min_entries=1)  # 迷你登记表 ⇒ 显式放宽下限（仅对照路径）
    hit = (rc == expect_rc)
    print("   %s %s：rc=%d（期望 %d）" % ("✅" if hit else "⛔", label, rc, expect_rc))
    return rc, hit


def main():
    import io
    import subprocess
    import time
    # ⓪ 前置：真实仓库当前状态只打印不判定（差分式与真实仓库是否干净解耦）
    print("=" * 92)
    print("阳性对照（临时 git 仓库）：%s ｜ ⛔ 未触碰真实工程文件（真实仓库零 git 调用）" % GATE)
    print("=" * 92)

    for _ in range(3):
        if not os.path.exists(SBASE):
            break
        rmtree_safe(SBASE)
        time.sleep(0.3)
    if os.path.exists(SBASE):
        print("⛔ 沙箱无法清理：%s" % SBASE)
        return 1
    try:
        os.makedirs(os.path.join(SBASE, "tools"))
    except OSError as e:
        print("⛔ 沙箱无法创建：%s" % e)
        return 1

    REG = '{"checkers": [{"file": "check_a.py", "kind": "gate", "ok_rc": [0], "review_rc": [1], "desc": "a"}]}'
    REG_PLUS = ('{"checkers": [{"file": "check_a.py", "kind": "gate", "ok_rc": [0], "review_rc": [1], "desc": "a"},'
                ' {"file": "check_b.py", "kind": "gate", "ok_rc": [0], "review_rc": [1], "desc": "b"}]}')

    def w(rel, s):
        io.open(os.path.join(SBASE, rel), "w", encoding="utf-8", newline="\n").write(s)

    def git(*a):
        return subprocess.run(["git"] + list(a), cwd=SBASE, capture_output=True)

    w("tools/check_a.py", "# a\n")
    w("tools/ctrl_a.py", "# ctrl of a\n")
    w("tools/check_b.py", "# b\n")
    w(REG_REL_PLACEHOLDER := "tools/checkers.json", REG)
    git("init", "-q")
    git("config", "user.email", "ctrl@example.invalid")
    git("config", "user.name", "ctrl")

    results = []
    try:
        # ── 相1 正向：登记表 + 登记件 + 配对件全部入库 ⇒ rc=0（基线干净）──
        git("add", "tools/checkers.json", "tools/check_a.py", "tools/ctrl_a.py")
        git("commit", "-q", "-m", "phase1 all in")
        rc, hit = _run_phase(SBASE, 0, "相1 正向·全入库")
        results.append(hit)

        # ── 相2 反向：登记表追加 check_b.py（磁盘在、未 add）⇒ Δ=+1 ──
        w("tools/checkers.json", REG_PLUS)
        rc2, hit2 = _run_phase(SBASE, 1, "相2 反向·登记未入库")
        results.append(hit2 and (rc2 - rc) == +1)

        # ── 相3 反向：先把 check_b 入库归零基线，再注入未入库的配对件 ctrl_b ⇒ Δ=+1 ──
        git("add", "tools/checkers.json", "tools/check_b.py")
        git("commit", "-q", "-m", "phase3 commit check_b only")
        rc0, hit0 = _run_phase(SBASE, 0, "相3 前·基线归零")
        results.append(hit0)
        w("tools/ctrl_b.py", "# ctrl of b\n")
        rc3, hit3 = _run_phase(SBASE, 1, "相3 反向·配对件未入库")
        results.append(hit3 and (rc3 - rc0) == +1)

        # ── 相4 反向：全部入库归零后，`mirror_review.baselines` 指向不存在的文件 ⇒ Δ=+1 ──
        git("add", "tools/ctrl_b.py")
        git("commit", "-q", "-m", "phase4 commit ctrl_b")
        rc0b, hit0b = _run_phase(SBASE, 0, "相4 前·基线归零")
        results.append(hit0b)
        REG_MISSING = ('{"checkers": [{"file": "check_a.py", "kind": "gate", "ok_rc": [0],'
                       ' "review_rc": [1], "desc": "a", "mirror_review":'
                       ' {"verdict": "harmless", "ctrl": "ctrl_a.py",'
                       ' "baselines": ["tools/no_such_baseline.json"]}}]}')
        w("tools/checkers.json", REG_MISSING)
        rc4, hit4 = _run_phase(SBASE, 1, "相4 反向·登记指向空气")
        results.append(hit4 and (rc4 - rc0b) == +1)
    finally:
        cleaned = rmtree_safe(SBASE)

    n_ok = sum(1 for x in results if x)
    print("对照成立：%d/%d 相" % (n_ok, len(results))
          + (" ｜ 沙箱已清理" if cleaned else " ｜ ⛔ 沙箱残留"))
    return 0 if n_ok == len(results) and cleaned else 1


if __name__ == "__main__":
    sys.exit(main())
