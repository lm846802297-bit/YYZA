#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_estate_map.py —— `tools/check_estate_map.py` 的**沙箱式阳性对照**

⭐ 判据 35dh ④／35eh／35ek：新写扫描器**必须**配阳性对照 —— 证明它「不是沉默通过」。
⭐ 判据 35fq①：**新建对照一律沙箱式**（⛔ 不采用「改真文件 ＋ try/finally 复原」——
   那会在中断后把真实工程改脏）。本器经 `tools/ctrl_gate_common.run_control()`
   只改沙箱副本（`<仓库根>/_st_ctrl/check_estate_map/`），真实工程 ⛔ 一个字节不动
   （驱动器收尾有 **md5 快照校验**，不是口头声明）。

⭐ 判据 35on（对照沙箱 FILES 必须含检查器的**定义源**＋被检文件**新增引用目标**）：
   `check_estate_map.py` 的 ⑥ 组 `os.walk(YYZA/game)` 统计引用、⑦/⑨ 组**全库扫 label**
   （核 `jump expression` 的动态派发目标是否在场、WIRED 目标段是否带回汇分流）
   ⇒ **镜像面必须是整个 `YYZA/game`**。若只镜像几个相关文件，基线里
   `search_raven_tower` 等 label 根本不存在 ⇒ ⑦/⑨ 假红。
   ⚠️ 这是本项目对照件最常见的坑（`ctrl_nohu_dlc.py` 首跑实测踩过同款）。

注入见下方 INJ 列表（逐条证明一项断言真能红；**全部同时施加、一次跑器**，各条期望标题互不遮蔽）：
  ① 地点表 `greenhouse` 改名（→`greenhouse_x`）  ⇒ ②「边引用」＋⑨「WIRED 合法地点」
                                                    ＋⑨「OFFCARD 幽灵键」红
  ② 掐断 `hall—rose_pergola` 那条边              ⇒ ②「BFS 可达全部」＋⑨「全图 BFS」
                                                    ＋⑦「hall→rose_pergola 相邻」红
  ③ 边表塞自环 `("hall","hall")`                 ⇒ ②「⛔ 无自环边」红
  ④ `hall` 的 `x` 改成 1.50                      ⇒ ④「合法 x/y」红
  ⑤ 蔷薇园 desc 塞「尸体」                        ⇒ ⑤「无事件定性词」红
  ⑥ `ESTATE_PILOT` 回潮（试点已退役）             ⇒ ⑨「PILOT 已退役」红
  ⑦ 卡片窗 `hisae_room` 改名（2 处）              ⇒ ③「卡片窗地点全部进了地图」红
  ⑧ 入口 `jump estate_map_hub` 改名              ⇒ ⑦「入口接线恰 1 次」红
  ⑨ `search_gate` 的回汇分流改名（恰第 1 处）     ⇒ ⑨「WIRED 目标段都带回汇分流」红
  ⑩ 屏出口 `Return("end")` 改名                  ⇒ ⑦「屏有出口」红
  ⑪ `ESTATE_SCENE_LABELS` 目标改成不存在 label   ⇒ ⑦「目标 label 全库存在」红
  ⑫ 移动核心 `estate_move_to` 改名               ⇒ ⑦「函数在场」＋⑧「走一步消耗时段」红
  ⑬ OFFCARD `corridor` 键改名（→`corridor_x`）   ⇒ ⑨「幽灵键」＋⑨「可见性来源」红
  ⑭ OFFCARD 蔷薇园行改坏 gate＋删 why            ⇒ ⑨「gate 白名单」＋⑨「必须写 why」红
  ⑮ 同源取数口 `_tbl = INVESTIGATION_MAP` 改名   ⇒ ⑨「estate_card_days 取数口」红
  ⑯ `estate_visible_places` 改名                 ⇒ ⑨「可见集函数在场」红
  ⑰ WIRED 塞 `nowhere`                          ⇒ ⑨「WIRED 合法地点」＋⑨「解析目标段」红
  ⑱ SCENE_LABELS 塞 `ito_room`（抄两份）         ⇒ ⑨「⛔ 抄两份」＋⑦「目标全库存在」红
  ⑲ data 塞一行含 earliest_day 的**代码**         ⇒ ⑨「⛔ 不另存 earliest_day」红
  ⑳ 删 `move_to` 里的 `estate_advance_time()`    ⇒ ⑧「走一步消耗时段」红
  ㉑ 屏内塞「（还剩 2 格。）」                     ⇒ ⑧「屏内无时段计数」红（零分母 C3）
  ㉒ portrait_hall 的分流改名（B 类）             ⇒ ⑨「带回汇分流」＋⑨「分流必须前置」红
  ㉓ hisae 的分流改名（C 类）                     ⇒ ⑨「带回汇分流」红
  ㉔ SCENE_LABELS 抄 hisae_room                   ⇒ ⑨「⛔ 抄两份」红
  ㉕ 兜底台词写死「门厅」                          ⇒ ⑩「不写死地名」红
  ㉖ estate_visited 回潮                          ⇒ ⑩「不得回潮」红
  ㉗ 行为史另存 day_window_order                  ⇒ ⑩「并入同一份」红
  ㉘ 通路站塞 H 型热点（可投线索）                ⇒ ⑪「全为 ambient」＋「无 clue_id」红
  ㉙ 通路站 required 非空                         ⇒ ⑪「required 为空」红
  ㉚ 通路点没配站（删 corridor 映射）             ⇒ ⑪「都配了氛围站」红
  ㉛ cast place 幽灵地点（corridor→corridor_x）   ⇒ ⑫「place 合法」红
  ㉜ cast time 非法（黄昏→中午）                  ⇒ ⑫「time 合法」红
  ㉝ cast day 非法（5→0）                          ⇒ ⑫「day 合法」红
  ㉞ cast 组合重复（同刻同地两遇）                ⇒ ⑫「组合唯一」红
  ㉟ estate_cast_here 改名                        ⇒ ⑫「函数在场」红
  ㊱ estate_cast_speaker 改名                     ⇒ ⑫「speaker 在场」红
  ㊲ arrive 删 cast 调用                          ⇒ ⑫「arrive 先判 cast」红
  ㊳ cast_play 塞 add_clue                        ⇒ ⑫「cast_play 不投放线索」红
  ㊴ cast head 塞「尸体」                          ⇒ ⑫「cast 台词无事件定性词」红
  ㊵ enter_map 删 cast_seen 清空                 ⇒ ⑫「进图清空 cast_seen」红
  ㊶ 地图屏加 cast 引用                           ⇒ ⑫「地图屏不读 cast 表」红
  ㊷ estate_cast_seen_mark 改名                  ⇒ ⑫「seen_mark 在场」红
  ㊸ cast_play 删 return                          ⇒ ⑫「cast_play 播完 return」红
  ㊺ cast 时段合法但不可达（昼→早）              ⇒ ⑫「真正可达」红（专验可达性复算）
  ㊻ cast who 不在 speaker 映射里（→ghost_x）     ⇒ ⑫「who 在 speaker 映射里」红
  ㊹ define ESTATE_CAST 改名                      ⇒ ⑫「定义在场且非空」红
    ⚠️ ⛔ ㊹ 独立跑一组（不与条目级注入同批）：define 改名后门禁解析不出任何 cast
       条目 ⇒ place/time/day/组合/台词断言全部空转（注入互相遮蔽，§七百六十五自纠同款）。

