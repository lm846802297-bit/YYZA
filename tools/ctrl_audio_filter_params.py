# -*- coding: utf-8 -*-
"""`check_audio_filter_params.py` 的阳性对照（判据 35vz）。

分两层：
  层 1：纯函数层——直接喂文本给 `scan_text()`／`judge()`，验 6 类判定
        （静默夹紧两种、Nyquist、混响失控、湿干为负、非常量不判）。
  层 2：端到端层——在临时目录造一个 mini `YYZA/game`，跑真检查器，
        验 rc=1（有违规）与 rc=0（干净）两条分支都成立。

退出码：0 = 对照全部成立（检查器可信）；1 = 对照不成立（⛔ 检查器不可信，别拿它的绿当结论）。
"""

import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import os
import shutil
import subprocess
import sys

# 模块级编码护栏：GBK 管道下不崩（判据 35iq 族；⛔ 不能只在 main() 里做）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import check_audio_filter_params as chk  # noqa: E402

CASES = [
    # (名字, 源码, 期望 fails, 期望 warns)
    ("干净-Lowpass", 'x = af.Lowpass(frequency=900, q=0.8)', 0, 0),
    ("夹紧-q过小", 'x = af.Lowpass(frequency=900, q=0.005)', 1, 0),
    ("夹紧-频率过小", 'x = af.Lowpass(frequency=0.5, q=1.0)', 1, 0),
    ("Nyquist-过高", 'x = af.Bandpass(frequency=30000, q=1.0)', 0, 1),
    ("混响失控", 'x = af.Reverb(resonance=1.4, dampening=800, wet=0.3, dry=1.0)', 0, 1),
    ("湿干为负", 'x = af.WetDry(af.Lowpass(frequency=900), wet=-1.0, dry=1.0)', 0, 1),
    ("非常量-不判", 'x = af.Lowpass(frequency=extra_lowpass, q=0.8)', 0, 0),
]


def layer1():
    ok = True
    for name, src, want_f, want_w in CASES:
        calls, _unk = chk.scan_text(src, "case.rpy")
        fails, warns, _unjudged = chk.judge(calls)
        got = (len(fails), len(warns))
        good = got == (want_f, want_w)
        print("  %s 层1 %-14s 期望 fail/warn=%s 实得 %s" %
              ("✅" if good else "❌", name, (want_f, want_w), got))
        ok = ok and good
    return ok


def _child_env():
    """子进程强制 UTF-8 stdout（判据 35iq 族：⛔ 别让子进程按 GBK 输出）。"""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


def layer2():
    ok = True
    tmp = tempfile.mkdtemp(prefix="ctrl_afp_")
    try:
        root = os.path.join(tmp, "game")
        os.makedirs(root)
        # 分支 A：干净
        io.open(os.path.join(root, "clean.rpy"), "w", encoding="utf-8", newline="\n").write(
            'init python:\n    a = 1\n\nlabel x:\n    $ pass\n'
            '# af.Lowpass(frequency=900, q=0.8)\n')
        rc_clean = subprocess.run([sys.executable, os.path.join(HERE, "check_audio_filter_params.py"),
                                   "--root", root, "--quiet"],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  env=_child_env())
        good_a = rc_clean.returncode == 0
        print("  %s 层2 干净分支 rc=%d（期望 0）" % ("✅" if good_a else "❌", rc_clean.returncode))
        ok = ok and good_a

        # 分支 B：注入一处 q 过小
        io.open(os.path.join(root, "bad.rpy"), "w", encoding="utf-8", newline="\n").write(
            'init python:\n    filt = renpy.audio.filter.Lowpass(frequency=900, q=0.001)\n')
        rc_bad = subprocess.run([sys.executable, os.path.join(HERE, "check_audio_filter_params.py"),
                                 "--root", root],
                                capture_output=True, text=True, encoding="utf-8", errors="replace",
                                env=_child_env())
        good_b = rc_bad.returncode == 1 and "静默夹紧" in (rc_bad.stdout or "")
        print("  %s 层2 注入分支 rc=%d（期望 1，且打出「静默夹紧」）" %
              ("✅" if good_b else "❌", rc_bad.returncode))
        ok = ok and good_b
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))
    return ok


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    print("阳性对照 ctrl_audio_filter_params.py（判据 35vz）")
    ok1 = layer1()
    ok2 = layer2()
    ok = ok1 and ok2
    print("%s 对照%s：层1 %s ／ 层2 %s" %
          ("✅" if ok else "❌", "全部成立" if ok else "不成立",
           "OK" if ok1 else "FAIL", "OK" if ok2 else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
