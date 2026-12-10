#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/ctrl_py_static.py —— `tools/check_py_static.py` 的阳性对照（判据 35u / 35pe）

为什么需要它（项目惯例：**新器必配 `ctrl_*`**）：
  筛查器的价值全在「红得起来 ＋ 绿得可信」。只跑 `check_py_static.py` 看到 rc=0，
  可能只是**它根本不会报**（恒绿），也可能是扫描面扫空了——两者都无法自证。
  本对照在 `tempfile.mkdtemp()` 里造已知好坏的样本，让被检器扫那个临时目录，
  **断言坏样本全部被抓、好样本不误伤**，从而把「器有效」变成可重复的机器结论。

四段对照（全绿才算对照成立）：
  ① 混合样本（3 坏 ＋ 1 好）⇒ 期望 rc=1；三个坏样本各自被**点名**且规则码对得上
     ①-a 引用未定义名          → 必须命中 F821
     ①-b 同名函数定义两次      → 必须命中 F811
     ①-c 字面量重复键 `(1, 1)` → 必须命中 F601
     ①-d 好样本 ⛔ 不得出现在命中明细里（零假阳性）
  ② 只放好样本 ⇒ 期望 rc=0（防「只会红不会绿」的器）
  ③ 混合样本 ＋ `--quiet` ⇒ 期望 rc=1 且**明细不出**（只留汇总计数）
  ④ 空目录 ⇒ 期望 rc=2「没查到」（⛔ 不是违规、⛔ 不是环境不满足）

⛔ 本对照不写仓库内任何文件：样本全在 tempfile 临时目录里，跑完即删。
⛔ 本对照不依赖被检器的默认扫描面：一律用 `--target <临时目录>` 指定。

退出码：0＝对照成立 ｜ 1＝对照不成立 ｜ 3＝环境不满足（找不到 ruff —— 判据 35st，⛔ 不是违规）
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

# 核 D（check_encoding_guard）：spawn python 的父进程必须给子进程 UTF-8 环境
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(HERE, "check_py_static.py")

# (样本文件名, 内容, 期望命中的规则码；None ＝ 好样本)
SAMPLES = (
    (
        "bad_f821_undefined.py",
        "def compute():\n"
        "    return undefined_name_xyz + 1\n",
        "F821",
    ),
    (
        "bad_f811_redef.py",
        "def duplicate_name():\n"
        "    return 1\n"
        "\n"
        "\n"
        "def duplicate_name():\n"
        "    return 2\n",
        "F811",
    ),
    (
        "bad_f601_dup_key.py",
        "CONFIG = {\n"
        '    (1, 1): "a",\n'
        '    (1, 1): "b",\n'
        "}\n",
        "F601",
    ),
    (
        "good_clean.py",
        "import os\n"
        "import sys\n"
        "\n"
        "\n"
        "def greet(name):\n"
        '    if name in ("alpha", "beta"):\n'
        '        return "hi " + name\n'
        '    return "hi"\n'
        "\n"
        "\n"
        'if __name__ == "__main__":\n'
        '    sys.stdout.write(greet(os.environ.get("USER", "alpha")))\n',
        None,
    ),
)

GOOD_NAME = "good_clean.py"
TIMEOUT_S = 300


