#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_probe_selfproof.py —— check_probe_selfproof.py 的阳性对照（自检器）

为什么必须有它
----------------------------------------------------------------------------
判据 35st 同款纪律：**一个从来没报过红的检查器，等于没写**。
本对照在临时目录里**自造三类事故**（不碰真实仓库），逐类确认检查器能报出来，
再确认「正常探针」不被误报（阴性对照）。

三类阳性样本（对应检查器的 A / B / C 三档）
----------------------------------------------------------------------------
A. 同批结论全相反：结果文件里 ① 两条全 FAIL、② 两条全 PASS
B. 已知误用 API：源码里出现 `renpy.display.image.get_image(`
C. 探针挂 `label start:`

阴性样本（⛔ 不该报）
----------------------------------------------------------------------------
D. 全部 PASS 的正常结果
E. 只有单条 FAIL（一张图真坏、其余好的情形）⇒ 不算矛盾
F. 用 `renpy.has_image()` 的正确写法

退出码
----------------------------------------------------------------------------
0 = 对照全部符合预期（阳性全中 + 阴性全不中）
1 = 有不符合预期的项（说明检查器失效或过宽）

⚠️ 本脚本不写仓库内的任何生产文件，只在 `tempfile.mkdtemp()` 里造样本。
"""
import os
import re
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Windows 默认控制台／管道是 GBK：本器 print 里含 ✅🟡🔴 等非 GBK 字符，
# 不加护栏会在 GBK 管道下自崩（判据见 tools/check_encoding_guard.py 核 B）。
# ⚠️ 必须排在第一个非 ASCII print 之前（核 A 查的是模块级 sys 时序）。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_probe_selfproof.py")


def _run_on(root):
    """在给定临时根下跑检查器（用环境变量替根，避免改动生产代码）"""
    env = dict(os.environ)
    env["PROBE_SELFPROOF_ROOT"] = root
    r = subprocess.run(
        [sys.executable, CHECKER],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, timeout=120,
    )
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _mkroot():
    root = tempfile.mkdtemp(prefix="ctrl_probe_selfproof_")
    os.makedirs(os.path.join(root, "YYZA", "game"), exist_ok=True)
    os.makedirs(os.path.join(root, "tools"), exist_ok=True)
    return root


def case_A(out_dir):
    """同批结论全相反"""
    p = os.path.join(out_dir, "demo_probe_result.txt")
    with open(p, "w", encoding="utf-8") as f:
        # ⚠️ 必须让 ① 组**两条全 FAIL**（≥2 且全红），才是「同批结论全相反」。
        #    写成「一条 PASS 一条 FAIL」不叫矛盾 —— 那是「真有一张图坏了」的正常情形
        #    （由 case_E 阴性对照覆盖，⛔ 不该报）。
        f.write(
            "FAIL ① image 已注册：cg_a\n"
            "FAIL ① image 已注册：cg_b\n"
            "PASS ② 真机可渲染：cg_a (1920x1080)\n"
            "PASS ② 真机可渲染：cg_b (1920x1080)\n"
        )
    return p


def case_B(game_dir):
    """已知误用 API"""
    p = os.path.join(game_dir, "_demo_probe.rpy")
    with open(p, "w", encoding="utf-8") as f:
        f.write(
            "init python:\n"
            "    def chk(n):\n"
            "        return renpy.display.image.get_image(n) is not None\n"
        )
    return p


def case_C(game_dir):
    """探针挂 label start"""
    p = os.path.join(game_dir, "_demo2_probe.rpy")
    with open(p, "w", encoding="utf-8") as f:
        f.write("label start:\n    return\n")
    return p


def case_D(out_dir):
    """正常：全部 PASS"""
    p = os.path.join(out_dir, "ok_probe_result.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write(
            "PASS ① image 已注册：cg_a\n"
            "PASS ① image 已注册：cg_b\n"
            "PASS ② 真机可渲染：cg_a\n"
            "PASS ② 真机可渲染：cg_b\n"
        )
    return p


def case_E(out_dir):
    """单条 FAIL（真有一张坏图）⇒ 不该算矛盾"""
    p = os.path.join(out_dir, "single_fail_probe_result.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write(
            "FAIL ① image 已注册：cg_bad\n"
            "PASS ② 真机可渲染：cg_good\n"
        )
    return p


def case_F(game_dir):
    """正确写法：renpy.has_image"""
    p = os.path.join(game_dir, "_demo3_probe.rpy")
    with open(p, "w", encoding="utf-8") as f:
        f.write(
            "init python:\n"
            "    def chk(n):\n"
            "        return renpy.has_image(n)\n"
        )
    return p


def case_G(game_dir):
    """注释里提到错 API（沿革留档）⇒ ⛔ 不该报"""
    p = os.path.join(game_dir, "_demo4_probe.rpy")
    body = (
        "init python:\n"
        "    # 2026-10-29 修正：原用 renpy.display.image.get_image() 全 None，已改 has_image\n"
        "    def chk(n):\n"
        "        return renpy.has_image(n)\n"
    )
    with open(p, "w", encoding="utf-8") as f:
        f.write(body)
    return p


def main():
    if not os.path.exists(CHECKER):
        print("FAIL 检查器不存在：%s" % CHECKER)
        return 1

    results = []

    def expect(label, rc_and_out, want_hit):
        rc, out = rc_and_out
        hit = (rc == 1) or ("候选" in out and "🟡" in out)
        ok = (hit == want_hit)
        results.append((ok, label, rc, hit, want_hit,
                        "" if ok else out[:600]))
        print(("  ✅ " if ok else "  ❌ ") + "%s → rc=%d 命中=%s（期望命中=%s）"
              % (label, rc, hit, want_hit))

    # ---- 阳性：逐类单独造，确认都能报 ----
    print("[阳性对照] 三类事故逐类自造：")
    for name, maker, target in [
        ("A 同批判据全相反", case_A, "out"),
        ("B 误用 get_image", case_B, "game"),
        ("C 探针挂 label start", case_C, "game"),
    ]:
        root = _mkroot()
        target_dir = (os.path.join(root, "YYZA", "game") if target == "game"
                      else os.path.join(root, "tools"))
        maker(target_dir)
        expect(name, _run_on(root), True)

    # ---- 阴性：正常探针不该报 ----
    print("\n[阴性对照] 正常探针不该被误报：")
    root = _mkroot()
    gd = os.path.join(root, "YYZA", "game")
    td = os.path.join(root, "tools")
    case_D(td)
    case_F(gd)
    expect("D 全 PASS 的正常结果", _run_on(root), False)

    root = _mkroot()
    gd = os.path.join(root, "YYZA", "game")
    td = os.path.join(root, "tools")
    case_E(td)
    expect("E 单条 FAIL（真坏一张图）", _run_on(root), False)

    # G：注释里提到错 API（沿革留档）—— 本器最初按「出现即报」误伤过自己，
    #    加了注释过滤后必须确认这类不再报（否则等于逼人删掉有价值的沿革记录）。
    root = _mkroot()
    gd = os.path.join(root, "YYZA", "game")
    case_G(gd)
    expect("G 注释里提错 API（沿革留档）", _run_on(root), False)

    # 阳性计数方向说明（供人读）
    n_ok = sum(1 for r in results if r[0])
    print("\n汇总：%d/%d 项符合预期" % (n_ok, len(results)))
    for ok, label, rc, hit, want, extra in results:
        if not ok and extra:
            print("\n--- %s 的意外输出（前 600 字）---" % label)
            print(extra)

    return 0 if n_ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