阴性对照（第二次跑器，`mut_rc=0`）：把蔷薇园 desc 换成另一句**合法**现象层描述
  ⇒ 全器必须仍 rc=0 且汇总仍 `PASS=54 FAIL=0`——证明 ⑤ 的词表**没有过宽误报**
  （⛔ 只证明「抓得到」，还要证明「不乱抓」，判据 35jg 两侧同证）。

契约：沙箱基线 rc=0 且无 FAIL 行；注入后 rc=1 且 EXPECT 标题**全部出现**；沙箱随后清理。
退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import needle, run_control  # noqa: E402

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GATE = "check_estate_map.py"

PLACES = "YYZA/game/data/estate_map.rpy"
CARDS = "YYZA/game/data/investigation_map.rpy"
SCREEN = "YYZA/game/screens/estate_map_screen.rpy"
SYS = "YYZA/game/systems/estate_explore.rpy"
ENTRY = "YYZA/game/script/d1_arrival.rpy"
CAST = "YYZA/game/data/estate_cast.rpy"
HUB = "YYZA/game/script/estate_map_hub.rpy"
SCREEN2 = "YYZA/game/screens/estate_scene_screen.rpy"
SCENE_DATA = "YYZA/game/data/estate_scene.rpy"


def _mirror():
    """镜像门禁会读的**全部** `.rpy`（⛔ 排除 .bak／_tmp）。

    理由见文件头注「判据 35on」：本门禁 ⑥/⑦/⑨ 组都会 `os.walk(YYZA/game)`
    ⇒ 镜像面必须是整个 game，否则基线假红。
    """
    game = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "YYZA", "game")
    root = os.path.dirname(os.path.dirname(game))
    out = []
    for dp, _dn, fns in os.walk(game):
        for fn in fns:
            if not fn.endswith(".rpy") or ".bak" in fn or fn.startswith("_tmp"):
                continue
            out.append(os.path.relpath(os.path.join(dp, fn), root).replace("\\", "/"))
    ## ⑭ 组会核 images/ui/icon_estate_<pid>.png 在不在 ⇒ 图标素材也必须镜像，
    ## 否则沙箱里没有 images/ui 目录 ⇒ 基线假红（2026-10-23 实测 FileNotFoundError）。
    ui = os.path.join(game, "images", "ui")
    if os.path.isdir(ui):
        for fn in sorted(os.listdir(ui)):
            if fn.startswith("icon_estate_") and fn.endswith(".png"):
                out.append(os.path.relpath(os.path.join(ui, fn), root).replace("\\", "/"))
    ## ⑬ 场景底图/立绘的「已注册 image」核验对本门禁是「声明 ∨ 盘上文件」两态；
    ## `bg_hisae_room` 这类**无 image 声明、靠文件名自动接管**的图只有文件能证它存在
    ## ⇒ 场景表里点到的 bg_/spr_ 图也必须镜像，否则沙箱基线假红（2026-10-23 实测）。
    sdata = os.path.join(game, "data", "estate_scene.rpy")
    if os.path.isfile(sdata):
        _need = set(re.findall(r'"((?:bg|spr)_[a-zA-Z0-9_]+)"',
                               open(sdata, encoding="utf-8").read()))
        for _sub in ("bg", "spr"):
            _d = os.path.join(game, "images", _sub)
            if not os.path.isdir(_d):
                continue
            for _fn in sorted(os.listdir(_d)):
                if os.path.splitext(_fn)[0] in _need:
                    out.append(os.path.relpath(os.path.join(_d, _fn), root)
                               .replace("\\", "/"))
    ## ⑮ 组核剖面底图 PNG 在不在 ＋ 生成器脚本能不能读 ⇒ 两者也要镜像，
    ## 否则沙箱里缺它们 ⇒ 基线自带 2 条 FAIL（2026-10-23 实测「基线不干净」被本器自己抓住）。
    _plan = os.path.join(game, "images", "bg", "bg_estate_plan.png")
    if os.path.isfile(_plan):
        out.append(os.path.relpath(_plan, root).replace("\\", "/"))
    _gen = os.path.join(root, "tools", "gen_estate_plan.py")
    if os.path.isfile(_gen):
        out.append("tools/gen_estate_plan.py")
    return sorted(set(out))


