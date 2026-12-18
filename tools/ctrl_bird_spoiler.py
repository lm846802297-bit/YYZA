#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照（沙箱）：tools/check_bird_spoiler.py（15 断言，逐断言注入）。

判据 35ek／35fg①／35mi：沙箱式——把门禁＋其读取的输入镜像到 OS 临时目录，
⛔ 只改沙箱副本，真实工程零触碰。

⚠️ check_bird_spoiler 的 rc 是**二值**（0＝PASS／1＝有失败），而其 13/14/15 等
   断言的通过行**也打印条目名** ⇒ 只验「条目名出现」＝空转。正解（判据 35lx）＝
   `base_rc=None` ＋ `base_expect`（基线该项 [OK ]）＋ `expect`（注入后同一项 [FAIL]）
   ——**状态标记是分水岭**，敏感性与仓库干净度解耦。

17 注入（覆盖 18 断言的代表面，每条各打红一项）：
    1  L3 行号集被改（删 8892:26 那行 ⇒ 断言 1 红）
    2  BIRD_CARD_VISIBLE 缺一张卡（删 C1-A5 ⇒ 断言 2 红）
    3  bird_rebuttals_visible 抓行号失效（改 re.search 目标串 ⇒ 断言 3 红）
    4  bird_card_revealed 不用 BIRD_CARD_VISIBLE（删该行 ⇒ 断言 4 红）
    5  hs_submit_bird 缺分级门控（改函数名 ⇒ 断言 5 红）
    6  鸦手账屏过滤失效（改调用名 ⇒ 断言 7 红）
    7  _bird_chapter 退回下标写法（return int(store.nohu_chapter) ⇒ 断言 14 红·35el 回归形态）
    8  §五 线索门控失效（N04 阈值 8→0 ⇒ 断言 15 红·本轮核心防线）
    9  反馈清洗退回裸赋值（⇒ 断言 16 红·体验微调批）
   10  手账屏 summary 退回裸渲染（⇒ 断言 17 红·体验微调批）
   11  手账屏反证退回裸渲染（⇒ 断言 17 红·实测两调用点，35my）
   12  再提交引导丢状态门（⇒ 断言 18 红）
   13  屏面接线名字错（⇒ 断言 18 红·NameError 形态）
   14  局部变量遮蔽全局函数（⇒ 断言 18 红·TypeError 形态）
   ── 2026-10-26 增补（task-4 · 普查 §四 第 204 行证伪）──────────────
   15  §五 N04 条目**整条删除**（缺键形态 ⇒ 断言 15 红）
   16  §五 N08 阈值 14→0（中键单独变异 ⇒ 断言 15 红）
   17  §五 N10 阈值 9→0（末键单独变异 ⇒ 断言 15 红）
   ⭐ 为什么不重复既有第 8 枪（它已把 N04 8→0）：普查称「N04/N08/N10 三条的值都已被
      字面量等值断言看过」——三条是**同一个 and 表达式**里的三个键，只变异一个键证明不了
      另两个键真被读（若实现退化成只比 N04，旧对照照样全绿）。故 N04 走「缺键」、
      N08/N10 走「值变异」：一枪一键、互不遮蔽（判据 35ek）。

