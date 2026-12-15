# -*- coding: utf-8 -*-
"""ctrl_check_yyza_bgm_catalog.py —— `check_yyza_bgm_catalog.py` 的阳性对照。

⭐ 为什么必须有它（判据 35km／35ny：恒绿的门禁＝没有门禁）：
   真仓三十三首当前全绿，但「绿」不能证明它会红——正则可能没解析到条目、
   文件存在性/表项/解锁点任一分支可能根本不生效。⇒ 在临时沙箱造最小仓库：
     ① 条目、文件、表项、解锁点全齐 ⇒ rc=0/PASS
     ② 磁盘缺 .ogg ⇒ rc=1 且点名
     ③ 音量表缺表项 ⇒ rc=1 且点名
     ④ 找不到 unlock_music ⇒ rc=1 且点名
     ⑤ 目录文件不存在 ⇒ rc=3/ENV（⛔ 不把「没目录可查」当绿）

用法：python tools/ctrl_check_yyza_bgm_catalog.py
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
CHECKER = os.path.join(HERE, "check_yyza_bgm_catalog.py")

GOOD = "bgm_yyza_ctrl_good"
EXTRA = "bgm_yyza_ctrl_extra"


def catalog(*ids):
    rows = "".join(
        '    "%s": ("ctrl", "ctrl", "BGM", "%s.ogg"),\n' % (i, i)
        for i in ids
    )
    return "_EXTRA_MUSIC = {\n" + rows + "}\n"


def levels(*ids):
    rows = "".join('    "audio/bgm/%s.ogg": 1.0,\n' % i for i in ids)
    return "AUDIO_LEVEL = {\n" + rows + "}\n"


def build(root, ids, disk_ids, level_ids, unlock_ids, with_catalog=True):
    game = os.path.join(root, "YYZA", "game")
    os.makedirs(os.path.join(game, "systems"), exist_ok=True)
    os.makedirs(os.path.join(game, "data"), exist_ok=True)
    os.makedirs(os.path.join(game, "script"), exist_ok=True)
    os.makedirs(os.path.join(game, "audio", "bgm"), exist_ok=True)

    if with_catalog:
        with open(os.path.join(game, "systems", "music_extra.rpy"), "w",
                  encoding="utf-8", newline="") as f:
            f.write(catalog(*ids))
    with open(os.path.join(game, "data", "audio_levels.rpy"), "w",
              encoding="utf-8", newline="") as f:
        f.write(levels(*level_ids))
    with open(os.path.join(game, "script", "ctrl.rpy"), "w",
              encoding="utf-8", newline="") as f:
        for i in unlock_ids:
            f.write('$ unlock_music("%s")\n' % i)
    for i in disk_ids:
        with open(os.path.join(game, "audio", "bgm", i + ".ogg"), "wb") as f:
            f.write(b"OggS\x00ctrl")
    return root


def run(root):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, CHECKER, "--root", root],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_bgm_catalog_")
    results = []
    try:
        r = build(os.path.join(tmp, "clean"), [GOOD], [GOOD], [GOOD], [GOOD])
        rc, out = run(r)
        results.append(("① 文件/表项/解锁点全齐 ⇒ rc=0/PASS",
                        rc == 0 and "PASS 1/1" in out, "rc=%d" % rc))

        r = build(os.path.join(tmp, "nofile"), [GOOD], [], [GOOD], [GOOD])
        rc, out = run(r)
        results.append(("② 磁盘缺 .ogg ⇒ rc=1 且点名",
                        rc == 1 and "磁盘缺文件" in out and GOOD in out, "rc=%d" % rc))

        r = build(os.path.join(tmp, "nolevel"), [GOOD], [GOOD], [], [GOOD])
        rc, out = run(r)
        results.append(("③ 音量表缺表项 ⇒ rc=1 且点名",
                        rc == 1 and "缺表项" in out and GOOD in out, "rc=%d" % rc))

        r = build(os.path.join(tmp, "nounlock"), [GOOD], [GOOD], [GOOD], [])
        rc, out = run(r)
        results.append(("④ 缺 unlock_music ⇒ rc=1 且点名",
                        rc == 1 and "找不到 unlock_music" in out and GOOD in out, "rc=%d" % rc))

        r = build(os.path.join(tmp, "nocatalog"), [GOOD], [GOOD], [GOOD], [GOOD],
                  with_catalog=False)
        rc, out = run(r)
        results.append(("⑤ 目录文件缺失 ⇒ rc=3/ENV",
                        rc == 3 and "ENV" in out, "rc=%d" % rc))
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