INJ = [
    # ① 地点表改名 ⇒ 边悬空 ＋ WIRED/OFFCARD 里那个键不再是合法地点
    {"rel": PLACES,
     "old": '        "greenhouse":   {"name": "温室",',
     "new": '        "greenhouse_x": {"name": "温室",'},
    # ② 掐断 hall—rose_pergola ⇒ 全图断成两半
    {"rel": PLACES,
     "old": '    ("hall", "rose_pergola"),\n', "new": ""},
    # ③ 自环
    {"rel": PLACES,
     "old": '    ("greenhouse", "lakeboat"),\n]',
     "new": '    ("greenhouse", "lakeboat"),\n    ("hall", "hall"),\n]'},
    # ④ 坐标越界
    {"rel": PLACES,
     "old": '"x": 0.396, "y": 0.612,', "new": '"x": 1.50, "y": 0.612,'},
    # ⑤ desc 塞事件定性词
    {"rel": PLACES,
     "old": '"desc": "铁艺的拱廊。藤已经枯了，喷泉也干了。"',
     "new": '"desc": "尸体旁的拱廊。"'},
    # ⑥ 试点已退役 ⇒ 回潮必须红（防止有人把「绕过 earliest_day」的旧机制加回来）
    {"rel": PLACES,
     "old": 'define ESTATE_WIRED = ["hellgate", "ito_room", "arima_room", "portrait_hall", '
            '"storage_room", "ossuary", "lakeboat", "hisae_room", '
            '"raven_tower", "greenhouse", "rose_pergola"]',
     "new": 'define ESTATE_WIRED = ["hellgate", "ito_room", "arima_room", "portrait_hall", '
            '"storage_room", "ossuary", "lakeboat", "hisae_room", '
            '"raven_tower", "greenhouse", "rose_pergola"]\n'
            'define ESTATE_PILOT = []'},
    # ⑦ 卡片窗 id 改名（hisae_room 在 d6／d7 各一条 ⇒ 2 处）
    {"rel": CARDS,
     "old": '{"id": "hisae_room", "name": "日纱自室",',
     "new": '{"id": "hisae_room_x", "name": "日纱自室",',
     "count": 2},
    # ⑧ 入口跳到一个不存在的 label
    {"rel": ENTRY,
     "old": "            jump estate_map_hub\n", "new": "            jump estate_map_hub_x\n"},
    # ⑨ 恰改 search_gate 的分流（「地狱之门」注释行唯一，⛔ 不数总数——多行锚精确定位）
    {"rel": ENTRY,
     "old": "    # P0-B 离开地狱之门时停止声音错位\n"
            "    $ stop_dissonance(fade=2.0)\n"
            "    # [探索A阶段 2026-10-23] 回汇分流：从地图走进来的回地图，否则照旧回搜查中枢（原路径零变化）\n"
            "    if estate_from_map:",
     "new": "    # P0-B 离开地狱之门时停止声音错位\n"
            "    $ stop_dissonance(fade=2.0)\n"
            "    # [探索A阶段 2026-10-23] 回汇分流：从地图走进来的回地图，否则照旧回搜查中枢（原路径零变化）\n"
            "    if estate_from_map_x:"},
    # ⑩ 屏出口改名
    {"rel": SCREEN,
     "old": 'action Return("end")', "new": 'action Return("done")'},
    # ⑪ 动态派发目标改成不存在的 label（键仍合法 ⇒ 只该命中「目标全库存在」这条）
    {"rel": SYS,
     "old": '"raven_tower": "search_raven_tower",',
     "new": '"raven_tower": "search_raven_tower_x",'},
    # ⑫ 移动核心函数改名
    {"rel": SYS,
     "old": "    def estate_move_to(pid):", "new": "    def estate_move_to_x(pid):"},
    # ⑬ OFFCARD 幽灵键（corridor 失去可见性来源 ⇒ 双红）
    {"rel": PLACES,
     "old": '    "corridor":     {"gate": "always",',
     "new": '    "corridor_x":   {"gate": "always",'},
    # ⑭ OFFCARD 坏 gate ＋ 空 why（fail-closed 断言两侧）
    {"rel": PLACES,
     "old": '    "rose_pergola": {"gate": "week2", "why": "二周目限定场景，一周目进入即出戏（P2-2 异变位）"},',
     "new": '    "rose_pergola": {"gate": "always_x", "why": ""},'},
    # ⑮ 同源取数口改名 ⇒ ⑨「estate_card_days 读卡片窗」红
    {"rel": SYS,
     "old": "            _tbl = INVESTIGATION_MAP",
     "new": "            _tblx = INVESTIGATION_MAP"},
    # ⑯ 可见集函数改名 ⇒ ⑨「estate_visible_places 在场」红
    {"rel": SYS,
     "old": "    def estate_visible_places(day=None):",
     "new": "    def estate_visible_places_x(day=None):"},
    # ⑰ WIRED 塞不存在的点 ⇒ ⑨「WIRED 合法地点」＋⑨「解析目标段」红
    {"rel": PLACES,
     "old": 'define ESTATE_WIRED = ["hellgate", "ito_room", "arima_room", "portrait_hall", '
            '"storage_room", "ossuary", "lakeboat", "hisae_room", '
            '"raven_tower", "greenhouse", "rose_pergola"]',
     "new": 'define ESTATE_WIRED = ["hellgate", "ito_room", "arima_room", "portrait_hall", '
            '"storage_room", "ossuary", "lakeboat", "hisae_room", '
            '"raven_tower", "greenhouse", "rose_pergola", "nowhere"]'},
    # ⑱ SCENE_LABELS 抄一份卡片地点（ito_room 已有卡片 jump_label）⇒ ⑨「⛔ 抄两份」红
    {"rel": SYS,
     "old": '    "rose_pergola": "search_rose_pergola",',
     "new": '    "rose_pergola": "search_rose_pergola",\n'
            '    "ito_room": "search_ito_x",'},
    # ⑲ data 里塞一份 earliest_day 代码（同源 ⛔ 另存事实源；锚用 START 行，避开 ⑰ 共用 WIRED 行）
    {"rel": PLACES,
     "old": 'define ESTATE_START = "hall"',
     "new": 'define estate_probe_earliest_day = 1\n'
            'define ESTATE_START = "hall"'},
    # ⑳ 删掉「走一步推进时段」⇒ ⑧「move_to 消耗时段」必须红
    #   ⚠️ 2026-10-23 锚更新：原锚含 `estate_mark_visited(pid)`，该函数已注销（判据 35lk 死状态清理）
    #      ⇒ 改锚到现行两行（记行为史＋推进时段）。
    #   🔴 2026-11-03 锚更新（并行会话**回退**了「走一步按距离分档耗时」改动）：
    #      `estate_advance_time` 回到 `steps=1` 默认无参调用，`_cost`／`estate_walk_cost`
    #      已从 estate_explore.rpy 消失（grep 0 命中）⇒ 上一版锚（写死 `if _cost > 0:` +
    #      `estate_advance_time(_cost)`）0 命中，本器自己抓住。改回现行三行。
    {"rel": SYS,
     "old": "        store.estate_here = pid\n"
            "        estate_note_visit(pid)\n"
            "        estate_advance_time()\n",
     "new": "        store.estate_here = pid\n"
            "        estate_note_visit(pid)\n"},
    # ㉑ 屏内塞计数 ⇒ ⑧「屏内无时段计数」必须红（零分母 C3）
    #   ⚠️ 2026-10-23 锚更新：原锚 `add Solid("#0f0d0b")` 已随底图上屏被换成 `add "bg_estate_plan"`
    #      ⇒ 旧锚命中 0 次（本器自己报「锚点命中 0 次」抓住）。改锚到底图上那行之后的
    #      压条绘制行（现行且唯一），⛔ 不要再锚回已删除的纯色底。
    {"rel": SCREEN,
     "old": '    add Solid("#00000066") xysize (config.screen_width, 168) ypos 0\n',
     "new": '    add Solid("#00000066") xysize (config.screen_width, 168) ypos 0\n'
            '    text "（还剩 2 格。）"\n'},
    # ㉒ portrait_hall 的分流改名（B 类·锚＝画框台词行）⇒ ⑨「带回汇分流」＋⑨「分流必须前置」红
    {"rel": "YYZA/game/script/d2_encounter.rpy",
     "old": '        "（画框好像又歪了一点。也可能是我上次记错了。）"\n'
            '    # [探索A阶段 2026-10-23] 回汇分流：从地图走进来的回地图，否则照旧（原路径零变化）\n'
            '    if estate_from_map:',
     "new": '        "（画框好像又歪了一点。也可能是我上次记错了。）"\n'
            '    # [探索A阶段 2026-10-23] 回汇分流：从地图走进来的回地图，否则照旧（原路径零变化）\n'
            '    if estate_from_map_x:'},
    # ㉓ 日纱自室的地图分流改名 ⇒ ⑨「带回汇分流」红
    {"rel": "YYZA/game/script/d6_kagamigi.rpy",
     "old": "    if estate_from_map:\n",
     "new": "    if estate_from_map_x:\n"},
    # 复现第六日离开房间时提前退出调查，保留第七日回窗作为对照。
    {"rel": "YYZA/game/script/d6_kagamigi.rpy",
     "old": "    if in_investigation_window():\n        jump search_hub\n",
     "new": "    if in_investigation_window():\n"
            '        if int(ai_config.get("current_day", 1)) == 6:\n'
            "            jump d6_investigation_departure\n"
            "        jump search_hub\n"},
    # ㉔ SCENE_LABELS 抄 hisae_room（C 类也有卡片 ⇒ 抄两份）⇒ ⑨「⛔ 抄两份」红
    {"rel": SYS,
     "old": '    "rose_pergola": "search_rose_pergola",',
     "new": '    "rose_pergola": "search_rose_pergola",\n'
            '    "hisae_room": "search_hisae_x",'},
    # ㉕ 兜底台词写死地名（原 bug 形态）⇒ ⑩「不写死地名」红
    {"rel": "YYZA/game/script/estate_map_hub.rpy",
     "old": '    if _estate_desc:\n        "[_estate_desc]"',
     "new": '    if _estate_desc:\n        "（门厅。楼梯就在那边。）"'},
    # ㉖ 死变量回潮（estate_visited 加回来）⇒ ⑩「不得回潮」红
    #   ⚠️ 锚必须带行尾注释（该 default 行有 `# 「本次是从地图走进来的」…`）——只写代码部分会 0 命中
    {"rel": SYS,
     "old": 'default estate_from_map = False       # 「本次是从地图走进来的」',
     "new": 'default estate_visited = []\n'
            'default estate_from_map = False       # 「本次是从地图走进来的」'},
    # ㉗ 行为史另存第二事实源 ⇒ ⑩「并入 record_window_visit」红
    {"rel": SYS,
     "old": '            record_window_visit(estate_current_day(), pid)',
     "new": '            store.day_window_order.setdefault("x", []).append(pid)'},
    # ㉘ 通路站塞一条 H 型热点（＝能投线索）⇒ ⑪「全为 ambient」＋「无 clue_id」红
    #   ⚠️ 锚点里带**坐标字面量** ⇒ 站点坐标一重标，这里必须同步（2026-10-29 实测踩到：
    #      `amb_cor_door_plates` 由 (0.50,0.34) 重标为 (0.33,0.50) ⇒ 锚点 0 命中 ⇒ 元门禁假红。
    #      判据：改 `investigation_sites.rpy` 的任何 x/y 后，grep 全部 ctrl_* 的坐标锚点。）
    {"rel": "YYZA/game/data/investigation_sites.rpy",
     "old": '            {"id": "amb_cor_door_plates", "x": 0.33, "y": 0.50, "type": "ambient",',
     "new": '            {"id": "hs_leak", "x": 0.50, "y": 0.34, "clue_id": "H01", "type": "H",'
            ' "title": "x", "text": "y"},\n'
            '            {"id": "amb_cor_door_plates", "x": 0.33, "y": 0.50, "type": "ambient",'},
    # ㉙ 让礼拜堂带必查项并退出自由查看模式，覆盖两条站点断言。
    {"rel": "YYZA/game/data/investigation_sites.rpy",
     "old": '"cg": "bg_chapel_day",\n        "free_mode": True,',
     "new": '"cg": "bg_chapel_day",'},
    {"rel": "YYZA/game/data/investigation_sites.rpy",
     "old": '        "required": [],\n    },\n}\n',
     "new": '        "required": ["amb_chap_cross"],\n    },\n}\n'},
    # ㉚ 通路点没配站（删掉 hall 那一行）⇒ ⑪「通路点都配了氛围站」红
    #   ⚠️ 必须删**别站**（⛔ 删 corridor）：⑪ 组按 ESTATE_SITES 遍历，删掉某键
    #      会让那个站点整块不被检查 ⇒ 「全为 ambient／无 clue_id」两条也跟着消失
    #      （本批实测踩过：㉘ 与 ㉚ 都改 corridor ⇒ 两条断言同时蒸发，对照假不成立）。
    {"rel": PLACES,
     "old": '    "hall": "estate_hall",\n', "new": ""},
    # ㉛ cast place 幽灵地点（corridor→corridor_x）
    {"rel": CAST,
     "old": '"id": "cast_hisae_corridor_d1", "day": 1, "time": "昼", "place": "corridor",',
     "new": '"id": "cast_hisae_corridor_d1", "day": 1, "time": "昼", "place": "corridor_x",'},
    # ㉜ cast time 非法（黄昏→中午）
    {"rel": CAST,
     "old": '"id": "cast_yamabe_hall_d4", "day": 4, "time": "黄昏", "place": "hall",',
     "new": '"id": "cast_yamabe_hall_d4", "day": 4, "time": "中午", "place": "hall",'},
    # ㉝ cast day 非法（5→0）
    {"rel": CAST,
     "old": '"id": "cast_miyako_hall_d5", "day": 5, "time": "黄昏", "place": "hall",',
     "new": '"id": "cast_miyako_hall_d5", "day": 0, "time": "黄昏", "place": "hall",'},
    # ㉞ 组合重复（与 cast_hisae_hall_d2 同 day/time/place/who ⇒ 同人同刻同地登两回；
    #   ⚠️ ⛔ 2026-10-24 修锚点：并行会话把 estate_cast.rpy 扩到 32 条、且**删改了**原
    #      dup 锚点 `"src": "日常动线（取食—送食—收空）"}`；门禁「组合唯一」的键已含 who
    #      ⇒ dup 必须与某条**现行**条目四元组全同才算重复。选 cast_hisae_hall_d2（唯一被
    #      ㉛/㊺/㉜/㉝ 都绕开的一条）——用 (2,黄昏,hall,hisae)。）
    {"rel": CAST,
     "old": "define ESTATE_CAST = [\n",
     "new": "define ESTATE_CAST = [\n"
            '    {"id": "cast_dup", "day": 2, "time": "黄昏", "place": "hall", "who": "hisae"},\n'},
    # ㉟ estate_cast_here 改名 ⇒ ⑫「estate_cast_here 在场」红
    {"rel": SYS,
     "old": "    def estate_cast_here(who=None):", "new": "    def estate_cast_here_x(who=None):"},
    # ㊱ estate_cast_speaker 改名 ⇒ ⑫「estate_cast_speaker 在场」红
    {"rel": SYS,
     "old": "    def estate_cast_speaker(who):", "new": "    def estate_cast_speaker_x(who):"},
    # ㊲ 删「到点先开场景屏」⇒ ⑫「到点先进地点场景屏」＋⑬「hub 接线」红
    {"rel": HUB,
     "old": "    call screen estate_scene_screen()\n", "new": ""},
    # ㊳ cast_play 塞 add_clue ⇒ ⑫「cast_play 体内不投放线索」红
    {"rel": HUB,
     "old": "    $ _c = cast\n",
     "new": "    $ _c = cast\n    $ add_clue(\"H01\", title=\"x\", text=\"y\")\n"},
    # ㊴ cast head 塞「尸体」⇒ ⑫「cast 台词无事件定性词」红
    {"rel": CAST,
     "old": '"head": "（日纱从走廊那头走过来，垂着额发。）",',
     "new": '"head": "（尸体旁的托盘。）",'},
    # ㊵ enter_map 删 cast_seen 清空 ⇒ ⑫「进图清空 estate_cast_seen」红
    {"rel": SYS,
     "old": "        store.estate_from_map = False\n"
            "        store.estate_cast_seen = []\n",
     "new": "        store.estate_from_map = False\n"},
    # ㊶ 地图屏加 cast 引用 ⇒ ⑫「地图屏不读 cast 表」红
    {"rel": SCREEN,
     "old": "init python:\n    ## 横坐标夹到安全区",
     "new": "init python:\n    _x = ESTATE_CAST\n    ## 横坐标夹到安全区"},
    # ㊷ estate_cast_seen_mark 改名 ⇒ ⑫「estate_cast_seen_mark 在场」红
    {"rel": SYS,
     "old": "    def estate_cast_seen_mark(eid):", "new": "    def estate_cast_seen_mark_x(eid):"},
    # ㊸ cast_play 删 return ⇒ ⑫「cast_play 播完 return」红
    {"rel": HUB,
     "old": "    $ estate_cast_seen_mark(_c[\"id\"])\n    return\n",
     "new": "    $ estate_cast_seen_mark(_c[\"id\"])\n"},
    # ㊺ cast 时段可行但不可达（昼→早：早是合法时段，但进场重置为早、走一步才推进
    #   ⇒ arrive 时永不为早）⇒ ⑫「真正可达」红（本条专验可达性复算真的在算）
    {"rel": CAST,
     "old": '"id": "cast_hisae_corridor_d3", "day": 3, "time": "昼", "place": "corridor",',
     "new": '"id": "cast_hisae_corridor_d3", "day": 3, "time": "早", "place": "corridor",'},
    # ㊻ cast who 不在 speaker 映射里 ⇒ ⑫「who 在 speaker 映射里」红
    {"rel": CAST,
     "old": '"time": "黄昏", "place": "ito_room",\n     "who": "tsujimura",',
     "new": '"time": "黄昏", "place": "ito_room",\n     "who": "ghost_x",'},
    # ㊼ hub 场景循环的 talk 分支改名 ⇒ ⑬「点立绘→播遭遇」红
    {"rel": HUB,
     "old": '    if _estate_rs.startswith("talk:"):',
     "new": '    if _estate_rs.startswith("huat:"):'},
    # ㊽ 场景屏 talk 出口改名 ⇒ ⑬「场景屏出口 talk:」红
    {"rel": SCREEN2,
     "old": '            action Return("talk:%s" % _who)',
     "new": '            action Return("huat:%s" % _who)'},
    # ㊾ 场景屏立绘不走 spr_fit_alpha ⇒ ⑬「立绘经 spr_fit_alpha」红
    {"rel": SCREEN2,
     "old": "        _t = spr_fit_alpha(name, h)",
     "new": "        _t = _fit_alpha_x(name, h)"},
    # ㊿ 场景屏 init python 里自读 ESTATE_CAST ⇒ ⑬「不自读 cast 表」红
    {"rel": SCREEN2,
     "old": "init python:\n",
     "new": "init python:\n    _x_probe = ESTATE_CAST\n"},
    # ⓵ 场景底图表少一个地点 ⇒ ⑬「覆盖全部地点」红
    {"rel": SCENE_DATA,
     "old": '    "storage_room": "bg_attic_storage",\n', "new": ""},
    # ⓶ 立绘映射值改成不存在的 image ⇒ ⑬「立绘都是已注册 image」红
    {"rel": SCENE_DATA,
     "old": '    "yamabe":    "spr_yamabe_01",',
     "new": '    "yamabe":    "spr_yamabe_99",'},
    # ⓷ 删掉加奈绘的在场闲话 ⇒ ⑬「有立绘的人都有 idle」红
    {"rel": SCENE_DATA,
     "old": '    "kanae": [\n        "（加奈绘把扑克牌收进袖口，歪头看我。）",\n'
            '        "（加奈绘踩着地毯的边线过来，又退回去。）",\n    ],\n',
     "new": ""},
    # ⓸ 地图屏去掉 blend="add" ⇒ ⑭「图标走 blend=add」红
    {"rel": SCREEN,
     "old": '                       xysize=(size, size), blend="add")',
     "new": '                       xysize=(size, size))'},
    # ⓹ 图标路径写死一个 pid ⇒ ⑭「按 pid 派生」红
    {"rel": SCREEN,
     "old": '        _d = Transform("images/ui/icon_estate_%s.png" % pid,',
     "new": '        _d = Transform("images/ui/icon_estate_hall.png",'},
    # ⓺ 屏上不铺剖面底图（退回纯色）⇒ ⑮「地图屏真的铺了这张底图」红
    {"rel": SCREEN,
     "old": '    add "bg_estate_plan"\n',
     "new": '    add Solid("#0f0d0b")\n'},
    # ⓻ 层标签退回写死像素 ⇒ ⑮「层标签 y 由 estate_floor_bands() 算出」红
    #    ⚠️ 锚随实现改过三次（2026-10-23）。现行形态：四层各有一行预算
    #       `$ _lyX = int(_band.get("<层>", …)) - 12`，再在 text 块 `ypos _lyX`。
    #    🔴 判据已加强为「四处 `_band.get(...)` 取数口 ≥4」⇒ 只改一层仍剩 3 处，
    #       **不会红**（2026-10-23 ctrl 实测正是这样漏报的）。
    #       ⇒ 注入必须把**四层全部**改成写死常量，才是真的「y 与楼板线脱钩」。
    {"rel": SCREEN,
     "old": '    $ _ly2 = int(_band.get("2F", 300)) - 12\n',
     "new": '    $ _ly2 = 360\n'},
    {"rel": SCREEN,
     "old": '    $ _ly1 = int(_band.get("1F", 650)) - 12\n',
     "new": '    $ _ly1 = 630\n'},
    {"rel": SCREEN,
     "old": '    $ _lyb = int(_band.get("B1", 850)) - 12\n',
     "new": '    $ _lyb = 840\n'},
    {"rel": SCREEN,
     "old": '    $ _lyo = int(_band.get("室外", 640)) - 12\n',
     "new": '    $ _lyo = 420\n'},
    # ⓼ Composite 退回三元组 ⇒ ⑰「必须扁平交替」红（真机 ValueError，lint 看不见）
    #    ⚠️ 锚随实现改（2026-10-23 门洞腿 L 形改造）：房间框改 `Composite(*_args)`
    #       循环拼参 ⇒ 字面量三元组注入无处可落；改注入「两次 append 合成一次三元组」
    #       ——对数失衡，⑰ 的动态拼参分支判红（同批改，判据 35lu）。
    {"rel": SCREEN,
     "old": '            _args.append((int(_lx), int(_ly)))\n'
            '            _args.append(Solid(_col, xysize=(_lw, _lh)))',
     "new": '            _args.append((int(_lx), int(_ly), Solid(_col, xysize=(_lw, _lh))))'},
    # ⓽ 层标签 ypos 直接喂裸 float ⇒ ⑰「走 int()」红（真机控件飞出画面）
    {"rel": SCREEN,
     "old": '        ypos _ly2\n',
     "new": '        ypos _band.get("2F", 300)\n'},
    # ⓬ 房间框 add 定位裸 float（`xpos _bb[0]`）⇒ ⑰「走 int()」红
    #    （2026-10-23 二次踩坑：L 形改造把定位从 `estate_map_room_box(_pid)[0]` 换成
    #      `_bb[0]` 时漏了 int() ⇒ 框整体飞出画面，真机只剩底噪；lint/门禁全绿）
    {"rel": SCREEN,
     "old": '            xpos int(_bb[0])\n',
     "new": '            xpos _bb[0]\n'},
    # ⓫ 同一人同一(day,时段)落在两个地点 ⇒ ⑫「分身」红（判据 35qi 的核心用例）
    #    ⚠️ 锚取新批里 marie 那条的 time（现为「夜」）；改成「黄昏」后即与
    #       `cast_marie_portrait_d2`（d2·黄昏·肖像廊）同刻同人两个地点。
    {"rel": CAST,
     "old": '{"id": "cast_marie_ito_d2", "day": 2, "time": "夜", "place": "ito_room"',
     "new": '{"id": "cast_marie_ito_d2", "day": 2, "time": "黄昏", "place": "ito_room"'},
    # ⓾ 房间框改遍历全部 ESTATE_PLACES ⇒ ⑯「在 _shown 循环里画」红（C1 提前揭示）
    {"rel": SCREEN,
     "old": '    for _pid in _shown:\n        $ _bx = estate_map_room(_pid, _pid == _here)',
     "new": '    for _pid in ESTATE_PLACES:\n        $ _bx = estate_map_room(_pid, _pid == _here)'},

    # ══════════════════════════════════════════════════════════════════════════
    # 🔴 2026-10-26（判据 29ey）：「定义在场」→「条目内容对不对」的新判据各配一条对照。
    #    这 8 条**专门证明旧判据（`"X = {" in src`）抓不到、新判据抓得到**。
    # ══════════════════════════════════════════════════════════════════════════
    # ⓐ 某地点条目缩进从 8 格搬到 12 格 ⇒ 主解析器（写死 `^\s{8}`）静默丢条
    #    旧判据 `"ESTATE_PLACES = {" in _src` 仍绿；新判据「解析条数 == 表内 name 字段数」红。
    #    ⚠️ 2026-10-26 首版实测**抓不到**：两路取法都用「最小缩进」对齐 ⇒ 一起丢同一条
    #       ⇒ 键集仍相等（本器自纠一次）。⇒ 正解是换成**与缩进无关**的第二路取法
    #       （数表内 `"name":` 字段数），本条注入正是它的招牌用例。
    {"rel": PLACES,
     "old": '        "storage_room": {"name": "储藏室",',
     "new": '            "storage_room": {"name": "储藏室",'},
    # ⓘ 键名带 `-`（主解析器只认 `\w+` ⇒ 整条静默丢；`_def_keys` 认 `[\w-]` ⇒ 键集不等）
    {"rel": PLACES,
     "old": '"hellgate":     {"name": "地狱之门",',
     "new": '"hell-gate":     {"name": "地狱之门",'},
    # ⓑ 边表一条变成 3 元组 ⇒ 主解析器（只认 2 元组）跳过而不报错
    {"rel": PLACES,
     "old": '    ("greenhouse", "lakeboat"),\n',
     "new": '    ("greenhouse", "lakeboat", "hall"),\n'},
    # ⓒ 同一对地点重复登记（旧判据完全看不见；两处改法会不一致）
    {"rel": PLACES,
     "old": '    ("hall", "chapel"),\n',
     "new": '    ("hall", "chapel"),\n    ("hall", "chapel"),\n'},
    # ⓓ zone 清空（字段一直**被解析、却从未被断言**）
    {"rel": PLACES,
     "old": '"hall":         {"name": "门厅",       "zone": "主馆",',
     "new": '"hall":         {"name": "门厅",       "zone": "",'},
    # ⓔ floor 越界（写错层 ⇒ 屏上 `_band.get()` 落默认值 ⇒ 图标画到错误楼层带）
    {"rel": PLACES,
     "old": '"corridor":     {"name": "走廊",       "zone": "主馆", "floor": "2F",',
     "new": '"corridor":     {"name": "走廊",       "zone": "主馆", "floor": "3F",'},
    # ⓕ 两个地点同名（复制粘贴残留，玩家分不清）
    {"rel": PLACES,
     "old": '"chapel":       {"name": "礼拜堂",     "zone": "主馆", "floor": "1F",',
     "new": '"chapel":       {"name": "门厅",       "zone": "主馆", "floor": "1F",'},
    # ⓖ 卡片窗地点再登记进 OFFCARD（两套可见性来源 ⇒ 35lz 双事实源）
    {"rel": PLACES,
     "old": '    "raven_tower":  {"gate": "week2", "why": "同蔷薇园：二周目限定异变场景"},',
     "new": '    "raven_tower":  {"gate": "week2", "why": "同蔷薇园：二周目限定异变场景"},\n'
            '    "lakeboat":     {"gate": "always", "why": "注入：与卡片窗重叠（两套可见性）"},'},
    # ⓗ 保留 def 但删掉唯一调用点 ⇒ 死代码。
    #    ⚠️ 这条是**新判据的招牌用例**：旧判据 `"def estate_move_to(" in src` 依旧绿。
    #    🔴 2026-10-26 追加：同时**在注释里写上函数名** ⇒ 证明新加的「字符串字面量也算引用」
    #       那条支路**没把注释里的名字当调用点**（35ch：判定一律走 code_only）。
    {"rel": HUB,
     "old": "        $ _estate_ok = estate_move_to(_estate_r.split(\":\", 1)[1])",
     "new": "        # estate_move_to 已下线（注释里的名字不该被当成调用点）\n"
            "        $ _estate_ok = estate_move_to_x(_estate_r.split(\":\", 1)[1])"},

    # ══════════════════════════════════════════════════════════════════════════
    # 🔴 2026-10-26 第二批（弱判据瘦身 · 判据 29ey·补）：把「只判非空／只判有无」的
    #    判据换成**值域 / 唯一性**断言，每条各配一条对照。
    # ══════════════════════════════════════════════════════════════════════════
    # ⓙ zone 与 floor 不相容（分区决定楼层：地下只能在 B1）——旧判据只判「非空」仍绿
    {"rel": PLACES,
     "old": '"ossuary":      {"name": "入殓所",     "zone": "地下", "floor": "B1",',
     "new": '"ossuary":      {"name": "入殓所",     "zone": "主馆", "floor": "B1",'},
    # ⓚ OFFCARD `gate=day` 的 day 越界（9 > 本体七天 ⇒ 该地点永不出现且不报错）
    {"rel": PLACES,
     "old": '    "chapel":       {"gate": "day", "day": 7,',
     "new": '    "chapel":       {"gate": "day", "day": 9,'},
    # ⓛ 两条 cast 共用同一个 id（id＝播发幂等键 ⇒ 后一条永远播不出来）
    #    ⚠️ 2026-10-26 首版实测**互相遮蔽**：原做法是「复用某条真实 id」，而 ㊴ 注入的「尸体」
    #       台词在**同一 id 的第二条**里 ⇒ 台词扫描取到的是我插的那条（无 head）⇒
    #       ㊴ 的期望 FAIL 消失（判据 35ek：注入互遮蔽）。⇒ 改用**两条新条目共用同一个新 id**，
    #       ⛔ 不碰任何真实条目的文本块。
    {"rel": CAST,
     "old": "define ESTATE_CAST = [\n",
     "new": 'define ESTATE_CAST = [\n'
            '    {"id": "cast_dupz", "day": 3, "time": "昼", "place": "corridor", "who": "hisae"},\n'
            '    {"id": "cast_dupz", "day": 4, "time": "昼", "place": "corridor", "who": "hisae"},\n'},
    # ⓜ 两个地点共用同一个剧情段 label（走进 B 点会演 A 点的段）
    {"rel": SYS,
     "old": '    "greenhouse": "search_greenhouse",',
     "new": '    "greenhouse": "search_rose_pergola",'},
]

