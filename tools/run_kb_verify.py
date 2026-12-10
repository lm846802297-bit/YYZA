# -*- coding: utf-8 -*-
"""A1 缓推真机验证：调真实 nohu_map_screen，在缓推进行中与结束归位各截一帧，
量化镜头推进（进行中帧 vs 归位帧）+ 归位后节点按钮可点区精确。
"""
import os, sys, shutil, subprocess, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wb_io  # noqa: E402
from run_with_retry import run_renpy

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
RT = os.path.join(HERE, "_nohu_map_shot")
DST = os.path.join(RT, "YYZA")

PROBE = '''# -*- coding: utf-8 -*-
init 1900 python:
    import os
    if os.environ.get("KB_VERIFY") == "1":
        store._kb_armed = True
        store._kb_dir = os.environ["KB_VERIFY_DIR"]
        store._kb_step = 0
        store._kb_png = ""
        store._kb_rects = []

    def _kb_focus():
        rects = []
        allr = []
        for _f in renpy.display.focus.focus_list:
            try:
                w = _f.w; h = _f.h; x = _f.x; y = _f.y
            except Exception:
                continue
            if w and h:
                allr.append((int(x), int(y), int(w), int(h)))
            if w and h and w < 400 and h < 200:
                rects.append((int(x), int(y), int(w), int(h), int(x+w/2.0), int(y+h/2.0)))
        store._kb_rects = rects
        store._kb_all = allr

screen _kb_shot_screen(_delay=0.0, _outpath=""):
    # 2026-11-21（判据 ㉖）：⛔ 不能 modal —— 顶层截图屏一旦 modal，会把底层
    # nohu_map_screen 的 textbutton 全部挡出 focus_list ⇒ _kb_focus() 永远拿到 []。
    # 本屏只是透明叠层 + timer，不 modal 不影响截图。
    zorder 300
    # call screen 驱动 interact；interact 推进期间底下地图屏的 Ken Burns 缓推同步走。
    # timer _delay 秒后在屏仍在栈时截屏，再 Return 退栈（map_shot 探针成熟范式）。
    add Solid("#00000000")
    timer _delay action [Function(renpy.screenshot, _outpath),
                         Function(_kb_focus),
                         Return("go")]

label _kb_entry:
    $ store.nohu_chapter = 0
    $ store.nohu_visited = ["senbon_gate"]
    $ store.nohu_cur_place = "senbon_gate"
    $ store.nohu_time = "夜"
    $ renpy.preferences.transitions = 0
    $ renpy.preferences.text_cps = 0
    # 底下 show 真实地图屏（开始 Ken Burns 缓推），顶层用连续 call screen 推进 interact。
    # 缓推动画按交互时间走：每次 call screen 的 _delay 就是该帧距缓推开始的时长。
    $ renpy.show_screen("nohu_map_screen")
    # 帧1：缓推进行中（0.4s，zoom 介于 1.04->1.0）
    $ store._kb_png = os.path.join(store._kb_dir, "kb_mid.png")
    call screen _kb_shot_screen(_delay=0.4, _outpath=store._kb_png)
    $ store._kb_mid_rects = list(store._kb_rects)
    $ store._kb_mid_all = list(store._kb_all)
    # 帧2：缓推结束归位（累计约 0.4+1.5=1.9s > 1.2s，zoom=1.0）
    $ store._kb_png = os.path.join(store._kb_dir, "kb_end.png")
    call screen _kb_shot_screen(_delay=1.5, _outpath=store._kb_png)
    $ store._kb_end_rects = list(store._kb_rects)
    $ store._kb_end_all = list(store._kb_all)
    $ renpy.hide_screen("nohu_map_screen")
    python:
        _lines = ["KB VERIFY RESULT",
                  "mid rects  (0.4s)  = %s" % (store._kb_mid_rects,),
                  "end rects  (1.9s)  = %s" % (store._kb_end_rects,),
                  "mid ALL focus (0.4s) = %s" % (store._kb_mid_all,),
                  "end ALL focus (1.9s) = %s" % (store._kb_end_all,)]
        with open(os.path.join(store._kb_dir, "kb_log.txt"), "w", encoding="utf-8") as _fh:
            _fh.write("\\n".join(_lines) + "\\n")
    $ renpy.quit()
'''