def _write_samples(tmpdir, only_good=False):
    for name, text, code in SAMPLES:
        if only_good and code is not None:
            continue
        path = os.path.join(tmpdir, name)
        with io.open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def _run_checker(target, extra=()):
    """跑被检器。返回 (rc, stdout)。"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    r = subprocess.run(
        [sys.executable, MAIN, "--target", target] + list(extra),
        cwd=target, capture_output=True, text=True,
        encoding="utf-8", errors="replace", env=env, timeout=TIMEOUT_S,
    )
    return r.returncode, r.stdout


def _detail_lines(out):
    """命中明细行（形如 `xxx.py:12:F821: 消息`）。"""
    keep = []
    for line in out.splitlines():
        for code in ("F821", "F811", "F601"):
            if (":%s: " % code) in line:
                keep.append(line)
                break
    return keep


def phase_mixed():
    """① 混合样本：3 坏全抓、1 好不误伤。"""
    d = tempfile.mkdtemp(prefix="ctrl_pystatic_mixed_")
    try:
        _write_samples(d)
        rc, out = _run_checker(d)
        print("① 混合样本（3 坏 ＋ 1 好）：rc=%d" % rc)
        if rc == 3:
            print("   ⚠️  被检器报环境不满足（rc=3）")
            return 3, out
        if rc != 1:
            print("   ❌ 期望 rc=1，实际 rc=%d" % rc)
            print(out[-800:])
            return 1, out
        for name, _text, code in SAMPLES:
            if code is None:
                continue
            hit = [ln for ln in out.splitlines()
                   if name in ln and (":%s: " % code) in ln]
            if not hit:
                print("   ❌ 漏报：%s 未被点名（或规则码不是 %s）" % (name, code))
                print(out[-800:])
                return 1, out
            print("   ✅ 抓到 %-24s → %s  %s" % (name, code, hit[0].strip()[:110]))
        if GOOD_NAME in out:
            print("   ❌ 假阳性：好样本 %s 被误伤" % GOOD_NAME)
            for ln in out.splitlines():
                if GOOD_NAME in ln:
                    print("      " + ln.strip()[:160])
            return 1, out
        print("   ✅ 好样本 %s 未被误伤（零假阳性）" % GOOD_NAME)
        return 0, out
    finally:
        cleanup_safe(d)


def phase_only_good():
    """② 只放好样本：器必须给绿（防「恒红」与「只会红不会绿」）。"""
    d = tempfile.mkdtemp(prefix="ctrl_pystatic_good_")
    try:
        _write_samples(d, only_good=True)
        rc, out = _run_checker(d)
        print("② 只放好样本：rc=%d" % rc)
        if rc != 0:
            print("   ❌ 期望 rc=0（不该有命中），实际 rc=%d" % rc)
            print(out[-800:])
            return 1
        if "零命中" not in out:
            print("   ❌ rc=0 但输出里没有「零命中」字样（判定可能没走到）")
            print(out[-800:])
            return 1
        print("   ✅ 好样本单独跑＝零命中 rc=0")
        return 0
    finally:
        cleanup_safe(d)


def phase_quiet():
    """③ --quiet：只打汇总计数，明细不出。"""
    d = tempfile.mkdtemp(prefix="ctrl_pystatic_quiet_")
    try:
        _write_samples(d)
        rc, out = _run_checker(d, ("--quiet",))
        print("③ 混合样本 ＋ --quiet：rc=%d" % rc)
        if rc != 1:
            print("   ❌ 期望 rc=1（命中数不变），实际 rc=%d" % rc)
            print(out[-800:])
            return 1
        details = _detail_lines(out)
        if details:
            print("   ❌ --quiet 下仍有明细行 %d 条" % len(details))
            for ln in details[:3]:
                print("      " + ln.strip()[:160])
            return 1
        if "合计" not in out:
            print("   ❌ --quiet 下没打汇总计数（应保留「合计」行）")
            print(out[-800:])
            return 1
        print("   ✅ 明细已省掉，汇总计数保留")
        return 0
    finally:
        cleanup_safe(d)


def phase_empty():
    """④ 空目录：rc=2「没查到」，⛔ 不是违规、⛔ 不是环境不满足。"""
    d = tempfile.mkdtemp(prefix="ctrl_pystatic_empty_")
    try:
        rc, out = _run_checker(d)
        print("④ 空扫描面：rc=%d" % rc)
        if rc != 2:
            print("   ❌ 期望 rc=2（没查到），实际 rc=%d" % rc)
            print(out[-800:])
            return 1
        if "扫描面为空" not in out:
            print("   ❌ rc=2 但没给出「扫描面为空」说明")
            print(out[-800:])
            return 1
        print("   ✅ 空扫描面 ⇒ rc=2（没查到，⛔ 不是违规）")
        return 0
    finally:
        cleanup_safe(d)


def main():
    if not os.path.isfile(MAIN):
        print("❌ 被检器缺失：%s" % MAIN)
        return 1

    print("阳性对照：%s" % MAIN)
    print("")

    rcs = []
    rc1, out1 = phase_mixed()
    rcs.append(rc1)
    if rc1 == 3:
        print("")
        print("⛔ 环境不满足（找不到 ruff）⇒ rc=3。⛔ 不是违规，不判对照失败（判据 35st）。")
        print("   复跑方式：先确认 ruff 在位 —— "
              r"C:\yyza_vendor\venv\Scripts\ruff.exe --version")
        return 3

    print("")
    rcs.append(phase_only_good())
    print("")
    rcs.append(phase_quiet())
    print("")
    rcs.append(phase_empty())

    print("")
    if any(rcs):
        print("❌ 阳性对照不成立（失败段：%s）⇒ rc=1"
              % ", ".join(str(i + 1) for i, rc in enumerate(rcs) if rc))
        return 1
    print("✅ 阳性对照成立：check_py_static 打得红（F821/F811/F601 三条全抓）、"
          "绿得可信（好样本零命中）、--quiet 只留汇总、空扫描面 rc=2")
    return 0


if __name__ == "__main__":
    sys.exit(main())
