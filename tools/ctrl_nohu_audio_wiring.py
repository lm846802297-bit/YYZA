# -*- coding: utf-8 -*-
"""ctrl_nohu_audio_wiring.py —— `check_nohu_audio_wiring.py` 的阳性对照。

为什么必须有它（判据 35km／35ny：恒绿的门禁＝没有门禁）：
  本器保证新建的 `check_nohu_audio_wiring.py` 真能抓红、且不误伤：
    ① 干净迷你仓：调用键都在 MUSIC、盘上 nohu BGM 均可达、零调用键不误伤 ⇒ rc=0 PASS
    ② 剧本调用 `nohu_typo` 不在 MUSIC ⇒ rc=1 且点名 key 与 文件:行号
    ③ 盘上有 `bgm_nohu_orphan.ogg` 但无被调用 passage 指向 ⇒ rc=1 且点名曲名
    ④ 缺失键只出现在注释里（`# $ play_bg("nohu_ghost")`）⇒ rc=0 不误伤
    ⑤ audio_map.rpy 缺失 ⇒ rc=3 ENV（⛔ 别把「没表可查」当绿）
    ⑥ nohu 剧本存在但零 play_bg（扫描面为空）⇒ rc=3 ENV（⛔ 别把空扫描当干净）
    ⑦ nohu AMBIENCE_CALLS 值不在 AMBIENCE ⇒ rc=1 且规则3点名
    ⑧ AMBIENCE 指向的环境音文件缺失 ⇒ rc=1 且规则3点名文件名

用法：python tools/ctrl_nohu_audio_wiring.py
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
CHECKER = os.path.join(HERE, "check_nohu_audio_wiring.py")

MAP_CLEAN = '''# -*- coding: utf-8 -*-
init python:
    MUSIC = {
        "nohu_a": "bgm_nohu_a.ogg",       # 正常键
        "nohu_b": None,                   # 进段停乐也合法
        "nohu_legacy": "bgm_nohu_legacy.ogg",  # 零调用键（信息汇报，不拦门禁；QA242 后真仓为 0）
    }
    AMBIENCE = {
        "clean": "ambience_clean.ogg",
        "missing": "ambience_missing.ogg",
    }
    AMBIENCE_CALLS = {
        "nohu_a": "clean",
        "nohu_b": None,
    }
'''

SCRIPT_CLEAN = '''# -*- coding: utf-8 -*-
label start:
    $ play_bg("nohu_a")
    $ play_bg("nohu_b")
    # $ play_bg("nohu_ghost")
    return
'''


def build(root, map_text=MAP_CLEAN, script_text=SCRIPT_CLEAN, bgm_files=("bgm_nohu_a.ogg",),
          sfx_files=("ambience_clean.ogg",)):
    game = os.path.join(root, "YYZA", "game")
    os.makedirs(os.path.join(game, "data"), exist_ok=True)
    os.makedirs(os.path.join(game, "script"), exist_ok=True)
    bgm_dir = os.path.join(game, "audio", "bgm")
    os.makedirs(bgm_dir, exist_ok=True)
    sfx_dir = os.path.join(game, "audio", "sfx")
    os.makedirs(sfx_dir, exist_ok=True)
    if map_text is not None:
        with open(os.path.join(game, "data", "audio_map.rpy"), "w",
                  encoding="utf-8", newline="\n") as f:
            f.write(map_text)
    if script_text is not None:
        with open(os.path.join(game, "script", "nohu_ch01.rpy"), "w",
                  encoding="utf-8", newline="\n") as f:
            f.write(script_text)
    for name in bgm_files:
        with open(os.path.join(bgm_dir, name), "wb") as f:
            f.write(b"")
    for name in sfx_files:
        with open(os.path.join(sfx_dir, name), "wb") as f:
            f.write(b"")
    return root


def run(root):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, CHECKER, "--root", root],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_nohu_audio_wiring_")
    results = []
    try:
        # ① 干净迷你仓 ⇒ PASS（零调用键不误伤）
        r = build(os.path.join(tmp, "clean"))
        rc, out = run(r)
        results.append(("① 干净接线（含零调用键）⇒ rc=0/PASS",
                        rc == 0 and "RESULT: PASS" in out, "rc=%d" % rc))

        # ② 剧本调用键不在 MUSIC ⇒ FAIL 点名 key 与文件
        script2 = SCRIPT_CLEAN.replace('$ play_bg("nohu_b")',
                                       '$ play_bg("nohu_typo")')
        r = build(os.path.join(tmp, "missing_music"), script_text=script2)
        rc, out = run(r)
        results.append(("② 调用键不在 MUSIC ⇒ rc=1 点名 key 与文件:行号",
                        rc == 1 and "nohu_typo" in out and "nohu_ch01.rpy:" in out and "规则1" in out,
                        "rc=%d" % rc))

        # ③ 盘上孤立 BGM ⇒ FAIL 点名曲名
        r = build(os.path.join(tmp, "orphan_bgm"),
                  bgm_files=("bgm_nohu_a.ogg", "bgm_nohu_orphan.ogg"))
        rc, out = run(r)
        results.append(("③ 盘上孤立 bgm_nohu_*.ogg ⇒ rc=1 点名曲名",
                        rc == 1 and "bgm_nohu_orphan.ogg" in out and "规则2" in out,
                        "rc=%d" % rc))

        # ④ 缺失键只在注释里 ⇒ 不应被扫描（rc=0）
        r = build(os.path.join(tmp, "comment_only"))
        rc, out = run(r)
        results.append(("④ 注释里的 play_bg 不算调用 ⇒ rc=0",
                        rc == 0 and "RESULT: PASS" in out and "nohu_ghost" not in out,
                        "rc=%d" % rc))

        # ⑤ 缺 audio_map.rpy ⇒ ENV
        r = build(os.path.join(tmp, "nomap"), map_text=None)
        rc, out = run(r)
        results.append(("⑤ audio_map.rpy 缺失 ⇒ rc=3/ENV",
                        rc == 3 and "ENV" in out, "rc=%d" % rc))

        # ⑥ nohu 剧本零 play_bg（空扫描）⇒ ENV
        r = build(os.path.join(tmp, "empty_scan"),
                  script_text='# -*- coding: utf-8 -*-\nlabel start:\n    return\n')
        rc, out = run(r)
        results.append(("⑥ nohu 剧本零 play_bg（空扫描）⇒ rc=3/ENV",
                        rc == 3 and "ENV" in out, "rc=%d" % rc))

        # ⑦ nohu AMBIENCE_CALLS 值不在 AMBIENCE ⇒ FAIL 点名
        map7 = MAP_CLEAN.replace('"nohu_a": "clean",', '"nohu_a": "ghost_amb",')
        r = build(os.path.join(tmp, "bad_amb_name"), map_text=map7)
        rc, out = run(r)
        results.append(("⑦ AMBIENCE_CALLS 值未定义 ⇒ rc=1 点名值",
                        rc == 1 and "ghost_amb" in out and "规则3" in out, "rc=%d" % rc))

        # ⑧ AMBIENCE 指向的文件缺失 ⇒ FAIL 点名文件名
        map8 = MAP_CLEAN.replace('"nohu_a": "clean",', '"nohu_a": "missing",')
        r = build(os.path.join(tmp, "missing_amb_file"), map_text=map8)
        rc, out = run(r)
        results.append(("⑧ 环境音文件缺失 ⇒ rc=1 点名文件名",
                        rc == 1 and "ambience_missing.ogg" in out and "规则3" in out, "rc=%d" % rc))
    finally:
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except OSError:
            pass

    print("=" * 78)
    for label, ok, extra in results:
        print(" %s %-52s %s" % ("✅" if ok else "❌", label, extra))
    passed = all(ok for _l, ok, _e in results)
    print("=" * 78)
    print("CTRL:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())