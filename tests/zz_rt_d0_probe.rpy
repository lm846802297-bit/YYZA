# 探针脚本：d0 序章路径验证（强类型修正版）
# 🔴 核心策略：强制使用普通 Python dict/set，避免 RevertableSet/numpy 兼容问题

init -50 python:
    import os as _os
    
    # 第一步：删除所有 persistent 文件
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
    
    # 第二步：强制修正 persistent 类型为普通 Python dict
    _ps = persistent
    
    # 🔴 关键：使用普通 dict 替换 RevertableSet，避免 numpy 兼容问题
    for _key in ("_seen_ever", "_seen_images", "_seen_audio"):
        try:
            _ps.__dict__[_key] = {}
        except Exception:
            setattr(_ps, _key, {})
    
    # _seen_translates 使用 set
    try:
        _ps.__dict__["_seen_translates"] = set()
    except Exception:
        setattr(_ps, "_seen_translates", set())
    
    # 确保 _changed 存在且正确
    if not hasattr(_ps, '_changed') or not isinstance(_ps._changed, dict):
        _ps._changed = {}
    
    # 记录修正结果
    _debug_path = _os.path.join(config.basedir, "probe_debug.log")
    with open(_debug_path, "w", encoding="utf-8") as _f:
        _f.write(f"[init -50] persistent id={id(_ps)}\n")
        for _key in ("_seen_ever", "_seen_images", "_seen_audio", "_seen_translates"):
            _v = getattr(_ps, _key, None)
            _f.write(f"[init -50] {_key} = {type(_v).__name__}: {repr(_v)[:50]}\n")

init -40 python:
    # 第三步：再次验证并修正（确保无遗漏）
    _ps = persistent
    for _key in ("_seen_ever", "_seen_images", "_seen_audio"):
        _v = getattr(_ps, _key, None)
        if _v is None or type(_v).__name__ == "RevertableSet":
            try:
                _ps.__dict__[_key] = {}
            except Exception:
                setattr(_ps, _key, {})
    
    _v = getattr(_ps, "_seen_translates", None)
    if _v is None or type(_v).__name__ == "RevertableSet":
        try:
            _ps.__dict__["_seen_translates"] = set()
        except Exception:
            setattr(_ps, "_seen_translates", set())
    
    # 追加调试信息
    import os as _os
    _debug_path = _os.path.join(config.basedir, "probe_debug.log")
    with open(_debug_path, "a", encoding="utf-8") as _f:
        _f.write("\n[init -40] After correction:\n")
        for _key in ("_seen_ever", "_seen_images", "_seen_audio", "_seen_translates"):
            _v = getattr(_ps, _key, None)
            _f.write(f"[init -40] {_key} = {type(_v).__name__}: {repr(_v)[:50]}\n")

init -15 python:
    import os as _os
    def _cb(name, abnormal):
        try:
            with open(_os.path.join(config.basedir, "d0_result.txt"), "a", encoding="utf-8") as f:
                f.write(name + chr(10))
        except Exception:
            pass
    config.label_callback = _cb

label splashscreen:
    jump prologue
