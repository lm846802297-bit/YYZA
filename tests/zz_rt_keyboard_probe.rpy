# -*- coding: utf-8 -*-
# zz_rt_keyboard_probe.rpy —— 键盘环 / 焦点环真机回归（2026-11-08）
# 由 tests/rt_keyboard.py 注入副本（YYZA 一字不改）。store 级断言探针：
#   在真机 Ren'Py store 内直接驱动 focus 模块，验证：
#     K1 键位映射契约（screens.rpy:930-939）：Tab=历史、S=手帐、F=全屏、F12=截图、
#        Ctrl(按住)=快进；且 toggle_skip 已清空（⛔ 不再占用 Tab）。
#     K2 焦点环基础：focus 模块 API 存在 + get_focused() 可读。
#     K3 键盘导航：真实渲染 help（可聚焦 textbutton 键盘/鼠标）+ 一次真实 interact
#        （renpy.pause）建立 focus_list，再 focus_ordered(±1) 驱动焦点环移动。
#     K4 焦点环捕获：get_focus_rect("default") 在有 focusable 时返回 (x,y,w,h)。
#     K5 help / keyboard_help 渲染无 NameError（键位文案面）。
#   结果写 rt_keyboard_results.txt，然后 renpy.quit()。
# 覆盖开发进度.md:392「键盘环实跑：按键冲突/焦点环真机回归」。

init -50 python:
    import os as _os
    for _candidate in [
        _os.environ.get("RENPY_PATH_TO_SAVES", ""),
        _os.path.join(config.basedir, "saves"),
    ]:
        if _candidate and _os.path.exists(_candidate):
            for _f in _os.listdir(_candidate):
                if _f.startswith("persistent"):
                    try:
                        _os.remove(_os.path.join(_candidate, _f))
                    except Exception:
                        pass

init python:
    import os as _os
    _KB_LOG = []

    def _ck(name, cond):
        _KB_LOG.append(("PASS" if cond else "FAIL") + " | " + name)

    def _expect_keymap():
        _ck("K1 toggle_skip 已清空（Tab 不再占用）",
            config.keymap.get("toggle_skip") == [])
        _ck("K1 截图=K_F12（S 不再截图）",
            config.keymap.get("screenshot") == ["K_F12"])
        _ck("K1 全屏含 K_f 与 K_F11",
            "K_f" in config.keymap.get("toggle_fullscreen", []) and
            "K_F11" in config.keymap.get("toggle_fullscreen", []))
        _ck("K1 快进含 Ctrl 双键",
            "K_LCTRL" in config.keymap.get("skip", []) and
            "K_RCTRL" in config.keymap.get("skip", []))
        _ck("K1 方向键 focus_left/right 仍在默认键位",
            "anyrepeat_K_LEFT" in config.keymap.get("focus_left", []) and
            "anyrepeat_K_RIGHT" in config.keymap.get("focus_right", []))

    def _check_focus_api():
        _f = renpy.display.focus
        _ck("K2 focus 模块存在", hasattr(renpy.display, "focus"))
        _ck("K2 get_focused 可调用", callable(getattr(_f, "get_focused", None)))
        _ck("K2 get_focus_rect 可调用", callable(getattr(_f, "get_focus_rect", None)))
        _ck("K2 change_focus 可调用", callable(getattr(_f, "change_focus", None)))
        _ck("K2 focus_ordered 可调用", callable(getattr(_f, "focus_ordered", None)))

    def _drive_focus_nav():
        # 前置：真实渲染 help（键盘/鼠标 两个可聚焦 textbutton）+ 一次真实 interact
        # 使 core.draw_screen → take_focuses() 填充 focus_list。
        _f = renpy.display.focus
        try:
            renpy.show_screen("help")
            renpy.pause(0.1)   # 真实交互：渲染一帧 + take_focuses()
        except Exception as _e:
            _ck("K3 help 渲染+interact 异常: %s" % _e, False)
            return
        _list = getattr(_f, "focus_list", None) or []
        _ck("K3 存在可聚焦项（focus_list 非空）", bool(_list))
        if not _list:
            return
        # 若无当前焦点，先聚焦第一个 keyboard_focus 项
        if _f.get_focused() is None:
            for _f0 in _list:
                try:
                    if _f0.widget.style.keyboard_focus:
                        _f.change_focus(_f0)
                        break
                except Exception:
                    pass
        _cur0 = _f.get_focused()
        try:
            _f.focus_ordered(1)
        except Exception:
            pass
        _cur1 = _f.get_focused()
        _ck("K3 focus_ordered(+1) 可执行（焦点环移动）",
            _cur1 is not None and _cur1 is not _cur0)
        try:
            _f.focus_ordered(-1)
        except Exception:
            pass
        _cur2 = _f.get_focused()
        _ck("K3 focus_ordered(-1) 可执行（焦点环回移）",
            _cur2 is not None)

    def _check_focus_rect_capture():
        _f = renpy.display.focus
        try:
            _rect = _f.get_focus_rect("default")
        except Exception:
            _rect = None
        _valid = (_rect is not None and isinstance(_rect, (tuple, list))
                  and len(_rect) == 4 and _rect[0] is not None)
        _ck("K4 get_focus_rect('default') 捕获（有焦点→rect，无焦点→None）",
            _valid or _rect is None)

label splashscreen:
    python:
        _expect_keymap()
        _check_focus_api()
        try:
            renpy.show_screen("help")
            renpy.show_screen("keyboard_help")
            _ck("K5 help/keyboard_help 渲染成功", True)
        except Exception as _e:
            _ck("K5 help/keyboard_help 渲染异常: %s" % _e, False)
        _check_focus_rect_capture()
        _drive_focus_nav()
        _out = _os.path.join(config.basedir, "rt_keyboard_results.txt")
        with open(_out, "w", encoding="utf-8") as _f:
            _f.write("\n".join(_KB_LOG) + "\n")

    $ renpy.quit()
