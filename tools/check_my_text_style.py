#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_my_text_style.py —— 🔴 **本会话新增文案 · 文风核对**

⭐ 来历（主人要求）：「把先前加的其他文案（行动系统 131 处、风格差分）也都过一遍文风核对」。

📌 做法：**用 git diff 精确提取**本会话新增的**玩家面文案**（⛔ 不靠注释标记猜）——
   base ＝ `7713d2d`（本会话行动系统起点之前）。
   ⚠️ 我先前试过「按注释标记扫」⇒ **误抓既有原文**（原作台词也落在
       `[行动系统]` 标记后 25 行内）⇒ ✅ 改用 git diff。

核 4 类：
  ① **NPC 台词**：长句（≥15 字）须带语气词（啊/吧/嘛/啰/哪/呢/啦/呀）
     ⭐ 原作风骨：麦卡托（语气词＋挑衅俏皮）／辻村（口语＋牢骚）／
        木更津（语气词＋掉书袋）
  ② **旁白**（香月）：⛔ Q-I 白名单禁词（我想起/我记得/我知道/我发现/我明白…）
  ③ 旁白：⛔ 假线索写法（判据 35dk）／⛔ 出戏词（现代事物）
  ④ 旁白：⛔ 现代/网络口语腔（超级／{巨,超,贼}＋褒贬）
     ⚠️ 2026-10-29 收窄：原表含「挺/特别」并冠以「香月＝书面雅」——**该前提无权威依据**
     （角色设定集:75 实为「中短，自嘲密布／内心吐槽、自贬比喻、说书人插话」），
     且原作旁白实测 `特别` 5 处、`挺` 2 处 ⇒ 已撤这两个词，详见 COLLOQ 定义处注释。

   ⭐ 2026-10-12 **m03979 补**：**原作逐字引文 ⇒ 四类全部豁免**（去标点归一化 ＋ 12 字滑动窗
      比对原作；先例＝`check_ai_slop_style.py:19`／`:139-154`）。⚠️ 来历：归属订正把
      原作 L545 的辻村自我介绍挂回 `tsujimura`（原误挂 `kisarazu`）⇒ 该行成了「本会话
      新增行」而被 ① 判红；但本器核的是**我写的文风**，原作引文不是我写的 ⇒ 豁免，
      并把豁免条数打印出来（⛔ 不静默）＋对判据本身做自试（真引文 True／自造句 False）。

    ⭐ 2026-10-12 **m01331 补（主人授权「逐项处理上面 2/4/5/7」之 ②）**：
       **属性/样式语句剥离**。Ren'Py 的「标识符 + 字符串」属性族
       （`text_font "…"`/`text_color "#fff"`/`text_size 20`/`size 12`/`font "…"`/
       `background "…"`/`hover_background "…"`）与台词**同形**，`NPC_RE` 单靠
       正则区分不了 ⇒ 假红。实测误报：`notebook_3d.rpy` 的
       `text_font "fonts/SourceHanSerifSC-Regular.otf"`（35 字符、无语气词）
       被 ① 判红（我先前只改那行代码绕开，**检查器本身的病没治**）。
       ✅ 修法＝在进 NPC_RE 匹配前先剥掉这一类语句（`_is_attr_statement()`），
       判据＝首标识符 ∈ `ATTR_NAMES`／带 `_font`/`_color`/`_size`/`_background`
       等后缀／带 `hover_`/`selected_`/`insensitive_`/`idle_` 前缀。
       ⛔ **不**把这些标识符加进 `SKIP_SPEAKERS`——那是把「属性的」误当「NPC 的」，
       会重蹈 `check_ai_slop_style.py:207-210` 记录的漏检坑（`text "…"`/
       `textbutton "…"` 被宽形态漏掉）。同时按判据 35fu **自带阳性/阴性对照**
       （10 阳 / 5 阴）写进器内，防「恒绿」。

