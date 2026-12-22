# -*- coding: utf-8 -*-
# （原 docstring 注释，.rpy 不支持模块 docstring——lint 判不可达误报）
# 有翼之暗 - L3 阶段隐性矛盾插入点
# P3-3 扩展：为第3日（畝傍案）添加隐性矛盾捕捉点

# 2026-09-21 实施
# （docstring 尾）

# ============================================================
# L3-M1: 木更津时间矛盾检测点
# 在 d3_amine.rpy 的适当位置 call 此 label
# ============================================================
label l3_contradiction_kisa_time:
    # （原 docstring 注释 · 矛盾检测点说明）
    # 木更津时间矛盾：
    # - 木更津说在某个时间段经过骨室附近
    # - 但香月的证词显示在那个时间听到骨室有响动
    # - 矛盾：如果木更津在场，为何保持沉默？
    
    python:
        # 检查是否满足触发条件
        if check_hidden_contradiction_available("L3_kisa_time"):
            # 显示视觉提示
            renpy.show("contradiction_hint_edge", at_list=[contradiction_edge_flicker])
            renpy.pause(0.6, hard=False)
            renpy.hide("contradiction_hint_edge")
    
    menu:
        "（木更津的时间……和之前听到的证词对不上？）" if check_hidden_contradiction_available("L3_kisa_time"):
            $ catch_hidden_contradiction("L3_kisa_time")
            
            scene bg_hall with dissolve
            "（木更津说，十二点半前后，他进过骨室。）"
            "（十二点四十五分，骨室那边还有响动。）"
            "（如果那时他在里面，为什么一句也没提？）"
            
            $ _unc_ok = unlock_clue_if_registered("C_kisa_骨室异常")
            if _unc_ok:
                "（这一处，记进手帐。）"
            else:
                "（手帐里已经记下这一处了。）"
            
            $ add_investigation_exp(15)
            
            pause 1.0
        
        "（先继续听下去）":
            pass
    
    return


# ============================================================
# L3-M2: 日纱地点矛盾检测点
# ============================================================
label l3_contradiction_hiasa_location:
    # （原 docstring 注释 · 矛盾检测点说明）
    # 日纱地点矛盾：
    # - 日纱说在走廊撞见堀井
    # - 但堀井证词显示一直在自室
    # - 矛盾：谁在说谎？或者时间记忆有误？
    
    python:
        if check_hidden_contradiction_available("L3_hiasa_location"):
            renpy.show("contradiction_hint_edge", at_list=[contradiction_edge_flicker])
            renpy.pause(0.6, hard=False)
            renpy.hide("contradiction_hint_edge")
    
    menu:
        "（日纱说在走廊见到堀井……但堀井的证词是？）" if check_hidden_contradiction_available("L3_hiasa_location"):
            $ catch_hidden_contradiction("L3_hiasa_location")
            
            scene bg_corridor with dissolve
            "（日纱说，她是在走廊撞见堀井的。）"
            "（堀井的说法，却是一直待在房里。）"
            "（同一条走廊，两个人记住的位置不一样。）"
            
            $ _unc_ok = unlock_clue_if_registered("C_hiasa_证词疑点")
            if _unc_ok:
                "（这一处，记进手帐。）"
            else:
                "（手帐里已经记下这一处了。）"
            
            $ add_investigation_exp(15)
            
            pause 1.0
        
        "（暂时相信她的说法）":
            pass
    
    return


# ============================================================
# L3-M3: 香月声音来源矛盾检测点
# ============================================================
label l3_contradiction_kozuki_sound:
    # （原 docstring 注释 · 矛盾检测点说明）
    # 香月声音来源矛盾：
    # - 香月在地狱之门外听见骨室响动
    # - 但两地相隔甚远且有厚墙阻隔
    # - 矛盾：声音如何传播？空间结构有玄机？
    
    python:
        if check_hidden_contradiction_available("L3_kozuki_sound"):
            renpy.show("contradiction_hint_edge", at_list=[contradiction_edge_flicker])
            renpy.pause(0.6, hard=False)
            renpy.hide("contradiction_hint_edge")
    
    menu:
        "（骨室与地狱之门相隔那么远……声音怎么传过来的？）" if check_hidden_contradiction_available("L3_kozuki_sound"):
            $ catch_hidden_contradiction("L3_kozuki_sound")
            
            scene bg_hell_gate_exterior with dissolve
            "（地狱之门和骨室之间，隔着厚石墙，还有一条长走廊。）"
            "（香月却在地狱之门外，听见了骨室的响动。）"
            
            $ _unc_ok = unlock_clue_if_registered("C_空间结构异常")
            if _unc_ok:
                "（这一处，记进手帐。）"
            else:
                "（手帐里已经记下这一处了。）"
            
            $ add_investigation_exp(20)
            
            pause 1.0
        
        "（也许是回声的关系）":
            pass
    
    return


# ============================================================
# 【测试】双证矛盾指认系统（#03）
# 调用方式：call test_contradiction_match_demo
# ============================================================
label test_contradiction_match_demo:
    scene bg_room with dissolve
    "【测试：双证矛盾指认系统】"
    "接下来你会看到两份记录并排显示。"
    "请找出互相矛盾的两句话。"
    pause 1.5

    # 启动双证指认界面
    $ start_contradiction_match("L3H1_yamabe_time")

    "——测试结束——"
    return