def main():
    if not os.path.exists(SDK):
        print("ENV：缺 Ren'Py SDK"); return 3
    os.makedirs(RT, exist_ok=True)
    shutil.copytree(SRC, DST,
                    ignore=shutil.ignore_patterns("*.rpyc", "cache", "saves",
                                                  "*.log", "traceback.txt", "errors.txt",
                                                  "*.bak*"),
                    dirs_exist_ok=True)

    # 2026-11-21（判据 ㉔）：nohu_map_screen 是 `modal True`；本探针在它上面再 `call screen`
    # 一个带 timer 的截图屏。modal 只影响输入屏蔽、不影响布局 ⇒ 与画廊同一手法：
    # **只在这个沙箱副本里**剥掉 modal，生产零改动。
    from run_dialog_shot import strip_screen_modals
    _mchanged, _mok = strip_screen_modals(DST, ["nohu_map_screen"])
    print("[modal] stripped=%s 写盘成功=%s" % (_mchanged, _mok))
    if not _mok:
        print("WARN 剥 modal 写盘失败")
    # 注入探针 + 清掉会干扰的旧探针
    probe_path = os.path.join(DST, "game", "_kb_verify_probe.rpy")
    probe_lines = PROBE.count("\n")
    wb_io.write_checked(probe_path, PROBE, "\n",
                        must_contain=("_kb_shot_screen",))
    written = open(probe_path, encoding="utf-8").read()
    assert "_kb_shot_screen" in written, "写后自检失败：探针内容未落盘"
    print("[probe] _kb_verify_probe.rpy 已写入 (%d 行)" % probe_lines)
    for stale in ["_probe_zoom_anchor.rpy", "_nohu_map_shot_probe.rpy"]:
        p = os.path.join(DST, "game", stale)
        if os.path.exists(p): os.remove(p)

    vp = os.path.join(DST, "game", "_voice_probe.rpy")
    src = open(vp, encoding="utf-8").read()
    if "_kb_armed" not in src:
        gate = ('\n    if getattr(renpy.store, "_kb_armed", False):\n'
                '        jump _kb_entry\n')
        before_lines = src.count("\n")
        src = src.replace("label splashscreen:\n", "label splashscreen:\n"+gate, 1)
        wb_io.write_checked(vp, src, "\n", expect_delta=3,
                            must_contain=("_kb_armed",))
        after = open(vp, encoding="utf-8").read()
        assert "_kb_armed" in after and after.count("\n") == before_lines + 3, \
            "写后自检失败：门控未落盘或行数不符"
        print("[gate] armed branch injected")

    for f in ["kb_log.txt","kb_mid.png","kb_end.png"]:
        p = os.path.join(RT, f)
        if os.path.exists(p): os.remove(p)

    print("真机 A1 缓推验证 ...")
    _runlog = os.path.join(RT, "_run_stdout.log")
    ## 2026-11-21（启动层收口）：并入统一层；crash/timeout 自动重试、默认 dummy 音频、退出码分类。
    res = run_renpy(DST, sdk=SDK, timeout=180, attempts=3, out_log=_runlog,
                    extra_env={"KB_VERIFY": "1", "KB_VERIFY_DIR": RT}, verbose=True)
    rc = res.rc
    print("renpy rc=%s kind=%s 用时 %.1fs（%d 次尝试）"
          % (rc, res.kind, res.elapsed, res.attempts))
    if rc != 0:
        print(res.log_tail)
        tb = os.path.join(DST, "traceback.txt")
        if os.path.exists(tb):
            print(open(tb, encoding="utf-8", errors="replace").read()[-2000:])

    logp=os.path.join(RT,"kb_log.txt")
    if os.path.exists(logp): print("---- kb_log ----"); print(open(logp,encoding="utf-8").read())
    else: print("❌ kb_log 未生成"); return 1
    for f in ["kb_mid.png","kb_end.png"]:
        p=os.path.join(RT,f)
        print(("✅ %s %dKB"%(f,os.path.getsize(p)//1024)) if os.path.exists(p) else ("❌ %s 缺"%f))
    return 0

if __name__=="__main__": sys.exit(main())
