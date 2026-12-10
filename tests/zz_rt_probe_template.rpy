init python:
    # 在 init 阶段删除 persistent 文件（如果存在）
    import os as _os
    for _candidate in [
        _os.environ.get("RENPY_PATH_TO_SAVES", ""),
        _os.path.join(config.basedir, "saves"),
    ]:
        if _candidate:
            _pf = _os.path.join(_candidate, "persistent")
            if _os.path.exists(_pf):
                try:
                    _os.remove(_pf)
                except Exception:
                    pass

init python:
    import os as _os
    def _cb(name, abnormal):
        try:
            with open(_os.path.join(config.basedir, "d0_result.txt"), "a", encoding="utf-8") as f:
                f.write(name + "\n")
        except Exception:
            pass
    config.label_callback = _cb
    # 确保 _seen_* 是正确类型
    _ps = renpy.game.persistent
    for _k in ("_seen_ever", "_seen_images", "_seen_audio", "_seen_translates"):
        if not isinstance(getattr(_ps, _k, None), (set, dict)):
            setattr(_ps, _k, {})

# 自动点击 say/choice 屏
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

# 覆盖默认 splashscreen，直接跳入序章
label splashscreen:
    jump prologue
