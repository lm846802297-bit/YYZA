# -*- coding: utf-8 -*-
# （原 docstring 注释，.rpy 不支持模块 docstring——lint 判不可达误报）
# 有翼之暗 - 隐性矛盾配置数据
# L3/L4 阶段的隐性矛盾点定义

# 每个隐性矛盾需要玩家结合手帐线索才能发现
# 矛盾等级：
# - yellow（显性）：一读即感异常，现有 L5 六帧
# - orange（隐性）：需结合 1-2 条线索
# - red（深层）：需结合 2-3 条线索 + 二周目知识
# （docstring 尾）

# 隐性矛盾配置字典
# 键 = 矛盾 ID，值 = 配置字典
define HIDDEN_CONTRADICTIONS = {
    
    # ========== L3-M1：木更津证词 - 山部看漏的人 ==========
    "L3_kisa_time": {
        "label": "L3_kisa_time",
        "level": "orange",
        "required_clues": ["U15", "H39", "H38"],  # 映射：木更津「看漏的人」簇＋不上锁的储藏室（约十二点女佣取食）
        "title": "楼梯上被看漏的人",
        "description": "木更津说，山部会看漏一个人——畝傍；山部却记得住上下楼的每个人。储藏室不上锁，约十二点女佣会去取食。畝傍是怎么下的楼？",
        "hint": "回想山部的证词与储藏室被发现的时机",
        "unlock_clue": "C_空间折叠推测",
        "catch_reward": 15,  # 经验值奖励
    },
    
    # ========== L3-M2：日纱陈述 - 九点五十分的楼梯 ==========
    "L3_hiasa_location": {
        "label": "L3_hiasa_location",
        "level": "orange",
        "required_clues": ["U13", "H30", "U15"],  # 映射：日纱自述的楼梯时刻＋额发与身手＋山部「看漏」的名单
        "title": "九点五十分的证词",
        "description": "日纱说，山部从九点五十分起就在修楼梯的扶手。她垂着额发，身手却与年龄不相称。山部则记得上下楼的每个人。她为什么把山部的时刻记得这样清楚？",
        "hint": "对照日纱的证词与山部的回忆",
        "unlock_clue": "C_隐秘空间",
        "catch_reward": 15,
    },
    
    # ========== L3-M3：伊都私室 - 地狱之门 ==========
    "L3_kozuki_sound": {
        "label": "L3_kozuki_sound",
        "level": "orange",
        "required_clues": ["H02", "H59", "U59"],  # 映射：地狱之门＝伊都私室/断头台/灯油耗尽
        "title": "地狱之门里的断头台",
        "description": "「地狱之门」是伊都独自待着的地方，钥匙由他自己收着，屋里立着一台断头台。他半夜去那里，那盏唯一的油灯却已经耗尽。他在黑暗里做什么？",
        "hint": "想想地狱之门是谁的地方、里面摆着什么",
        "unlock_clue": "C_地下通道",
        "catch_reward": 20,
    },
    
    # ========== L4-M1：实施时段 - 时点记录 ==========
    "L4_execution_window": {
        "label": "L4_execution_window",
        "level": "orange",
        "required_clues": ["H10", "H06", "H34"],  # 映射：多侍摩棺中斩首＋伊都死亡推定时间＋伊都死后三十分钟内切脚
        "title": "尚未厘清的时间",
        "description": "伊都死于深夜三点到三点半之间，双脚在死后三十分钟内被切下。多侍摩的头和遗体同在棺中，却看不出在哪里斩下。搬运、清理与布置各要多久，记录里一句也没写——这些事，一个人做得完吗？",
        "hint": "想想记录里还缺了哪些耗时",
        "unlock_clue": "C_共犯可能性",
        "catch_reward": 20,
    },
    
    # ========== L4-M2：现场状态 - 血迹矛盾 ==========
    "L4_bloodstain_pattern": {
        "label": "L4_bloodstain_pattern",
        "level": "red",  # 深层矛盾，需要二周目知识
        # 🔴 2026-10-26 修（判据 29ey·补4 · 死数据）：原值 ["C_骨室血迹","C_灵柩血迹","C_移尸方式"]
        #   改为三条真实可获线索：H16 断头台无痕·无血反应／H10 棺中头与遗体同棺／H06 死亡推定时间。
        #   三者均 channel="必看" ⇒ 读到第四章的玩家必然持有。
        "required_clues": ["H16", "H10", "H06"],
        "week_lock": 2,  # 二周目才开放
        "title": "血迹分布的矛盾",
        "description": "置棺室地面的血迹有拖拽的痕迹，棺内的血迹却呈滴落状。同一具尸体，两处血迹的形态截然不同。",
        "hint": "对照地面的拖痕与棺内的滴落状",
        "unlock_clue": "C_死亡时点疑云",
        "catch_reward": 30,
    },
    
    # ========== L4-M3：毒与刀 - 时间与目的 ==========
    "L4_motive_evidence": {
        "label": "L4_motive_evidence",
        "level": "red",  # 深层矛盾
        "required_clues": ["H32", "H43", "R02"],  # 映射：慢性的毒＋死后三天的斩首＋斩首的功能（替换身份）
        "week_lock": 2,
        "title": "毒与刀之间",
        "description": "多侍摩被连续数月喂食砒霜，头却是在死去的三天后才被切下。斩首的用处，是让身份可以被替换。毒与刀之间，为什么隔了这么久？",
        "hint": "把慢性的毒与三天后的斩首放在一起看",
        "unlock_clue": "C_真实意图",
        "catch_reward": 30,
    },
    
}

# 隐性矛盾捕捉奖励等级
define CONTRADICTION_REWARDS = {
    "orange": 15,  # 隐性矛盾
    "red": 30,     # 深层矛盾
}

# 隐性矛盾的视觉提示配置
define CONTRADICTION_VISUAL_HINT = {
    "enabled": True,  # 是否启用视觉提示
    "intensity": 0.15,  # 提示强度（0.0-1.0）
    "type": "edge_flicker",  # 提示类型：edge_flicker（边缘闪烁）/noise（噪点增强）
    "duration": 0.3,  # 闪烁持续时间（秒）
}