EXPECT = [
    "FAIL ②⛔ 边的引用都能在 ESTATE_PLACES 里找到",
    "FAIL ②ESTATE_START（hall）BFS 可达全部地点",
    "FAIL ②⛔ 无自环边",
    "FAIL ③卡片窗地点全部进了地图",
    "FAIL ④⛔ 每个地点都有合法 x/y",
    "FAIL ⑤⛔ desc 无事件定性词",
    "FAIL ⑦入口接线恰 1 次",
    "FAIL ⑦到点分派的目标 label 全库存在",
    "FAIL ⑦移动核心函数在场：estate_move_to()",
    "FAIL ⑦屏有出口",
    "FAIL ⑦⛔ `hall→rose_pergola` 相邻（须可走）",
    "FAIL ⑧⛔ 走一步消耗时段",
    "FAIL ⑧⛔ 屏内无时段计数",
    "FAIL ⑨⛔ ESTATE_PILOT／estate_pilot 已退役",
    "FAIL ⑨⛔ data/estate_map.rpy 不另存 earliest_day",
    "FAIL ⑨estate_card_days 读卡片窗 INVESTIGATION_MAP",
    "FAIL ⑨estate_visible_places 在场",
    "FAIL ⑨OFFCARD 键都是合法地点",
    "FAIL ⑨OFFCARD gate 只许 always／week2／day",
    "FAIL ⑨OFFCARD 每条必须写 why",
    "FAIL ⑨⛔ 每个地点都有可见性来源",
    "FAIL ⑨全图 BFS 从起点可达全部地点",
    "FAIL ⑨ESTATE_WIRED 非空且都是合法地点",
    "FAIL ⑨WIRED 每个地点都能解析出目标段",
    "FAIL ⑨⛔ WIRED 卡片地点不得同时登记在 ESTATE_SCENE_LABELS",
    "FAIL ⑨⛔ WIRED 目标段都带回汇分流",
    "FAIL ⑨⛔ 分流必须前置",
    "FAIL ⑨日纱自室的场景卡回到当天调查列表",
    "FAIL ⑩⛔ 到点兜底台词不写死地名",
    "FAIL ⑩⛔ estate_visited／estate_mark_visited 不得回潮",
    "FAIL ⑩地图移动并入 record_window_visit 同一份行为史",
    "FAIL ⑪⛔ 站点 estate_corridor 的热点全为 ambient（零线索投放）",
    "FAIL ⑪⛔ 站点 estate_corridor 无 clue_id（通路点 ⛔ 投线索）",
    "FAIL ⑪⛔ 站点 estate_chapel required 为空（无「待完成」压力）",
    "FAIL ⑪通路点（未接线 label 的地点）都配了氛围站（⛔ 点了没反应）",
    "FAIL ⑫⛔ cast 的 place 都是合法地点（∈ ESTATE_PLACES）",
    "FAIL ⑫⛔ cast 的 time 都是合法时段（早/昼/黄昏/夜）",
    "FAIL ⑫⛔ cast 的 day ∈ 1–7",
    "FAIL ⑫⛔ cast 的 (day,time,place,who) 组合唯一（⛔ 同一人同刻同地登两回）",
    "FAIL ⑫⛔ 每条 cast 的 (day,时段,地点) 在当时真正可达（可见性∩拓扑∩时段推进）",
    "FAIL ⑫⛔ cast 的 who 在 speaker 映射里（或空＝旁白）",
    "FAIL ⑫estate_cast_here 在场",
    "FAIL ⑫estate_cast_speaker 在场",
    "FAIL ⑫到点先进地点场景屏、再按点击往里走",
    "FAIL ⑬hub 里 call screen estate_scene_screen()",
    "FAIL ⑬场景屏出口：点立绘",
    "FAIL ⑬hub 场景循环处理 talk:",
    "FAIL ⑬⛔ 场景屏立绘经 spr_fit_alpha",
    "FAIL ⑬⛔ 场景屏不自读 ESTATE_CAST",
    "FAIL ⑬⛔ 场景底图表覆盖全部地点",
    "FAIL ⑬立绘都是已注册 image",
    "FAIL ⑬每个有立绘的角色都有 idle 旁白",
    "FAIL ⑭地图屏图标走 blend",
    "FAIL ⑭地图屏图标路径按 pid 派生",
    "FAIL ⑫⛔ estate_cast_play 体内不投放线索（⛔ add_clue）",
    "FAIL ⑫⛔ cast 台词无事件定性词（玩家面四不）",
    "FAIL ⑫进图清空 estate_cast_seen（幂等重置）",
    "FAIL ⑫⛔ 地图屏不读 cast 表（无预知）",
    "FAIL ⑫estate_cast_seen_mark 在场",
    "FAIL ⑫estate_cast_play 播完 return（⛔ 不 jump 出去丢分派）",
    "FAIL ⑮地图屏真的铺了这张底图",
    "FAIL ⑮层标签 y 由 estate_floor_bands() 算出",
    "FAIL ⑯房间框在 _shown 循环里画",
    "FAIL ⑰⛔ Composite 不用三元组",
    "FAIL ⑰⛔ 层标签/房间框 xpos/ypos 走 int()",
    "FAIL ⑫⛔ 同一人同一(day,时段)不得出现在两个地点（分身）",
    # ── 2026-10-26（判据 29ey）：「定义在场」→「内容对不对」的 9 条新判据 ──
    "FAIL ①ESTATE_PLACES 解析条数 == 表内 name 字段数",
    "FAIL ①ESTATE_PLACES 定义块键集 == 解析键集",
    "FAIL ①ESTATE_EDGES 每条数据行都是 2 元组",
    "FAIL ①ESTATE_EDGES 定义条目 ↔ 解析条数一致",
    "FAIL ①⛔ 边表无重复登记",
    "FAIL ④⛔ 每个地点的 zone 非空且与 floor 相容",
    "FAIL ⑦⛔ ESTATE_SCENE_LABELS 的目标 label 不得两点共用",
    "FAIL ⑫⛔ cast 的 id 唯一且带 cast_ 前缀",
    "FAIL ⑨OFFCARD gate=day 的 day ∈ 1–7",
    "FAIL ④⛔ 每个地点的 floor 都是屏上 estate_floor_bands() 真取用的层键",
    "FAIL ④⛔ 地点显示名不得重复",
    "FAIL ⑨⛔ 卡片窗与 OFFCARD 互斥",
    "FAIL ⑦移动核心函数在场：estate_move_to()",
]

