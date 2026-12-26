# ============================================================================
# data/matrix_cast_gate.rpy —— 矩阵家族角色名揭示门（QA276）
# ----------------------------------------------------------------------------
# 共犯可行性 / 共犯潜力 / 嫁祸关系图 / 在场者总表只展示本局已经听过的人物。
# 日门槛按首次公开日；中野欣子只在 L4 末卡/尾声被叫出，按 U95 / R30 判定。
# 未揭示人物不入行列、不上反查条、不进 AI 注入；「日纱位」统一显示为「日纱」。
# ============================================================================
init -1 python:

    MATRIX_CAST_NAMES = {
        1: "香月", 2: "木更津", 3: "麦卡托", 4: "多侍摩", 5: "御诸",
        6: "夕颜", 7: "雾绘", 8: "日纱", 9: "椎月", 10: "欣子",
        11: "菅彦", 12: "宫古",
    }

    # 首次在正文被叫出名字的日号（0 = 序章）。欣子不按日号，单列判定。
    MATRIX_CAST_REVEAL_DAY = {
        1: 0, 2: 0, 3: 1, 4: 0, 5: 2, 6: 1, 7: 1, 8: 1, 9: 3,
        11: 1, 12: 3,
    }

    def matrix_cast_player_day():
        """本局当前日号：优先存读档日，其次章节名，再退回 ai_config。"""
        day = getattr(store, "saved_story_day", None)
        if day is None:
            titles = ("第一日", "第二日", "第三日", "第四日", "第五日", "第六日", "第七日")
            title = getattr(store, "current_chapter", None)
            if title in titles:
                day = titles.index(title) + 1
            else:
                day = (getattr(store, "ai_config", None) or {}).get("current_day", 1)
        try:
            return int(day)
        except (TypeError, ValueError):
            return 1

    def matrix_cast_kinuko_revealed():
        """欣子在 L4 末卡被叫出；尾声同名场景换挂 R30。"""
        try:
            return bool(has("U95") or has("R30"))
        except Exception:
            return False

    def matrix_cast_is_revealed(cid, day=None):
        try:
            cid = int(cid)
        except (TypeError, ValueError):
            return False
        if cid == 10:
            return matrix_cast_kinuko_revealed()
        need = MATRIX_CAST_REVEAL_DAY.get(cid)
        if need is None:
            return False
        if day is None:
            day = matrix_cast_player_day()
        try:
            return int(day) >= need
        except (TypeError, ValueError):
            return False

    def matrix_cast_revealed_ids(ids, day=None):
        out = []
        for cid in ids or ():
            try:
                cid = int(cid)
            except (TypeError, ValueError):
                continue
            if matrix_cast_is_revealed(cid, day) and cid not in out:
                out.append(cid)
        return out

    def matrix_cast_name(cid):
        try:
            return MATRIX_CAST_NAMES.get(int(cid), "某人")
        except (TypeError, ValueError):
            return "某人"

    def matrix_cast_player_label(text):
        return str(text or "").replace("日纱位", "日纱")