用法：python tools/ctrl_bird_spoiler.py    （退出码 0＝对照成立／1＝有注入打不红／2＝锚点不唯一）
"""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

GATE = "check_bird_spoiler.py"
HS = "YYZA/game/systems/hypothesis_system.rpy"
SCREEN = "YYZA/game/screens/nohu_bird_notebook_screen.rpy"
CARDS = "YYZA/game/data/solution_cards.rpy"
CLUES = "YYZA/game/data/nohu_clues.rpy"

# 断言 9-13 是「内置四章模拟」（读沙箱内的真源算逻辑，非字符串匹配）⇒
# 逻辑模拟类注入若改映射表也能打红，但代表面与 1/2 重叠，本对照不重复注入。
INJECTIONS = [
    # 1  删 L3 行号 8892 映射（断言 1：L3 行号集 != 权威集）
    {"rel": HS, "old": '        8892: 26,  # 远臣宫殿前方被杀',
     "new": '        8893: 26,  # [ctrl 注入] 改掉 8892'},
    # 2  删 C1-A5 可见性（断言 2：8 卡覆盖）
    {"rel": HS, "old": '"C1-A5": 0, ', "new": ''},
    # 3  反证行号正则失效（断言 3：函数体内不再有 re.search）
    {"rel": HS, 'old': '_m = re.search(r"\\*\\*(L\\d+(?:[／/]L\\d+)*)\\*\\*", str(_r))',
     "new": '_m = re.match(r"@NOT@", str(_r))'},
    # 4  卡可见性函数丢映射（断言 4）
    {"rel": HS, "old": 'need = int(BIRD_CARD_VISIBLE.get(sid, 0))',
     "new": 'need = int(_UNRELATED.get(sid, 0))'},
    # 5  提交桥丢分级门控调用（断言 5）
    {"rel": HS, "old": '        _visible = bird_rebuttals_visible(sid)',
     "new": '        _visible = bird_rebuttals_visible_DISABLED(sid)'},
    # 6  手账屏丢过滤（断言 7）
    {"rel": SCREEN, "old": 'bird_rebuttals_visible(_bird_sel)',
     "new": 'bird_rebuttals_visible_DISABLED(_bird_sel)'},
    # 7  _bird_chapter 错把下标当章号（断言 14/19）。
    {"rel": HS, "old": "        import re\n        _i = int(getattr(store, \"nohu_chapter\", 0) or 0)",
     "new": "        return int(store.nohu_chapter or 0)\n        import re\n"
            "        _i = int(getattr(store, \"nohu_chapter\", 0) or 0)"},
    # 8  §五 线索门控阈值失效（断言 15：N04 8→0）
    {"rel": CLUES, "old": '"N04": 8,   #', "new": '"N04": 0,   # [ctrl 注入]'},
    # 9  反馈清洗管线丢失（断言 16：提交桥退回裸文本；2026-12 反馈暂存抽成 helper）
    {"rel": HS,
     "old": '_bird_remember_feedback(sid, _bird_feedback_text(str((_r or {}).get("text", "")), sid),',
     "new": '_bird_remember_feedback(sid, str((_r or {}).get("text", "")),  # [ctrl 注入]'},
    # 10 手账屏 summary 退回裸渲染（断言 17 调用点一）
    {"rel": SCREEN,
     "old": 'text _bird_escape(hs_player_text(_c.get("summary", ""))):',
     "new": 'text _bird_escape(_c.get("summary", "")):  # [ctrl 注入]'},
    # 11 手账屏反证退回裸渲染（断言 17 调用点二——收紧后查两调用点，35my）
    {"rel": SCREEN,
     "old": '$ _rt = _bird_escape(hs_player_text(str(_r)))',
     "new": '$ _rt = _bird_escape(str(_r))  # [ctrl 注入]'},
    # 12 再提交引导丢状态门（断言 18：删「未提交不许 True」的 rejected 前置——
    #    真机实证的回归形态：探针残留 reveal 计数会让未提交卡误 True）
    {"rel": HS,
     "old": '        if (hs_results or {}).get(sid) != "rejected":\n            return False\n        _vis = bird_rebuttals_visible(sid)',
     "new": '        _vis = bird_rebuttals_visible(sid)  # [ctrl 注入] 状态门已删'},
    # 13 屏面接线名字错（断言 18 真名核对——试玩探针实锤的 NameError 形态）
    {"rel": SCREEN,
     "old": 'and _bird_more_hint(_bird_sel)',
     "new": 'and _bird_more_hint_fn(_bird_sel)  # [ctrl 注入] 名字与系统定义不符'},
    # 14 局部变量遮蔽全局函数（断言 18 遮蔽核对——试玩探针实锤的 TypeError 形态）
    {"rel": SCREEN,
     "old": '$ _bird_show_hint = _bird_state == "rejected" and _bird_more_hint(_bird_sel)',
     "new": '$ _bird_more_hint = _bird_state == "rejected" and _bird_more_hint(_bird_sel)  # [ctrl 注入] 遮蔽'},
    # ── 2026-10-26 增补（普查 §四 第 204 行证伪）：N04/N08/N10 三键各一枪 ──
    #    锚点与注入文本在 __main__ 里按真源现填（判据 35kq：⛔ 不手抄数据表行）。
    {"rel": CLUES, "old": "", "new": ""},   # 15 N04 整条删除（占位，__main__ 填）
    {"rel": CLUES, "old": "", "new": ""},   # 16 N08 14→0（占位，__main__ 填）
    {"rel": CLUES, "old": "", "new": ""},   # 17 N10 9→0（占位，__main__ 填）
]

# 每条注入期望的 [FAIL] 断言标题（按注入序对应）
EXPECTS = [
    ["[FAIL] 1"],
    ["[FAIL] 2"],
    ["[FAIL] 3"],
    ["[FAIL] 4"],
    ["[FAIL] 5"],
    ["[FAIL] 7"],
    ["[FAIL] 14"],
    ["[FAIL] 15"],
    ["[FAIL] 16"],
    ["[FAIL] 17"],
    ["[FAIL] 17"],
    ["[FAIL] 18"],
    ["[FAIL] 18"],
    ["[FAIL] 18"],
    ["[FAIL] 15"],   # 15 N04 整条删除
    ["[FAIL] 15"],   # 16 N08 值变异
    ["[FAIL] 15"],   # 17 N10 值变异
]
# 基线侧对应项必须通过（状态标记分水岭，防空转）
BASE_EXPECTS = [
    ["[OK ] 1"],
    ["[OK ] 2"],
    ["[OK ] 3"],
    ["[OK ] 4"],
    ["[OK ] 5"],
    ["[OK ] 7"],
    ["[OK ] 14"],
    ["[OK ] 15"],
    ["[OK ] 16"],
    ["[OK ] 17"],
    ["[OK ] 17"],
    ["[OK ] 18"],
    ["[OK ] 18"],
    ["[OK ] 18"],
    ["[OK ] 15"],    # 15 N04 整条删除
    ["[OK ] 15"],    # 16 N08 值变异
    ["[OK ] 15"],    # 17 N10 值变异
]
NOTES = [
    "L3 行号集（删 8892）", "BIRD_CARD_VISIBLE（删 A5）", "反证正则失效",
    "卡可见性丢映射", "提交桥丢分级门控", "手账屏丢过滤",
    "_bird_chapter 退回下标（35el）", "§五 N04 阈值失效（断言15）",
    "反馈清洗退回裸赋值（断言16）", "手账屏 summary 退回裸渲染（断言17·点一）",
    "手账屏反证退回裸渲染（断言17·点二）", "再提交引导丢状态门（断言18）",
    "再提交引导接线名字错（断言18·真名核对）",
    "再提交引导局部变量遮蔽（断言18·TypeError 形态）",
    "§五 N04 条目整条删除（断言15·缺键形态）",
    "§五 N08 阈值 14→0（断言15·中键）",
    "§五 N10 阈值 9→0（断言15·末键）",
]

if __name__ == "__main__":
    # 注入 7 需要「_bird_chapter 整个函数体」当锚点 ⇒ 从真源现取（⛔ 不手抄，判据 35kq：
    # 锚点从文件复制；且函数体长、手抄必错）。切片＝从 def 行到下一个同缩进 def 行。
    _hs_txt = io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "YYZA", "game", "systems", "hypothesis_system.rpy"),
                      encoding="utf-8", newline="").read()
    _lines = _hs_txt.splitlines(True)
    _start = next(i for i, l in enumerate(_lines) if l.startswith("    def _bird_chapter("))
    _end = next(i for i in range(_start + 1, len(_lines))
                if _lines[i].startswith("    def "))
    _old_fn = "".join(_lines[_start:_end])
    _buggy_fn = (
        "    def _bird_chapter():\n"
        "        # [ctrl 注入] 35el 回归形态：把下标当章号\n"
        "        return int(store.nohu_chapter or 0)\n"
    )
    INJECTIONS[6] = {"rel": HS, "old": _old_fn, "new": _buggy_fn}

    # 注入 15-17：§五 NOHU_CLUE_MIN_CHAPTER 三个键各一枪 —— 锚点按真源现填（判据 35kq），
    # 且**先断言该行在真源里唯一**（⛔ 锚点不唯一＝注入乱改，判据 35fg①）。
    _clues_txt = io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                      "YYZA", "game", "data", "nohu_clues.rpy"),
                         encoding="utf-8", newline="").read()

    def _min_chapter_line(key):
        """取 `NOHU_CLUE_MIN_CHAPTER` **块内**该键的整行（含缩进）；真源须恰好 1 行。

        ⚠️ 必须限定在块内：`NOHU_CLUES` 里也有 `"N04": dict(` 形态的键
        （实测两处同名键）⇒ 全文件搜索会命中 2 行、锚点不唯一。
        """
        _b0 = _clues_txt.find("NOHU_CLUE_MIN_CHAPTER = {")
        _b1 = _clues_txt.find("\n    }", _b0) if _b0 >= 0 else -1
        if _b0 < 0 or _b1 < 0:
            raise SystemExit("[ctrl_bird_spoiler] 找不到 NOHU_CLUE_MIN_CHAPTER 块")
        hit = [l for l in _clues_txt[_b0:_b1].splitlines()
               if l.strip().startswith('"%s":' % key)]
        if len(hit) != 1:
            raise SystemExit("[ctrl_bird_spoiler] NOHU_CLUE_MIN_CHAPTER[%s] 行定位失败：命中 %d 行"
                             % (key, len(hit)))
        return hit[0]

    for _idx, _key, _new_body, _why in (
            (14, "N04", "# [ctrl 注入] N04 条目整条删除（缺键形态）", "N04 整条删除"),
            (15, "N08", '"N08": 0,  # [ctrl 注入] 阈值 14→0', "N08 14→0"),
            (16, "N10", '"N10": 0,  # [ctrl 注入] 阈值 9→0', "N10 9→0")):
        _ln = _min_chapter_line(_key)
        _indent = _ln[:len(_ln) - len(_ln.lstrip())]
        INJECTIONS[_idx] = {"rel": CLUES, "old": _ln, "new": _indent + _new_body}
        if INJECTIONS[_idx]["new"] == INJECTIONS[_idx]["old"]:
            raise SystemExit("[ctrl_bird_spoiler] 注入为空操作：%s" % _why)

    rc_all = 0
    for inj, exp, bexp, note in zip(INJECTIONS, EXPECTS, BASE_EXPECTS, NOTES):
        rc = run_control(gate=GATE,
                         files=[HS, SCREEN, CARDS, CLUES,
                                "YYZA/game/data/nohu_chapters.rpy",
                                "YYZA/game/data/nohu_sites.rpy",
                                "YYZA/game/script/nohu_ending_main.rpy"],
                         injections=[inj],
                         expect=exp,
                         base_rc=None,        # 二值 rc + 基线可能被并行会话弄脏 ⇒ 不假设干净
                         base_expect=bexp,
                         mut_rc=1,
                         note=note)
        if rc != 0:
            rc_all = rc
    if rc_all == 0:
        print("\u2705 对照成立：%d/%d 注入逐一打红对应断言，门禁非常绿摆设" % (len(INJECTIONS), len(INJECTIONS)))
    sys.exit(rc_all)
