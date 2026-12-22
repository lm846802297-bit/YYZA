# -*- coding: utf-8 -*-
# （原 docstring 注释，.rpy 不支持模块 docstring——lint 判不可达误报）
# 有翼之暗 - L3 阶段隐性矛盾插入点
# P3-3 扩展：为第3日（畝傍案）添加隐性矛盾捕捉点

# 2026-09-21 实施
# （docstring 尾）

# ============================================================
# L3-M1: 木更津证词与山部看漏的人
# 在 d3_amine.rpy 的适当位置 call 此 label
# ============================================================
label l3_contradiction_kisa_time:
    # （原 docstring 注释 · 矛盾检测点说明）
    # 木更津证词与山部看漏的人：
    # - 山部守在上二楼的唯一楼梯，记得上下楼的每个人
    # - 木更津却说，他会看漏一个——畝傍
    # - 储藏室不上锁，约十二点女佣会去取食：畝傍是怎么下的楼？
    
    python:
        # 检查是否满足触发条件
        if check_hidden_contradiction_available("L3_kisa_time"):
            # 显示视觉提示
            renpy.show("contradiction_hint_edge", at_list=[contradiction_edge_flicker])
            renpy.pause(0.6, hard=False)
            renpy.hide("contradiction_hint_edge")
    
    menu:
        "（山部说没漏掉谁……木更津却说，他会看漏一个？）" if check_hidden_contradiction_available("L3_kisa_time"):
            $ catch_hidden_contradiction("L3_kisa_time")
            
            scene bg_hall with dissolve
            "（山部守在上二楼的唯一楼梯，说自己谁也没漏。）"
            "（木更津却说，他会看漏一个——畝傍。）"
            "（储藏室不上锁，约十二点女佣会去取食。）"
            "（畝傍是怎么下的楼？）"
            
            $ _unc_ok = unlock_clue_if_registered("C_空间折叠推测")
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
# L3-M2: 日纱证词与九点五十分的楼梯
# 在 d3_amine.rpy 的适当位置 call 此 label
# ============================================================
label l3_contradiction_hiasa_location:
    # （原 docstring 注释 · 矛盾检测点说明）
    # 日纱证词与九点五十分的楼梯：
    # - 日纱说山部从九点五十分起修楼梯扶手
    # - 她垂着额发，身手却与年龄不相称
    # - 山部说上下楼的人都记得：她为什么把时刻记得这样清楚？
    
    python:
        if check_hidden_contradiction_available("L3_hiasa_location"):
            renpy.show("contradiction_hint_edge", at_list=[contradiction_edge_flicker])
            renpy.pause(0.6, hard=False)
            renpy.hide("contradiction_hint_edge")
    
    menu:
        "（日纱把山部修楼梯的时刻记得这样清楚……）" if check_hidden_contradiction_available("L3_hiasa_location"):
            $ catch_hidden_contradiction("L3_hiasa_location")
            
            scene bg_corridor with dissolve
            "（日纱说，山部从九点五十分起就在修楼梯的扶手。）"
            "（她垂着额发，身手却与年龄不相称。）"
            "（山部说，上下楼的人他都记得。）"
            "（她为什么把山部的时刻记得这样清楚？）"
            
            $ _unc_ok = unlock_clue_if_registered("C_隐秘空间")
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
# L3-M3: 伊都私室——地狱之门
# 在 d3_amine.rpy 的适当位置 call 此 label
# ============================================================
label l3_contradiction_kozuki_sound:
    # （原 docstring 注释 · 矛盾检测点说明）
    # 地狱之门：
    # - 是伊都独自待着的地方，钥匙自己收着
    # - 屋里立着一台断头台，唯一的油灯已经耗尽
    # - 他半夜去那里做什么？
    
    python:
        if check_hidden_contradiction_available("L3_kozuki_sound"):
            renpy.show("contradiction_hint_edge", at_list=[contradiction_edge_flicker])
            renpy.pause(0.6, hard=False)
            renpy.hide("contradiction_hint_edge")
    
    menu:
        "（地狱之门是伊都的地方……屋里还立着断头台？）" if check_hidden_contradiction_available("L3_kozuki_sound"):
            $ catch_hidden_contradiction("L3_kozuki_sound")
            
            scene bg_hell_gate_exterior with dissolve
            "（「地狱之门」是伊都独自待着的地方。）"
            "（钥匙由他自己收着，屋里立着一台断头台。）"
            "（他半夜一个人去，那盏唯一的油灯却已耗尽。）"
            "（他在黑暗里做什么？）"
            
            $ _unc_ok = unlock_clue_if_registered("C_地下通道")
            if _unc_ok:
                "（这一处，记进手帐。）"
            else:
                "（手帐里已经记下这一处了。）"
            
            $ add_investigation_exp(20)
            
            pause 1.0
        
        "（先放一放）":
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
