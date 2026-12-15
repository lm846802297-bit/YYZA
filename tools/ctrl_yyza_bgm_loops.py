# -*- coding: utf-8 -*-
"""ctrl_check_yyza_bgm_loops.py —— `check_yyza_bgm_loops.py` 的阳性对照。

⭐ 为什么必须有它（判据 35km／35ny：恒绿的门禁＝没有门禁）：
   真仓 33 首全绿，但「绿」不能证明接缝检测真的会红。⇒ 临时沙箱造最小仓库：
     ① 首尾连续的 OGG ⇒ rc=0/PASS
     ② 首尾大幅跳变的 OGG ⇒ rc=1 且点名
     ③ 表项指向不存在的文件 ⇒ rc=1 且点名
     ④ 音量表没有任何原创条目 ⇒ rc=1（⛔ 不把「没东西可查」当绿）

用法：python tools/ctrl_check_yyza_bgm_loops.py
⛔ 只写系统临时目录（tempfile.mkdtemp），跑完即删；不碰真仓任何文件。
需要 numpy+soundfile；缺库时本对照自身按 ENV rc=3 退出。
"""

import os
import shutil
import subprocess
import sys
import tempfile

try:
    import numpy as np
    import soundfile as sf
except ImportError as exc:
    print("ENV: %s" % exc, file=sys.stderr)
    raise SystemExit(3)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

try:
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_yyza_bgm_loops.py")

GOOD = "bgm_yyza_ctrl_good.ogg"
BAD = "bgm_yyza_ctrl_bad.ogg"
GONE = "bgm_yyza_ctrl_gone.ogg"


def write_ogg(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sf.write(path, data, 44100, format="OGG", subtype="VORBIS")


def build(root, entries, files):
    game = os.path.join(root, "YYZA", "game")
    os.makedirs(os.path.join(game, "data"), exist_ok=True)
    rows = "".join('    "audio/bgm/%s": 1.0,\n' % e for e in entries)
    with open(os.path.join(game, "data", "audio_levels.rpy"), "w",
              encoding="utf-8", newline="") as f:
        f.write("AUDIO_LEVEL = {\n" + rows + "}\n")
    n = 8820
    for name, kind in files:
        p = os.path.join(game, "audio", "bgm", name)
        if kind == "good":
            t = np.arange(n) / 44100.0
            data = np.stack([0.05 * np.sin(2 * np.pi * 220 * t)] * 2, axis=1)
        else:
            ramp = np.linspace(0.0, 0.8, n)
            data = np.stack([ramp, ramp], axis=1)
        write_ogg(p, data)
    return root


def run(root):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, CHECKER, "--root", root],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_bgm_loops_")
    results = []
    try:
        r = build(os.path.join(tmp, "clean"), [GOOD], [(GOOD, "good")])
        rc, out = run(r)
        results.append(("① 首尾连续 ⇒ rc=0/PASS",
                        rc == 0 and "1/1" in out, "rc=%d" % rc))

        r = build(os.path.join(tmp, "seam"), [BAD], [(BAD, "bad")])
        rc, out = run(r)
        results.append(("② 首尾大幅跳变 ⇒ rc=1 且点名",
                        rc == 1 and "FAIL" in out and BAD in out, "rc=%d" % rc))

        r = build(os.path.join(tmp, "nofile"), [GONE], [])
        rc, out = run(r)
        results.append(("③ 表项指向缺失文件 ⇒ rc=1 且点名",
                        rc == 1 and "FAIL" in out and GONE in out, "rc=%d" % rc))

        r = build(os.path.join(tmp, "noentry"), [], [])
        rc, out = run(r)
        results.append(("④ 无原创条目 ⇒ rc=1",
                        rc == 1 and "No original score entries" in out, "rc=%d" % rc))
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