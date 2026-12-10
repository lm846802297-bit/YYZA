# -*- coding: utf-8 -*-
"""tools/run_dialog_shot.py —— 对话框（say 屏）真机截图探针 v2。

要点（v1 教训）：
  · ⛔ 不用 `renpy.show_screen("say", ...)` 手动造屏 —— 实测正文 xpos 不生效
    （文字贴到屏幕 x=0，与 style 的 dialogue_xpos=300 不符），几何读数全废。
  · ✅ 走真实 say：临时 Character + `preferences.afm_enable/afm_time` 自动推进，
    callback 在 `slow_done`（打字结束、推进之前）截图，拿到的是真实交互帧。

做法与 run_chapter_bg_shot.py 同源：整工程复制到沙箱、独立 save_directory，
探针 rpy 在 splashscreen 门控里跑一段演示对话。

场景：
    short   单行短句 + 短姓名
    mid     40 字（1.0 档 1 行 / 1.75 档 2 行）
    edge    80 字满行（1.0 档 2 行 / 1.75 档 3 行）
    long    长姓名（名牌宽度）
    anno    追记浮层（直接写 latest_annotation，绕过数据依赖）

用法：
    python tools/run_dialog_shot.py                     # 全场景 × 两档
    python tools/run_dialog_shot.py --scale 1.0
    python tools/run_dialog_shot.py --scenes short,edge
输出：tools/_dialog_shot/<scale>/<scene>.png + _state.txt
退出码：0＝截图齐全；1＝失败；3＝ENV（缺 SDK）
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
RT = os.path.join(HERE, "_dialog_shot")
DST = os.path.join(RT, "YYZA")

sys.path.insert(0, HERE)
from run_with_retry import run_renpy, KIND_OK  # noqa: E402  （同目录：统一启动层，2026-11-21 第二十刀）

SCENES = {
    "short": "夜里风大，走廊的窗我替您关上了。",
    "mid": "灯影在墙上晃了一下，我抬头去看，却只看见窗帘在动，屋里并没有风。",
    "edge": ("朝萩抱头苦思。他大概已经确信外人是凶手，并以此为出发点建立了种种的假设。"
             "但这些假设现在却都泡汤了。不过朝萩天性冷静，脑筋转得也很快，一定可以很快地重头开始推算。"),
    "long": "名字很长的时候，名牌会不会被截断？",
    "chain1": "夜里风大，走廊的窗我替您关上了。",
    "chain2": "灯影在墙上晃了一下，我抬头去看，却只看见窗帘在动，屋里并没有风。",
    "chain3": ("朝萩抱头苦思。他大概已经确信外人是凶手，并以此为出发点建立了种种的假设。"
               "但这些假设现在却都泡汤了。不过朝萩天性冷静，脑筋转得也很快，一定可以很快地重头开始推算。"),
    "chain4": "他抬头看我，看了很久，最后什么也没说。",
    "anno2": ("朝萩抱头苦思。他大概已经确信外人是凶手，并以此为出发点建立了种种的假设。"
              "但这些假设现在却都泡汤了。不过朝萩天性冷静，脑筋转得也很快，一定可以很快地重头开始推算。"),
    "limit": ("朝萩抱头苦思。他大概已经确信外人是凶手，并以此为出发点建立了种种的假设。"
              "但这些假设现在却都泡汤了。不过朝萩天性冷静，脑筋转得也很快，一定可以很快地重头开始推算。"
              "他抬起头，目光越过桌上的卷宗，落在门口那道尚未干透的雨痕上，久久没有移开，"
              "仿佛那上面写着什么他还没读懂的句子。"),
    "choice": "选项框取证（不渲染台词，仅 show choice screen）",
    "quick": "快捷栏取证（overlay 是否自动显示）",
    "prefs": "设置屏取证（直接 show_screen 绕开 game_menu 入口）",
    "save": "存档界面取证（file_slots，6 常规格 + 特殊槽）",
    "gallery": "鉴赏界面取证（cg_gallery 五页签）",
    "gdiag": "鉴赏屏分段诊断（不 show 屏，只计时数据层/纯函数）",
    "achdiag": "成就页口径诊断 + 定时 pause 遇 modal 实测（第二十刀 §二/§四）",
}
## limit —— 2026-11-19 第八刀补：**超限**长句（约 130 字，超出 check_line_len80 的 80 字上限），
##   只为测「4 行时框内是否溢出」这一边界；⛔ 不得当作剧本口径的样例。
## 场景用途（2026-11-19 第八刀 · 主人点名「跑真实剧情」的自动化近似）：
##   chain1..4 —— 连续四句切换（13/30/100/18 字），验框体是否随内容抖动、▼ 是否稳定、
##                名牌自适应宽度在同角色连续说话时是否不跳。
##   anno2     —— 追记浮层 + 100 字长段落叠加（原来 anno 只有 16 字短句，测不到重叠）。

PROBE_HEAD = '''# -*- coding: utf-8 -*-
## 对话框截图探针 v2（真实 say + AFM 自动推进）
init 1900 python:
    import os
    if os.environ.get("DLG_SHOT") == "1":
        store._dlg_armed = True
        store._dlg_dir = os.environ["DLG_SHOT_DIR"]
        store._dlg_idx = 0
        store._dlg_pending = {}

init python:
    import os as _dlg_os

    def _dlg_shot(name):
        try:
            renpy.screenshot(_dlg_os.path.join(store._dlg_dir, name + ".png"))
        except Exception as e:
            try:
                with open(_dlg_os.path.join(store._dlg_dir, "_shot_err.txt"), "a",
                          encoding="utf-8") as f:
                    f.write("%s: %r\\n" % (name, e))
            except Exception:
                pass

    def _dlg_state(tag):
        try:
            w = renpy.style.get_style("window")
            d = renpy.style.get_style("say_dialogue")
            with open(_dlg_os.path.join(store._dlg_dir, "_state.txt"), "a",
                      encoding="utf-8") as f:
                f.write("[%s] scale=%r win_ymin=%r win_ymax=%r dlg_xmin=%r dlg_xmax=%r "
                        "dlg_ypos=%r line_spacing=%r size=%r\\n" %
                        (tag, getattr(preferences, "text_size_scale", None),
                         getattr(w, "yminimum", None), getattr(w, "ymaximum", None),
                         getattr(d, "xminimum", None), getattr(d, "xmaximum", None),
                         getattr(d, "ypos", None), getattr(d, "line_spacing", None),
                         getattr(d, "size", None)))
        except Exception as e:
            try:
                with open(_dlg_os.path.join(store._dlg_dir, "_state_err.txt"), "a",
                          encoding="utf-8") as f:
                    f.write("state(%s): %r\\n" % (tag, e))
            except Exception:
                pass

    def _dlg_cb(event, **kwargs):
        """Character callback：打字结束（slow_done）时按队列截图。"""
        if event == "slow_done":
            _n = store._dlg_pending.pop("next", None)
            if _n is not None:
                _dlg_shot(_n)
                _dlg_state(_n)

    def _dlg_arm(name):
        store._dlg_pending["next"] = name

    ## 2026-11-19 第十二刀：选项框真机取证。choice 屏需要 (caption, action) 对象，
    ##   这里造最小替身（caption/action/chosen 三属性），走真实 choice screen 渲染，
    ##   padding/borders/字体全部走真机 style，不是合成图。
    class _DlgFakeItem(object):
        def __init__(self, cap):
            self.caption = cap
            self.action = Return(0)
            self.chosen = False

    def _dlg_shot_choice():
        try:
            items = [_DlgFakeItem(u"「我替您关上了，您早些歇息。」"),
                     _DlgFakeItem(u"「那扇窗……昨天是谁开的？」")]
            renpy.show_screen("choice", items=items)
            renpy.pause(0.2, hard=True)
            _dlg_shot("choice")
            renpy.hide_screen("choice")
        except Exception as e:
            try:
                with open(_dlg_os.path.join(store._dlg_dir, "_choice_err.txt"), "a",
                          encoding="utf-8") as f:
                    f.write("%r\\n" % (e,))
            except Exception:
                pass

    def _dlg_gdiag():
        """2026-11-21 第十八刀：鉴赏屏分段诊断。
        **不 show 屏**（cg_gallery 一 show 就卡死），只量数据层与纯函数耗时，
        把"哪一段慢"从猜测变成读数。"""
        import time
        _r = []
        try:
            _r.append("CG_CATALOG=%d" % len(store.CG_CATALOG))
            _r.append("CG_THUMB=%d" % len(store.CG_THUMB))
            _t0 = time.time()
            _pr = store.portrait_roles_present()
            _r.append("portrait_roles_present=%d items %.3fs" % (len(_pr), time.time() - _t0))
            _t0 = time.time()
            for _cid in list(store.CG_CATALOG.keys())[:20]:
                store.compute_fit_size("images/cg/" + store.CG_CATALOG[_cid][2], 96, 88)
            _r.append("compute_fit_size x20 %.3fs" % (time.time() - _t0))
            _t0 = time.time()
            for _cid in list(store.CG_CATALOG.keys())[:20]:
                store.CG_THUMB.get(_cid)
            _r.append("CG_THUMB.get x20 %.3fs" % (time.time() - _t0))
        except Exception as _e:
            _r.append("ERR %r" % (_e,))
        try:
            with open(_dlg_os.path.join(store._dlg_dir, "_gdiag.txt"), "a", encoding="utf-8") as _f:
                _f.write("\\n".join(_r) + "\\n")
        except Exception:
            pass

    def _dlg_achdiag():
        """2026-11-21 第二十刀：成就页口径诊断 —— 直接读 persistent.unlocked_cg，不依赖屏渲染。"""
        _r = []
        try:
            _cgs = getattr(persistent, "unlocked_cg", None) or {}
            _r.append("unlocked_cg type=%s len=%d" % (type(_cgs).__name__, len(_cgs)))
            try:
                _r.append("keys[:6]=%r" % (list(_cgs.keys())[:6],))
            except Exception:
                _r.append("keys not listable")
            _n = store._ach_count(_cgs) if hasattr(store, "_ach_count") else -1
            _r.append("ach_count=%r  half=%r  all=%r" % (_n, _n >= 10, _n >= 20))
            _r.append("week_ever_reached=%r" % (getattr(persistent, "week_ever_reached", None),))
            _r.append("CG_CATALOG=%d" % len(store.CG_CATALOG))
        except Exception as _e:
            _r.append("ERR %r" % (_e,))
        try:
            with open(_dlg_os.path.join(store._dlg_dir, "_achdiag.txt"), "a", encoding="utf-8") as _f:
                _f.write("\\n".join(_r) + "\\n")
        except Exception:
            pass

    def _dlg_pausemodal():
        """定时 pause 遇上 modal True 会不会也死锁？（rt_ep02 三处用的正是这个形态）"""
        _r = []
        try:
            _t0 = renpy.get_game_runtime()
            renpy.show_screen("achievement_gallery")
            renpy.pause(0.3, modal=False)
            _r.append("PAUSE_0.3_MODAL returned in %.3fs" % (renpy.get_game_runtime() - _t0))
        except Exception as _e:
            _r.append("ERR %r" % (_e,))
        try:
            with open(_dlg_os.path.join(store._dlg_dir, "_pausemodal.txt"), "a", encoding="utf-8") as _f:
                _f.write("\\n".join(_r) + "\\n")
        except Exception:
            pass
'''

PROBE_FLOW = '''label _dlg_entry:
    $ _s = float(os.environ.get("DLG_SCALE", "1.0"))
    $ preferences.text_size_scale = _s
    $ apply_text_scale()
    $ preferences.afm_enable = True
    $ preferences.afm_time = 1.1
    ## ⚠ 探针专用 Character 必须显式给 size 标签：kind=adv 会继承默认角色的
    ##   what_prefix（含 apply_text_scale 写入的 {size=N}），实测 1.0 档被继承
    ##   成 57px / 1.75 档 63px，量出的行宽与档位全部错配。真实角色走
    ##   apply_text_scale 的同款标签，这里按档位显式复刻。
    $ _sz = int(gui.text_size * _s)
    scene bg_hall_night
    show spr_hiasa_01 as _dlg_spr at right

    ## 2026-11-19 第五刀补：走 `kind=` 继承**真实角色**（hiasa/makkato），
    ##   这样 who_args/what_args 里的 namebox_style 与角色色才是真机的走法。
    ##   直接传 namebox_style= 实测无效（边框仍是 accent 金 184,146,74）——
    ##   `namebox_style` 需要经 Character 的 split_properties 进 properties，
    ##   运行时手写 kwarg 未必分流；用 kind 继承可复刻 define 时的真实路径。
    $ _d = Character(kind=hiasa, callback=_dlg_cb, ctc=None,
                      what_prefix="{size=%d}" % _sz, what_suffix="{/size}")
'''
PROBE_LONGNAME = '''    $ _d2 = Character("麦卡托·卢兹·柯尼希斯瓦尔德", kind=makkato,
                      callback=_dlg_cb, ctc=None,
                      what_prefix="{size=%d}" % _sz, what_suffix="{/size}")
'''
PROBE_TAIL = '''    $ renpy.quit()
    return
'''


def build_flow(scenes):
    body = [PROBE_FLOW]
    if "short" in scenes:
        body.append('    $ _dlg_arm("short")\n    _d "夜里风大，走廊的窗我替您关上了。"\n')
    if "mid" in scenes:
        body.append('    $ _dlg_arm("mid")\n'
                    '    _d "灯影在墙上晃了一下，我抬头去看，却只看见窗帘在动，屋里并没有风。"\n')
    if "edge" in scenes:
        body.append('    $ _dlg_arm("edge")\n    _d "%s"\n' % SCENES["edge"])
    if "long" in scenes:
        body.append(PROBE_LONGNAME)
        body.append('    $ _dlg_arm("long")\n'
                    '    _d2 "名字很长的时候，名牌会不会被截断？"\n')
    if "anno" in scenes:
        body.append('    $ store.latest_annotation = ("c99", "追记", '
                    '"他说的那口钟，三年前就拆了——那么十二月的夜里，他听见的是什么？")\n')
        body.append('    $ _dlg_arm("anno")\n'
                    '    _d "追记的是框顶上方这一条，不应压住正文与名牌。"\n')
    if "chain" in scenes:
        ## 连续四句真实台词，每句各截一张：验框体不随内容抖动、▼ 稳定、名牌不跳。
        for _i in range(1, 5):
            body.append('    $ _dlg_arm("chain%d")\n    _d "%s"\n' % (_i, SCENES["chain%d" % _i]))
    if "anno2" in scenes:
        body.append('    $ store.latest_annotation = ("c99", "追记", '
                    '"他说的那口钟，三年前就拆了——那么十二月的夜里，他听见的是什么？")\n')
        body.append('    $ _dlg_arm("anno2")\n    _d "%s"\n' % SCENES["anno2"])
    if "limit" in scenes:
        body.append('    $ _dlg_arm("limit")\n    _d "%s"\n' % SCENES["limit"])
    if "choice" in scenes:
        ## 2026-11-19 第十二刀：选项框真机取证（自带截图，不走 _dlg_arm 队列）
        body.append('    $ _dlg_shot_choice()\n')
    if "quick" in scenes:
        ## 2026-11-19 第十三刀：快捷栏取证。
        ##   实测 overlay_screens.append("quick_menu") 在探针沙箱里**不自动渲染**
        ##   （改动前后截图都没有它）⇒ 这里强制 show，先让"栏本身"可被看见再谈改位置。
        body.append('    $ renpy.show_screen("quick_menu")\n')
        body.append('    $ _dlg_arm("quick")\n    _d "快捷栏取证：这一帧里应该能看到它。"\n')
    if "prefs" in scenes:
        ## 2026-11-19 第十四刀：设置屏取证。直接 show_screen 绕开 game_menu 的进入路径
        ##（菜单层在探针环境拍不到，与 quick_menu 同一类问题：先证明"屏能渲染"）。
        body.append('    $ renpy.show_screen("preferences")\n')
        ## ⚠ 1.5s：game_menu 有 ui_menu_fade 淡入（0.3s 时底图 alpha 还很低 ⇒ 露出游戏画面，
        ##   会让人误判"设置屏没有暗底 / 文字不可读"。必须等淡入完成再拍。）
        body.append('    $ renpy.pause(1.5, hard=True)\n')
        body.append('    $ _dlg_shot("prefs")\n')
        body.append('    $ renpy.hide_screen("preferences")\n')
    if "save" in scenes:
        ## 2026-11-20 第十五刀：存档界面取证（同样等 ui_menu_fade 淡入）。
        body.append('    $ renpy.show_screen("file_slots", title=_("保存游戏"), is_save=True)\n')
        body.append('    $ renpy.pause(1.5, hard=True)\n')
        body.append('    $ _dlg_shot("save")\n')
        body.append('    $ renpy.hide_screen("file_slots")\n')
    if "gallery" in scenes:
        ## 2026-11-21 第十六刀 / 2026-11-20 扩：鉴赏区五页签连拍
        ## （CG／音乐／成就／结局／解答）。modal 已由 strip_screen_modals 在沙箱内剥除。
        for _out, _scr in GALLERY_TABS:
            body.append('    $ renpy.show_screen("%s")\n' % _scr)
            body.append('    $ renpy.pause(1.5, hard=True)\n')
            body.append('    $ _dlg_shot("%s")\n' % _out)
            body.append('    $ renpy.hide_screen("%s")\n' % _scr)
    if "gdiag" in scenes:
        ## 2026-11-21 第十八刀：分段诊断。**不 show 屏**（show 会卡死），只计数据层与纯函数，
        ## 用于把"到底哪一段慢"从猜测变成读数。
        body.append('    $ _dlg_gdiag()\n')
        body.append('    $ _dlg_shot("gdiag")\n')
    if "achdiag" in scenes:
        ## 2026-11-21 第二十刀：先读 persistent 口径，再实测「定时 pause + modal」；
        ## 两件事放同一轮里做，省一次沙箱复制（≈11s）与一次真机启动。
        body.append('    $ _dlg_achdiag()\n')
        body.append('    $ _dlg_pausemodal()\n')
        body.append('    $ _dlg_shot("achdiag")\n')
    body.append(PROBE_TAIL)
    return PROBE_HEAD + "".join(body)


## 2026-11-20：鉴赏区五个页签屏（CG／音乐／成就／结局／解答）全部是
## `tag menu` + `modal True` ⇒ 探针 show_screen + pause 会死锁，须逐个剥 modal。
## ⚠ 只改沙箱副本；modal 只影响输入屏蔽、不影响布局 ⇒ 截图仍代表真机。
GALLERY_TABS = [
    ("gallery_cg",       "cg_gallery"),
    ("gallery_music",    "music_gallery"),
    ("gallery_achv",     "achievement_gallery"),
    ("gallery_ending",   "ending_gallery"),
    ("gallery_solution", "solution_gallery"),
]


def _strip_modal_block(text, screen_name):
    """定位 `screen <name>(` 的块（到下一个列首非注释行为止），删掉块内单行的 modal True。"""
    import re
    m = re.search(r"^screen\s+%s\(" % re.escape(screen_name), text, re.M)
    if not m:
        return text, 0
    lines = text.split("\n")
    start = text[:m.start()].count("\n")
    i = start + 1
    end = len(lines)
    while i < len(lines):
        ln = lines[i]
        if ln.strip() == "" or ln[:1] in (" ", "\t") or ln.strip().startswith("#"):
            i += 1
            continue
        end = i
        break
    removed = 0
    for j in range(start, end):
        if lines[j].strip() == "modal True":
            lines[j] = None
            removed += 1
    if not removed:
        return text, 0
    return "\n".join(l for l in lines if l is not None), removed


def strip_screen_modals(dst, names):
    """在沙箱 game/ 下按屏名剥 modal True。返回 (剥掉的 (屏名,文件名) 列表, 是否写盘成功)。"""
    changed = []
    layer = os.path.join(dst, "game")
    for root, _dirs, files in os.walk(layer):
        for fn in sorted(files):
            if not fn.endswith(".rpy"):
                continue
            p = os.path.join(root, fn)
            try:
                src = open(p, "rb").read().decode("utf-8")
            except Exception:
                continue
            txt = src
            for nm in names:
                if ("screen %s(" % nm) not in txt:
                    continue
                txt, r = _strip_modal_block(txt, nm)
                if r:
                    changed.append((nm, fn))
            if txt != src:
                with open(p, "w", encoding="utf-8", newline="") as f:
                    f.write(txt)
                if open(p, "rb").read().decode("utf-8") != txt:
                    return changed, False
    return changed, True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", default="1.0,1.75")
    ap.add_argument("--scenes", default="short,mid,edge,long,anno")
    ap.add_argument("--keep-sandbox", action="store_true")
    ap.add_argument("--timeout", type=int, default=200, help="单次启动墙钟上限（秒）")
    ap.add_argument("--attempts", type=int, default=4, help="最多启动尝试次数（含首次）")
    ap.add_argument("--reset-persistent", action="store_true",
                    help="起跑前清空探针 persistent（隔离上一轮解锁残留）")
    args = ap.parse_args()

    if not os.path.exists(SDK):
        print("ENV：缺 Ren'Py SDK")
        return 3

    scenes = [s.strip() for s in args.scenes.split(",") if s.strip()]
    bad = [s for s in scenes if s not in SCENES and s not in ("anno", "chain")]
    if bad:
        print("未知场景：%s" % ",".join(bad))
        return 1
    scales = [float(s.strip()) for s in args.scale.split(",") if s.strip()]

    os.makedirs(RT, exist_ok=True)
    if args.reset_persistent:
        ## 2026-11-21：探针 persistent 与生产隔离（options.rpy 里改成 -probe-dlg）；
        ## 上一轮「620 张已达成」很可能就是这里的残留，不重置会污染下一轮读数。
        pers = os.path.join(os.environ.get("APPDATA", ""), "RenPy", "WingedDarkness-probe-dlg")
        if os.path.isdir(pers):
            shutil.rmtree(pers, ignore_errors=True)
        print("[0/4] 探针 persistent 已重置：%s" % pers)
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
                       'define config.save_directory = "WingedDarkness-probe-dlg"', 1)
        if s2 != s:
            with open(opt, "w", encoding="utf-8", newline="\n") as f:
                f.write(s2)
            print("      [隔离] save_directory → WingedDarkness-probe-dlg")
    else:
        print("[1/4] 复用沙箱")

    ## 2026-11-20：gallery 场景专用补丁。show_screen + 含 modal True 的屏 +
    ## pause 会死锁（2026-11-21 那轮的「鉴赏屏卡死」即此，非游戏缺陷）。
    if "gallery" in scenes:
        names = [s for _o, s in GALLERY_TABS]
        got, okw = strip_screen_modals(DST, names)
        if not okw:
            print("      [warn] modal 剥除后写盘校验失败")
            return 1
        if got:
            print("      [探针补丁] 已剥 modal：%s" % "、".join("%s(%s)" % g for g in got))
        else:
            print("      [warn] 未剥到任何 modal —— 屏名可能改了，gallery 场景会超时")

    try:
        _pd = os.path.join(os.environ.get("APPDATA", ""), "RenPy",
                           "WingedDarkness-probe-dlg", "persistent")
        if os.path.exists(_pd):
            os.remove(_pd)
            print("      [重置] 探针 persistent")
    except Exception as _e:
        print("      [warn] persistent 重置失败：%s" % _e)

    flow = build_flow(scenes)
    probe_path = os.path.join(DST, "game", "_dlg_probe.rpy")
    with open(probe_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(flow)
    back = open(probe_path, encoding="utf-8").read()
    assert back == flow, "探针 rpy 写盘校验失败"
    print("[2/4] 探针已写入（scenes=%s）" % ",".join(scenes))

    vp = os.path.join(DST, "game", "_voice_probe.rpy")
    if not os.path.exists(vp):
        print("❌ 挂载点缺失：_voice_probe.rpy")
        return 1
    src = open(vp, encoding="utf-8").read()
    if "label splashscreen:" not in src:
        print("❌ _voice_probe.rpy 无 label splashscreen")
        return 1
    if "_dlg_armed" not in src:
        gate = ('\n    # 对话框截图探针（定义在 _dlg_probe.rpy）。\n'
                '    if getattr(renpy.store, "_dlg_armed", False):\n'
                '        jump _dlg_entry\n')
        src = src.replace("label splashscreen:\n", "label splashscreen:\n" + gate, 1)
        with open(vp, "w", encoding="utf-8", newline="\n") as f:
            f.write(src)
        print("[3/4] 门控已注入")
    else:
        print("[3/4] 门控已存在")

    print("[4/4] 真机启动并截图...")
    ok = True
    for sc in scales:
        outdir = os.path.join(RT, ("%.2f" % sc).replace(".", "_"))
        os.makedirs(outdir, exist_ok=True)
        for _n in ["_state.txt", "_shot_err.txt", "_state_err.txt"] + [s + ".png" for s in scenes]:
            _p = os.path.join(outdir, _n)
            if os.path.exists(_p):
                os.remove(_p)
        env = {"DLG_SHOT": "1", "DLG_SHOT_DIR": outdir,
               "DLG_SCALE": "%.2f" % sc,
               "PYTHONIOENCODING": "utf-8"}
        _runlog = os.path.join(outdir, "_run_stdout.log")
        t0 = time.time()
        ## 2026-11-21 第二十刀：启动层收口到 tools/run_with_retry.py ——
        ## 重试只对 crash(0xC0000005) / timeout 生效，rc=1 这类确定性失败不重试（白烧墙钟）。
        ## （旧注释「无音频必崩 75%」已被实测推翻：Start-Process 直启 5/5、无音频 4/4；
        ##   崩的是 subprocess+stdout 重定向形态、且崩在首输出之前。见记忆 §第二十刀 §三）
        res = run_renpy(DST, sdk=SDK, timeout=args.timeout, attempts=args.attempts,
                        out_log=_runlog, extra_env=env, verbose=True)
        rc = res.rc
        if rc != 0:
            print("⚠ scale=%s 启动未成功（kind=%s rc=%s，%d 次尝试）"
                  % (sc, res.kind, rc, res.attempts))
            ok = False
            continue
        ## 场景名 → 实际产物名（2026-11-19 第八刀：chain 一个场景产 4 张、anno2 名字即产物名）
        need = []
        for n in scenes:
            if n == "chain":
                need += ["chain%d" % i for i in range(1, 5)]
            elif n == "anno2":
                need.append("anno2")
            elif n == "gallery":
                need += [o for o, _s in GALLERY_TABS]
            else:
                need.append(n)
        missing = [n for n in need if not os.path.exists(os.path.join(outdir, n + ".png"))]
        if missing:
            ok = False
            print("❌ scale=%s 缺图：%s（rc=%s）" % (sc, ",".join(missing), rc))
            with open(_runlog, "rb") as _lf:
                print("---- renpy stdout (tail 1500) ----")
                print(_lf.read()[-1500:].decode("utf-8", "replace"))
            for tb in ("traceback.txt", "errors.txt"):
                tbp = os.path.join(DST, tb)
                if os.path.exists(tbp):
                    print("---- %s ----" % tb)
                    print(open(tbp, encoding="utf-8", errors="replace").read()[-1500:])
        else:
            print("✅ scale=%s 截图 OK（rc=%s，%.1fs）" % (sc, rc, time.time() - t0))
        st = os.path.join(outdir, "_state.txt")
        if os.path.exists(st):
            print("   " + open(st, encoding="utf-8").read().strip().replace("\n", "\n   "))

    # ⚠ Ren'Py 运行会在沙箱写 game/cache/shaders.txt（含 \r\r 双重转换），
    #   check_eol_corruption 会把沙箱算进仓库扫描根 ⇒ 跑完必须清掉该缓存，
    #   否则 --keep-sandbox 留下的沙箱会变成门禁假红（2026-11-19 实证）。
    _sh = os.path.join(DST, "game", "cache", "shaders.txt")
    if os.path.exists(_sh):
        try:
            os.remove(_sh)
            print("    已清理沙箱 cache/shaders.txt")
        except Exception:
            pass

    if not args.keep_sandbox:
        shutil.rmtree(DST, ignore_errors=True)
        print("    沙箱已清理")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
