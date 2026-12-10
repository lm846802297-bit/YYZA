# -*- coding: utf-8 -*-
"""ctrl_audio_mixers.py —— `check_audio_mixers.py` 的阳性对照（三件套之一）。

⭐ 为什么必须有它（判据 35km／35ny：恒绿的门禁＝没有门禁）：
   本器真仓当前是绿的（2 个通道 ambience／ui 都有滑块），但**绿不能证明它会红**——
   典型假绿有两种：① `scan_rpy` 的 `register_channel(` 正则没匹配上（regs 空 → 空循环 → PASS）
   ② `scan_sliders` 把任何 `Preference("...")` 都算覆盖（→ 永远覆盖）。⇒ 临时沙箱里要求它：
     ① 通道有 mixer、设置页有对应滑块 ⇒ rc=0 PASS
     ② 通道有 mixer、设置页**没有**滑块 ⇒ rc=1 且点名该 mixer（本器存在的理由）
     ③ 设置页文件不存在 ⇒ rc=3 ENV（⛔ 别把「没设置页可查」当绿）

用法：python tools/ctrl_audio_mixers.py
⛔ 只写系统临时目录（tempfile.mkdtemp），跑完即删；不碰真仓任何文件。
"""
import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

try:
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_audio_mixers.py")

MIXER = "ctrlroom"

AUDIO_RPY = (
    "# -*- coding: utf-8 -*-\n"
    "init python:\n"
    '    renpy.music.register_channel("ctrl_amb", mixer="%s")\n' % MIXER
)

SCREENS_OK = (
    "# -*- coding: utf-8 -*-\n"
    "screen preferences():\n"
    "    vbox:\n"
    '        bar value Preference("mixer %s volume")\n' % MIXER
)

SCREENS_BAD = (
    "# -*- coding: utf-8 -*-\n"
    "screen preferences():\n"
    "    vbox:\n"
    '        bar value Preference("music volume")\n'
)


def build(root, screens_text, with_screens=True):
    game = os.path.join(root, "YYZA", "game")
    os.makedirs(game, exist_ok=True)
    with open(os.path.join(game, "audio_system.rpy"), "w", encoding="utf-8", newline="") as f:
        f.write(AUDIO_RPY)
    if with_screens:
        with open(os.path.join(game, "screens.rpy"), "w", encoding="utf-8", newline="") as f:
            f.write(screens_text)
    return root


def run(root):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, CHECKER, "--root", root],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_audio_mixers_")
    results = []
    try:
        # ① mixer 有滑块 ⇒ PASS
        r = build(os.path.join(tmp, "clean"), SCREENS_OK)
        rc, out = run(r)
        results.append(("① mixer 在设置页有滑块 ⇒ rc=0/PASS",
                        rc == 0 and "PASS" in out, "rc=%d" % rc))

        # ② mixer 没滑块 ⇒ CHECK(1) 且点名 mixer
        r = build(os.path.join(tmp, "noslider"), SCREENS_BAD)
        rc, out = run(r)
        results.append(("② mixer 缺滑块 ⇒ rc=1 且点名",
                        rc == 1 and "没有滑块" in out and MIXER in out, "rc=%d" % rc))

        # ③ 设置页不存在 ⇒ rc=3 ENV（⛔ 不许当绿）
        r = build(os.path.join(tmp, "noscreens"), SCREENS_OK, with_screens=False)
        rc, out = run(r)
        results.append(("③ 设置页缺失 ⇒ rc=3/ENV",
                        rc == 3 and "ENV" in out, "rc=%d" % rc))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("=" * 78)
    for label, ok, extra in results:
        print(" %s %-44s %s" % ("✅" if ok else "❌", label, extra))
    passed = all(ok for _l, ok, _e in results)
    print("=" * 78)
    print("CTRL:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
