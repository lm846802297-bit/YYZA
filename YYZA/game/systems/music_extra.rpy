# ============================================================================
# systems/music_extra.rpy —— 原创配乐扩展（2026-12-15）
# ----------------------------------------------------------------------------
# 三首零版权程序化 BGM 的段落映射与音乐画廊条目。
# 放在独立文件、以 init 3 追加，避免改动并行会话正在编辑的 audio_map.rpy /
# gallery.rpy 主体；MUSIC 在 init 0 定义、MUSIC_CATALOG 在 init -1 定义，
# 到 init 3 时两者都已就位。
# ============================================================================
init 3 python:
    _music_extra_map = {
        # 骨堂/置棺室：从入口的解谜曲切到地下专属的低音持续＋稀疏钟声。
        "search_ossuary_crypt": "bgm_yyza_crypt.ogg",
        # 走廊遭遇收束：麦卡托关门后切到更窄动态的暮色回廊，留一段余味。
        "d5_corridor_after": "bgm_yyza_dusk.ogg",
        # 雪后清晨：尸体发现后从朝晨曲切到更冷的雪景专属曲。
        "ch2_d6_dawn_snow": "bgm_yyza_snow.ogg",
    }
    _music_extra_catalog = {
        "bgm_yyza_crypt": ("石阶之下", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_crypt.ogg"),
        "bgm_yyza_snow": ("雪落无声", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_snow.ogg"),
        "bgm_yyza_dusk": ("暮色回廊", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_dusk.ogg"),
    }
    if isinstance(getattr(store, "MUSIC", None), dict):
        store.MUSIC.update(_music_extra_map)
    # 切曲不打断清晨的风声：新段落沿用父段落的 ambience。
    if isinstance(getattr(store, "AMBIENCE_CALLS", None), dict):
        store.AMBIENCE_CALLS["ch2_d6_dawn_snow"] = "wind"
    if isinstance(getattr(store, "MUSIC_CATALOG", None), dict):
        store.MUSIC_CATALOG.update(_music_extra_catalog)
    del _music_extra_map, _music_extra_catalog