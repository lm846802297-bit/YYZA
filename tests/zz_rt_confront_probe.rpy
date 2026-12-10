init -20 python:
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

init -15 python:
    import os as _os
    def _cb(name, abnormal):
        try:
            with open(_os.path.join(config.basedir, "confront_result.txt"), "a", encoding="utf-8") as f:
                f.write(name + chr(10))
        except Exception:
            pass
    config.label_callback = _cb

init 999:
    screen say(who, what):
        style_prefix "say"
        window:
            id "window"
            if who is not None:
                text who id "who"
            text what id "what"
        timer 0.02 action Return()

    screen choice(items):
        on "show" action items[0].action
        vbox:
            for i in items:
                textbutton i.caption action i.action

    # 🔴 自动关闭手账屏幕（journal_forced 模式用 ESC 返回）
    screen notebook_3d_screen(_standalone=False):
        timer 0.3 action Return()

label splashscreen:
    jump ch3_ultimate_confront
