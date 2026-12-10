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
            with open(_os.path.join(config.basedir, "d5_result.txt"), "a", encoding="utf-8") as f:
                f.write(name + chr(10))
        except Exception:
            pass
    config.label_callback = _cb

label splashscreen:
    jump ch02_start
