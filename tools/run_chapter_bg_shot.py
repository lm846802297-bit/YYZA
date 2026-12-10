# -*- coding: utf-8 -*-
"""tools/run_chapter_bg_shot.py —— 章节页纸底真机截图探针（P1-2 接线验收）。

做法与 run_tracing_overlay_shot.py 同源：整工程复制到沙箱、独立 save_directory、
探针 rpy 在 splashscreen 门控里直接 show screen chapter_title_display 并截图。

用法：
    python tools/run_chapter_bg_shot.py                     # 接线态（有切图）
    python tools/run_chapter_bg_shot.py --variant fallback  # 缺图回退态（临时藏起切图）
输出：tools/_chapter_bg_shot/<variant>.png + debug.txt
退出码：0＝截图产生；1＝失败；3＝ENV（缺 SDK）
"""
import argparse
import os
import shutil
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
RT = os.path.join(HERE, "_chapter_bg_shot")
DST = os.path.join(RT, "YYZA")

PROBE = '''# -*- coding: utf-8 -*-
init 1900 python:
    import os
    if os.environ.get("CBG_SHOT") == "1":
        store._cbg_armed = True
        store._cbg_dir = os.environ["CBG_SHOT_DIR"]
        store._cbg_out = os.environ["CBG_OUT"]

label _cbg_entry:
    $ store.ct_num = "第一日"
    $ store.ct_title = "赴馆"
    $ store.ct_date = "十二月二日"
    $ store.ct_place = "苍鸦城"
    show screen chapter_title_display
    $ renpy.pause(1.0, hard=True)
    $ renpy.screenshot(os.path.join(store._cbg_dir, store._cbg_out))
    $ renpy.quit()
    return
'''


PROBE_FLOW = '''# -*- coding: utf-8 -*-
init 1900 python:
    import os
    if os.environ.get("CBG_SHOT") == "1":
        store._cbg_armed = True
        store._cbg_dir = os.environ["CBG_SHOT_DIR"]

    def _cbg_grab(name):
        try:
            renpy.screenshot(os.path.join(store._cbg_dir, name + ".png"))
        except Exception:
            pass
        try:
            with open(os.path.join(store._cbg_dir, "_cbg_state.txt"), "a", encoding="utf-8") as _f:
                _f.write("%s num=%r title=%r date=%r\\n" %
                         (name, store.ct_num, store.ct_title, store.ct_date))
        except Exception:
            pass

screen _cbg_demo():
    zorder 250
    $ _dn = store.ct_num
    $ _dt = store.ct_title
    $ _dm = "  ・  ".join(x for x in (store.ct_date, store.ct_place) if x)
    vbox:
        xalign 0.5
        yalign 0.5
        spacing 16
        if _dn:
            text _dn:
                size 72
                color "#b8924a"
                font "fonts/SourceHanSerifSC-Regular.otf"
                xalign 0.5
        if _dt:
            text _dt:
                size 56
                color "#ece7dd"
                font "fonts/SourceHanSerifSC-Regular.otf"
                xalign 0.5
        if _dm:
            text _dm:
                size 32
                color "#9a8f7a"
                font "fonts/SourceHanSansCN-Regular.otf"
                xalign 0.5

screen _cbg_timers():
    zorder 300
    timer 1.4 action Function(_cbg_grab, "flow_typing")
    timer 2.4 action Function(_cbg_grab, "flow_full")
    timer 2.9 action Function(_cbg_grab, "flow_demo_1")
    timer 3.4 action Function(_cbg_grab, "flow_demo_2")
    timer 4.4 action Function(_cbg_grab, "flow_hold")

label _cbg_entry:
    jump _cbg_flow

label _cbg_flow:
    show screen _cbg_timers
    if os.environ.get("CBG_DEMO") == "1":
        show screen _cbg_demo          # 对照屏：逐帧读 store（验证修法用）
    call chapter_title_intro("序章", "侦探事务所", "十二月一日", "侦探事务所")
    $ renpy.quit()
    return
'''