# ── 阴性对照：换一句**合法** desc ⇒ 必须零 FAIL（证明 ⑤ 词表不过宽）──
NEG_INJ = [
    {"rel": PLACES,
     "old": '"desc": "铁艺的拱廊。藤已经枯了，喷泉也干了。"',
     "new": '"desc": "铁艺的拱廊。藤枯了，池底积着一层落叶。"'},
]
NEG_EXPECT = [needle("estate_map.summary")]   # ⚠️ 加断言必须同批改**登记表**（判据 35lu·补2）
# 🔴 2026-10-29（判据 35lu·补2）：读数已移出本文件、登记到 `ctrl_gate_common.NEEDLES`
#    的 `estate_map.summary` —— 主器加一条断言时只改登记表一处（⛔ 别再写回字面量）。
# 🔴 2026-10-29（本会话代改）：150 → 151，因并行会话在 check_estate_map.py 新增
#    ⑧「走一步的耗时须按距离分档」一条断言（同批改了 `estate_move_to` 的分档耗时实现）。
# 🔴 2026-11-03：151 → 150 —— 并行会话**回退**了 ⑧ 分档改动（`estate_advance_time`
#    回到 `steps=1` 无参，`_cost`／`estate_walk_cost` 从 estate_explore.rpy 消失），
#    断言条数退回 150。读数登记在 `ctrl_gate_common.NEEDLES["estate_map.summary"]`。
# 🔴 2026-10-23 加 ⑮ 组时同批改的读数：129 → 140（新增 11 条：素材／注册／铺图／标签同源／生成器）
# 🔴 2026-10-26（判据 29ey）140 → 147（净 +7）
#    ＝ ①「解析条数==name 字段数」「定义块键集==解析键集」「边表每条都是 2 元组」「无重复登记」
#       （原 2 条换 4 条 ＝ +2）＋ ④「zone」「floor 层键」「显示名不重复」(+3)
#       ＋ ⑨「卡片窗∩OFFCARD 互斥」(+1) ＋ ⑧/⑬ 函数判据标题改动不增条数
#   ⛔ 这里写的是**地板＋对照期望**两用：既证「阴性注入后仍零 FAIL」，也锁「断言总数没被悄悄减掉」。

