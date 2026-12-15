# ============================================================================
# systems/music_extra.rpy —— 原创配乐扩展（2026-12-15）
# ----------------------------------------------------------------------------
# 三十三首程序合成原创 BGM 的段落映射与音乐画廊条目。
# 放在独立文件、以 init 3 追加，避免改动并行会话正在编辑的 audio_map.rpy /
# gallery.rpy 主体；MUSIC 在 init 0 定义、MUSIC_CATALOG 在 init -1 定义，
# 到 init 3 时两者都已就位。
# ============================================================================
init 3 python:
    _music_extra_map = {
        # 第一日抵达：穿过半塌铁门、苍鸦城第一次出现在林荫道尽头。
        "ch1_arrive_mansion": "bgm_yyza_arrival.ogg",
        # 骨堂/置棺室：从入口的解谜曲切到地下专属的低音持续＋稀疏钟声。
        "search_ossuary_crypt": "bgm_yyza_crypt.ogg",
        # 走廊遭遇收束：麦卡托关门后切到更窄动态的暮色回廊，留一段余味。
        "d5_corridor_after": "bgm_yyza_dusk.ogg",
        # 雪后清晨：尸体发现后从朝晨曲切到更冷的雪景专属曲。
        "ch2_d6_dawn_snow": "bgm_yyza_snow.ogg",
        # 第二日长桌：从馆内通用氛围换成克制的室内乐。
        "d2_dinner": "bgm_yyza_dinner.ogg",
        # 第三日储藏室：定时装置现场，换成带秒针感的低音拨弦。
        "d3_storage": "bgm_yyza_storage.ogg",
        # 第四日勒克纳诺瓦书：灯下读旧书，换成稀疏的钟琴与低音。
        "d4_legenova": "bgm_yyza_study.ogg",
        # 第七日重逢与夜巡：久别重逢的暖灯，转入苍鸦城的阴冷夜色。
        "d7_reunion": "bgm_yyza_day7_return.ogg",
        "d7_night": "bgm_yyza_day7_night.ogg",
        # 第八日 L4 动机：今镜家唱片里的镇魂曲。
        "ch10_l4_motive": "bgm_yyza_quiet_requiem.ogg",
    }
    _music_extra_catalog = {
        "bgm_yyza_wrong_conclusion": ("未落的尾音", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_wrong_conclusion.ogg"),
        "bgm_yyza_nohu_palace_dusk": ("余烬与初雨", "鸦 DLC · 原创配乐", "BGM", "bgm_yyza_nohu_palace_dusk.ogg"),
        "bgm_yyza_church_steps": ("钟后长阶", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_church_steps.ogg"),
        "bgm_yyza_nohu_palace_hall": ("内殿回纹", "鸦 DLC · 原创配乐", "BGM", "bgm_yyza_nohu_palace_hall.ogg"),
        "bgm_yyza_arashiyama": ("岚山午后", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_arashiyama.ogg"),
        "bgm_yyza_nohu_rain_gate": ("雨中门庭", "鸦 DLC · 原创配乐", "BGM", "bgm_yyza_nohu_rain_gate.ogg"),
        "bgm_yyza_portrait_memory": ("画中旧影", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_portrait_memory.ogg"),
        "bgm_yyza_nohu_underfloor": ("榻下泉音", "鸦 DLC · 原创配乐", "BGM", "bgm_yyza_nohu_underfloor.ogg"),
        "bgm_yyza_lake_still": ("水面之下", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_lake_still.ogg"),
        "bgm_yyza_nohu_heron_dawn": ("鹭池微明", "鸦 DLC · 原创配乐", "BGM", "bgm_yyza_nohu_heron_dawn.ogg"),
        "bgm_yyza_yugao_wait": ("日影停处", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_yugao_wait.ogg"),
        "bgm_yyza_nohu_crest": ("倒影之纹", "鸦 DLC · 原创配乐", "BGM", "bgm_yyza_nohu_crest.ogg"),
        "bgm_yyza_corridor_warning": ("擦肩之际", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_corridor_warning.ogg"),
        "bgm_yyza_arrival": ("苍鸦城", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_arrival.ogg"),
        "bgm_yyza_nohu_heron_pond": ("鹭池涟漪", "鸦 DLC · 原创配乐", "BGM", "bgm_yyza_nohu_heron_pond.ogg"),
        "bgm_yyza_title": ("有翼之暗", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_title.ogg"),
        "bgm_yyza_crypt": ("石阶之下", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_crypt.ogg"),
        "bgm_yyza_snow": ("雪落无声", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_snow.ogg"),
        "bgm_yyza_dusk": ("暮色回廊", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_dusk.ogg"),
        "bgm_yyza_dinner": ("长桌余温", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_dinner.ogg"),
        "bgm_yyza_storage": ("尘埃计时", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_storage.ogg"),
        "bgm_yyza_study": ("灯下书页", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_study.ogg"),
        "bgm_yyza_day7_return": ("重逢的灯", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_day7_return.ogg"),
        "bgm_yyza_day7_night": ("苍鸦城夜影", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_day7_night.ogg"),
        "bgm_yyza_quiet_requiem": ("回声如挽歌", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_quiet_requiem.ogg"),
        "bgm_yyza_nohu_mirror_river": ("镜川回声", "鸦 DLC · 原创配乐", "BGM", "bgm_yyza_nohu_mirror_river.ogg"),
        "bgm_yyza_portraits": ("画框内外", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_portraits.ogg"),
        "bgm_yyza_nohu_ridge": ("山鸦之前", "鸦 DLC · 原创配乐", "BGM", "bgm_yyza_nohu_ridge.ogg"),
        "bgm_yyza_hidden_in_plain_sight": ("藏木于林", "有翼之暗 · 原创配乐", "BGM", "bgm_yyza_hidden_in_plain_sight.ogg"),
        "bgm_yyza_nohu_slope_shrine": ("山腰遥影", "鸦 DLC · 原创配乐", "BGM", "bgm_yyza_nohu_slope_shrine.ogg"),
    }
    if isinstance(getattr(store, "MUSIC", None), dict):
        store.MUSIC.update(_music_extra_map)
        # Reuse main-story tracks; keep the native DLC cue if an asset is missing.
        _nohu_shared_music = {
            "nohu_ch0001_senbon_room_winter": "bgm_yyza_snow.ogg",
            "nohu_ch26_riverbed_end": "bgm_yyza_quiet_requiem.ogg",
        }
        store.MUSIC.update({cue: name for cue, name in _nohu_shared_music.items()
                            if renpy.loadable("audio/bgm/" + name)})
        del _nohu_shared_music
        if renpy.loadable("audio/bgm/bgm_yyza_wrong_conclusion.ogg"):
            store.MUSIC["e_makkato_outro"] = "bgm_yyza_wrong_conclusion.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_nohu_palace_dusk.ogg"):
            store.MUSIC["nohu_ch26_palace_dusk"] = "bgm_yyza_nohu_palace_dusk.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_church_steps.ogg"):
            store.MUSIC["ch3_church_arrive"] = "bgm_yyza_church_steps.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_nohu_palace_hall.ogg"):
            store.MUSIC["nohu_ch12_palace_naiden"] = "bgm_yyza_nohu_palace_hall.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_arashiyama.ogg"):
            store.MUSIC["d7_date"] = "bgm_yyza_arashiyama.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_nohu_rain_gate.ogg"):
            store.MUSIC["nohu_ch09_senbon_gate_rain"] = "bgm_yyza_nohu_rain_gate.ogg"
            store.MUSIC["nohu_ch09_senbon_courtyard_rain"] = "bgm_yyza_nohu_rain_gate.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_portrait_memory.ogg"):
            store.MUSIC["ch2_after_identity"] = "bgm_yyza_portrait_memory.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_nohu_underfloor.ogg"):
            store.MUSIC["nohu_ch12_underfloor_stream"] = "bgm_yyza_nohu_underfloor.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_lake_still.ogg"):
            store.MUSIC["ch2_lake_scene"] = "bgm_yyza_lake_still.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_nohu_heron_dawn.ogg"):
            store.MUSIC["nohu_ch08_heron_pond_dawn"] = "bgm_yyza_nohu_heron_dawn.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_yugao_wait.ogg"):
            store.MUSIC["d5_yugao_room"] = "bgm_yyza_yugao_wait.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_nohu_crest.ogg"):
            store.MUSIC["nohu_ch26_gate_crest"] = "bgm_yyza_nohu_crest.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_corridor_warning.ogg"):
            store.MUSIC["d5_corridor_warning"] = "bgm_yyza_corridor_warning.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_nohu_heron_pond.ogg"):
            store.MUSIC["nohu_ch02_heron_pond"] = "bgm_yyza_nohu_heron_pond.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_nohu_slope_shrine.ogg"):
            store.MUSIC["nohu_ch02_palace_far"] = "bgm_yyza_nohu_slope_shrine.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_hidden_in_plain_sight.ogg"):
            store.MUSIC["d4_lecture"] = "bgm_yyza_hidden_in_plain_sight.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_nohu_ridge.ogg"):
            store.MUSIC["nohu_ch0001_mountain_path"] = "bgm_yyza_nohu_ridge.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_portraits.ogg"):
            store.MUSIC["d2_portraits"] = "bgm_yyza_portraits.ogg"
        if renpy.loadable("audio/bgm/bgm_yyza_nohu_mirror_river.ogg"):
            store.MUSIC["nohu_ch26_river_rain"] = "bgm_yyza_nohu_mirror_river.ogg"
    # 切曲不打断清晨的风声：新段落沿用父段落的 ambience。
    if isinstance(getattr(store, "AMBIENCE_CALLS", None), dict):
        store.AMBIENCE_CALLS["ch2_d6_dawn_snow"] = "wind"
        store.AMBIENCE_CALLS["ch1_arrive_mansion"] = "wind"
    if isinstance(getattr(store, "MUSIC_CATALOG", None), dict):
        store.MUSIC_CATALOG.update(_music_extra_catalog)
    del _music_extra_map, _music_extra_catalog