PROBE_NINE = '''# -*- coding: utf-8 -*-
init 1900 python:
    import os
    if os.environ.get("CBG_SHOT") == "1":
        store._cbg_armed = True
        store._cbg_dir = os.environ["CBG_SHOT_DIR"]

label _cbg_entry:
    jump _cbg_nine

label _cbg_nine:
    ## 九章顺序过一遍：真实调用参数（与 script/*.rpy 的 call 一致）
    $ os.environ["YYZA_SHOT_CHAPTER"] = "nine/01_prologue.png"
    call chapter_title_intro("序章", "侦探事务所", "十二月一日", "侦探事务所")
    $ os.environ["YYZA_SHOT_CHAPTER"] = "nine/02_d1_arrival.png"
    call chapter_title_intro("第一日", "赴馆", "十二月二日", "苍鸦城")
    $ os.environ["YYZA_SHOT_CHAPTER"] = "nine/03_d2_encounter.png"
    call chapter_title_intro("第二日", "邂逅", "十二月三日", "苍鸦城")
    $ os.environ["YYZA_SHOT_CHAPTER"] = "nine/04_d3_amine.png"
    call chapter_title_intro("第三日", "畝傍", "十二月四日", "苍鸦城")
    $ os.environ["YYZA_SHOT_CHAPTER"] = "nine/05_d4_sizuma.png"
    call chapter_title_intro("第四日", "静马", "十二月五日", "苍鸦城")
    $ os.environ["YYZA_SHOT_CHAPTER"] = "nine/06_d5_makkato.png"
    call chapter_title_intro("第五日", "麦卡托", "十二月六日", "苍鸦城")
    $ os.environ["YYZA_SHOT_CHAPTER"] = "nine/07_d6_kagamigi.png"
    call chapter_title_intro("第六日", "镝木", "十二月七日", "苍鸦城")
    $ os.environ["YYZA_SHOT_CHAPTER"] = "nine/08_d7_church.png"
    call chapter_title_intro("第七日", "教会", "十二月八日", "苍鸦城")
    $ os.environ["YYZA_SHOT_CHAPTER"] = "nine/09_epilogue.png"
    call chapter_title_intro("尾声", "落幕", "十二月九日", "苍鸦城")
    $ renpy.quit()
    return
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=["wired", "fallback", "flow", "nine"], default="wired")
    ap.add_argument("--demo", action="store_true", help="flow 档叠对照屏（逐帧读 store）")
    ap.add_argument("--keep-sandbox", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(SDK):
        print("ENV：缺 Ren'Py SDK")
        return 3
    os.makedirs(RT, exist_ok=True)
    if os.path.isdir(DST) and not args.keep_sandbox:
        shutil.rmtree(DST)
    if not os.path.isdir(DST):
        print("[1/4] 复制工程到沙箱...")
        t0 = time.time()
        shutil.copytree(SRC, DST,
                        ignore=shutil.ignore_patterns("*.rpyc", "cache", "saves",
                                                      "*.log", "traceback.txt", "errors.txt",
                                                      "*.bak*"),
                        dirs_exist_ok=True)
        print("      完成 %.1fs" % (time.time() - t0))
        opt = os.path.join(DST, "game", "options.rpy")
        s = open(opt, encoding="utf-8").read()
        s2 = s.replace('define config.save_directory = "WingedDarkness-1788970333"',
                       'define config.save_directory = "WingedDarkness-probe-cbg"', 1)
        if s2 != s:
            with open(opt, "w", encoding="utf-8", newline="\n") as f:
                f.write(s2)
            print("      [隔离] save_directory → WingedDarkness-probe-cbg")
    else:
        print("[1/4] 复用沙箱")

    try:
        _pd = os.path.join(os.environ.get("APPDATA", ""), "RenPy",
                           "WingedDarkness-probe-cbg", "persistent")
        if os.path.exists(_pd):
            os.remove(_pd)
            print("      [重置] 探针 persistent")
    except Exception as _e:
        print("      [warn] persistent 重置失败：%s" % _e)

    # 缺图回退态：把切图临时移出 game/（只动沙箱副本）
    asset = os.path.join(DST, "game", "images", "ui", "ui_chapter_bg.png")
    away = asset + ".away"
    if args.variant == "fallback" and os.path.exists(asset):
        os.replace(asset, away)
        print("      [回退态] 切图已临时移出")
    elif args.variant == "wired" and os.path.exists(away):
        os.replace(away, asset)
        print("      [接线态] 切图已复原")

    out_name = "flow_full.png" if args.variant in ("flow", "nine") else "%s.png" % args.variant
    shot = os.path.join(RT, out_name)
    NINE_DIR = os.path.join(RT, "tools", "nine")
    if args.variant == "nine":
        os.makedirs(NINE_DIR, exist_ok=True)
        for _f in os.listdir(NINE_DIR):
            if _f.lower().endswith(".png"):
                os.remove(os.path.join(NINE_DIR, _f))
        shot = os.path.join(NINE_DIR, "09_epilogue.png")
    for _n in ("flow_typing.png", "flow_full.png", "flow_hold.png", "wired.png", "fallback.png"):
        _p = os.path.join(RT, _n)
        if os.path.exists(_p):
            os.remove(_p)

    probe_body = {"flow": PROBE_FLOW, "nine": PROBE_NINE}.get(args.variant, PROBE)
    probe_path = os.path.join(DST, "game", "_cbg_probe.rpy")
    with open(probe_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(probe_body)
    back = open(probe_path, encoding="utf-8").read()
    assert back == probe_body, "探针 rpy 写盘校验失败"
    print("[2/4] 探针已写入（variant=%s）" % args.variant)

    vp = os.path.join(DST, "game", "_voice_probe.rpy")
    if not os.path.exists(vp):
        print("❌ 挂载点缺失：_voice_probe.rpy")
        return 1
    src = open(vp, encoding="utf-8").read()
    if "label splashscreen:" not in src:
        print("❌ _voice_probe.rpy 无 label splashscreen")
        return 1
    if "_cbg_armed" not in src:
        gate = ('\n    # 章节页纸底截图探针（定义在 _cbg_probe.rpy）。\n'
                '    if getattr(renpy.store, "_cbg_armed", False):\n'
                '        jump _cbg_entry\n')
        src = src.replace("label splashscreen:\n", "label splashscreen:\n" + gate, 1)
        with open(vp, "w", encoding="utf-8", newline="\n") as f:
            f.write(src)
        print("[3/4] 门控已注入")
    else:
        print("[3/4] 门控已存在")

    print("[4/4] 真机启动并截图...")
    debug = os.path.join(RT, "debug.txt")
    env = dict(os.environ)
    env.update({"CBG_SHOT": "1", "CBG_SHOT_DIR": RT, "CBG_OUT": out_name,
                "PYTHONIOENCODING": "utf-8"})
    if args.demo:
        env["CBG_DEMO"] = "1"
    t0 = time.time()
    rc = None
    _runlog = os.path.join(RT, "_run_stdout.log")
    try:
        with open(_runlog, "wb") as _lf:
            r = subprocess.run([SDK, DST, "run"], stdout=_lf, stderr=subprocess.STDOUT,
                               timeout=180, env=env)
        rc = r.returncode
        if not os.path.exists(shot):
            print("---- renpy stdout (tail 1200) ----")
            with open(_runlog, "rb") as _lf:
                print(_lf.read()[-1200:].decode("utf-8", "replace"))
            for tb in ("traceback.txt", "errors.txt"):
                tbp = os.path.join(DST, tb)
                if os.path.exists(tbp):
                    print("---- %s ----" % tb)
                    print(open(tbp, encoding="utf-8", errors="replace").read()[-1500:])
            return 1
    except subprocess.TimeoutExpired:
        print("⚠ 超时（截图未出）")
        return 1
    with open(debug, "w", encoding="utf-8", newline="\n") as f:
        f.write("variant=%s\nrc=%s\ntime=%.1fs\nshot=%s\n"
                % (args.variant, rc, time.time() - t0, shot))
    print("✅ 截图 OK：%s（rc=%s，%.1fs）" % (shot, rc, time.time() - t0))
    if not args.keep_sandbox:
        shutil.rmtree(DST, ignore_errors=True)
        print("    沙箱已清理")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
