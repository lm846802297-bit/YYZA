# -*- coding: utf-8 -*-
# （原 docstring 注释，.rpy 不支持模块 docstring——lint 判不可达误报）
# 有翼之暗 - L4 阶段隐性矛盾插入点（二周目深层矛盾）
# P3-3 扩展：为第4日（置棺室揭示）添加深层矛盾捕捉点

# 2026-09-21 实施
# （docstring 尾）

# ============================================================
# L4-M5: 血迹分布矛盾（二周目专属）
# 在置棺室勘验屏中作为特殊热点
# ============================================================
label l4_contradiction_bloodstain:
    # （原 docstring 注释 · 矛盾检测点说明）
    # 血迹分布矛盾（二周目深层）：
    # - 置棺室地面的血迹有拖拽痕迹
    # - 棺内血迹呈滴落状
    # - 同一具尸体出现两种血迹形态
    
    # 二周目门控
    if getattr(store, "week_count", 1) < 2:
        return

    # 🔴 2026-10-29 修（C-2 · 主人裁定 B：改用现成资产，不动共用函数）：
    #   原实现把 `scene cg_ossuary_bloodstain` 放在 **menu 选项内部**（捕捉成功之后），
    #   造成**时序倒置**：玩家在勘验屏看到的是站点底图 `cg_ossuary_body`
    #   （竖幅棺内特写，`fit="contain"` ⇒ 屏幕可见区 x≈0.288–0.712，画面里**没有地面**），
    #   却被要求「发现地面拖拽纹 vs 柩内滴落纹的矛盾」——**没看见就要推**。
    #   ⇒ 把「看地面」提到**推理之前**：点热点即先上血迹特写，再进 menu。
    #   资产复用：`cg_ossuary_bloodstain.jpg`（1920×1080，已注册于 `images_cg.rpy:608`，
    #   本 label 原本就用到它）＝铺石地面血泊＋喷溅＋向外拖拽条痕，与旁白「地面的血迹」
    #   完全吻合；实测血色占比 2.51%、质心 (0.525,0.420)。
    #   ⛔ 不改 `investigation_sites.rpy` 的站点底图：`ossuary` 是勘验站，棺内特写是主体，
    #      换底图会让 obs_head／obs_hands 的 closeup 与站位全失效（代价远大于收益）。
    #   ⛔ 不碰 `systems/flags.rpy` 的 `hidden_contradiction` 分支（该分支不读 `closeup`；
    #      若给它加 closeup 支持，`close_investigation_closeup()` 会二次触发
    #      `force_investigation_finishing`，free_mode 站点的收束语义需重验 ⇒ 本轮绕开）。
    scene cg_ossuary_bloodstain with dissolve
    "（我俯身去看棺材旁的地面。）"
    
    python:
        if check_hidden_contradiction_available("L4_bloodstain_pattern"):
            renpy.show("contradiction_hint_edge", at_list=[contradiction_edge_flicker])
            renpy.pause(0.6, hard=False)
            renpy.hide("contradiction_hint_edge")
    
    menu:
        "（这两处血迹的形态……为什么如此不同？）" if check_hidden_contradiction_available("L4_bloodstain_pattern"):
            $ catch_hidden_contradiction("L4_bloodstain_pattern")
            
            "（置棺室地面的血，有拖拽过的痕迹。）"
            "（棺内的血，却是滴落状。）"
            "（一处拖过，一处滴下。同一具尸体，两处血迹的形态不同。）"
            
            # `C_死亡时点疑云` 注册在 data/clue_combinations.rpy 的 CLUES_H_NEW；
            # 统一走 unlock_clue_if_registered：命中真源才写入，未注册不会落开发 id。
            # 矛盾描述由 `catch_hidden_contradiction` → `add_journal_note` 落盘，内容不丢。
            $ _unc_ok = unlock_clue_if_registered("C_死亡时点疑云")
            if _unc_ok:
                "（这一处，记进手帐。）"
            else:
                "（手帐里已经记下这条了。）"
            
            $ add_investigation_exp(30)
            
            pause 1.5
        
        "（暂时无法解释）":
            pass
    
    return


# ============================================================
# L4-M6: 毒与刀（二周目专属）
# ============================================================
label l4_contradiction_motive:
    # （原 docstring 注释 · 矛盾检测点说明）
    # 毒与刀（二周目深层）：
    # - 多侍摩被连续数月喂食砒霜
    # - 头却是在死后第三天才被切下
    # - 斩首的用处，是让身份可以被替换
    
    # 二周目门控
    if getattr(store, "week_count", 1) < 2:
        return
    
    python:
        if check_hidden_contradiction_available("L4_motive_evidence"):
            renpy.show("contradiction_hint_edge", at_list=[contradiction_edge_flicker])
            renpy.pause(0.6, hard=False)
            renpy.hide("contradiction_hint_edge")
    
    menu:
        "（毒喂了几个月，头却隔了三天才切下……）" if check_hidden_contradiction_available("L4_motive_evidence"):
            $ catch_hidden_contradiction("L4_motive_evidence")
            
            scene bg_ossuary with dissolve
            "（毒是几个月里一点点喂下去的。）"
            "（头，却是在死后第三天才切下的。）"
            "（斩首的用处，是让身份可以被替换。）"
            
            $ _unc_ok = unlock_clue_if_registered("C_真实意图")
            if _unc_ok:
                "（这一处，记进手帐。）"
            else:
                "（手帐里已经记下这一处了。）"
            
            $ add_investigation_exp(30)
            
            pause 1.5
        
        "（也许只是为了掩盖身份）":
            pass
    
    return


# ============================================================
# 便捷调用：在置棺室勘验屏中嵌入血迹矛盾热点
# ============================================================
label ossuary_bloodstain_hotspot:
    # （原 docstring 注释）置棺室勘验屏中的血迹热点 / 二周目玩家点击血迹时触发
    
    "（置棺室地面，拖拽的痕迹很清楚。）"
    
    # 触发血迹矛盾检测
    call l4_contradiction_bloodstain
    
    return


# ============================================================
# 便捷调用：在 L4 真相揭示前嵌入动机矛盾检测
# ============================================================
label l4_reveal_motive_check:
    # （原 docstring 注释）L4 真相揭示前的动机审视 / 二周目玩家在揭示真相前的最后思考
    
    "（动机、手法、时机，都摆在眼前。）"
    "（还有哪一处没有对上？）"
    
    # 触发动机矛盾检测
    call l4_contradiction_motive
    
    return