退出码：0=通过 / 1=有 FAIL
"""
import io
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_inflight as _gi                       # noqa: E402  （在途窗口通用件·判据 35wl·补3）
BASE = "7713d2d"          # ⭐ 本会话起点（行动系统之前）
MOOD = "啊吧嘛啰哪呢啦呀哦嗯哟"
NPC_RE = re.compile(r'^(\w+)\s+"([^"]+)"$')
NAR_RE = re.compile(r'^"([^"]+)"$')

# 🔴 2026-10-29 新增：**段级边界**（`# [XXX_BEG]` … `# [XXX_END]`）
#   用途：Q-I 这类「按语境可合法例外」的判据需要能显式声明一个区间。
#   ⚠️ 只有**显式声明**的才跳过；⛔ 不靠缩进/label/函数名猜。边界须成对。
BEG_RE = re.compile(r'^#\s*\[([A-Z0-9_]+)_BEG\]')
END_RE = re.compile(r'^#\s*\[([A-Z0-9_]+)_END\]')

# 哪些 tag 的区间只跳过 Q-I（将来别的判据要区间豁免，加在这里）
EXEMPT_QITAGS = ("META_DBL",)


def scan_exempt_ranges(path):
    """返回 (ranges, unpaired)。ranges=[(tag,start,end)]（1-based 含两端）。"""
    try:
        txt = io.open(path, encoding="utf-8", errors="replace").read().split("\n")
    except Exception:
        return [], []
    opens, ranges, unpaired = {}, [], []
    for i, rawl in enumerate(txt, 1):
        s = rawl.strip()
        m = BEG_RE.match(s)
        if m:
            opens.setdefault(m.group(1), []).append(i)
            continue
        m = END_RE.match(s)
        if m:
            tag = m.group(1)
            if opens.get(tag):
                ranges.append((tag, opens[tag].pop(), i))
            else:
                unpaired.append((tag, i))
    for tag, ls in opens.items():
        for b in ls:
            unpaired.append((tag, b))
    return ranges, unpaired

QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
FAKE = re.compile(r"(只有一扇|我没有数|过吗？|移到别处)")
# 🔴 2026-10-25 补（判据 35jg 收窄/扩面）：`MODERN` 原只覆盖「现代器物」，漏了**游戏自身
#   的进度/存档语汇** —— 实测 `systems/retro_rebuild.rpy:691` 旁白「你**一周目**信的那个圆满
#   **结局**」，「结局」已在表内被抓到，但「一周目」本身逃过（同句只因「结局」才判红）。
#   ⇒ 补 `周目` 家族与存档类：它们是**开发者/机制层**词，⛔ 玩家旁白里不该出现
#   （玩家面四不：无开发者术语）。⚠️ 只补这一类，⛔ 不把「立绘/CG/台词」等**创作侧**词并进来
#   （那些在美术/文档语汇里有正当用法，一并收会把真旁白判红 ⇒ 违反 35jg）。
MODERN = re.compile(r"(手机|电脑|网络|视频|监控|打卡|路线|选项|结局"
                    r"|周目|通关|存档|读档)")

# 🔴 2026-10-13 **35gv 收窄**：`超/巨/贼` 原为**单字**禁词 ⇒ 过宽。
#   来历（《鸦》DLC 落盘后跑红）：`（门上刻着巨大的四格菱纹。）` 被 ④ 判红，而该句是
#   **《鸦》原作 L8571 逐字**；实测全库 `巨/超/贼` 用例 **40+ 处**全是书面复合词——
#     `巨大`(巨大效应/巨大的谜团/巨大痛苦/巨大的鸟笼/巨大声响)／`巨型`(巨型井底/巨型老汉/
#     巨型图案)／`巨额`(巨额遗产)／`巨人`／`巨猾`(老奸巨猾)／`艰巨的`／
#     `超越`(超越时空/超越人类智慧/超越常识/超越东南亚王宫/超越常轨)／`超自然`／`超时`／
#     `超乎`／`超科学`／`超脱`／`超然于`／`超大型`／`超人`／`马贼`(马贼的女首领)…
#   ⇒ **单字命中＝假阳性**。真口语化用法＝「{巨,超,贼}＋褒贬形容词」（超好看/巨贵/贼快）。
#   ✅ 修法＝只在**该组合**下判禁词，⛔ 不整体删除（删了会把真口语腔一起放行）。
#   ⭐ 必加**阳性+阴性双向自试**（判据 35ek／35fz③：收窄类改动最容易把判据改死）。
# 🔴 2026-10-23 **主人裁定「就是/真的 保留口语词、不动文案」**：
#   「就是」（断定/强调）与「真的」（确认/疑问）在**香月第一人称旁白**里本是正常书面雅
#   口吻（如「她就是玫瑰」「它就是这个样子」「真的对得上吗」），⛔ 不属出戏口语词 ⇒
#   从禁词表**移除**（⛔ 不逐条改文案）。⚠️ 收窄类改动易把真出戏词一起放行（判据 35ek／
#   35fz③），故保留「挺/超级/特别」＋{巨,超,贼} 褒贬组，并同步下方 ④ 阴阳自试。
# 🔴 2026-10-29 **收窄**（主人指出「没有书面语设定」⇒ 回原作取证后撤词）：
#   原表 `(挺|超级|特别)` 的前提「香月＝书面雅」只存在于本器 docstring 与 MEMORY_DETAIL
#   （我 2026-10-12 的推论），**不是**角色设定、也不是主人裁定。权威出处
#   `角色设定集:75` 写的是「中短，自嘲密布／内心吐槽、自贬比喻、说书人插话」（偏口语）。
#   回原作实测，`有翼之暗.md` 的**旁白**里：
#     `特别` 5 处（L67 特别便宜／L1113 特别意味深长／L1611 并没有什么特别的发现／
#                    L3617 特别战战兢兢／L5606 特别迟缓）
#     `挺`   2 处（L425 没准儿还挺合适／L6170 挺起胸膛（动词））
#   ⇒ 原作旁白本就用这两个词。判据若禁，等于要求写手比原作者更「书面雅」＝假阳性。
#   ⛔ 只撤 `挺`／`特别`；`超级`（原作旁白 0 处、现代感强）与
#   `{巨,超,贼}＋褒贬`（网络口语腔）**保留判红**。
COLLOQ = re.compile(r"(超级)"
                    r"|(?:巨|超|贼)(?:好|棒|爽|帅|酷|快|美|强|贵|便宜|多|少|累|难|香|甜"
                    r"|好看|不错|厉害|好玩|可怕|有趣|可爱)")
# 🔴 2026-10-13 **35gv 补漏**：`add "…"` 不是台词（同 `show/hide/scene` 一族）——
#   实测 `YYZA/game/screens/nohu_map_screen.rpy:27` 的 `add "bg_nohu_village"` 被
#   `NPC_RE` 当 NPC 台词 ⇒ ① 判红（假阳性）。同形语句另见 `add "#b8924a"`（颜色字面量）
#   与 `fit "contain"`／`id "tb_viewport"`（screen 属性）⇒ 一并归入属性语句剥离，
#   ⛔ 不进 `SKIP_SPEAKERS`（理由同 `_is_attr_statement` 注释：那是把语句类误当人）。
SKIP_SPEAKERS = ("narrate", "color", "return", "background", "scrollbars",
                  "hover_background", "text", "show", "hide", "scene",
                  # ⚠️ 2026-10-12 补：`centered` 是**旁白语句**（非说话人）——
                  #   本器 `NPC_RE` 是「标识符 + 引号」的宽形态，会把 `centered "…"`
                  #   误当 NPC 台词 ⇒ 长句无语气词时**假红**（实测 `layer_visual_trans.rpy:31`）。
                  #   归属先例＝`check_ai_slop_style.py:176` 明写「`centered "…"` ＝ 旁白／内心独白
                  #   ⇒ **受检**」，即本项目一贯口径：`centered` 属旁白、⛔ 不适用「NPC 须带语气词」。
                  "centered")

# 🔴 2026-10-12 m01331 补：**属性/样式语句剥离**（缺它 ⇒ `NPC_RE` 把属性行当 NPC 台词）
#   根因：Ren'Py 的「标识符 + 字符串」语句族（`text_font "…"`/`text_color "#fff"`/
#   `text_size 20`/`size 12`/`font "…"`/`color "#000"`/`background "…"`/
#   `hover_background "…"`）与台词**同形**，`NPC_RE` 无法光靠正则区分 ⇒ 假红。
#   实测误报：`notebook_3d.rpy` 那行 `text_font "fonts/SourceHanSerifSC-Regular.otf"`
#   （35 字符，无语气词）被 ① 判红，假阳性。
#   修法选择：⛔ 不把这些标识符加进 `SKIP_SPEAKERS`——那是把「属性的」误当「NPC 的」，
#      重蹈 `check_ai_slop_style.py:207-210` 记录的漏检坑（`text "…"`/`textbutton "…"`
#      会被宽形态漏掉）；✅ 正确修法＝**进 NPC_RE 匹配前先剥离这一类语句**：
#      判据＝「首标识符 ∈ ATTR_NAMES」或「标识符带 `_font`/`_color`/`_size`/`_background`/
#      `_padding`/`_spacing`/`_align`/`_outline`/`_indent` 后缀」或「带 `hover_`/`selected_`/
#      `insensitive_`/`idle_` 前缀」或「整行带 `=`」⇒ 跳过，不参与 NPC/旁白统计。
#   保护：不去动 `SKIP_SPEAKERS` 原有条目（避免重蹈漏检坑）。
ATTR_NAMES = frozenset((
    "text_font", "text_color", "text_size", "text_align", "text_style",
    "font", "color", "size", "align", "outlines", "outline_scaling",
    "background", "hover_background", "idle_background", "selected_background",
    "selected_hover_background", "insensitive_background",
    "foreground", "hover_foreground", "insensitive_foreground",
    "selected_foreground", "hover_sound", "activate_sound",
    "mousewheel", "draggable", "xysize", "xsize", "ysize", "xpos", "ypos",
    "spacing", "padding", "line_spacing", "first_indent", "rest_indent",
    "text_xfill", "text_yfill", "text_justify", "slow_abortable", "slow_cps",
    "slow_cps_multiplier", "subpixel", "antialias", "link_color",
    "link_hover_color",
    # 🔴 2026-10-23 补：**GUI 资源属性**（`gui.init` 风格块里的素材/样式引用，⛔ 不是说话人）——
    #   实测 `screens.rpy:65/70` 的 `thumb "gui/slider/...thumb.png"`（滑块 thumb 图）与
    #   `coverage_matrix_player.rpy:35`／`epilogue.rpy` 的 `style_prefix "…"`（screen 风格前缀名）
    #   被 `NPC_RE` 当 NPC 台词 ⇒ ① 判红（假阳性）。`thumb`／`style_prefix` 在 Ren'Py 里
    #   是 gui 风格属性，⛔ 不可能同时是说话人 ⇒ 剥离安全（同 `background`/`hover_*` 一族）。
    #   全库实测 `thumb`/`style_prefix` 行首形态仅 `screens.rpy`(4) 与 4 个 screen 文件的
    #   style_prefix 属性行，无人名/说话人撞名 ⇒ 阴阳自试须覆盖。
    "thumb", "style_prefix",
))

_ATTR_SUFFIX = ("_font", "_color", "_size", "_background", "_padding",
                "_spacing", "_align", "_outline", "_indent")
_ATTR_PREFIX = ("hover_", "selected_", "insensitive_", "idle_")

# 🔴 2026-10-13 **35gv**：**语句类**标识符（不是属性、也不是说话人）——与 `NPC_RE` 同形。
#   实测（`git diff 7713d2d` 全量枚举「标识符 + 字符串」行）：
#     `add "bg_nohu_village"`（`screens/nohu_map_screen.rpy:27`）／`add "#b8924a"` 颜色字面量
#     `fit "contain"`（`screens.rpy`）／`id "tb_viewport"（systems/toolbox_menu.rpy）
# ⚠️ `voice "…"` 形态全库实测 0 行（承 35hg，2026-10-13 记）⇒ 本次不列。
# 🔴 2026-10-14 **35hw**：**探针类**语句同形。实证＝`_voice_probe.rpy:208`
#     `_voice_probe_ch "（语音探针：这段台词显示期间应能听到…）"`（并行会话提交
#     `7252395d` 纳入版本库的真机探针）被 `NPC_RE` 当台词 ⇒ 语气词判红。
#   ⇒ 修法＝按**文件名/标识符**剥离，⛔ 不改台词文案（探针必须自我描述清楚）。
# 🔴 2026-10-15 **35jx**：`style "…"` 语句同形（实测 `systems/gallery.rpy:571` 的
#     `style "gallery_thumb_unlocked"` 被 `NPC_RE` 当 NPC 台词 ⇒ 语气词判红）。
#     实证：全库该形态 20+ 处（`game_menu_*`／`gallery_*`／`godel_*` 等全是 **style 名**，
#     ⛔ 不是人名）；Ren'Py 里 `style` 是语句关键字，⛔ 不可能同时是说话人 ⇒ 剥离安全。
#     ⚠️ 与 `SKIP_SPEAKERS` 的分工照旧：这是**语句类**、⛔ 不塞进说话人白名单。
_STMT_NAMES = frozenset(("add", "fit", "id", "style",
                         # 🔴 2026-10-25 补（35jg）：Ren'Py **test DSL** 的语句关键字。
                         #   实证＝`tests_yyza.rpy` 的
                         #     `description "标题画面能起来，且标题按钮都在（不空白/不半死）"`
                         #   被 `NPC_RE` 当 NPC 台词 ⇒ 「长句无语气词」假红（本轮 ① 的两条全是它）。
                         #   依据：`description` 只在 `testcase` 块里作语句头（引擎
                         #   `renpy/test/testparser.py`），⛔ 不可能是说话人姓名。
                         #   ⚠️ 同理预留 test DSL 其余语句头：`assert`/`screenshot`/`until`/
                         #   `advance`/`repeat`/`pause`/`click` 多为无引号形态，命中不了
                         #   `NPC_RE`，故只列真会带字符串的 `description`（⛔ 不预先扩表，
                         #   宁窄勿宽 —— 35jg）。
                         "description"))

_PROBE_ID = re.compile(r"^_[A-Za-z]|_probe$|_probe_")


def _unt_ok(rel):
    """未跟踪文件是否该并入扫描面（2026-10-14 批 1）。

    ⛔ 排除 `_tmp*`（本地临时探针）与含 `.bak` 者（历史备份）——
      它们本就不该受检，且会被 `.gitignore` 挡掉；这里再兜一层，
      防「有人把备份复制成非 ignore 名」⇒ 污染判据。
    """
    b = os.path.basename(rel)
    return (rel.endswith(".rpy") and not b.startswith("_tmp") and ".bak" not in b)


def _is_attr_statement(st):
    """判 Ren'Py 属性/样式语句（与台词同形）⇒ NPC_RE 匹配前先剥掉。

    阳性对照（必须返回 True）：
      text_font "fonts/SourceHanSerifSC-Regular.otf"   ← 本轮误报原型
      text_color "#2a2a2a"
      hover_background "#3a3530"
      size 20
    阴性对照（必须返回 False，⛔ 别把真台词也剥了）：
      tsujimura "初次见面请多多关照。"
      "香月想。"
    """
    st = st.strip()
    m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)(\s|=)", st)
    if not m:
        return False
    n = m.group(1)
    if n in ATTR_NAMES:
        return True
    if n.endswith(_ATTR_SUFFIX):
        return True
    if n.startswith(_ATTR_PREFIX):
        return True
    # 🔴 2026-10-13 35gv：语句类（`add "…"`／`fit "contain"`／`id "…"`）
    if n in _STMT_NAMES:
        return True
    # 🔴 2026-10-14 35hw：探针类标识符（`_voice_probe_ch "（语音探针：…）"`）
    #   ⚠️ ⛔ 不认 `_ "…"`（那是玩家面旁白，见 _STMT_NEG）⇒ 下划线后必须还有字符。
    #   ⚠️ `spr_probe_fit` 属**素材名＋属性**（`probe_fit` 是 attribute），⛔ 靠 _probe 后缀不够通用
    #      ⇒ 只在**标识符段**里出现 `probe` 才算（`spr_probe_fit` 不命中，保持收窄）。
    if n != "_" and ("probe" in n.split("_")[1:-1] or _PROBE_ID.match(n)):
        return True
    return False

# ── 🔴 2026-10-12 m03979：**原作逐字引文 ⇒ 不判**（照抄 check_ai_slop_style.py 的做法）──
# ── 🔴 2026-10-13 35gv：**豁免源从单部扩为多部 + 短引文整串回退** ──
#   来历：《鸦》DLC 落盘后，本器报 `nohu_ending_main.rpy:188/:471/:539` 为①同队违规，
#     但这三句是 **《鸦》原作逐字**（L279「不过，这里以前似乎被称作野户。」／
#     L8751「很遗憾，我并不是大镜，也不想成为那种东西。」／
#     L8507「我在等你。父亲曾说，你一定能够带我出去。」）——而本器原先**只挂
#     《有翼之暗》一部**（`ORIG` 单源）⇒ 把《鸦》引文全判红，属**豁免源缺口**。
#   同理 `:387`「门上刻着巨大的四格菱纹。」（《鸦》L8571 逐字）去标点后**仅 11 字**，
#     旧口径 `len(c) < win` ⇒ 直接 `return False` ⇒ 短引文**永远豁免不了**（静默缺口）。
#   ✅ 修法二件：① 源＝多部（`_SOURCES`，逐部缓存；缺文件不参与，⛔ 不因此判红）
#                ② `len(c) < win` 时回退**整串包含**判定（下限 `_MIN_WHOLE=6` 字，
#                   防 1–5 字短碎片在巨量原作里偶然命中）。
SOURCES = (
    os.path.join(ROOT, "脚本", "原作", "有翼之暗.md"),
    os.path.join(ROOT, "脚本", "原作", "鸦_麻耶雄嵩.md"),
    os.path.join(ROOT, "脚本", "原作", "密室庄.md"),
)
ORIG = SOURCES[0]          # ⚠️ 保留旧名（向后兼容：其余脚本/文档仍引它）
# 🔴 2026-10-29 补 `‘’`（中文单引号）：原作《有翼之暗.md》里 `‘` 出现 **123 处**，
#   本项目台本统一改用 `『』` 表示内层引用。原表只收 `『』`、漏了 `‘’`
#   ⇒ 归一化后**原作侧仍残留 `‘’`**、台本侧已被剥掉 ⇒ 12 字窗永远对不上
#   ⇒ **原作逐字引文被误判为自造句**（实测 3 条：d1_arrival:349／:854、
#   d8_l4_reveal:801）。补上 `‘’` 后三条全部 HIT。`”“` 早已在表内，本条与之同构。
PUNCT = re.compile(r"[\s\u3000「」『』“”‘’\"'—–\-…・、。，！？：；（）()【】\[\]]")
_MIN_WHOLE = 6             # 短引文整串回退的字数下限（<6 字不判引文）

# Ren'Py 文本标签 {fact}/{claim}/{kw}/{contradict} 等 与 [[...]] 变形标记
_MARK_RE = re.compile(r"\[\[.*?\]\]|{[^}]*}")

def _strip_marks(t):
    """剥离 [[...]] 与 {tag} 文本标签，返回玩家可见文案（用于字数/语气词/in_source 判定）。"""
    return _MARK_RE.sub("", t or "")


def _norm(s):
    return PUNCT.sub("", s)


_orig_c = [None]
_winset_cache = None


def _orig_list():
    """多部原作的归一化语料（逐部缓存；缺文件跳过 ⇒ ⛔ 不因缺文件判红）。"""
    if _orig_c[0] is None:
        out = []
        for p in SOURCES:
            if os.path.exists(p):
                out.append((p, _norm(io.open(p, "rb").read().decode("utf-8", "replace"))))
        _orig_c[0] = out
    return _orig_c[0]


def _winsets():
    """各源语料的 12 字窗**集合**（进程内缓存一次）。

    ⚠️ 2026-10-17 性能等价改造（判据 35ln/35mf）：原实现 `in_source_hit` 对每条
    文案×每窗×每源做 `w in o` 线性扫描（cProfile：29738 次调用占 7.09s/7.79s）。
    `w in o` ⇔ `w ∈ {o 的所有 12 字窗}`——纯集合成员判定，逐窗返回序（源序×窗序
    递增）与原实现完全一致。先例＝`check_ai_slop_style.py:274 _winsets()`（35ln
    批，双真实实现 68792 条逐条相等 0 不等）；本器等价性＝双实跑 stdout 逐字节
    diff＋rc 相同（.bak_prefast vs 新版）。
    """
    global _winset_cache
    if _winset_cache is None:
        out = []
        for p, o in _orig_list():
            if o and len(o) >= 12:
                out.append((p, frozenset(o[i:i + 12] for i in range(len(o) - 11))))
            else:
                out.append((p, frozenset()))
        _winset_cache = out
    return _winset_cache


def _orig_norm():
    """向后兼容：返回**合并**语料（旧调用点只看长度）。"""
    return "".join(o for _, o in _orig_list())


def in_source(text, win=12):
    """去标点后任一 12 字窗能在**任一部**原作找到 ⇒ 原作引文（⚠️ step=1 全覆盖）。

    短引文（去标点后 < win 字）回退**整串包含**判定，下限 `_MIN_WHOLE`。
    返回 bool（旧调用点兼容）；`in_source_hit()` 另返回出处，供打印（⛔ 不静默）。
    """
    return in_source_hit(text, win) is not None


def in_source_hit(text, win=12):
    """同 `in_source`，但返回 `(源路径, 命中串)` 或 `None`（用于报出处）。

    ⭐ 2026-10-17（35ln 手法）：12 字窗判定走 `_winsets()` 预建集合（O(1) 成员
    判定），逐窗返回序与旧 `w in o` 完全一致；win≠12 的调用保持旧线性路径。

    ⭐ 2026-11-15（{fact}/{claim} 标签试点接线批）：判定前先剥 `{fact}`／`{claim}` 等
    文本标签与 `[[...]]` 变形标记。根因：标签是渲染层元数据（现象层／归因层着色，
    `screens.rpy:1011-1012`），**不在玩家可见文案里**；但 12 字窗匹配按原始串算，
    标签字符会打断窗口 ⇒ 原作逐字引文一旦被标注就永不豁免（假红）。
    例：`"{claim}凶手就是你{/claim}！"` 剥标签后＝`「凶手就是你！」`，与原作 `:8620` 一致。
    """
    c = _norm(_strip_marks(text))
    srcs = _orig_list()
    if not srcs:
        return None
    if len(c) >= win:
        if win == 12:
            for p, ws in _winsets():
                if not ws:
                    continue
                for i in range(0, len(c) - win + 1):
                    if c[i:i + win] in ws:
                        return (p, c[i:i + win])
        else:
            for p, o in srcs:
                if not o:
                    continue
                for i in range(0, len(c) - win + 1):
                    w = c[i:i + win]
                    if w in o:
                        return (p, w)
        return None
    if len(c) >= _MIN_WHOLE:
        for p, o in srcs:
            if c in o:
                return (p, "整串:" + c)
    return None

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ⭐ 自证 ①：base 必须可解析（否则 diff 范围**静默错误**⇒漏检）
_rb = subprocess.run(["git", "cat-file", "-t", BASE], capture_output=True,
                     text=True, encoding="utf-8", errors="replace")
_base_ok = (("commit" in (_rb.stdout or "")) and _rb.returncode == 0)
ck("⓪base 可解析（%s）" % BASE, _base_ok,
   "type=%s" % ((_rb.stdout or "").strip() or "FAIL"))

# 🔴 2026-10-25（判据 35ss 第三批 · 提速 7.8s → 0.9s）：pathspec **收窄到 `.rpy`**。
#   实测同一 base、同一仓库：`git diff BASE -- YYZA/game` ＝ **7.795s / 8,238,224 B**；
#   `git diff BASE -- ':(glob)YYZA/game/**/*.rpy'` ＝ **891ms / 3,924,179 B**（8.5×）。
#   ⭐ 为什么收窄是**等价**的（⛔ 不是为快而缩小射程）：
#     ① 本器只对 `.rpy` 源行做判定（`NPC_RE`／`_is_attr_statement` 都是 Ren'Py 语句形态）；
#     ② 实测射程内 `+++ b/` 头 215 个，**非 .rpy 仅 2 个**：
#        `YYZA/game/data/cache/shaders.txt`（行是 `renpy.geometry renpy.texture` 之类、无引号）
#        与 `YYZA/game/images/diagrams/nohu_cinnabar_cycle_tri.svg`（行以 `<`/`.` 开头）
#        ⇒ 结构上都**不可能**命中 `^(\w+)\s+"([^"]+)"$`，本就一行也判不出来；
#     ③ `:(glob)` 形态覆盖 213 个头（含 12 个顶层 `YYZA/game/*.rpy`），⛔ 不是只扫子目录。
#   ⚠️ 慢的真因不是输出量：`git diff BASE --name-only` 也要 4.891s（判定「哪些文件变了」
#     占了大头，`--no-renames` 可从 7.8s 降到 2.9s 但会让改名文件整份变成「新增」＝口径变，
#     ⛔ 不采用）；收窄 pathspec 是**唯一既快又不动口径**的修法。
#   ✅ 等价性验收（实跑，2026-10-25）：改前 **6.83s** / 改后 **1.04s**（同机同仓，6.6×）；
#      stdout 逐行 diff **只差 1 处**：`⓪git diff 非空 | n=48922` → **n=48916**（−6 行，
#      正是那 2 个非 .rpy 文件的 added 行）⇒ 全部**判定项与文案计数完全不变**
#      （`⓪提取到文案数 NPC=1959 NAR=5496`、各 ①–⑨ 项 [] 一致、rc 同为 0）。
#      阳性对照 `tools/ctrl_my_text_style.py` 仍「✅ 对照成立」（1.12s）。
r = subprocess.run(["git", "diff", BASE, "--", ":(glob)YYZA/game/**/*.rpy"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
# ⭐ 自证 ②：diff 非空（否则可能是 base 取错 ⇒ 静默漏检）
_n_added = sum(1 for _l in (r.stdout or "").split("\n")
               if _l.startswith("+") and not _l.startswith("+++"))
ck("⓪git diff 非空（新增行 > 0）", _n_added > 0, "n=%d" % _n_added)

# 🔴🔴 2026-10-14 批 1 修（真盲区）：`git diff` **不含未跟踪文件**。
#   ⭐ 为什么危险：新写的章文件在 `git add` 之前**完全不进 diff** ⇒ 本器扫不到它，
#     报表上是「PASS」；等它被提交进库以后，同一批文案**突然全部现身**并可能判红。
#     ⇒ 「绿」在这一段时间里是**假的**（不是没违规，是没看见）。
#   实测（2026-10-14）：`script/nohu_ch00-01.rpy` 全文 161 条旁白**没有一条**在 diff 里。
#   ✅ 修法＝把 `git ls-files --others --exclude-standard`（未跟踪但未被 ignore）
#     的文件**按其全部行**并入扫描面（当作「新增」）。⚠️ 排除 `.bak_*`／`_tmp*`
#     （它们本就不该受检，且会被 ignore 规则挡住 ⇒ 这里再兜一层）。
_untracked = subprocess.run(
    ["git", "ls-files", "--others", "--exclude-standard", "--", "YYZA/game"],
    capture_output=True, text=True, encoding="utf-8", errors="replace")
_n_unt = 0
_n_qual = 0
_unt_lines = []
_unt_lineno = {}
for _f in (_untracked.stdout or "").split("\n"):
    _f = _f.strip()
    if not _f or not _unt_ok(_f):
        continue
    _n_qual += 1
    _p = os.path.join(ROOT, _f.replace("/", os.sep))
    if not os.path.exists(_p):
        continue
    _n_unt += 1
    for _zy, _l in enumerate(
            io.open(_p, encoding="utf-8", errors="replace").read().split("\n"), 1):
        _unt_lines.append((_f, _l))
        _unt_lineno[(_f, _l)] = _zy
# ⭐ 29ex（2026-10-25 · 存在性判据普查）：原来是 `ck(…, True, …)`＝**恒真断言**，
#   号称在验「未跟踪文件已并入扫描面」，其实什么都没验。
#   改成真判据：① git 调用成功；② 命中数 == 真实并入数（任何被静默跳过的路径都会被抓）。
ck("⓪未跟踪 .rpy 已并入扫描面（git 成功 且 并入数＝命中数）",
   _untracked.returncode == 0 and _n_unt == _n_qual,
   "命中 %d ／并入 %d ｜ 行 %d" % (_n_qual, _n_unt, len(_unt_lines)))

cur = None
NPC, NAR = [], []
_ln = None                      # 本行的「新文件行号」
_newln = 0
for l in (r.stdout or "").split("\n"):
    if l.startswith("+++ b/"):
        cur = l[6:].strip()
        continue
    if l.startswith("@@"):
        mh = re.search(r'\+(\d+)(?:,(\d+))?', l)
        _newln = int(mh.group(1)) if mh else 0
        continue
    if l.startswith("+"):
        if l.startswith("+++"):
            continue
        _ln = _newln
        _newln += 1
    elif l.startswith("-"):
        continue
    elif l.startswith(" "):
        _newln += 1
        continue
    else:
        continue
    st = l[1:].strip()
    if not st or st.startswith("#"):
        continue
    # 🔴 2026-10-12 m01331：属性/样式语句先剥（别让 `text_font "…"` 冒充 NPC 台词）
    if _is_attr_statement(st):
        continue
    m = NPC_RE.match(st)
    if m and m.group(1) not in SKIP_SPEAKERS:
        NPC.append((cur, m.group(1), m.group(2)))
        continue
    m2 = NAR_RE.match(st)
    if m2:
        NAR.append((cur, m2.group(1), _ln))

# ---- 未跟踪文件的内容同样进扫描面 ----
for _f, _raw in _unt_lines:
    st = _raw.strip()
    if not st or st.startswith("#"):
        continue
    if _is_attr_statement(st):
        continue
    m = NPC_RE.match(st)
    if m and m.group(1) not in SKIP_SPEAKERS:
        NPC.append((_f, m.group(1), m.group(2)))
        continue
    m2 = NAR_RE.match(st)
    if m2:
        _rl = _unt_lineno.get((_f, _raw))
        NAR.append((_f, m2.group(1), _rl))

print("=" * 88)
print("本会话新增文案 · 文风核对（base=%s）" % BASE)
print("=" * 88)
print("  NPC 台词 %d 条 ｜ 旁白 %d 条" % (len(NPC), len(NAR)))
_sk_npc = [t for _, _, t in NPC if in_source(t)]
_sk_nar = [t for _, t, _l in NAR if in_source(t)]
print("  ⤷ 其中**原作逐字引文**（豁免，⛔ 不判）：NPC %d 条 ｜ 旁白 %d 条"
      % (len(_sk_npc), len(_sk_nar)))
# ⭐ 自证 ③：提取到的文案数 > 0（⛔ 别让「0 条」冒充「全绿」）
ck("⓪提取到文案数 > 0", (len(NPC) + len(NAR)) > 0,
   "NPC=%d NAR=%d" % (len(NPC), len(NAR)))

# 🔴 2026-11-04（判据 38ac）：剥离 [[...]] 内联变形标记后再判字数/语气词。
#   根因：`z_scene_replay_labels.rpy:337` 的 `让你久等了。我是[[pinyin:麦卡托]]鲇。`
#   是合法台词——`[[...]]` 是 text_metamorphosis 的元数据标记（pinyin/kana/kana-k/
#   variant/reverse 五形态，YYZA/game/systems/text_metamorphosis.rpy:165-212），
#   渲染层会替换为实际变形结果、**不在玩家可见文案里**。但判据①拿**原始串 t** 算
#   长度/语气词 ⇒ 标记字符被计入 ⇒ 「我是[[pinyin:麦卡托]]鲇」被误判长句无语气词
#   ⇒ 假红（同款台词 `d5_makkato.rpy:78` 已入库、不在新增行扫描面故未报，假红仅
#   咬在途/新增件）。⇒ 判定前须剥离标记（`[[...]]` 整体消失，长度/语气词按可见文案算）。
#   ⚠️ 只改判据①判定，⛔ 不动 NPC/NAR 提取（标记仍在原文里；②③④⑤ 若也咬标记由
#      各自判据负责，本轮仅 ① 实证假红，不扩大改动面）。
#   形态：`[[pinyin:文本]]` / `[[kana:文本]]` / `[[kana-k:文本]]` / `[[variant:原=变]]`
#         / `[[reverse]]`（无冒号）。统一用 `\[\[.*?\]\]` 非贪婪剥。
_MARK_RE = re.compile(r"\[\[.*?\]\]|{[^}]*}")  # 2026-11-15（修门禁 bug）：补剥 Ren'Py 文本标签 {claim}／{/claim}／{fact} 等


def _strip_marks(t):
    """剥离 [[...]] 内联变形标记，返回玩家可见文案（用于字数/语气词判定）。"""
    return _MARK_RE.sub("", t or "")


# 🔴 2026-10-29（判据 35wl·补3）：**在途窗口**——别的会话正在改的文件不判红、降级 REVIEW。
#   动机：`manor.rpy` 被并行会话写到一半（` M`、mtime 02:37）时，本器会报「③旁白 ⛔ 假线索」，
#   与 35wl·补2 的探针同根；口径一律走 `gate_inflight`，⛔ 别在这里另写一套阈值。
#   ⚠️ 「在途」只是**延迟**，不是豁免：过窗（默认 30 分钟，`YYZA_INFLIGHT_MINUTES` 可调）仍红。
_DIRTY = _gi.git_dirty()
if _DIRTY is None:
    print("⚠️ git status 取不到 ⇒ 在途窗口不可用（⛔ 不把「取不到」当「全干净」，本器照判全部）")
_INFLIGHT = []          # [(file, age_min, kind, text)]


def _hard_only(rows, kind, text_of):
    """把落在**在途文件**上的违规挪进 `_INFLIGHT`（降级 REVIEW），其余原样返回。"""
    _inf, _hard = _gi.partition(rows, lambda r: r[0], dirty=_DIRTY)
    for _row, _age in _inf:
        _INFLIGHT.append((_row[0], _age, kind, text_of(_row)))
    return _hard


_OWNER_FILES = []          # 落在**硬判**上的文件（收尾声明 📌 归属用）


def _keep(rows):
    """把这一批硬判行涉及的文件登记下来（⛔ 去重、保持首次出现顺序）。"""
    for _r in rows or []:
        _f = str((_r[0] if isinstance(_r, tuple) else "") or "")
        if _f and _f not in _OWNER_FILES:
            _OWNER_FILES.append(_f)
    return rows


# 🔴 2026-12-10（本批）：**已配音冻结台词**豁免 ① —— 同一句在多分支复用会被
#   git diff 判成「新增行」，但它的文本早已被 voice_map.rpy 登记并录好音，
#   改字会与音频/字幕脱钩（本轮实证：manor.rpy 的 silent/else 双分支复用
#   makkato_274，句末无语气词 ⇒ ① 假红）。口径＝**voice_map 键的去标点归一化
#   全等**；⛔ 不按说话人/文件放行，未配音的新句照判。
_VOICE_MAP = [None]


def _voice_locked(text):
    if _VOICE_MAP[0] is None:
        _VOICE_MAP[0] = set()
        _vm = os.path.join(ROOT, "YYZA", "game", "data", "voice_map.rpy")
        try:
            _vt = io.open(_vm, encoding="utf-8", errors="replace").read()
            for _k in re.findall(r'^\s*u?"([^"]+)"\s*:\s*u?"audio/voice/', _vt, re.M):
                _VOICE_MAP[0].add(_norm(_k))
        except Exception:
            pass
    return _norm(_strip_marks(text)) in _VOICE_MAP[0]


bad1 = [(f, w, t) for f, w, t in NPC
        if len(_strip_marks(t)) >= 15
        and not any(c in _strip_marks(t) for c in MOOD)
        and not in_source(t)
        and not _voice_locked(t)]
bad1_hard = _keep(_hard_only(bad1, "①NPC", lambda r: r[2]))
ck("①NPC 长句须带语气词（≥15 字）", not bad1_hard, str([x[2][:26] for x in bad1_hard[:3]]))

# 🔴 2026-10-29：Q-I 支持段级边界跳过（只跳 Q-I；③④仍照判）
_EX_RANGE_CACHE = {}


def _exempt_qi(f, ln):
    if ln is None:
        return False
    if f not in _EX_RANGE_CACHE:
        _EX_RANGE_CACHE[f] = scan_exempt_ranges(
            os.path.join(ROOT, str(f).replace("/", os.sep)))[0]
    return any(tg in EXEMPT_QITAGS and a <= ln <= b
               for tg, a, b in _EX_RANGE_CACHE[f])


_h2 = _keep(_hard_only([(f, t) for f, t, _ln2 in NAR
                        if not in_source(t) and QI.search(t) and not _exempt_qi(f, _ln2)],
                        "②Q-I", lambda r: r[1]))
bad2 = [r[1] for r in _h2]
ck("②旁白 ⛔ Q-I 禁词", not bad2, str(bad2[:2]))

_h3 = _keep(_hard_only([(f, t) for f, t, _lx in NAR if not in_source(t) and FAKE.search(t)],
                        "③假线索", lambda r: r[1]))
bad3 = [r[1] for r in _h3]
ck("③旁白 ⛔ 假线索（35dk）", not bad3, str(bad3[:2]))
_h4 = _keep(_hard_only([(f, t) for f, t, _lx in NAR if not in_source(t) and MODERN.search(t)],
                        "③出戏词", lambda r: r[1]))
bad4 = [r[1] for r in _h4]
ck("③旁白 ⛔ 出戏词", not bad4, str(bad4[:2]))

_h5 = _keep(_hard_only([(f, t) for f, t, _lx in NAR if not in_source(t) and COLLOQ.search(t)],
                        "④口语化", lambda r: r[1]))
bad5 = [r[1] for r in _h5]
ck("④旁白 ⛔ 现代口语腔（超级／巨超贼+褒贬；挺/特别已按原作取证撤回）", not bad5, str(bad5[:2]))

# 🔴 2026-10-29（判据 35wl·补3 的阴阳两向自试）：在途窗口**必须双向点灯**——
#   ① 新鲜脏文件 ⇒ 降级（⛔ 不判红）；② **过窗仍硬判**（⛔ 否则等于给「改一半就收工」开永久豁免）。
_WIN_FRESH = _WIN_OLD = None
try:
    import shutil as _sh
    import tempfile as _tf
    import time as _tm
    _sb = _tf.mkdtemp(prefix="mtinwin_")
    os.makedirs(os.path.join(_sb, "game", "script"), exist_ok=True)
    _pf = os.path.join(_sb, "game", "script", "fresh.rpy")
    _po = os.path.join(_sb, "game", "script", "old.rpy")
    for _p in (_pf, _po):
        with io.open(_p, "w", encoding="utf-8", newline="\n") as _fh:
            _fh.write('"甲"\n')
    # 写后自证（判据 35hz·补：写盘特征要自带体积证据——本器因此能过 check_write_guard）
    if any(os.path.getsize(_p) != len('"甲"\n'.encode("utf-8")) for _p in (_pf, _po)):
        raise RuntimeError("自试夹具写盘不符")
    _past = _tm.time() - 45 * 60
    os.utime(_po, (_past, _past))
    _fake = {"game/script/fresh.rpy": " M", "game/script/old.rpy": " M"}
    # 🔴 自试必须**钉死 30 分钟**：它验的是「机制四态」，⛔ 不能被 `YYZA_INFLIGHT_MINUTES`
    #   带歪（本轮实测：外部设 60 时这条自试会自己判红 ⇒ 假红）。
    _WIN_FRESH = _gi.inflight_state("game/script/fresh.rpy", root=_sb, dirty=_fake, minutes=30)[0]
    _WIN_OLD = _gi.inflight_state("game/script/old.rpy", root=_sb, dirty=_fake, minutes=30)[0]
    # 窗口关掉（0）⇒ 连刚写的也硬判（阳性对照沙箱靠这条口径才测得到注入）
    _WIN_OFF = _gi.inflight_state("game/script/fresh.rpy", root=_sb, dirty=_fake, minutes=0)[0]
    # 🔴 2026-10-29 修（真因）：`rmtree(ignore_errors=True)` **挡不住** `sys.audit` 抛的
    #   `CHAT_REFERENCE_PROTECTED` —— ignore_errors 只忽略 os 层错误，audit 钩子在
    #   rmtree 内部抛 PermissionError，会直接冒出 try 块 ⇒ 把**已经算好的三个状态一起作废**
    #   ⇒ 自试恒报「构造失败」⇒ 这条断言长期假红。
    #   ⇒ 清理是**收尾动作**，⛔ 不该决定断言成败：单独 try 掉，并显式记录残留。
    try:
        _sh.rmtree(_sb, ignore_errors=True)
    except Exception as _ce:
        print("ℹ️ 夹具清理未完成（⛔ 不影响判定，残留 %s）：%s"
              % (_sb, str(_ce).split(":")[0]))
except Exception as _e:      # 构造失败 ⛔ 不能当「通过」
    print("⚠️ 在途窗口自试构造失败：%s" % _e)
    _WIN_FRESH = _WIN_OLD = _WIN_OFF = None
ck("⓪在途窗口自试（新鲜 ⇒ 降级 ／ 45 分钟 ⇒ 仍硬判 ／ 窗口=0 ⇒ 一律硬判）",
   _WIN_FRESH == "inflight" and _WIN_OLD == "stale" and _WIN_OFF == "stale",
   "新鲜=%s ／ 45 分钟=%s ／ 窗口0=%s（判据 35wl·补3；⛔ 过窗必判红）"
   % (_WIN_FRESH, _WIN_OLD, _WIN_OFF))

ck("⓪原作语料可读（豁免判据依赖它）", len(_orig_norm()) > 0,
   "chars=%d" % len(_orig_norm()))
ck("原作引文判据自试（真引文 True ／ 自造句 False）",
    in_source("初次见面请多多关照。我是府警的辻村。")
    and not in_source("这话说得倒是很长然而并没有什么语气词收尾"),
    "豁免 NPC %d ／ 旁白 %d" % (len(_sk_npc), len(_sk_nar)))

# 🔴 2026-10-12 m01331 补：**属性剥离判据自试**（判据 35fu：新判据必须自带对照，
#   否则「恒绿」＝最隐蔽假绿）。阳性（应判为属性语句 ⇒ 跳过）／阴性（应判为台词、
#   旁白 ⇒ ⛔ 别把真文案也剥了）。
_ATTR_POS = (
    'text_font "fonts/SourceHanSerifSC-Regular.otf"',   # 本轮误报原型
    'text_color "#2a2a2a"',
    'hover_background "#3a3530"',
    'size 20',
    'background "#1a1a1a"',
    'xsize 640',
    'line_spacing 4',
    'nb_tab_btn_text_color "#cdbfa0"',
    'selected_hover_background None',
    'idle_background None',
    # 🔴 2026-10-23 补：**GUI 资源属性**（本轮 ① 误报原型：`gui/slider/…thumb.png`×4＋
    #   `style_prefix "coverage_matrix"`）——必须判为属性语句 ⇒ 跳过，⛔ 不当台词。
    'thumb "gui/slider/horizontal_[prefix_]thumb.png"',
    'thumb "gui/phone/slider/vertical_[prefix_]thumb.png"',
    'style_prefix "coverage_matrix"',
)
_ATTR_NEG = (
    'tsujimura "初次见面请多多关照。我是府警的辻村。"',
    '"香月想。这不对劲。"',
    'centered "旁白很长很长但没有语气词收尾的一整句话写在这里"',
    'kisarazu "你怎么看？"',
    'text "这是玩家面文本不是属性"',
    # ⛔ 真台词即便含「风格/素材词」也须保留为台词（⛔ 别把真文案也剥了）：
    'marie "香月先生我问你，你玩不玩『ソウスケ』？"',
    'kazuki "（定时装置，让门在凶手离开后自动锁上？）"',
)
_attr_pos_n = sum(1 for _s in _ATTR_POS if _is_attr_statement(_s))
_attr_neg_n = sum(1 for _s in _ATTR_NEG if _is_attr_statement(_s))
ck("属性剥离判据自试（阳性 %d/%d 命中 ／ 阴性 %d/%d 误剥）"
   % (_attr_pos_n, len(_ATTR_POS), _attr_neg_n, len(_ATTR_NEG)),
   _attr_pos_n == len(_ATTR_POS) and _attr_neg_n == 0,
   "阳性须全中｜阴性须全不中")

# 🔴 2026-10-13 **35gv 补**：三件收窄/放宽改动**各自**的双向自试（判据 35ek／35ft）。
#   ⛔ 只跑基线发现不了「判据被改死」——必须阴阳两向都点亮（35ga④：恒绿是被掩盖出来的）。
_STMT_POS = ('add "bg_nohu_village"', 'add "#b8924a"', 'fit "contain"',
             'id "tb_viewport"',
             'style "gallery_thumb_unlocked"',
             'style "game_menu_outer_frame"',
             '_voice_probe_ch "（语音探针：这段台词显示期间应能听到）"',
             '_tmp_probe_log "（本地调试：不进入玩家面）"',
             'spr_probe_fit "contain"',
             # 🔴 2026-10-25 补：test DSL 语句头（本轮 ① 假阳性原型）
             'description "标题画面能起来，且标题按钮都在（不空白/不半死）"',
             'description "甲7 胶片颗粒 shader 在真机编译并出图（GLSL 有错就在这条炸）"')
_STMT_NEG = ('makkato "很遗憾，我并不是大镜，也不想成为那种东西。"',
             'text "这是玩家面文本"',
             '_ "（玩家面旁白：这里没有别人。）"',
             # ⛔ 真台词即便含 `description` 字样也须保留为台词（收窄不得反向放行）
             'makkato "那份 description，是你写的吧。"')
_stmt_pos_n = sum(1 for _s in _STMT_POS if _is_attr_statement(_s))
_stmt_neg_n = sum(1 for _s in _STMT_NEG if _is_attr_statement(_s))
ck("新增语句类剥离自试（阳性 %d/%d ／ 阴性 %d/%d 误剥）"
   % (_stmt_pos_n, len(_STMT_POS), _stmt_neg_n, len(_STMT_NEG)),
   _stmt_pos_n == len(_STMT_POS) and _stmt_neg_n == 0,
   "含 add/fit/id/style/description(test DSL)、颜色字面量与探针类标识符（下划线开头／_probe 后缀）")

# ④ `巨/超/贼` 收窄：**真口语腔仍须判红**（否则等于把判据删了）／**书面复合词须放行**
_COLLOQ_HIT_POS = ("这也太超好看了吧", "巨贵", "贼快",
                   # 🔴 2026-10-23 补（保留词仍须判红，⛔ 收窄不得放行真出戏词）：
                   # 🔴 2026-10-29 再收窄：`挺`/`特别` 已撤（原作旁白有实例），
                   #   故此处换回**仍在表内**的 `超级` 与 `{巨,超,贼}+褒贬` 组合。
                   "这道具巨可怕", "超级难看", "贼好看")     # 须命中
_COLLOQ_HIT_NEG = ("门上刻着巨大的四格菱纹。", "巨额遗产", "超越时空",
                   "马贼的女首领", "巨大的鸟笼空空荡荡。", "艰巨的任务",
                   # 🔴 2026-10-23 补（主人裁定：就是/真的＝香月正常书面雅，⛔ 不判红）：
                   "她就是玫瑰。", "第一天我来的时候，它就是这个样子。",
                   "真的对得上吗？", "行凶地认的就是这里啊。",
                   # 🔴 2026-10-29 补：**原作旁白逐句**（回原件取证，⛔ 不是自造句）——
                   #   撤 `挺`/`特别` 后，这些真旁白必须放行（阴性对照）。
                   "环境方面也是尽得大自然的惠顾，地价又特别便宜。",
                   "只是什么话一旦从他嘴里说出来，听起来就显得特别意味深长。",
                   "套在干枯的手指上没准儿还挺合适。")   # 须不命中
_cq_pos_n = sum(1 for _s in _COLLOQ_HIT_POS if COLLOQ.search(_s))
_cq_neg_n = sum(1 for _s in _COLLOQ_HIT_NEG if COLLOQ.search(_s))
ck("④单字收窄自试（口语腔 %d/%d 仍判红 ／ 书面复合 %d/%d 误判）"
   % (_cq_pos_n, len(_COLLOQ_HIT_POS), _cq_neg_n, len(_COLLOQ_HIT_NEG)),
   _cq_pos_n == len(_COLLOQ_HIT_POS) and _cq_neg_n == 0,
   "⛔ 收窄不得把真口语腔一起放行")

# 🔴 2026-10-25 补：`MODERN`（旁白出戏词）**扩面自试** —— 判据 35jg：扩表同样要双向点灯，
#   ⛔ 不许「加了词但没人证明它真能抓到 / 也没人证明它没抓错」。
_MODERN_HIT_POS = ("（你一周目信的那个圆满结局——原来从第一块砖起，就是歪着砌上去的。）",
                   "（这一周目，我谁也没救下。）",      # 变体：单用「周目」
                   "（他从口袋里摸出手机。）")          # 存量词须仍生效
_MODERN_HIT_NEG = ("（还是那座馆，还是那场雾。可你再走进去的那双眼睛，已经不是上一回的那双了。）",
                   "（那些前提，全塌了。）",
                   "（我把这栋房子翻了一遍。它不在我翻过的地方。）")
_md_pos_n = sum(1 for _s in _MODERN_HIT_POS if MODERN.search(_s))
_md_neg_n = sum(1 for _s in _MODERN_HIT_NEG if MODERN.search(_s))
ck("③出戏词扩面自试（现代/机制词 %d/%d 判红 ／ 真旁白 %d/%d 误判）"
   % (_md_pos_n, len(_MODERN_HIT_POS), _md_neg_n, len(_MODERN_HIT_NEG)),
   _md_pos_n == len(_MODERN_HIT_POS) and _md_neg_n == 0,
   "含周目/通关/存档/读档；⛔ 扩表不得把真旁白判红")

# 豁免源：**多源 + 短引文整串回退**（《鸦》L279／L8571-len11／自造句）
_MS_HIT = ("不过，这里以前似乎被称作野户。",      # 《鸦》L279（≥12 窗）
           "门上刻着巨大的四格菱纹。",            # 《鸦》L8571（去标点 11 字 ⇒ 走短引文回退）
           "我在等你。父亲曾说，你一定能够带我出去。")   # 《鸦》L8507
_MS_MISS = ("要是没有那些鸟，这里本来是个很静的地方。",   # 我方自造改写（非《鸦》L261）
            "这话说得倒是很长然而并没有什么语气词收尾")
_ms_hit_n = sum(1 for _s in _MS_HIT if in_source(_s))
_ms_miss_n = sum(1 for _s in _MS_MISS if in_source(_s))
ck("豁免源自试（多源引文 %d/%d 命中 ／ 自造句 %d/%d 误免）"
   % (_ms_hit_n, len(_MS_HIT), _ms_miss_n, len(_MS_MISS)),
   _ms_hit_n == len(_MS_HIT) and _ms_miss_n == 0,
   "源数=%d｜含短引文回退（≥%d 字）" % (len(_orig_list()), _MIN_WHOLE))

# 🔴 2026-10-14 批 1 补：**未跟踪文件并入扫描面**的阴阳双向自试（判据 35ek／35ga④）。
#   ⛔ 为什么必须自试：这条修法的失效**不会以「报错」形式出现**——它一旦坏掉，
#     表现是「某文件整份不被扫」＝**安静地变绿**（正是本次要修的那种假绿）。
#   ① 阳性：必须真的能从 `git ls-files --others` 拿到文件（⛔ 不得是空表还报「通过」）
#   ② 阴性：`.bak_*` 与 `_tmp*` 必须被排除（否则历史备份与临时探针会污染判据）
_unt_probe = [("YYZA/game/script/_tmp_x.rpy", "a"), ("YYZA/game/x.bak_1.rpy", "b"),
              ("YYZA/game/script/nohu_ch00-01.rpy", "c")]
_unt_kept = [f for f, _ in _unt_probe
             if _unt_ok(f)]
ck("未跟踪并入自试（阳性 %d/%d 保留 ／ 阴性 %d/%d 误收）"
   % (len(_unt_kept), 1,
      sum(1 for f, _ in _unt_probe if f != "YYZA/game/script/nohu_ch00-01.rpy"
          and _unt_ok(f)), 2),
   (len(_unt_kept) == 1
    and not any(_unt_ok(f) for f, _ in _unt_probe
                if f != "YYZA/game/script/nohu_ch00-01.rpy")),
   "⛔ 坏掉时表现为「整份文件不被扫」＝安静变绿（本器实测踩过）")

_ok = sum(1 for _, o, _ in C if o)
print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
if bad1:
    print("  NPC 不符:")
    for f, w, t in bad1[:10]:
        print("     %-22s %-10s %s" % (os.path.basename(f or "?"), w, t[:52]))
for _grp in (bad2, bad3, bad4, bad5):
    if _grp:
        print("  旁白不符:")
        for t in _grp[:10]:
            print("     %s" % t[:76])
        break
if _INFLIGHT:
    print()
    print("⏳ 在途文件上的违规 %d 条 —— 已降级 REVIEW（🔴 非豁免：过 %.0f 分钟仍存在即判红）"
          % (len(_INFLIGHT), _gi.resolve_minutes()))
    for _f, _age, _kind, _t in _INFLIGHT[:8]:
        print("   %s  %s  %s" % (_gi.describe(_f, _age), _kind, str(_t)[:40]))
print()
print("  [属性剥离自试明细] 阳性命中 %d/%d ｜ 阴性误剥 %d/%d"
       % (_attr_pos_n, len(_ATTR_POS), _attr_neg_n, len(_ATTR_NEG)))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
if _ok != len(C):
    # 判据 35lt·补3（主人 m03747 ③）：把「性质 + 出口」写在一行里 ——
    # 人看到 FAIL 时最想知道的是「该我改判据，还是该剧本作者改台词」。
    print("   ⇒ 🔴 这是**内容问题**（剧本／文案本身）：请该剧本的作者改后重跑；"
          "⛔ 别为了让本条变绿去加白名单、⛔ 别改判据。")
    _owners = []
    for _f in _OWNER_FILES:
        _st, _age = _gi.inflight_state(_f, dirty=_DIRTY)
        if _st == "stale":
            _owners.append(_f)
    for _f in _owners[:8]:
        print("📌 归属：%s（未提交且已过 %.0f 分钟窗口 ⇒ 归该文件的改动者）"
              % (_f, _gi.resolve_minutes()))
    if _owners:
        print("      ⇒ 由改动者提交后重跑：python tools/check_my_text_style.py")
sys.exit(0 if _ok == len(C) else 1)
