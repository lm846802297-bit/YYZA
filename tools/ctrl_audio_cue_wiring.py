# -*- coding: utf-8 -*-
"""ctrl_audio_cue_wiring.py —— `check_audio_cue_wiring.py` 的阳性对照。

为什么必须有它（判据 35km／35ny：恒绿的门禁＝没有门禁）：
  本器要保证新建的 `check_audio_cue_wiring.py` 真能红、且不误伤：
    ① 章首键有 1 处字面 play_bg、结局键有 1 处 ⇒ rc=0 PASS
    ② 章首键零调用（只在注释里出现不算）⇒ rc=1 且点名该键
    ③ 结局键零调用 ⇒ rc=1 且点名该键
    ④ 结局键在同一收束路径里被入口与 outro 各调一次（QA237 形态）⇒ rc=1 且点名路径
    ⑤ 两个不同收束分支共用同一结局键，中间隔着 menu 枢纽 ⇒ rc=0（防误伤 n3_stuck 形态）
    ⑥ audio_map.rpy 缺失 ⇒ rc=3 ENV（⛔ 别把「没表可查」当绿）

用法：python tools/ctrl_audio_cue_wiring.py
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
CHECKER = os.path.join(HERE, "check_audio_cue_wiring.py")

MAP_CLEAN = '''# -*- coding: utf-8 -*-
init python:
    CHAPTER_START_PASSES = {"st_a", "st_b"}
    CHAPTER_ENDING_PASSES = {"en_a", "en_b"}
'''

SCRIPT_CLEAN = '''# -*- coding: utf-8 -*-
label st_entry:
    $ play_bg("st_a")
    return

label st_entry_b:
    $ play_bg("st_b")
    return

label end_a:
    $ play_bg("en_a")
    return

label end_b:
    $ play_bg("en_b")
    return
'''


def build(root, map_text=MAP_CLEAN, scripts=None):
    game = os.path.join(root, "YYZA", "game")
    os.makedirs(os.path.join(game, "data"), exist_ok=True)
    os.makedirs(os.path.join(game, "script"), exist_ok=True)
    if map_text is not None:
        with open(os.path.join(game, "data", "audio_map.rpy"), "w",
                  encoding="utf-8", newline="\n") as f:
            f.write(map_text)
    for rel, text in (scripts or {}).items():
        p = os.path.join(game, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return root


def run(root):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, CHECKER, "--root", root],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_audio_cue_wiring_")
    results = []
    try:
        # ① 全接线干净 ⇒ PASS
        r = build(os.path.join(tmp, "clean"), scripts={"script/main.rpy": SCRIPT_CLEAN})
        rc, out = run(r)
        results.append(("① 章首/结局键各 1 处接线 ⇒ rc=0/PASS",
                        rc == 0 and "RESULT: PASS" in out, "rc=%d" % rc))

        # ② 章首键零调用（注释里出现不算）
        map2 = MAP_CLEAN.replace('"st_b"', '"st_missing"')
        script2 = SCRIPT_CLEAN.replace('$ play_bg("st_b")',
                                       '# $ play_bg("st_missing")\n    pass')
        r = build(os.path.join(tmp, "start_missing"), map2,
                  {"script/main.rpy": script2})
        rc, out = run(r)
        results.append(("② 章首键零调用（仅注释）⇒ rc=1 且点名",
                        rc == 1 and "st_missing" in out and "零调用" in out,
                        "rc=%d" % rc))

        # ③ 结局键零调用
        map3 = MAP_CLEAN.replace('"en_b"', '"en_missing"')
        script3 = SCRIPT_CLEAN.replace('$ play_bg("en_b")', 'pass')
        r = build(os.path.join(tmp, "end_missing"), map3,
                  {"script/main.rpy": script3})
        rc, out = run(r)
        results.append(("③ 结局键零调用 ⇒ rc=1 且点名",
                        rc == 1 and "en_missing" in out and "零调用" in out,
                        "rc=%d" % rc))

        # ④ 同一条收束路径重复触发（入口 call outro，outro 再次 play_bg）
        script4 = '''# -*- coding: utf-8 -*-
label st_entry:
    $ play_bg("st_a")
    return

label st_entry_b:
    $ play_bg("st_b")
    return

label end_a:
    $ play_bg("en_a")
    call outro_a
    return

label outro_a:
    $ play_bg("en_a")
    return

label end_b:
    $ play_bg("en_b")
    return
'''
        r = build(os.path.join(tmp, "dup"), scripts={"script/main.rpy": script4})
        rc, out = run(r)
        results.append(("④ 同路径重复 play_bg（入口→outro）⇒ rc=1 点名",
                        rc == 1 and "en_a" in out and "重复触发" in out
                        and "outro_a" in out, "rc=%d" % rc))

        # ⑤ 不同收束分支共用同一结局键，经 menu 枢纽相连 ⇒ 不误伤
        script5 = '''# -*- coding: utf-8 -*-
label st_entry:
    $ play_bg("st_a")
    return

label st_entry_b:
    $ play_bg("st_b")
    return

label end_a:
    $ play_bg("en_a")
    jump hub

label hub:
    menu:
        "甲":
            jump end_b
        "乙":
            return

label end_b:
    $ play_bg("en_a")
    return
'''
        map5 = MAP_CLEAN.replace('"en_b"', '"en_a"')
        # set literal 里重复字符串不会保留两份；把 sets 直接写成真实三键形态
        map5 = '''# -*- coding: utf-8 -*-
init python:
    CHAPTER_START_PASSES = {"st_a", "st_b"}
    CHAPTER_ENDING_PASSES = {"en_a"}
'''
        r = build(os.path.join(tmp, "menu_hub"), map5,
                  {"script/main.rpy": script5})
        rc, out = run(r)
        results.append(("⑤ menu 枢纽分叉共用结局键 ⇒ rc=0 不误伤",
                        rc == 0 and "RESULT: PASS" in out, "rc=%d" % rc))

        # ⑥ audio_map.rpy 缺失 ⇒ ENV
        r = build(os.path.join(tmp, "nomap"), None,
                  {"script/main.rpy": SCRIPT_CLEAN})
        rc, out = run(r)
        results.append(("⑥ audio_map.rpy 缺失 ⇒ rc=3/ENV",
                        rc == 3 and "ENV" in out, "rc=%d" % rc))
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