rc_pos = run_control(
    gate=GATE,
    files=_mirror(),
    injections=INJ,
    expect=EXPECT,
    note="46 处注入同时施加；镜像整个 YYZA/game（⑥/⑦/⑨ 组会全库扫）",
)

rc_neg = run_control(
    gate=GATE,
    files=_mirror(),
    injections=NEG_INJ,
    expect=NEG_EXPECT,
    mut_rc=0,
    note="阴性：换一句合法 desc 不得触发任何 FAIL（词表不过宽）",
)

# 🔴 ㊹ 独立对照：define 改名 ⇒ 解析面塌陷。⛔ 不能与条目级注入同批——
#    define 改名后门禁解析不出任何 cast 条目，place/time/day/组合/台词断言全部空转
#    （§七百六十五自纠第 1 条同款「注入互相遮蔽」）⇒ 单独跑一组。
rc_define = run_control(
    gate=GATE,
    files=_mirror(),
    injections=[{"rel": CAST,
                 "old": "define ESTATE_CAST = [", "new": "define ESTATE_CAST_x = ["}],
    expect=["FAIL ⑫ESTATE_CAST 定义在场且非空"],
    note="define 改名：解析面塌陷 ⇒ 定义在场断言红（独立跑，⛔ 不与条目级注入同批）",
)

