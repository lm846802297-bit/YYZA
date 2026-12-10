#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_nohu_dlc.py —— 《鸦》DLC（野户村篇）专属门禁

⭐ 来历（2026-10-13 · 主人 m13274／m13389／m13495）：主人指派把《鸦》里主角找到的
   地点做成「找到新地点」的入口，并把玩法做成**探索型**（村庄地图·点相邻节点移动
   ＋独立 N 线索）。落盘后**新建本器**，把该 DLC 的边界**锁死**——它是本项目第一个
   **非《有翼之暗》原作**的独立内容（同密室庄「稿纸之外」的性质），
   最容易出的错不是文风，而是**串进主线**。

🔴 本器的核心断言（六组）：
    ① 结构：7 个 DLC 文件齐备（places／clues／sites／events／explore／3 屏／剧本）
    ② 地点图：`NOHU_PLACES` 键集 ↔ `NOHU_EDGES` 引用**双向相等**
       ＋ `NOHU_START` BFS 可达**全部**地点（⛔ 不许有孤岛）
    ③ N 线索：`NOHU_CLUES` 定义键集 ↔ 实装引用集**双向相等**（⛔ 不许有死条目、
       ⛔ 不许有未定义的引用）
    ④ 🔴 隔离：DLC 文件里 ⛔ 不得出现 `record_ending(` ／ `record_ending_reached(`
       ／ `register_rejoin_trace(` ／ `persistent.e_bad_ends` ／ `persistent.e_rejoin_traces`
       ／ `achieved_endings` ／ `add_clue(` ／ `store.collected`
       —— 那八个是**苍鸦城主线**的记账面（`systems/week.rpy:71` 会把 DLC 结局记成
       「第 N 层」⇒ 玩家面误报「〔E1〕演出说」，判据 35dw 的来历）
    ⑤ 玩家面四不：⛔ 无「DLC／扩展／额外内容／联动」（C4 不出戏／不点破结构）
       ＋ ⛔ 无计数（C3 零分母）＋ ⛔ 无 PASSAGE 机制词
    ⑥ 数据契约（沿用 `data/investigation_sites.rpy:8-13` 的教训）：`type="N"` 的热点
       【必带】`clue_id／title／text` —— 代码按**硬索引**读 ⇒ 缺字段必须**当场报红**
       （⛔ 不许靠 `.get` 兜底静默掩盖）

⚠️ 注释剥离是硬要求（判据 35ch／35dh）：本 DLC 的头注里**逐字写着**那八个禁写键的
   名单（就是要让人看见）⇒ 所有代码断言一律跑 `code_only()`。

