# 诊断探针：检查 persistent 初始化状态
init -50 python:
    import os as _os
    # 删除所有 persistent 文件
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

init -40 python:
    # 诊断：检查 persistent 状态
    import os as _os
    _log_path = _os.path.join(config.basedir, "persistent_debug.log")
    with open(_log_path, "w", encoding="utf-8") as _f:
        _ps = persistent
        _f.write(f"[init -40] persistent id={id(_ps)}\n")
        _f.write(f"[init -40] hasattr(persistent, '_seen_ever')={hasattr(_ps, '_seen_ever')}\n")
        _seen_ever = getattr(_ps, '_seen_ever', None)
        _f.write(f"[init -40] _seen_ever={_seen_ever}, type={type(_seen_ever).__name__}\n")
        _f.write(f"[init -40] hasattr(persistent, '_changed')={hasattr(_ps, '_changed')}\n")
        if hasattr(_ps, '_changed'):
            _f.write(f"[init -40] _changed={_ps._changed}\n")

init -30 python:
    # 强制修正类型
    _ps = persistent
    for _key in ("_seen_ever", "_seen_images", "_seen_audio", "_seen_translates"):
        _old = getattr(_ps, _key, None)
        if _old is None or not isinstance(_old, set):
            setattr(_ps, _key, set())
            import os as _os
            with open(_os.path.join(config.basedir, "persistent_debug.log"), "a", encoding="utf-8") as _f:
                _f.write(f"[init -30] Fixed {_key}: {type(_old).__name__} -> set\n")
