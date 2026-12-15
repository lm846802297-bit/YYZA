# -*- coding: utf-8 -*-
"""ctrl_check_music_gallery_playback.py —— `check_music_gallery_playback.py` 的阳性对照。

⭐ 为什么必须有它（判据 35km／35ny：恒绿的门禁＝没有门禁）：
   真仓当前全绿，但「绿」不能证明它在音乐鉴赏逻辑坏掉时会红。⇒ 用真 gallery.rpy
   与两份变造副本做对照：
     ① 真文件 ⇒ rc=0/PASS
     ② 改名 `music_can_play`（模拟函数被误删/改名）⇒ rc≠0
     ③ 空文件（模拟解析失败/文件损坏）⇒ rc≠0
     ④ 路径不存在 ⇒ rc≠0

用法：python tools/ctrl_check_music_gallery_playback.py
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
ROOT = os.path.dirname(HERE)
CHECKER = os.path.join(HERE, "check_music_gallery_playback.py")
REAL = os.path.join(ROOT, "YYZA", "game", "systems", "gallery.rpy")


def run(path):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, CHECKER, path],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_music_gallery_")
    results = []
    try:
        rc, out = run(REAL)
        results.append(("① 真 gallery.rpy ⇒ rc=0/PASS",
                        rc == 0 and "PASS" in out, "rc=%d" % rc))

        broken = os.path.join(tmp, "broken.rpy")
        with open(REAL, "r", encoding="utf-8-sig") as f:
            text = f.read()
        with open(broken, "w", encoding="utf-8", newline="") as f:
            f.write(text.replace("def music_can_play(", "def music_can_play_broken("))
        rc, out = run(broken)
        results.append(("② 关键函数被改名 ⇒ rc≠0",
                        rc != 0, "rc=%d" % rc))

        empty = os.path.join(tmp, "empty.rpy")
        with open(empty, "w", encoding="utf-8", newline="") as f:
            f.write("")
        rc, out = run(empty)
        results.append(("③ 空文件 ⇒ rc≠0",
                        rc != 0, "rc=%d" % rc))

        rc, out = run(os.path.join(tmp, "missing.rpy"))
        results.append(("④ 路径不存在 ⇒ rc≠0",
                        rc != 0, "rc=%d" % rc))
    finally:
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass

    print("=" * 78)
    for label, ok, extra in results:
        print(" %s %-44s %s" % ("✅" if ok else "❌", label, extra))
    passed = all(ok for _l, ok, _e in results)
    print("=" * 78)
    print("CTRL:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())