# 🔴 WIRED 重复项的**独立对照**（2026-10-26）：`ESTATE_WIRED` 是**单行列表**，而 ⑥／⑰ 两条注入
#   都整行替换它 ⇒ 若把本条也塞进同批注入，会与那两条抢同一锚点（判据 35ek：锚点被别的注入改掉
#   ⇒ 本条 0 命中）。⇒ 单独跑一组，只做「名单里塞一个重复项」。
rc_wired_dup = run_control(
    gate=GATE,
    files=_mirror(),
    injections=[
        {"rel": PLACES,
         "old": 'define ESTATE_WIRED = ["hellgate", "ito_room", "arima_room", "portrait_hall", '
                '"storage_room", "ossuary", "lakeboat", "hisae_room", '
                '"raven_tower", "greenhouse", "rose_pergola"]',
         "new": 'define ESTATE_WIRED = ["hellgate", "ito_room", "arima_room", "portrait_hall", '
                '"storage_room", "ossuary", "lakeboat", "hisae_room", '
                '"raven_tower", "greenhouse", "rose_pergola", "hellgate"]'},
    ],
    expect=["FAIL ⑨⛔ ESTATE_WIRED 无重复项"],
    note="WIRED 名单塞重复项 ⇒ 「无重复」判据红（独立跑，⛔ 不与 ⑥/⑰ 抢整行锚点）",
)

# 🔴 动态派发支路对照（2026-10-26 · 判据 29ey·补）：把**唯一静态调用点**改成
#   「字符串字面量 ＋ 变量调用」——这正是 `jump/call expression <变量>` 的真实形态。
#   ⇒ 本器必须**仍然 PASS**（改前会因「零静态调用」判死代码 ⇒ 假红）。
#   ⛔ 这条对照证明的是「**不假红**」，与上面 75/75 的「抓得到」是两侧同证（判据 35jg）。
rc_dyn = run_control(
    gate=GATE,
    files=_mirror(),
    injections=[
        {"rel": HUB,
         "old": "        $ _estate_ok = estate_move_to(_estate_r.split(\":\", 1)[1])",
         "new": "        $ _estate_dynfn = \"estate_move_to\"\n"
                "        $ _estate_ok = _estate_dynfn(_estate_r.split(\":\", 1)[1])"},
    ],
    expect=["PASS ⑦移动核心函数在场：estate_move_to()"],
    mut_rc=0,
    note="动态派发支路：唯一调用点改成「字符串字面量＋变量调用」⇒ ⛔ 不许判成死代码（假红对照）",
)

sys.exit(rc_pos or rc_neg or rc_define or rc_dyn or rc_wired_dup)
