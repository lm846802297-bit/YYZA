#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ctrl_ui_nongoal.py —— `check_ui_nongoal.py` 的阳性对照（沙箱假工程，2026-10-23 立）

每例都在 `tempfile.mkdtemp()` 建一个最小假仓库，跑「被测门禁 + --root 沙箱」，
断言 rc 与关键输出 ⇒ 证明门禁**能红也能绿**（⛔ 恒绿的门禁等于没有）。

| 例 | 造法 | 期望 |
|:--:|---|---|
| A | 基线：§9.1 有 6 条 ❌，其中一行写 `icon_fake_*`；UI 目录只有无关图 `icon_clue_h.png` | rc=0 |
| B | 通配违规：A ＋ 放 `icon_fake_1.png` | rc=1，输出点名 `icon_fake_1.png` |
| C | 精确名违规：行里写 `` `icon_fake_exact` ``，放 `icon_fake_exact.png` | rc=1 |
| D | 权威文档缺失 | rc=2（射程自检） |
| E | §9.1 ❌ 行只有 3 条（< MIN_ROWS 5） | rc=2 |
| F | UI 目录缺失 | rc=2 |

⚠️ 每例独立 tempdir（⛔ 复用会让上一例的残留污染下一例，同 `ctrl_bg_stock_dangling.py` 的教训）。
⚠️ 生效范围只到 `--root` 沙箱：真仓文件一个字节都不动（本对照不写盘到仓库）。

用法：`python tools/ctrl_ui_nongoal.py`　退出码 0 = 全部通过
"""

import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    os.environ.setdefault("PYTHONUTF8", "1")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(HERE, "check_ui_nongoal.py")
DOC_REL = os.path.join("design", "art-bible", "v3.6_phase4_UI总设计_20260912.md")
UI_REL = os.path.join("YYZA", "game", "images", "ui")

# 六条 ❌ 行；第一条带通配 token，其余为占位（保证 ≥ MIN_ROWS）
DOC_TMPL = """# 假 UI 权威文档（对照件专用）

## §9 Non-goals（刻意不做清单）

### 9.1 不做清单

| 品类典型系统 | 状态 | 项目内实际承担者 | 不做理由 |
|---|:--:|---|---|
| 背包 / 物品栏 | ❌ 不做 | — | 假理由 |
| 测试图标（`icon_fake_*`） | ❌ 不做 | — | 假理由：通配 token |
| 独立地图系统 | ❌ 不做 | 手帐·时间轴 | 假理由 |
| 技能 / 状态 | ❌ 不做 | — | 假理由 |
| 成就系统 | ❌ 不做 | — | 假理由 |
| per-chapter 图标 | ❌ 不做 | 章节页 | 假理由 |

### 9.2 已做对照

| 品类 | 状态 | 承担者 |
|---|---|---|
| 线索图标 | ✅ 已列 | `icon_clue_h` |
"""

DOC_EXACT = DOC_TMPL.replace("| 测试图标（`icon_fake_*`） |", "| 测试图标（`icon_fake_exact`） |")

PASS = []
FAIL = []


def build_root(doc_text=None, ui_files=("icon_clue_h.png",), with_doc=True, with_ui=True):
    root = tempfile.mkdtemp(prefix="ctrl_ui_nongoal_")
    if with_doc:
        p = os.path.join(root, DOC_REL)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as fh:
            fh.write(doc_text if doc_text is not None else DOC_TMPL)
    if with_ui:
        d = os.path.join(root, UI_REL, "icons")
        os.makedirs(d, exist_ok=True)
        for fn in ui_files:
            with open(os.path.join(d, fn), "wb") as fh:
                fh.write(b"\x89PNG\r\n\x1a\n")   # 门禁只看文件名，不看内容
    return root


def run_gate(root):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    cp = subprocess.run(
        [sys.executable, GATE, "--root", root],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    return cp.returncode, (cp.stdout or "") + (cp.stderr or "")


def check(name, rc, out, want_rc, must=None, must_not=None):
    ok = True
    why = []
    if rc != want_rc:
        ok = False
        why.append("rc=%d，期望 %d" % (rc, want_rc))
    for s in (must or ()):
        if s not in out:
            ok = False
            why.append("输出缺 %r" % s)
    for s in (must_not or ()):
        if s in out:
            ok = False
            why.append("输出不该含 %r" % s)
    if ok:
        PASS.append(name)
        print("  ✅ %s" % name)
    else:
        FAIL.append((name, "; ".join(why), out))
        print("  ❌ %s ⇒ %s" % (name, "; ".join(why)))


def main():
    print("被测门禁：%s" % GATE)
    print("阳性对照：%d 例\n" % 6)

    cases = []

    # A 基线（应绿）
    r = build_root()
    cases.append(("A 基线：清单 ❌ 与目录无冲突", r, 0, None, None))
    # B 通配违规
    r = build_root(ui_files=("icon_clue_h.png", "icon_fake_1.png"))
    cases.append(("B 通配违规：icon_fake_* 命中 icon_fake_1.png", r, 1,
                  ["icon_fake_1.png", "RESULT: FAIL"], None))
    # C 精确名违规
    r = build_root(doc_text=DOC_EXACT, ui_files=("icon_fake_exact.png",))
    cases.append(("C 精确名违规：icon_fake_exact.png", r, 1,
                  ["icon_fake_exact.png"], None))
    # D 文档缺失
    r = build_root(with_doc=False)
    cases.append(("D 射程自检：权威文档缺失", r, 2, ["射程自检失败"], []))
    # E ❌ 行不足
    few = DOC_TMPL.replace(
        "| 独立地图系统 | ❌ 不做 | 手帐·时间轴 | 假理由 |\n"
        "| 技能 / 状态 | ❌ 不做 | — | 假理由 |\n"
        "| 成就系统 | ❌ 不做 | — | 假理由 |\n"
        "| per-chapter 图标 | ❌ 不做 | 章节页 | 假理由 |\n", "")
    r = build_root(doc_text=few)
    cases.append(("E 射程自检：§9.1 ❌ 行不足", r, 2, ["射程自检失败"], []))
    # F UI 目录缺失
    r = build_root(with_ui=False)
    cases.append(("F 射程自检：UI 目录缺失", r, 2, ["射程自检失败"], []))

    try:
        for name, root, want_rc, must, must_not in cases:
            rc, out = run_gate(root)
            print("例 %s" % name)
            for ln in out.strip().splitlines()[:6]:
                print("    | %s" % ln)
            check(name, rc, out, want_rc, must, must_not)
            print("")
    finally:
        for _n, root, _rc, _m, _mn in cases:
            shutil.rmtree(root, ignore_errors=True)

    print("汇总：PASS=%d FAIL=%d" % (len(PASS), len(FAIL)))
    if FAIL:
        for name, why, out in FAIL:
            print("\n---- 失败：%s ----\n%s" % (name, why))
            print(out[-1200:])
        return 1
    print("✅ 全部阳性对照通过（门禁能红能绿，且射程自检生效）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
