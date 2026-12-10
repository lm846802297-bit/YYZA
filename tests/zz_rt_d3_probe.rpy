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
    
    # 强制修正 persistent 类型
    _ps = persistent
    for _key in ("_seen_ever", "_seen_images", "_seen_audio"):
        try:
            _ps.__dict__[_key] = {}
        except Exception:
            setattr(_ps, _key, {})
    
    try:
        _ps.__dict__["_seen_translates"] = set()
    except Exception:
        setattr(_ps, "_seen_translates", set())

init -15 python:
    import os as _os
    def _cb(name, abnormal):
        try:
            with open(_os.path.join(config.basedir, "d3_result.txt"), "a", encoding="utf-8") as f:
                f.write(name + chr(10))
                f.flush()
        except Exception:
            pass
    config.label_callback = _cb

label splashscreen:
    jump d3_start
