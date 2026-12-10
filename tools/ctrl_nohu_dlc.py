#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_nohu_dlc.py —— `tools/check_nohu_dlc.py` 的**沙箱式阳性对照**

⭐ 判据 35dh ④／35eh／35ek：新写扫描器**必须**配阳性对照 —— 证明它「不是沉默通过」。
⭐ 判据 35fq①：**新建对照一律沙箱式**（⛔ 不采用「改真文件 ＋ try/finally 复原」——
   那会在中断后把真实工程改脏）。本器经 `tools/ctrl_gate_common.run_control()`
   只改沙箱副本（`<仓库根>/_st_ctrl/check_nohu_dlc/`），真实工程 ⛔ 一个字节不动。

八注入（每条证明一项断言真能红；**全部同时施加、一次跑器**，各条期望 FAIL 标题互不遮蔽）：
  ① `NOHU_PLACES` 删一个键（`old_well`）        ⇒ ②「边的引用都能在 NOHU_PLACES 里找到」必须红
  ② `NOHU_EDGES` 掐断一条（删 ruin_well 那条）  ⇒ ②「START BFS 可达全部地点」必须红（孤立点）
  ③ N 线索定义删一条（`N14`）                    ⇒ ③「无死线索」必须红
  ④ 剧本里塞一句 `$ record_ending(3)`            ⇒ ④「⛔ 不写 record_ending(」必须红
                                                 （⭐ 关键：证明词边界判据**不误放**主线调用）
  ⑤ 屏内塞一句 `"这是 DLC 扩展内容"`             ⇒ ⑤「⛔ 无 DLC／扩展」必须红
  ⑥ 热点删 `text` 字段（`n_body`）               ⇒ ⑥「N 类热点必带 clue_text」必须红
  ⑦ 入口 `jump nohu_main` 改成 `jump nohu_main_x` ⇒ ⑦「DLC 主 label 全库定义唯一」＋
                                                 「BFS 可达」必须红（两处，至少一处须命中）
  ⑧ 事件表加一条 `{"id": "ghost", …}`            ⇒ ⑦「事件表 label 全部在场」必须红

追加注入（同一次跑器，标题互不遮蔽）：
  ⑨-a 日程表塞非法值 ⇒ ⑨ 值合法性四条必须红
  ⑨-b 删掉遭遇函数 ⇒ ⑨「函数在场」必须红
  ⑨-c 键名数据行的**值**必须被玩家面扫描（35gt② 分支顺序：`"tail":` 行不能被裸引号分支抢先抓成键名）
  ⑩-a/b ⭐ 2026-10-22（35gt 补充例二 · 器侧正解实装）：**menu 选项**与**独立旁白**各含一个
      机制词（`flag`）⇒ ⑤C4「玩家面无 PASSAGE 机制词」必须红——证明 `"键名": 值` 排除式
      （`_KV_ROW_RE`）没把 212 处行尾冒号的 Ren'Py menu 选项一起排除掉（漏报侧对照）

阴性对照（第二次跑器，`mut_rc=0`）：把本轮真红形态 `"lock_flag": "…",` 数据行注入
  `nohu_places.rpy` ⇒ 全器必须仍 rc=0 且汇总仍 82/82——证明排除式只掉「键名」、
  不误伤真玩家面、也没放松任何断言（假红根治 ＋ 零漏报，两侧都有机械证明）。

契约：沙箱基线 rc=0 且无 FAIL 行；注入后 rc=1 且 EXPECT 标题**全部出现**；沙箱随后清理。
退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control, needle  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "check_nohu_dlc.py"

PLACES = "YYZA/game/data/nohu_places.rpy"
CLUES = "YYZA/game/data/nohu_clues.rpy"
SITES = "YYZA/game/data/nohu_sites.rpy"
EVENTS = "YYZA/game/data/nohu_events.rpy"
CAST = "YYZA/game/data/nohu_cast.rpy"
EXPLORE = "YYZA/game/systems/nohu_explore.rpy"
SCRIPT = "YYZA/game/script/nohu_ending_main.rpy"
MAP = "YYZA/game/screens/nohu_map_screen.rpy"
ENTRY = "YYZA/game/script/d4_branch_snow.rpy"


def _mirror():
    """镜像门禁会读的**全部** `.rpy`（⛔ 排除 .bak／_tmp）。

    ⚠️ 2026-10-13 实测（本器首跑踩过）：⛔ 不能只镜像「DLC 的 9 个文件 ＋ 入口」——
    本门禁 ⑦ 有一条**全库 BFS**（`start` → `nohu_main`，判「入口不是死代码」），
    沙箱里若只有 11 个文件，`start` 在图里根本不存在 ⇒ 基线 rc=1（假红）。
    正解＝与 `tools/ctrl_ending_variant_marks.py` 同款：镜像整个 `YYZA/game`。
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
    return sorted(set(out))


INJ = [
    # ① 地点表删一个键 ⇒ 边的引用悬空
    {"rel": PLACES,
     "old": '        "old_well": {\n', "new": '        "old_well_x": {\n'},
    # ② 断掉 ruin_well 那条边 ⇒ 孤岛
    {"rel": PLACES,
     "old": '        ("ruin", "ruin_well"),\n', "new": ""},
    # ③ 塞一条**没人引用**的线索定义 ⇒ 死线索（判定「定义未实装」）
    {"rel": CLUES,
     "old": '        "N14": dict(',
     "new": ('        "N15": dict(\n'
             '            title="对照用",\n'
             '            text="这条谁也没引用。",\n'
             '            src="L0",\n'
             '        ),\n'
             '        "N14": dict(')},
    # ④ 主线记账调用混进 DLC ⇒ 隔离断言必须红
    {"rel": SCRIPT,
     "old": '    $ nohu_record_ending("nohu_above")\n',
     "new": '    $ nohu_record_ending("nohu_above")\n    $ record_ending(3)\n'},
    # ⑤ 出戏词进屏幕 ⇒ 四不必须红
    #    ⚠️ 2026-11-16：地图屏已改时段氛围（`add _map_bg` ＋ 色罩），旧锚点
    #    `add "bg_nohu_village"` 已不存在 ⇒ 改用仍在场的 `add _map_bg`。
    {"rel": MAP,
     "old": '        add _map_bg\n',
     "new": '        add _map_bg\n        text "这是 DLC 扩展内容"\n'},
    # ⑥ N 类热点缺 text 字段 ⇒ 数据契约必须红
    {"rel": SITES,
     "old": '                 "clue_id": "N04", "title": "池畔的人",\n',
     "new": '                 "clue_id": "N04",\n'},
    # ⑦ 入口跳到一个不存在的 label
    {"rel": ENTRY, "old": "            jump nohu_main\n",
     "new": "            jump nohu_main_x\n"},
    # ⑧ 事件表加一条没有 label 的事件
    {"rel": EVENTS,
     "old": '    NOHU_EVENTS = [\n',
     "new": '    NOHU_EVENTS = [\n        {"id": "ghost", "act": 1, "day": 1, "time": "早", "place": "village_in"},\n'},
    # ⑨-a 日程表塞非法值（act/time/place/who 全非法）⇒ 值合法性必须红
    {"rel": CAST,
     "old": '        {"id": "cast_guard", "act": 4, "time": "黄昏", "place": "palace",\n',
     "new": ('        {"id": "cast_bad", "act": 9, "time": "凌晨", "place": "nope", "who": "ghost",\n'
             '         "lines": ["对照用。"], "src": "L0"},\n'
             '        {"id": "cast_guard", "act": 4, "time": "黄昏", "place": "palace",\n')},
    # ⑨-b 删掉遭遇函数 ⇒ 「函数在场」必须红
    {"rel": EXPLORE,
     "old": "    def nohu_cast_here():", "new": "    def nohu_cast_here_x():"},
    # ⑨-c ⭐ 键名数据行的**值**必须被玩家面扫描（35gt②：验证「带键名先判」的分支顺序——
    #     旧序下 `"tail":` 行被裸引号分支抢先抓成键名，值里的计数词漏检）
    {"rel": CAST,
     "old": '         "src": "L243（原说话人＝头仪；此句是村子常识，DLC 匿名化为路过村民）"},\n',
     "new": ('         "tail": "（已探索 3/12。）",\n'
             '         "src": "L243（原说话人＝头仪；此句是村子常识，DLC 匿名化为路过村民）"},\n')},
    # ⑩-a ⭐ 2026-10-22（35gt 补充例二 · 器侧正解实装）：**menu 选项**含机制词 ⇒ ⑤C4
    #     必须红——证明 `_KV_ROW_RE`（`"键名": 值` 排除式）没把行尾冒号的 Ren'Py
    #     menu 选项（212 处真玩家面）一起排除掉（漏报侧对照）
    {"rel": SCRIPT,
     "old": '    menu:\n        "（掀开它。）":\n            pass\n',
     "new": ('    menu:\n        "（掀开它。）":\n            pass\n'
             '        "（把 flag 收起来。）":\n'
             '            pass\n')},
    # ⑩-b 独立旁白串含机制词 ⇒ 同一断言必须红（D 形态零风险也留痕）
    {"rel": SCRIPT,
     "old": '    "（我把地板抬起来。底下有风。）"\n',
     "new": ('    "（我把地板抬起来。底下有风。）"\n'
             '    "（那个 flag 还插在门上。）"\n')},
    # ══════════════════════════════════════════════════════════════════════════
    # 🔴 2026-10-26（判据 29ey）：「定义在场」→「内容对不对」的新判据各配一条对照。
    #    这批**专证旧判据（`"NOHU_X = {" in 文件`）抓不到、新判据抓得到**。
    # ══════════════════════════════════════════════════════════════════════════
    # ⑪ place 条目缩进 8→12 格 ⇒ 主解析器（`_dict_keys` 写死 `^\s{8}`）静默丢条，
    #    旧判据仍绿；新判据「解析条数 == 表内 name 字段数」红。
    {"rel": PLACES,
     "old": '        "ruin_well": {\n', "new": '            "ruin_well": {\n'},
    # ⑫ place 键名带 `-`（主解析器只认 `\w+` ⇒ 整条丢；`_def_keys` 认 `[\w-]` ⇒ 键集不等）
    {"rel": PLACES,
     "old": '        "heron_pond": {\n', "new": '        "heron-pond": {\n'},
    # ⑬ 边表一条变 3 元组 ⇒ 主解析器只认 2 元组、跳过不报错
    {"rel": PLACES,
     "old": '        ("village_in", "senbon"),\n',
     "new": '        ("village_in", "senbon", "river"),\n'},
    # ⑭ 同一对地点重复登记（旧判据完全看不见）
    {"rel": PLACES,
     "old": '        ("backyard", "storehouse"),\n',
     "new": '        ("backyard", "storehouse"),\n        ("backyard", "storehouse"),\n'},
    # ⑮ N 线索条目缩进 8→12 格（严格解析丢一条、缩进无关解析不丢 ⇒ 条数不等）
    {"rel": CLUES,
     "old": '        "N05": dict(\n', "new": '            "N05": dict(\n'},
    # ⑯ 站点表少一个地点（每个地点都必须有勘验站，fail-closed）
    {"rel": SITES,
     "old": '        "senbon": {\n', "new": '        "senbon_x": {\n'},
    # ⑰ 事件表出现重复 id（动态派发会命中两条）
    {"rel": EVENTS,
     "old": '    NOHU_EVENTS = [\n',
     "new": ('    NOHU_EVENTS = [\n'
             '        {"id": "ghost", "act": 1, "day": 1, "time": "早", "place": "village_in"},\n')},
    # ⑱ 事件表出现一个**没有 id** 的 `{}` 块 ⇒ 条目数 ≠ 解析 id 数
    {"rel": EVENTS,
     "old": '    NOHU_EVENTS = [\n',
     "new": ('    NOHU_EVENTS = [\n'
             '        {"ev": "x", "act": 1, "day": 1, "time": "早", "place": "village_in"},\n')},
    # ⑲ 保留 def 但删掉唯一调用点 ⇒ 死代码（旧判据 `"def nohu_move_to(" in src` 依旧绿）
    #    🔴 2026-10-26 追加：同时在**注释**里写上函数名 ⇒ 证明「字符串字面量也算引用」那条支路
    #       没把注释里的名字当调用点（35ch：判定走 code_only）。
    {"rel": SCRIPT,
     "old": "        $ nohu_move_to(str(_nres)[5:])\n",
     "new": "        # nohu_move_to 已下线（注释里的名字不该被当成调用点）\n"
            "        $ nohu_move_to_x(str(_nres)[5:])\n"},
]

# ── 阴性对照（2026-10-22 · 35gt 补充例二 器侧正解）────────────────────────────
# 本轮真红形态：`"lock_flag": "nohu_storehouse_locked",` 数据行。注入后全器必须仍
# rc=0 且汇总仍 82/82 ⇒ 键名排除式只掉「键名」，不误伤真玩家面、不放松任何断言。
NEG_INJ = [
    {"rel": PLACES,
     "old": ('            "lock_key": "nohu_storehouse_locked",\n'
             '            "desc": "土墙上有一道裂缝，从墙根一直裂到屋檐。",\n'),
     "new": ('            "lock_key": "nohu_storehouse_locked",\n'
             '            "lock_flag": "nohu_storehouse_locked",\n'
             '            "desc": "土墙上有一道裂缝，从墙根一直裂到屋檐。",\n')},
]
NEG_EXPECT = [needle("nohu_dlc.summary")]   # 判据 35lu·补3：读数登记在 NEEDLES
# 🔴 2026-10-26（判据 29ey）82 → 86：① 组 5 条「定义在场」文本判据被 9 条内容判据替换（净 +4）。

EXPECT = [
    "FAIL ②⛔ 边的引用都能在 NOHU_PLACES 里找到",
    "FAIL ②NOHU_START",                    # 前缀匹配即可（BFS 可达全部地点）
    "FAIL ③⛔ 无死线索（每条定义都被实装引用）",
    "FAIL ④⛔ 不写 `record_ending(`",
    "FAIL ⑤C4 ⛔ 无「DLC／扩展／额外内容／联动」等出戏词",
    "FAIL ⑤C3 ⛔ 无计数／无缺口表达（零分母）",   # ⑨-c：键名行的值也要被扫
    "FAIL ⑤C4 ⛔ 玩家面无 PASSAGE 机制词",     # ⑩-a/b：menu 选项＋独立旁白仍要被扫
    "FAIL ⑥N 类热点必带 clue_id／title／text（fail-fast 契约）",
    "FAIL ⑦事件表",
    "FAIL ⑨act 值合法（1–4）",
    "FAIL ⑨time 值 ∈ NOHU_TIME_ORDER",
    "FAIL ⑨place 值 ∈ NOHU_PLACES",
    "FAIL ⑨who 值合法（toi／villager／matsumushi）",
    "FAIL ⑨遭遇函数在场（nohu_cast_here／nohu_cast_seen_mark）",
    # ── 2026-10-26（判据 29ey）：「定义在场」→「内容对不对」的 9 条新判据 ──
    "FAIL ①NOHU_PLACES 解析条数 == 表内 name 字段数",
    "FAIL ①NOHU_PLACES 定义块键集 == 解析键集",
    "FAIL ①NOHU_EDGES 每条数据行都是 2 元组",
    "FAIL ①NOHU_EDGES 定义条目 ↔ 解析条数一致且无重复登记",
    "FAIL ①NOHU_CLUES 定义块 ↔ 解析条数一致",
    "FAIL ①NOHU_SITES 键集 == NOHU_PLACES 键集",
    "FAIL ①NOHU_EVENTS 定义条目 ↔ 解析条数一致",
    "FAIL ①⛔ NOHU_EVENTS 每条都带 act／time／place",
    "FAIL ①⛔ NOHU_EVENTS 事件 id 唯一",
    "FAIL ①探索核心函数在场：nohu_move_to()",
]

rc_pos = run_control(
    gate=GATE,
    files=_mirror(),
    injections=INJ,
    expect=EXPECT,
    note="注入同时施加；⛔ 只改沙箱副本（判据 35fq① 沙箱式）",
)

# ── 阴性对照：数据行键名注入后必须零 FAIL（假红根治的机械证明）──
rc_neg = run_control(
    gate=GATE,
    files=_mirror(),
    injections=NEG_INJ,
    expect=NEG_EXPECT,
    mut_rc=0,
    note="阴性：`\"lock_flag\"` 数据行不得触发任何 FAIL（35gt 补充例二）",
)

# 🔴 动态派发支路对照（2026-10-26 · 判据 29ey·补）：本 DLC 真实存在
#   `call expression _alab`（热点 act 派发）与 `jump expression _chap_lab`（章段派发）。
#   ⇒ 把 `nohu_move_to` 的唯一静态调用改成「字符串字面量 ＋ 变量调用」，本器必须**仍 PASS**
#     （改前会因「零静态调用」判死代码 ⇒ 假红）。
rc_dyn = run_control(
    gate=GATE,
    files=_mirror(),
    injections=[
        {"rel": SCRIPT,
         "old": "        $ nohu_move_to(str(_nres)[5:])\n",
         "new": "        $ _nohu_dynfn = \"nohu_move_to\"\n"
                "        $ _nohu_dynfn(str(_nres)[5:])\n"},
    ],
    expect=["PASS ①探索核心函数在场：nohu_move_to()"],
    mut_rc=0,
    note="动态派发支路：唯一调用点改成「字符串字面量＋变量调用」⇒ ⛔ 不许判成死代码（假红对照）",
)

sys.exit(rc_pos or rc_neg or rc_dyn)