用法：python tools/check_nohu_dlc.py
退出码：0=通过 / 1=有 FAIL
"""
import glob
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")

# ── DLC 自己的文件（相对 YYZA/game）──
DLC_FILES = [
    "data/nohu_places.rpy",
    "data/nohu_clues.rpy",
    "data/nohu_sites.rpy",
    "data/nohu_events.rpy",
    # ⭐ 2026-10-14 施工图 §4.2 实装：章段表（key／label／day／performed）。
    #   ⚠️ 登记在此：本器 ⑩ 要核它，且 ③/⑧ 也按 DLC 文件整套扫。
    "data/nohu_chapters.rpy",
    "data/nohu_cast.rpy",
    "systems/nohu_explore.rpy",
    "screens/nohu_map_screen.rpy",
    "screens/nohu_scene_screen.rpy",
    "screens/nohu_ending_screen.rpy",
    "script/nohu_ending_main.rpy",
    # ⭐ 2026-10-14 批 1（序＋第一章）新增：施工图 §4.5 每批一个正文文件。
    #   ⚠️ 必须登记在此：本器 ③（N 线索两侧 grep）与 ⑧（引号配对）只扫 DLC_FILES，
    #     ⛔ 漏登记会让新文件里的 `nohu_gain("N01")` 等引用**不被看见** ⇒
    #     误报「死线索」（首次接线时实测：N01/N02/N03 三条被误判）。
    "script/nohu_ch00-01.rpy",
    # ⭐ 2026-10-14 批 2（第二章）新增：全篇施工 11 批的第 2 个正文文件。
    #   ⚠️ 同样必须登记（理由同上）：本文件里没有 `nohu_gain()` 调用（第二章零时段开销），
    #     但 ⑧ 引号配对与 ⑤ 玩家面四不**必须**扫到它——否则新章的旁白与台词不过门禁。
    "script/nohu_ch02.rpy",
    # ⭐ 2026-10-14 批 3（第三章 · 村侧）新增：全篇施工 11 批的第 3 个正文文件。
    #   ⚠️ 同样必须登记（理由同上）：本文件同样零时段开销、没有 `nohu_gain()`，
    #     但 ⑧ 引号配对与 ⑤ 玩家面四不**必须**扫到它——否则新章的旁白与台词不过门禁。
    #     ⚠️ 本文件是全篇第一个**第三人称**章段（村侧视角，原作第三章即第三人称），
    #       登记后 ② 旁白 Q-I／④ 旁白 COLLOQ 两类也会按旁白口径扫它（已按此写）。
    "script/nohu_ch03.rpy",
    "script/nohu_ch04.rpy",
    "script/nohu_ch05.rpy",
    "script/nohu_ch06.rpy",
    "script/nohu_ch07.rpy",
    # ⭐ 2026-10-14 批 3（第八章）新增：双视角（A/C/D 香月第一人称 ＋ B 村侧橘花第三人称），
    #   章内 `call nohu_side_run` 复走村侧子地图。⚠️ 同样必须登记（理由同上：⑧ 引号配对、
    #   ⑤ 玩家面四不、② 旁白 Q-I／④ 旁白 COLLOQ 都要扫到它）。
    "script/nohu_ch08.rpy",
    # ⭐ 2026-10-14 批 3（第九章）新增：主线单视角（第一人称），菅平家对谈＋斑纹／南村。
    #   ⚠️ 同样必须登记（理由同上：⑧ 引号配对、⑤ 玩家面四不、② 旁白 Q-I／④ 旁白 COLLOQ
    #     都要扫到它）；本文件零时段开销、无 `nohu_gain()` 调用。
    "script/nohu_ch09.rpy",
    "script/nohu_ch10.rpy",
    # 🆕 2026-11-13 第十章独立分支结局（血红暮色·「不在今晚回去」）：
    #   nohu_ch10.rpy:776 H 段麦卡托离场后香月独自归程，增 menu nohu_ch10_dusk
    #   第四档「不在今晚回去」⇒ 独立结局 nohu_ch10_dusk_stay。文件名含 nohu ⇒
    #   已豁免 check_mainline_invented_dialogue；须在此登记（理由同 ch13_branch）。
    "script/nohu_ch10_branch.rpy",
    "script/nohu_ch11.rpy",
    # 🆕 2026-11-13 第十一章独立分支结局（归途·「不在千本家待下去了」·呼应 ch10_dusk_stay）：
    #   nohu_ch11.rpy:490 章段收束前增 menu nohu_ch11_road 第三档「不在千本家待下去了。」
    #   ⇒ 独立结局 nohu_ch11_leave_road。与 ch10_dusk_stay 同族「中途离席」收束。
    #   文件名含 nohu ⇒ 已豁免；须在此登记（理由同 ch13_branch）。
    "script/nohu_ch11_branch.rpy",
    # 第十二章（批 4 第一章・原作 L4209–L4441）：主线单视角、零时段开销、
    #   无 `nohu_gain()` 调用；⑤ 四不／② 旁白 Q-I／④ 旁白 COLLOQ／⑧ 引号配对都要扫到它。
    "script/nohu_ch12.rpy",
    # 🆕 2026-11-13 第十二章独立分支结局（宫殿外·「不下山，转身回去」·呼应 ch11_leave_road）：
    #   nohu_ch12.rpy:593 香月回头停步处增 menu nohu_ch12_palace 第四档「转身回到宫殿」
    #   ⇒ 独立结局 nohu_ch12_leave_palace。文件名含 nohu ⇒ 已豁免；须在此登记（理由同 ch13_branch）。
    "script/nohu_ch12_branch.rpy",
    # 第十三章（批 4 第二章・原作 L4443–L4776）：主线单视角、零时段开销、
    #   无 `nohu_gain()` 调用；⑤ 四不／② 旁白 Q-I／④ 旁白 COLLOQ／⑧ 引号配对都要扫到它。
    "script/nohu_ch13.rpy",
    # 🆕 2026-11-12 第十三章独立分支结局（道路尽头「留在村里」）：文件名含 nohu ⇒
    #   已豁免 check_mainline_invented_dialogue；须在此登记 ⇒ ⑧ 引号配对／② 旁白
    #   Q-I／④ COLLOQ 才扫得到它。收束走 nohu_record_ending（DLC 自己那套）。
    "script/nohu_ch13_branch.rpy",
    # 第十四章（批 4 第三章・原作 L4777–L5191）：双视角（村侧橘花／樱花 ＋ 主线香月）、
    #   零时段开销、无 `nohu_gain()` 调用（本段是剧情节拍，⛔ 不发线索）；
    #   ⑤ 四不／② 旁白 Q-I／④ 旁白 COLLOQ／⑧ 引号配对都要扫到它。
    "script/nohu_ch14.rpy",
    # 第十五章（批 4 末章・原作 L5193–L5635）：主线单视角（香月）、零时段开销、
    #   无 `nohu_gain()` 调用；⑤ 四不／② 旁白 Q-I／④ 旁白 COLLOQ／⑧ 引号配对都要扫到它。
    "script/nohu_ch15.rpy",
    # 第十六章（批 5 首章・原作 L5637–L6350）：**双视角章**——A/B 段村侧第三人称
    #   （橘花·朝萩·阿啄·樱花）＋ C–G 段主线第一人称（香月）；零时段开销、
    #   无 `nohu_gain()`；⑤ 四不／② 旁白 Q-I／④ 旁白 COLLOQ／⑧ 引号配对都要扫到它。
    "script/nohu_ch16.rpy",
    # 🆕 2026-11-14 第十六章独立分支结局（离开龙树家·「不回去了，转身朝村外走」·呼应 ch11_leave_road）：
    #   nohu_ch16.rpy 章末增 menu nohu_ch16_leave 第三档 ⇒ 独立结局 nohu_ch16_turnback。
    #   文件名含 nohu ⇒ 已豁免 check_mainline_invented_dialogue；须在此登记
    #   ⇒ ⑧ 引号配对／② 旁白 Q-I／④ COLLOQ 才扫得到它。收束走 nohu_record_ending。
    "script/nohu_ch16_turnback.rpy",
    # 🆕 2026-11-14 第十八章独立分支结局（橘花的誓·「不能等了，明天一早就去找香月先生」）：
    #   nohu_ch18.rpy 章末增 menu nohu_ch18_resolve 第三档 ⇒ 独立结局 nohu_ch18_resolve_away。
    #   ⭐ 第一条「非香月视角」独立结局（村侧配角截断）；文件名含 nohu ⇒ 已豁免；须在此登记
    #   ⇒ ⑧ 引号配对／② 旁白 Q-I／④ COLLOQ 才扫得到它。收束走 nohu_record_ending。
    "script/nohu_ch18_resolve_away.rpy",
    # 🆕 2026-11-14 第十五章独立分支结局（蝉子婚事夜·「不想再管这些了」·香月从污赖与摆布里抽身）：
    #   nohu_ch15.rpy 章末增 menu nohu_ch15_evening 第三档 ⇒ 独立结局 nohu_ch15_withdraw_now。
    #   文件名含 nohu ⇒ 已豁免；须在此登记 ⇒ ⑧ 引号配对／② 旁白 Q-I／④ COLLOQ 才扫得到它。
    "script/nohu_ch15_withdraw_now.rpy",
    # 🆕 2026-11-14 第十四章独立分支结局（乙骨家后门·「今夜不进去了」·香月缺席目击）：
    #   nohu_ch14.rpy 后门增 menu nohu_ch14_door 第三档 ⇒ 独立结局 nohu_ch14_backout。
    #   🔴 现象层安全：尸体已被小孩发现，香月是否进屋不改死亡／尸体／到场者；ebisu_death 仍登记于 ch15。
    #   文件名含 nohu ⇒ 已豁免；须在此登记 ⇒ ⑧ 引号配对／② 旁白 Q-I／④ COLLOQ 才扫得到它。
    "script/nohu_ch14_backout.rpy",
    "script/nohu_ch17.rpy",
    # 🆕 2026-11-13 第十七章独立分支结局（关上纸门前·「不再回房间，转身离开」·呼应 ch11_leave_road）：
    #   nohu_ch17.rpy:681 香月离开头仪回到房间处，增 menu nohu_ch17_end 第四档
    #   ⇒ 独立结局 nohu_ch17_leave_tougi。文件名含 nohu ⇒ 已豁免；须在此登记（理由同 ch13_branch）。
    "script/nohu_ch17_branch.rpy",
    # 第十八章（批 5 第三章・原作 L6685–L6994）：**村侧全章**（橘花·朝萩 第三人称）；
    #   零时段开销、无 `nohu_gain()` 调用；⑤ 四不／② 旁白 Q-I／④ 旁白 COLLOQ／
    #   ⑧ 引号配对都要扫到它。
    "script/nohu_ch18.rpy",
"script/nohu_ch19.rpy",
    # 🆕 2026-11-13 第十九章独立分支结局（樱花归家夜·「不进弟弟的房间」·呼应 ch26_leave_truth）：
    #   nohu_ch19.rpy:440 樱花站在弟弟睡着的房门口，增 menu nohu_ch19_sakura 第三档「不进屋，转身走」
    #   ⇒ 独立结局 nohu_ch19_not_enter。文件名含 nohu ⇒ 已豁免；须在此登记（理由同 ch13_branch）。
    "script/nohu_ch19_branch.rpy",
    # 第二十章（批 6 首章・原作 L7237–L7512）：**双视角章**——A 段主线第一人称（香月）
    #   ＋ B 段村侧第三人称（橘花·朝萩·母亲）；零时段开销、无 `nohu_gain()`；
    #   ⑤ 四不／② 旁白 Q-I／④ 旁白 COLLOQ／⑧ 引号配对都要扫到它。
    "script/nohu_ch20.rpy",
    # 🆕 2026-11-12 第二十章独立分支结局（「当夜带松虫离开」）：文件名含 nohu ⇒
    #   已豁免 check_mainline_invented_dialogue；须在此登记 ⇒ ⑧ 引号配对／② 旁白
    #   Q-I／④ COLLOQ 才扫得到它。收束走 nohu_record_ending（DLC 自己那套）。
    "script/nohu_ch20_branch.rpy",
    # 🆕 2026-11-12 独立分支剧情铺开第二批（第九章「蝉子不再弹琴」）：
    #   nohu_ch09.rpy:204「我放弃继续说服她」是现成情绪缝 ⇒ 增 menu nohu_ch09_semiko
    #   第四档「不再追问」⇒ 独立结局 nohu_ch09_stop。文件名含 nohu ⇒ 已豁免
    #   check_mainline_invented_dialogue；须在此登记 ⇒ ⑧ 引号配对／② 旁白 Q-I／
    #   ④ COLLOQ 才扫得到它。收束走 nohu_record_ending（DLC 自己那套）。
    "script/nohu_ch09_branch.rpy",
    # 🆕 2026-11-12 独立分支剧情铺开第二批（第二十二章「不等麦卡托，离开废屋」）：
    #   nohu_ch22.rpy:89 menu nohu_ch22_ruin 增第四档「不等麦卡托，当夜就离开」
    #   ⇒ 独立结局 nohu_ch22_flee。文件名含 nohu ⇒ 已豁免；须在此登记（理由同上）。
    "script/nohu_ch22_branch.rpy",
    # 🆕 2026-11-14 第二十四章独立分支结局两条（opt=both_trigger「承诺轴 + 真相轴」）：
    #   ① 承诺轴 nohu_ch24_refuse：ch24 H 段蝉子托付钥匙，menu nohu_ch24_semiko 增
    #      第四档「（我握不住这个。）」⇒ 接不住托付、走出千本家。主题＝承诺的重量。
    #   ② 真相轴 nohu_ch24_silent：ch24 E 段「我必须向大家说明」，新增决策缝
    #      menu nohu_ch24_expose 增第四档「把真相压在心底、转身往村外走」。
    #      主题＝沉默 vs 揭发。文件名含 nohu ⇒ 已豁免；须在此登记（理由同上）。
    "script/nohu_ch24_refuse_branch.rpy",
    "script/nohu_ch24_silent_branch.rpy",
    # 🆕 2026-11-12 独立分支剧情铺开第二批（第二十五章「不上宫殿，转身回村」）：
    #   nohu_ch25.rpy:104 menu nohu_ch25_semiko 增第四档「转身回村子去」
    #   ⇒ 独立结局 nohu_ch25_turn_back。文件名含 nohu ⇒ 已豁免；须在此登记（理由同上）。
    "script/nohu_ch25_branch.rpy",
    # 第二十一章（批 6 第二章・原作 L7513–L7686）：主线单视角第一人称（香月）；
    #   零时段开销、无 `nohu_gain()`；⑤ 四不／② 旁白 Q-I／④ 旁白 COLLOQ／
    #   ⑧ 引号配对都要扫到它。⚠️ 笃郎无 define ⇒ 其台词走旁白＋「」引号。
    "script/nohu_ch21.rpy",
    # 🆕 2026-11-15 第二十一章独立分支结局（翼赞会围宅夜·「在门槛里侧站住，没有立刻走」）：
    #   nohu_ch21.rpy 章末「走向外面」后增 menu nohu_ch21_step_out 第二档 ⇒ 独立结局
    #   nohu_ch21_wait_door。与 ch11_leave_road/ch15_withdraw_now/ch19_not_enter 成同族
    #   「停步／抽身／缺席」母题。文件名含 nohu ⇒ 已豁免 check_mainline_invented_dialogue；
    #   须在此登记（理由同 ch13_branch）：⑧ 引号配对／② 旁白 Q-I／④ COLLOQ 才扫得到它。
    "script/nohu_ch21_wait_door.rpy",
    # 第二十二章（批 6 第三章・原作 L7687–L8024）：主线单视角第一人称（香月）＋
    #   橘花再登场；零时段开销、无 `nohu_gain()`；⑤ 四不／② 旁白 Q-I／
    #   ④ 旁白 COLLOQ／⑧ 引号配对都要扫到它。
    "script/nohu_ch22.rpy",
    # 第二十三章（批 6 第四章・原作 L8025–L8206）：村侧橘花／樱花双子视角；掐杀段
    #   按宪法 C1 做成零操作权演出（⛔ 不给 menu）；零时段开销、无 `nohu_gain()`；
    #   ⑤ 四不／② 旁白 Q-I／④ 旁白 COLLOQ／⑧ 引号配对都要扫到它。
    "script/nohu_ch23.rpy",
    # 🆕 2026-11-13 第二十三章独立分支结局（家门口→河边·橘花「不去了，留在家里」·呼应 ch26_leave_truth）：
    #   nohu_ch23.rpy:206 橘花答应去钓鱼之后，增 menu nohu_ch23_go 第二档「今天不去了」
    #   ⇒ 独立结局 nohu_ch23_stay_home。文件名含 nohu ⇒ 已豁免；须在此登记（理由同 ch13_branch）。
    "script/nohu_ch23_branch.rpy",

    # 第二十四章（批 7 首章・原作 L8207–L8538）：主线单视角第一人称，千本家灭门与
    #   井底的松虫（活人首次现身）；零时段开销、无 `nohu_gain()`；⛔ 掐杀段不在本章，
    #   ⑤ 四不／② 旁白 Q-I／④ 旁白 COLLOQ／⑧ 引号配对都要扫到它。
    "script/nohu_ch24.rpy",

    # 第二十五章（批 7 第二章・原作 L8539–L8726）：主线单视角第一人称，沿镜川北上
    #   潜入大镜宫殿、揭穿帘幕后的「大镜」＝麦卡托；`performed: ["palace_open"]`
    #   ⇒ 吞掉骨架事件浓缩版（同一条河不播两遍）；⑤ 四不／② 旁白 Q-I／
    #   ④ 旁白 COLLOQ／⑧ 引号配对都要扫到它。
    "script/nohu_ch25.rpy",

    # 第二十六章（批 7 末章・原作 L8728–L9060）：主线单视角第一人称，宫殿终局——
    #   麦卡托自陈全部真相（大镜＝野长濑＝自杀／庚＝心中另一人格／破伤风／托付松虫）
    #   与河床收束。`performed: []`（⛔ 不吞骨架事件；结局屏由探索面宫殿热点承担）；
    #   ⑤ 四不／② 旁白 Q-I／④ 旁白 COLLOQ／⑧ 引号配对都要扫到它。
    "script/nohu_ch26.rpy",
    # 🆕 2026-11-13 第二十六章（终章）独立分支结局（河岸·「不问了，转身走」）：
    #   nohu_ch26.rpy:241 D 段麦卡托「动动脑海就知道」后、E 段追问真相前，增 menu nohu_ch26_ask
    #   第三档「不问了。转身走。」⇒ 独立结局 nohu_ch26_leave_truth。真相未揭示（E–J 段跳过）、
    #   无现象层变动。文件名含 nohu ⇒ 已豁免；须在此登记（理由同 ch13_branch）。
    "script/nohu_ch26_branch.rpy",

    # ⭐ 2026-10-14 村侧子地图（排期表 §六「丙」完全体）：独立 NC 线索袋、零时段
    #   ⚠️ 必须登记：NC 线索与文案在这三处，⑤ 四不／⑧ 引号配对必须扫到。
    "data/nohu_side.rpy",
    "screens/nohu_side_screen.rpy",
    "script/nohu_side.rpy",

    # ⭐ 2026-10-17 鸦DLC独立手账（接鸦卡玩家面）：只读 case=C1 卡，不共用主线手账。
    "screens/nohu_bird_notebook_screen.rpy",
]
# ── 入口接线所在的主线文件（⛔ 只此一处允许被 DLC 触碰）──
ENTRY_REL = "script/d4_branch_snow.rpy"
ENTRY_LABEL = "d4_snow_ending_newplace"
ENTRY_TARGET = "nohu_main"


def rd(rel):
    p = os.path.join(G, rel.replace("/", os.sep))
    return io.open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""


_DOC_RE = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'')


def code_only(t):
    """丢注释与 Python 文档串 —— 判据文字大量存在于两者里（35ch／35dh）。

    ⚠️ 2026-10-13 实测：本 DLC 的头注与 docstring 里**逐字写着**禁写键名单
    （就是要让人看见）⇒ ⛔ 只剥 `#` 行是不够的：三引号文档串里的
    「DLC」「store.collected」「1/4」会被下文的玩家面词表抓成违规。
    """
    t = _DOC_RE.sub("", t)
    return "\n".join(l for l in t.split("\n")
                     if l.strip() and not l.lstrip().startswith("#"))


def seg(text, label):
    """取 `label <label>:` 段（到下一个顶层 label 为止）。"""
    m = re.search(r"^label %s:(.*?)(?=\nlabel |\Z)" % re.escape(label), text, re.M | re.S)
    return m.group(1) if m else ""


SRC = {rel: rd(rel) for rel in DLC_FILES}
ENTRY = rd(ENTRY_REL)

# ── 判据 29ey（2026-10-26 · 存在性判据普查的收尾）：「X 定义在场」→「条目内容对不对」──
#   旧判据 `"NOHU_PLACES = {" in _places` 只验「这行字在」，四类真故障全绿：
#     ① 某条目缩进改一格 ⇒ 主解析器（`_dict_keys` 写死 `^\s{8}`）**静默丢条**，
#        其余断言对着「剩下的条目」照样全绿；
#     ② 键名换成 `[\w-]` 之外形态 ⇒ 同上；
#     ③ 边表写成非 2 元组 ⇒ 解析出 0 条边，而「定义在场」仍绿；
#     ④ `def X(` 在场但被改成空壳／**全库零调用点**（死代码，35lk 同族）。
#   ⇒ 两道与主解析器**不同取法**的交叉验证 ＋ 一个「函数真被调用」判据。
#   ⛔ 不替代任何既有断言，只补「内容」面。


def _def_body(src, name, open_ch="{"):
    """取 `name = <open_ch> … <close>` 整段（括号配平；⛔ 不用贪婪正则，判据 35lq）。"""
    m = re.search(r"%s = \%s" % (re.escape(name), open_ch), src)
    if not m:
        return ""
    i = m.end() - 1
    cc = "}" if open_ch == "{" else "]"
    depth, j = 0, i
    while j < len(src):
        if src[j] == open_ch:
            depth += 1
        elif src[j] == cc:
            depth -= 1
            if depth == 0:
                break
        j += 1
    return src[i:j]


def _def_keys(src, name, open_ch="{", val_pat=r"\{|dict\("):
    r"""枚举 `name = {` 的定义块键（**缩进无关**：以该表最浅见的缩进为准，键允许 `[\w-]`）。

    🔴 与主解析器（`_dict_keys`，写死 `^\s{8}"(\w+)":\s*\{`）的差别正是判据的价值：
    条目缩进搬家／键名换形态时主解析器静默丢条，这里不丢 ⇒ 两边一比即露馅。
    """
    body = _def_body(src, name, open_ch)
    if not body:
        return []
    hits = [(len(m.group(1)), m.group(2))
            for m in re.finditer(r'^(\s*)"([\w-]+)"\s*:\s*(?:%s)' % val_pat, body, re.M)]
    if not hits:
        return []
    base = min(h[0] for h in hits)
    return [k for ind, k in hits if ind == base]


def _def_entry_count(src, name, open_ch="["):
    r"""枚举 `name = [` 里的条目块数（相对缩进；`{`／`(` 起头都算一条）。"""
    body = _def_body(src, name, open_ch)
    if not body:
        return 0
    hits = [(len(m.group(1)), m.group(2))
            for m in re.finditer(r'^(\s*)(\{|\()', body, re.M)]
    if not hits:
        return 0
    base = min(h[0] for h in hits)
    return sum(1 for ind, _ in hits if ind == base)


# 全库 .rpy 原文（**一次** walk：⑦ 组的 label 图与「调用点」判据共用 —— 判据 35mk）
ALL = {}
for _p in glob.glob(os.path.join(G, "**", "*.rpy"), recursive=True):
    _rel = os.path.relpath(_p, G).replace(os.sep, "/")
    try:
        ALL[_rel] = io.open(_p, encoding="utf-8", errors="replace").read()
    except Exception:
        pass
_CODE_CACHE = {}


def _code_of(rel):
    if rel not in _CODE_CACHE:
        _CODE_CACHE[rel] = code_only(ALL[rel])
    return _CODE_CACHE[rel]


def _call_sites(name):
    """数全库对该函数的调用点（只 `code_only` 提到过它的文件 —— 判据 35mk 增量≈0）。

    🔴 2026-10-26 补**动态派发支路**（判据 29ey·补）：只数 `name(` 会把
    「函数名存进变量、再由 `jump/call expression <变量>` 调用」判成死代码 ⇒ 假红。
    本 DLC 真实形态：`call expression _alab`（热点 act 类）／`jump expression _chap_lab`（章段派发）。
    ⇒ 函数名以**精确字符串字面量** `"name"` 出现在代码面也计一处可达引用
    （`code_only` 已剥注释与文档串，消息串如 `"nohu_x failed"` 也匹配不到 ⇒ 35ch）。
    """
    n_call, n_def = 0, 0
    for _rel, _txt in ALL.items():
        if name not in _txt:
            continue
        _c = _code_of(_rel)
        n_call += len(re.findall(r"\b%s\(" % re.escape(name), _c))
        n_def += len(re.findall(r"def\s+%s\(" % re.escape(name), _c))
        n_call += len(re.findall(r'"%s"' % re.escape(name), _c))
    return n_call - n_def


def _fn_body(src, name):
    """取 `    def name(...)` 到下一个 `    def ` 之间的体（末函数用 `\\Z` 兜底）。"""
    m = re.search(r"    def %s\([^)]*\):(.*?)(?=\n    def |\Z)" % re.escape(name), src, re.S)
    return m.group(1) if m else ""


def _fn_ok(src, name):
    """「函数在场」升级版：`def name(` 在场 ＋ 函数体非空 ＋ 全库 ≥1 处调用点。

    ⚠️ 「体非空」口径＝`pass` 之外至少 1 行有效语句（⛔ 别要求 ≥2 行：一行 `return` 合法）。
    """
    if ("def %s(" % name) not in src:
        return False, "无 def 签名"
    _stmts = [_l.strip() for _l in
              _fn_body(code_only(src), name).split("\n") if _l.strip()]
    if not _stmts or all(_s == "pass" for _s in _stmts):
        return False, "函数体为空壳（无有效语句或只有 pass）"
    if _call_sites(name) < 1:
        return False, "全库零调用点（死代码）"
    return True, ""

C = []
EXEMPTS = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


def exempt(t):
    EXEMPTS.append(t)


# ── ⓪ 前置：DLC 文件全部可读（⛔ 读不到就报红，别静默通过）──
_miss = [rel for rel, s in SRC.items() if not s]
ck("⓪%d 个 DLC 文件全部可读" % len(DLC_FILES), not _miss, str(_miss))
ck("⓪入口所在地的主线文件可读（%s）" % ENTRY_REL, bool(ENTRY), "%d B" % len(ENTRY))

_places = SRC.get("data/nohu_places.rpy", "")
_clues = SRC.get("data/nohu_clues.rpy", "")
_sites = SRC.get("data/nohu_sites.rpy", "")
_events = SRC.get("data/nohu_events.rpy", "")
_explore = SRC.get("systems/nohu_explore.rpy", "")
_script = SRC.get("script/nohu_ending_main.rpy", "")
_cp = code_only(_places)


def _dict_keys(src, name):
    """取 `name = { "k": … }` 的顶层键（括号配平，⛔ 不用正则贪婪）。

    ⚠️ 2026-10-26（判据 29ey）：本函数从 ② 组上移至此——① 组的交叉验证要用它；
    同时它是「**主解析器**」那一侧（写死 `^\\s{8}` ＋ `\\w+`），
    与 `_def_keys`（缩进无关 ＋ `[\\w-]`）构成双路，正是新判据的判别力来源。
    """
    m = re.search(r"%s = \{" % re.escape(name), src)
    if not m:
        return []
    i = m.end() - 1
    depth, j = 0, i
    while j < len(src):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                break
        j += 1
    body = src[i:j]
    return re.findall(r'^\s{8}"(\w+)":\s*\{', body, re.M)


# ── ① 结构：数据表与函数（🔴 2026-10-26 判据 29ey：从「定义在场」升级为「内容对不对」）──
#   旧的六条 `"NOHU_X = {" in 文件` 全是**文本在场**判据（见文件头注释的四类失灵）。
#   ⇒ 换成双路交叉验证；`NOHU_START`／屏两处原本就是解析/行锚，保留。
_def_pk = _def_keys(_cp, "NOHU_PLACES")
_n_pk_name = len(re.findall(r'"name"\s*:', _def_body(_cp, "NOHU_PLACES")))
_pk0 = _dict_keys(_cp, "NOHU_PLACES")
ck("①NOHU_PLACES 解析条数 == 表内 name 字段数（⛔ 缩进变形被静默丢条）",
   len(_pk0) == _n_pk_name and _n_pk_name >= 10,
   "解析=%d 表内 name 字段=%d" % (len(_pk0), _n_pk_name))
ck("①NOHU_PLACES 定义块键集 == 解析键集（键名形态变形 ⛔ 静默丢条）",
   bool(_def_pk) and set(_def_pk) == set(_pk0),
   "定义块=%d 解析=%d 差=%s" % (len(_def_pk), len(_pk0),
                              sorted(set(_def_pk) ^ set(_pk0))))
_eb0 = _def_body(_cp, "NOHU_EDGES", "[")
_edges0 = re.findall(r'\(\s*"(\w+)"\s*,\s*"(\w+)"\s*\)', _eb0)
_odd_edge0 = [_l.strip() for _l in _eb0.split("\n")
              if '"' in _l
              and not re.match(r'^\("[^"]*",\s*"[^"]*"\)$', _l.strip().rstrip(","))]
ck("①NOHU_EDGES 每条数据行都是 2 元组（⛔ 非 2 元组形态会被主解析器静默跳过）",
   not _odd_edge0, "非 2 元组行=%s" % (_odd_edge0[:3],))
ck("①NOHU_EDGES 定义条目 ↔ 解析条数一致且无重复登记",
   _def_entry_count(_cp, "NOHU_EDGES") == len(_edges0)
   and len(_edges0) == len({tuple(sorted(e)) for e in _edges0}) and len(_edges0) >= 8,
   "定义条目=%d 解析=%d 去重后=%d" % (_def_entry_count(_cp, "NOHU_EDGES"), len(_edges0),
                                len({tuple(sorted(e)) for e in _edges0})))
_m_start = re.search(r'^\s*NOHU_START = "(\w+)"', _cp, re.M)
ck("①NOHU_START 定义在场", bool(_m_start),
   _m_start.group(1) if _m_start else "")
# 线索表：主解析器写死 `^\s{8}"(N\d{2})":\s*dict\(` ⇒ 与「**缩进与键名都无关**」的
# `dict(` 出现次数对账（每条线索正好一个 `: dict(`）。
# ⚠️ 2026-10-26 首版用的是「min 缩进」取法 ⇒ 单条缩进搬家时两路**一起**丢同一条 ⇒
#    相等 ⇒ 抓不到（本器自纠一次，ctrl 首跑实测未命中）。正解＝数 `dict(`。
_clue_body = _def_body(_clues, "NOHU_CLUES")
_clue_strict = len(re.findall(r'^\s{8}"(N\d{2})":\s*dict\(', _clues, re.M))
_clue_def = len(re.findall(r":\s*dict\(", _clue_body))
ck("①NOHU_CLUES 定义块 ↔ 解析条数一致（缩进/键名变形 ⛔ 静默丢条）",
   _clue_strict == _clue_def and _clue_def >= 10,
   "严格解析=%d 表内 dict( 块=%d" % (_clue_strict, _clue_def))
# 站点表：主解析器不按「键」取，而是按热点字段扫 ⇒ 用「每个地点都配站点」做内容判据。
_site_keys = _def_keys(_sites, "NOHU_SITES")
ck("①NOHU_SITES 键集 == NOHU_PLACES 键集（每个地点都必须有勘验站，fail-closed）",
   bool(_site_keys) and set(_site_keys) == set(_pk0),
   "缺站=%s 幽灵站=%s" % (sorted(set(_pk0) - set(_site_keys)),
                       sorted(set(_site_keys) - set(_pk0))))
_ev_body = _def_body(_events, "NOHU_EVENTS", "[")
_ev_ids0 = re.findall(r'"id":\s*"(\w+)"', _ev_body)
_bad_ev = [e for e in _ev_ids0
           if len(re.findall(r'"id":\s*"%s"' % re.escape(e), _ev_body)) > 1]
ck("①NOHU_EVENTS 定义条目 ↔ 解析条数一致（每条一个 `{}` 块）",
   _def_entry_count(_events, "NOHU_EVENTS") == len(_ev_ids0) and bool(_ev_ids0),
   "定义条目=%d 解析 id=%d" % (_def_entry_count(_events, "NOHU_EVENTS"), len(_ev_ids0)))
ck("①⛔ NOHU_EVENTS 每条都带 act／time／place 三字段且条数对齐（⛔ 缺字段=硬索引炸）",
   len(re.findall(r'"act":', _ev_body)) == len(_ev_ids0)
   and len(re.findall(r'"time":', _ev_body)) == len(_ev_ids0)
   and len(re.findall(r'"place":', _ev_body)) == len(_ev_ids0),
   "id=%d act=%d time=%d place=%d" % (
       len(_ev_ids0), len(re.findall(r'"act":', _ev_body)),
       len(re.findall(r'"time":', _ev_body)), len(re.findall(r'"place":', _ev_body))))
ck("①⛔ NOHU_EVENTS 事件 id 唯一（重复 id ⇒ 动态派发命中两条）", not _bad_ev, str(_bad_ev))
# 探索核心的关键函数（缺一个就代表状态机断链）—— 判「签名＋体＋有调用点」
for _fn in ("nohu_enter", "nohu_move_to", "nohu_advance_time", "nohu_look",
            "nohu_take_event", "nohu_record_ending"):
    _okf, _whyf = _fn_ok(_explore, _fn)
    ck("①探索核心函数在场：%s()" % _fn, _okf,
       ("签名在但%s（判据 29ey：在场 ≠ 有内容／有人调）" % _whyf) if not _okf else "")
# 三块屏（`call screen` 的对象必须真的存在；check_modal_screen_return 只管出口）
for _scr, _rel in (("nohu_map_screen", "screens/nohu_map_screen.rpy"),
                   ("nohu_scene_screen", "screens/nohu_scene_screen.rpy"),
                   ("nohu_ending_screen", "screens/nohu_ending_screen.rpy")):
    ck("①screen %s 定义在场" % _scr,
       bool(re.search(r"^screen %s\s*\(" % _scr, SRC.get(_rel, ""), re.M)))


# ── ② 地点图：键集 ↔ 边引用双向相等 ＋ START 可达全部 ──
# ⚠️ 2026-10-26（判据 29ey）：`_dict_keys` 已上移到 ① 组之前（① 的交叉验证要用它）。
_tbl = re.search(r"NOHU_PLACES = \{(.*?)\n    \}", _places, re.S)
_pk = sorted(_dict_keys(_cp, "NOHU_PLACES"))
_edges = re.findall(r'\(\s*"(\w+)"\s*,\s*"(\w+)"\s*\)', _cp)
_e_refs = sorted({x for e in _edges for x in e})
ck("②NOHU_PLACES 键数 ≥ 10", len(_pk) >= 10, "n=%d" % len(_pk))
ck("②NOHU_EDGES 条数 ≥ 8", len(_edges) >= 8, "n=%d" % len(_edges))
_orphan = [k for k in _pk if k not in _e_refs]
ck("②⛔ 无孤岛地点（每个键至少出现在一条边里）", not _orphan, str(_orphan))
_bad_ref = [r for r in _e_refs if r not in _pk]
ck("②⛔ 边的引用都能在 NOHU_PLACES 里找到", not _bad_ref, str(_bad_ref))
_self = [e for e in _edges if e[0] == e[1]]
ck("②⛔ 无自环边", not _self, str(_self))

# START BFS（无向）
_adj = {}
for _a, _b in _edges:
    _adj.setdefault(_a, set()).add(_b)
    _adj.setdefault(_b, set()).add(_a)
_m0 = re.search(r'^\s*NOHU_START = "(\w+)"', _cp, re.M)
_start = _m0.group(1) if _m0 else ""
_seen, _stack = {_start}, [_start]
while _stack:
    _cur = _stack.pop()
    for _nx in _adj.get(_cur, ()):
        if _nx not in _seen:
            _seen.add(_nx)
            _stack.append(_nx)
_unreach = sorted(set(_pk) - _seen)
ck("②NOHU_START（%s）BFS 可达全部地点" % _start, not _unreach,
   "不可达=%s 可达 %d/%d" % (_unreach, len(_seen), len(_pk)))
ck("②NOHU_START 自身是合法地点", _start in _pk, _start)


# ── ③ N 线索两侧 grep（定义 ↔ 实装引用）双向相等 ──
_def_n = sorted(set(re.findall(r'^\s{8}"(N\d{2})":\s*dict\(', _clues, re.M)))
if not _def_n:
    _def_n = sorted(set(re.findall(r'"(N\d{2})":\s*dict\(', _clues)))
_use_n = sorted({x for rel, s in SRC.items()
                 if rel != "data/nohu_clues.rpy"
                 for x in re.findall(r'"(N\d{2})"', code_only(s))})
ck("③N 线索定义数 ≥ 10", len(_def_n) >= 10, "n=%d" % len(_def_n))
_unused = [x for x in _def_n if x not in _use_n]
ck("③⛔ 无死线索（每条定义都被实装引用）", not _unused, str(_unused))
_undef = [x for x in _use_n if x not in _def_n]
ck("③⛔ 引用的线索都已定义", not _undef, str(_undef))
ck("③N 编号一律两位补零（判据 check_id_collision IC-1）",
   all(re.match(r"^N\d{2}$", x) for x in _def_n))


# ── ④ 🔴 隔离：⛔ 不碰主线记账面 ──
# ⚠️ 必须用**词边界**匹配：本 DLC 自己的 `nohu_record_ending(` 里含子串
#    `record_ending(` ⇒ 朴素的 `in` 判定会把它自己判成违规（本器首跑真踩过）。
FORBID = [
    (r"(?<![A-Za-z0-9_])record_ending\s*\(",
     "把 DLC 结局记成「第 N 层」（35dw 的来历）"),
    (r"(?<![A-Za-z0-9_])record_ending_reached\s*\(",
     "污染 achieved_endings／week_ever_reached"),
    (r"(?<![A-Za-z0-9_])register_rejoin_trace\s*\(",
     "那是主线「走到了别处但主线继续」的足迹键"),
    (r"persistent\.e_bad_ends", "那是主线失败结局的陈列键"),
    (r"persistent\.e_rejoin_traces", "那是主线回汇足迹键"),
    (r"(?<![A-Za-z0-9_])achieved_endings", "那是主线层结局清单"),
    (r"(?<![A-Za-z0-9_])add_clue\s*\(", "那会写进主线线索袋 store.collected"),
    (r"(?<![A-Za-z0-9_])show_ending\s*\(", "那是主线终局演出通道"),
]
for _pat, _why in FORBID:
    _hits = [(rel, len(re.findall(_pat, code_only(s)))) for rel, s in SRC.items()
             if re.search(_pat, code_only(s))]
    ck("④⛔ 不写 `%s`" % _pat.replace("(?<![A-Za-z0-9_])", "").replace("\\s*\\(", "("),
       not _hits, ("命中=%s（%s）" % (_hits[:3], _why)) if _hits else "")
# 唯一允许的跨周目键
ck("④✅ 唯一跨周目记账＝persistent.nohu_ending／nohu_seen",
   ("persistent.nohu_ending = " in _explore) and ("persistent.nohu_seen = " in _explore))
ck("④兜底：variables.rpy 对两个 DLC 键做旧存档兼容",
   ("persistent.nohu_ending is None" in
    io.open(os.path.join(G, "data", "variables.rpy"), encoding="utf-8",
            errors="replace").read())
   if os.path.exists(os.path.join(G, "data", "variables.rpy")) else False)


# ── ⑤ 玩家面四不（C3 零分母／C4 不出戏）──
# ⚠️ 只取**玩家面文本**（引号内），⛔ 不扫代码标识符：本 DLC 自己的函数叫
#    `nohu_set_flag()` 含 `flag` ⇒ 朴素的全文 grep 会误报（本器首跑真踩过）。
# 🔴 `"键名": 值` 数据行判定式（35gt 补充例二 · 2026-10-22 主人批示实装）：
#    引号串后紧跟 `:` 且同行还有非空白值 ⇒ 该引号串是**键名**不是文案。
#    实测口径：DLC 35 个文件里同行值数据行 244 处、行尾冒号 menu 选项 212 处、
#    独立引号串 4583 处；本式只排除第一类，后两类（真玩家面）零损失。
_KV_ROW_RE = re.compile(r'"[^"]*"\s*:\s*\S')


def _player_text(src):
    """抽出**玩家可见文案**（判据 35ch 同族：⛔ 别把代码标识符当台词）。

    只认这四类行（与 `tools/check_ai_slop_style.py` / `check_my_text_style.py`
    的取行口径一致 ⇒ 全项目同一套「什么算玩家面」的定义）：

        "…"                    旁白／menu 选项／内心
        <speaker> "…"          NPC 台词
        text "…"               屏内文字
        "name|desc|title|text|narration": "…"    数据表里的玩家面字段

    ⚠️ 2026-10-13 实测（本器首跑真踩过两次）：⛔ 不能拿「所有引号串」顶替 ——
    `getattr(store, "nohu_flags", None)` 的键名、dict 的 `"flag":` 键名都会被
    机制词表抓成违规。正解＝**只按行形态取**，而不是按引号取。

    ⚠️ 2026-10-22 补（35gt 补充例二 · 主人批示实装）：裸引号分支还有一类残余盲区——
    **白名单外的 `"键名": 值` 数据行**（如 `"lock_flag": "nohu_storehouse_locked",`）：
    键名不在白名单 ⇒ 落到裸引号分支 ⇒ 被当成玩家文案收（`flag` 撞 ⑤C4 机制词表，本轮真红）。
    正解＝引号串后紧跟 `:` 且同行还有值 ⇒ **它是键不是文案**，排除（menu 选项
    `"…。":` 是行尾冒号、独立旁白 `"…"` 无冒号，两者都不受影响）。
    """
    out = []
    for _l in code_only(src).split("\n"):
        _st = _l.strip()
        _m = None
        # ⚠️ 分支顺序：带键名的数据行必须先判（否则 `"name": "…"` 会被下面的
        #    裸引号分支抢先抓成键名 `name`，值反而漏检 —— 2026-10-13 实测真踩）。
        _mk = re.match(r'^"(?:name|desc|title|text|narration|lines|head|tail)"\s*:\s*"([^"]*)"', _st)
        if _mk:
            _m = _mk
        elif _st.startswith('"') and not _KV_ROW_RE.match(_st):
            # ⛔ 2026-10-22：`"键名": 值` 数据行不进玩家面（键名不是文案；
            #    `"选项。":` 行尾冒号形态是 Ren'Py menu 选项，仍要收）。
            _m = re.match(r'"([^"]*)"', _st)
        elif re.match(r'^[A-Za-z_]\w*\s+"', _st):
            _m = re.match(r'^[A-Za-z_]\w*\s+"([^"]*)"', _st)
        elif re.match(r'^text\s+"', _st):
            _m = re.match(r'^text\s+"([^"]*)"', _st)
        if _m and _m.group(1).strip():
            out.append(_m.group(1))
    return "\n".join(out)


_pl = "\n".join(_player_text(SRC[rel]) for rel in DLC_FILES)
_bad_dev = re.findall(r"(DLC|扩展内容|额外内容|联动|补丁|(?<!窗)外传|资料片)", _pl)
ck("⑤C4 ⛔ 无「DLC／扩展／额外内容／联动」等出戏词", not _bad_dev, str(_bad_dev[:3]))
_bad_cnt = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种|已探索\s*\d+|未解锁", _pl)
ck("⑤C3 ⛔ 无计数／无缺口表达（零分母）", not _bad_cnt, str(_bad_cnt[:3]))
_bad_mech = re.findall(r"(机制|分支点|flag|route|层名|解锁|存档|读档|变量)", _pl)
ck("⑤C4 ⛔ 玩家面无 PASSAGE 机制词", not _bad_mech, str(_bad_mech[:3]))
# 终局文案⛔ 不解释、不点名真凶（同 bad_end_screen 口径）
_endl = SRC.get("screens/nohu_ending_screen.rpy", "")
_bad_concl = re.findall(r"(凶手是|真凶|主谋|是他杀|大镜就是|麦卡托是)", _endl)
ck("⑤C6 ⛔ 终局文案不下结论（丙型永不裁定）", not _bad_concl, str(_bad_concl[:2]))


# ── ⑥ 数据契约：type="N" 的热点必带 clue_id／title／text ──
_hs_blocks = re.findall(r'\{"id":\s*"(\w+)",(.*?)\},', _sites, re.S)
_bad_hs = []
for _hid, _body in _hs_blocks:
    _ty = re.search(r'"type":\s*"(\w+)"', _body)
    _t = (_ty.group(1) if _ty else "N")   # 缺省即 N（与主线一致）
    if _t == "N":
        for _f in ("clue_id", "title", "text"):
            if ('"%s":' % _f) not in _body:
                _bad_hs.append("%s 缺 %s" % (_hid, _f))
    elif _t == "act":
        if '"label":' not in _body:
            _bad_hs.append("%s（act）缺 label" % _hid)
    elif _t == "ambient":
        if '"narration":' not in _body:
            _bad_hs.append("%s（ambient）缺 narration" % _hid)
    else:
        _bad_hs.append("%s 未知 type=%s" % (_hid, _t))
ck("⑥N 类热点必带 clue_id／title／text（fail-fast 契约）", not _bad_hs,
   str(_bad_hs[:4]))


# ── ⑦ 入口接线（⛔ 只此一处；且主线的回汇结构必须完好）──
_seg = seg(code_only(ENTRY), ENTRY_LABEL)
ck("⑦入口 label %s 存在" % ENTRY_LABEL, bool(_seg))
ck("⑦入口 menu 在同一支路内", "menu:" in _seg)
ck("⑦`jump %s` 恰 1 次" % ENTRY_TARGET,
   code_only(ENTRY).count("jump %s" % ENTRY_TARGET) == 1,
   "n=%d" % code_only(ENTRY).count("jump %s" % ENTRY_TARGET))
ck("⑦`jump %s` 落在 %s 段内" % (ENTRY_TARGET, ENTRY_LABEL),
   ("jump %s" % ENTRY_TARGET) in _seg)
ck("⑦入口先 `renpy.block_rollback()`（单向门，⛔ 不可回退）",
   "renpy.block_rollback()" in _seg)
# ⭐ 最关键：主线回汇结构必须**原地保留** —— 选「不进」即完全走原路。
ck("⑦主线回汇足迹仍在（⛔ 未被 DLC 顶掉）",
   'register_rejoin_trace("d4_snow_newplace")' in code_only(ENTRY))
ck("⑦主线 `return` 仍在（⛔ 不留悬空出口）", "return" in _seg)
# 入口 label 在全库唯一
# ⚠️ 2026-10-26（判据 29ey）：全库 `ALL` 已上移到 ① 组之前（`_call_sites` 要用），
#    此处不再重建（判据 35mk：⛔ 同一批文件 walk 两遍）。
_deflab = {}
for _rel, _txt in ALL.items():
    for _lab in re.findall(r"^label (\w+):", code_only(_txt), re.M):
        _deflab.setdefault(_lab, []).append(_rel)
ck("⑦入口 label 全库定义唯一（%s）" % ENTRY_LABEL,
   len(_deflab.get(ENTRY_LABEL, [])) == 1, str(_deflab.get(ENTRY_LABEL, [])[:3]))
ck("⑦DLC 主 label `%s` 全库定义唯一" % ENTRY_TARGET,
   len(_deflab.get(ENTRY_TARGET, [])) == 1, str(_deflab.get(ENTRY_TARGET, [])[:3]))
# 全库 BFS：start → DLC 主 label（⛔ 别让入口成为死代码）
_graph = {}
for _rel, _txt in ALL.items():
    _t = code_only(_txt)
    _labs = [(m.start(), m.group(1)) for m in re.finditer(r"^label (\w+):", _t, re.M)]
    for _li, (_lpos, _lab) in enumerate(_labs):
        _lend = _labs[_li + 1][0] if _li + 1 < len(_labs) else len(_t)
        _e = set(re.findall(r"^\s*(?:jump|call)\s+(\w+)", _t[_lpos:_lend], re.M))
        # Ren'Py 语义：label 块末尾不是 return/jump/call 时，执行会**落空续行**
        # 进同文件下一个 label（2026-12-10 实证：d3 章改用落空续行后，
        # 旧图只认显式 jump/call ⇒ 可达 431→110、后半部全被判死代码）。
        _lines = [x.rstrip() for x in _t[_lpos:_lend].split("\n") if x.strip()]
        _last = _lines[-1].strip() if _lines else ""
        if (_li + 1 < len(_labs) and _last
                and not _last.startswith(("return", "jump ", "call "))
                and "renpy.jump" not in _last and "full_restart" not in _last):
            _e.add(_labs[_li + 1][1])
        _graph.setdefault(_lab, set()).update(_e)
_ss, _st2 = {"start"}, ["start"]
while _st2:
    _c = _st2.pop()
    for _n in _graph.get(_c, ()):
        if _n not in _ss:
            _ss.add(_n)
            _st2.append(_n)
ck("⑦从 `start` BFS 可达 DLC 主 label（⛔ 非死代码）", ENTRY_TARGET in _ss,
   "可达 label 数=%d" % len(_ss))
# DLC 内部 label 不得断链
_dlc_labs = set()
for _rel in DLC_FILES:
    _dlc_labs |= set(re.findall(r"^label (\w+):", code_only(SRC[_rel]), re.M))
_all_labs = set()
for _t in ALL.values():
    _all_labs |= set(re.findall(r"^label (\w+):", code_only(_t), re.M))
_dangling = []
# ⚠️ 2026-10-14 修：`_dyn` 原写在循环体内 ⇒ 每轮被**覆盖**，⑦末行实际检查的是
#   「DLC_FILES 里最后一个文件」而非全 DLC。批 1 新增 `nohu_ch00-01.rpy`（无动态派发）
#   排到末位后，该断言当场由 n=2 变 n=0 报红 ⇒ 暴露了这个**循环变量泄漏**。
#   正解＝累积（`_dyn_total`），语义与注释一致＝「全 DLC 共登记了几处动态派发」。
_dyn_total = 0
for _rel in DLC_FILES:
    _cd = code_only(SRC[_rel])
    # ⚠️ `call expression <变量>`／`call expression "前缀" + 变量` 是**动态派发**
    #    （本 DLC 用它做「事件表 → label」的间接跳转）⇒ 静态查不到目标，
    #    ⛔ 不可当断链判红（判据：静态可达性检查只能判**静态目标**）。
    _dyn_total += len(re.findall(r"call\s+expression\s+", _cd))
    # ⚠️ 2026-10-14 补（施工图 §4.2 实装时暴露）：`jump expression <变量>` 同为
    #   **动态派发**（章段分派用）⇒ 朴素的 `jump\s+(\w+)` 会把关键字 `expression`
    #   抓成一个不存在的裸 label 而误报断链。正解＝负前瞻排除，并计入动态派发数。
    _dyn_total += len(re.findall(r"^\s*jump\s+expression\s+", _cd, re.M))
    _static = re.findall(r"^\s*jump\s+(?!expression\s)(\w+)", _cd, re.M) \
        + re.findall(r"^\s*call\s+(?!expression\s|screen\s)(\w+)", _cd, re.M)
    for _j in _static:
        if _j not in _all_labs:
            _dangling.append((_rel, _j))
ck("⑦DLC 内零断链（静态 jump/call 目标全库存在）", not _dangling, str(_dangling[:3]))
# ⭐ 动态派发必须**自证目标可枚举**：事件 label 前缀 + 事件 id 表 ⇒ 逐个核在场
_ev_ids = re.findall(r'"id":\s*"(\w+)",\s*"act"', _events)
_miss_ev = [e for e in _ev_ids if ("label nohu_ev_%s:" % e) not in _script]
ck("⑦事件表 %d 条的 label 全部在场（动态派发可枚举）" % len(_ev_ids),
   bool(_ev_ids) and not _miss_ev, "缺=%s" % str(_miss_ev[:4]))
# 同上：热点 act 类 label 也走动态派发（`call expression _alab`）
_act_labs = re.findall(r'"label":\s*"(nohu_\w+)"', _sites)
_miss_act = [x for x in _act_labs if ("label %s:" % x) not in _script]
ck("⑦热点 act 类 %d 个 label 全部在场" % len(_act_labs),
   bool(_act_labs) and not _miss_act, "缺=%s" % str(_miss_act[:4]))
ck("⑦动态派发处数已登记（call expression）", _dyn_total >= 2, "n=%d" % _dyn_total)


# ── ⑧ 引号配对（判据 35dd · ⛔ 排除 Python docstring）──
_bad_q = []
for _rel in DLC_FILES + [ENTRY_REL]:
    _s = SRC.get(_rel, ENTRY)
    for _i, _l in enumerate(_s.split("\n"), 1):
        _st = _l.strip()
        if not _st or _st.startswith("#"):
            continue
        if _st.startswith('"""') or _st.endswith('"""'):
            continue
        if not _st.startswith('"'):
            continue
        if _st.count('"') % 2 != 0:
            _bad_q.append((_rel, _i, _st[:60]))
ck("⑧引号成对（判据 35dd）", not _bad_q, str(_bad_q[:2]))


# ── ⑨ 村民遭遇（设计文档 §3.0.3 第 4 件；数据 data/nohu_cast.rpy）──
# ⛔ 走过去才知道：地图屏 ⛔ 不读日程表（无预知提示）。
# ⛔ 零分母：遭遇不显示任何「遇到 x/N」。
_cst_rel = "data/nohu_cast.rpy"
_cst = SRC.get(_cst_rel, "")
_explore = SRC.get("systems/nohu_explore.rpy", "")
_script = SRC.get("script/nohu_ending_main.rpy", "")
ck("⑨data/nohu_cast.rpy 在场且定义 NOHU_CAST", "NOHU_CAST = [" in _cst)
_cast_ids = re.findall(r'"id":\s*"(cast_\w+)"', _cst)
ck("⑨遭遇条目 ≥6 且 id 唯一", len(_cast_ids) >= 6 and len(set(_cast_ids)) == len(_cast_ids),
   str(_cast_ids))
ck("⑨每条必带 who/lines/src（head/tail 可选）",
   _cst.count('"who":') == len(_cast_ids) and _cst.count('"lines":') == len(_cast_ids)
   and _cst.count('"src":') == len(_cast_ids))
_bad_cast_act = [a for a in re.findall(r'"act":\s*(\d+)', _cst) if a not in ("1", "2", "3", "4")]
ck("⑨act 值合法（1–4）", not _bad_cast_act, str(_bad_cast_act))
_nohu_times = re.findall(r'NOHU_TIME_ORDER\s*=\s*\[(.*?)\]', _explore, re.S)
_times_ok = set(re.findall(r'"([^"]+)"', _nohu_times[0])) if _nohu_times else set()
_bad_cast_time = [t for t in re.findall(r'"time":\s*"([^"]+)"', _cst) if t not in _times_ok]
ck("⑨time 值 ∈ NOHU_TIME_ORDER", not _bad_cast_time, str(_bad_cast_time))
_places_keys = set(re.findall(r'^\s{8}"(\w+)":\s*\{', _places, re.M))
_bad_cast_place = [p for p in re.findall(r'"place":\s*"([^"]+)"', _cst) if p not in _places_keys]
ck("⑨place 值 ∈ NOHU_PLACES", not _bad_cast_place, str(_bad_cast_place))
_bad_cast_who = [w for w in re.findall(r'"who":\s*"([^"]+)"', _cst) if w not in ("toi", "villager", "matsumushi")]
ck("⑨who 值合法（toi／villager／matsumushi）", not _bad_cast_who, str(_bad_cast_who))
ck("⑨src 全部带原作出处（L 行号）", all("L" in s for s in re.findall(r'"src":\s*"([^"]+)"', _cst)))
ck("⑨遭遇函数在场（nohu_cast_here／nohu_cast_seen_mark）",
   bool(re.search(r"def nohu_cast_here\(\)", _explore))
   and bool(re.search(r"def nohu_cast_seen_mark\(", _explore)))
ck("⑨分派在场（move 分支判定 ＋ call nohu_encounter）",
   "nohu_cast_here()" in _script and "call nohu_encounter" in _script
   and "label nohu_encounter" in _script)
ck("⑨⛔ 地图屏不读日程表（无预知提示）",
   "NOHU_CAST" not in SRC.get("screens/nohu_map_screen.rpy", "")
   and "nohu_cast" not in SRC.get("screens/nohu_map_screen.rpy", ""))
ck("⑨⛔ 遭遇不计数（剧本与屏无「遇到 x/N」）",
   not re.search(r"遇到\s*\d|遭遇\s*\d", _pl + SRC.get("screens/nohu_map_screen.rpy", "")))
# ⛔ 事件撞点：遭遇的 (act, time, place) 不得与剧本事件重合（同刻双播＝节奏冲突）
_ev_keys = set()
for _ev_blk in re.findall(r'\{"id":\s*"(?:\w+)"[^}]*\}', SRC.get("data/nohu_events.rpy", "")):
    _ea = re.search(r'"act":\s*(\d+)', _ev_blk)
    _et = re.search(r'"time":\s*"([^"]+)"', _ev_blk)
    _ep = re.search(r'"place":\s*"([^"]+)"', _ev_blk)
    if _ea and _et and _ep:
        _ev_keys.add((_ea.group(1), _et.group(1), _ep.group(1)))
_cast_keys = set()
for _cb in re.findall(r'\{"id":\s*"(?:cast_\w+)"[^}]*\}', _cst):
    _ca = re.search(r'"act":\s*(\d+)', _cb)
    _ct = re.search(r'"time":\s*"([^"]+)"', _cb)
    _cp = re.search(r'"place":\s*"([^"]+)"', _cb)
    if _ca and _ct and _cp:
        _cast_keys.add((_ca.group(1), _ct.group(1), _cp.group(1)))
_dup_keys = sorted(_ev_keys & _cast_keys)
ck("⑨⛔ 遭遇与剧本事件不同刻同地（撞点 %s）" % (_dup_keys or "无"),
   not _dup_keys, str(_dup_keys))


# ── ⑩ 章段调度（施工图 §4.2 实装 · 2026-10-14；数据 data/nohu_chapters.rpy）──
#   机制：章段由 `nohu_advance_time()` 里的 `nohu_take_chapter()` 按「日到」触发；
#   章末 `nohu_chapter_close("<key>")` 收束 ⇒ 交回探索循环 ⇒ 玩家走一个时段 ⇒ 下一章。
#   ⛔ 已取消「线性 jump 链」：章段与章段之间必须经过玩家的一个探索时段。
_ch_rel = "data/nohu_chapters.rpy"
_ch = SRC.get(_ch_rel, "")
_all_code = code_only("\n".join(SRC[r] for r in DLC_FILES))
_ch_keys = re.findall(r'"key":\s*"([\w-]+)"', _ch)
_ch_labs = re.findall(r'"label":\s*"(nohu_\w+)"', _ch)
_ch_days = re.findall(r'"day":\s*(None|\d+)', _ch)
_ch_times = re.findall(r'"time":\s*(None|"([^"]*)")', _ch)
ck("⑩章段表在场且 ≥2 条、key 唯一",
   "NOHU_CHAPTERS = [" in _ch and len(_ch_keys) >= 2
   and len(set(_ch_keys)) == len(_ch_keys), "n=%d %s" % (len(_ch_keys), _ch_keys))
ck("⑩每条都带 label／day／time／performed 四字段",
   len(_ch_labs) == len(_ch_keys) and len(_ch_days) == len(_ch_keys)
   and len(_ch_times) == len(_ch_keys)
   and _ch.count('"performed":') == len(_ch_keys),
   "label=%d day=%d time=%d performed=%d" % (len(_ch_labs), len(_ch_days),
                                             len(_ch_times), _ch.count('"performed":')))
ck("⑩day 取值合法（None 或 1–22 的整数）",
   bool(_ch_days) and all(d == "None" or 1 <= int(d) <= 22 for d in _ch_days),
   str(_ch_days))
_bad_t = [t[1] for t in _ch_times if t[0] != "None" and t[1] not in ("早", "昼", "黄昏", "夜")]
ck("⑩time 取值合法（None 或 早／昼／黄昏／夜）", bool(_ch_times) and not _bad_t,
   str(_bad_t))
_miss_ch = [l for l in _ch_labs if l not in _dlc_labs]
ck("⑩章段入口 label 全部在场（动态派发可枚举）",
   bool(_ch_labs) and not _miss_ch, "缺=%s" % str(_miss_ch[:4]))
_close = re.findall(r'nohu_chapter_close\("([\w-]+)"\)', _all_code)
_per_file = {}
for _rel in DLC_FILES:
    _n = len(re.findall(r'nohu_chapter_close\("', code_only(SRC[_rel])))
    if _n:
        _per_file[_rel] = _n
ck("⑩章段 key ↔ 收束调用一一对应（每正文文件恰好 1 次）",
   sorted(_close) == sorted(_ch_keys)
   and sorted(_per_file.values()) == [1] * len(_ch_keys)
   and len(_per_file) == len(_ch_keys),
   "调用=%s 表=%s 每文件=%s" % (sorted(_close), sorted(_ch_keys), _per_file))
_nd = re.search(r"^default nohu_chapter = (\d+)", _explore, re.M)
ck("⑩`default nohu_chapter` == 章段条数（旧存档从此处继续）",
   bool(_nd) and int(_nd.group(1)) == len(_ch_keys),
   "default=%s 表=%d" % (_nd.group(1) if _nd else "缺", len(_ch_keys)))
_m_cc = re.search(r"def nohu_chapter_close\(key\):(.*?)\n    def ", _explore, re.S)
_cc_body = _m_cc.group(1) if _m_cc else ""
ck("⑩分派在场（take_chapter／pending_chapter／jump expression）",
   "nohu_take_chapter()" in _explore and "nohu_pending_chapter" in _script
   and "jump expression" in _script
   and _explore.find("nohu_take_chapter()") < _explore.find("nohu_take_event()"),
   "优先=%s" % (_explore.find("nohu_take_chapter()")
                < _explore.find("nohu_take_event()")))
_after_time = _script.partition("\nlabel nohu_after_time:\n")[2].split("\nlabel ", 1)[0]
_encounter_at = _after_time.find("call nohu_encounter")
_chapter_dispatch_at = _after_time.find("jump expression _nch")
ck("⑩章段分派在村民遭遇之后（⛔ 不吞掉本格遭遇）",
   0 <= _encounter_at < _chapter_dispatch_at,
   "encounter=%d dispatch=%d" % (_encounter_at, _chapter_dispatch_at))
ck("⑩⛔ 章段收束体内不推时段（时钟只由玩家推进）",
   bool(_cc_body)
   and not re.search(r"nohu_advance_time|nohu_move_to|nohu_look\(", _cc_body))
_push = [rel for rel in DLC_FILES if rel.startswith("script/nohu_ch")
         and re.search(r"nohu_advance_time\(|nohu_move_to\(|nohu_look\(",
                       code_only(SRC[rel]))]
ck("⑩⛔ 章段正文零时段开销（不调三个推时段的函数）", not _push, str(_push))


# ── 输出 ──
_ok = sum(1 for _, o, _ in C if o)
print("=" * 96)
print("《鸦》DLC（野户村篇）专属门禁 —— 独立内容·隔离与结构")
print("=" * 96)
if EXEMPTS:
    print("  ⚠️ 显式登记豁免 %d 条（⛔ 非静默）：" % len(EXEMPTS))
    for _e in EXEMPTS:
        print("     · %s" % _e)
    print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
sys.exit(0 if _ok == len(C) else 1)
