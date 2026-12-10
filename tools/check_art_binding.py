#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_art_binding.py —— 美术图「在盘上 → 进游戏」一致性检查器（只读）

为什么要有这个器
----------------------------------------------------------------------------
本仓最贵的一类静默失效不是崩溃，而是**图在盘上、玩家永远看不见**：
  ① 图落进 `YYZA/game/images/bg|cg/`，但没有任何 `image` 声明 / `declare_image()` 登记
     ⇒ 剧本里那句 `scene bg_xxx` 到真机才炸（`image not found`），静态无人拦；
  ② 有声明但剧本零 `scene/show` ⇒ 图是死资产（白占体积、白耗美术工时）；
  ③ 重制候选图躺在 `images/bg/_tmp_regen/` 里没投放 ⇒ 游戏里还是旧图（本次要抓的坑）。

三件事（BG 与 CG 分别成段）
----------------------------------------------------------------------------
1. **注册**：图名（stem）是否被声明为 Ren'Py image；
2. **挂点**：该 image 名是否被 `scene`/`show` 真引用过；
3. **临时区未投放**：`_tmp*` 目录里比同名活文件更新的候选图。

⚠️ 图名声明的真实形态（2026-10-29 逐文件 grep 实测，⛔ 不要凭猜测写死单一写法）
----------------------------------------------------------------------------
本仓共 3 种形态，全部实测存在：
  A. `image <名> = "<字面路径>"` —— 主力形态（images_bg.rpy / images_cg.rpy / images_cg_spr.rpy 等）
  B. `image <名> = Transform("<路径>", ...)`（images_cg.rpy:464 起 4 处，含跨行）、
     `= Composite(...)`（images_cg.rpy:546）、`= cg_fit(...)`（images_cg.rpy:524）
     ⇒ **路径仍以字符串字面量出现在 RHS 里**，所以按「RHS 里的图片路径」认领文件，
       ⛔ 不按「形态白名单」判 ⇒ 以后新增 `Transform`/`Composite` 变体不会漏。
  C. `init python:` 里 `declare_image("名")` / `for _name in (...): declare_image(_name)`
     —— images.rpy 的占位名登记（实测 120 个名字走循环登记）；
     `declare_image()` 会按 `images.rpy:29 _ASSET_DIRS = ("", "cg/", "bg/", "spr/", "ui/")`
     的搜索顺序自己去盘上找同名真图 ⇒ 「名字 == 文件 stem」时算注册。

⛔ 为什么不把 Ren'Py 「自动图」算作注册
----------------------------------------------------------------------------
`game/images/` 下文件会按「相对路径、`/`→空格」自动成 image（见 tools/check_image_defined.py 头注：
`images/bg/bedroom.png` → `bg bedroom`）⇒ `images/bg/bg_hisae_room.jpg` 的自动名是
`bg bg_hisae_room`（tag=bg、属性=bg_hisae_room），而剧本写的是 `scene bg_hisae_room`（单 tag）——
**匹配不上**。这正是 images.rpy:114 那条注释的来历（「本项目走 declare_image() 显式登记，⛔ 不依赖目录自动图」）。
⇒ 自动图不计入注册，否则本器对着 1702 张图恒绿，等于白写。

豁免（每条都写了理由，⛔ 无理由白名单）
----------------------------------------------------------------------------
1. 路径任一段含 `_tmp` / `.bak` / `_archive` / `.trash` ⇒ 归档/临时区，非上屏资产，剔除。
2. 目录名 `thumbs` ⇒ **派生缩略图**：`systems/gallery.rpy:344` `_tp = "images/cg/thumbs/" + _img`
   说明 thumb 是画廊按需派生的 96×88、~2KB 缓存（实测 903 张、均为 1.5~2KB），
   从来不作为 image 声明或 scene 挂点 ⇒ 剔除，否则 903 条假红淹没真信号。
3. CG 画廊：`systems/gallery.rpy:24 CG_CATALOG` 用**裸文件名**存图（`"cg_hall.jpg"`），
   显示时再拼前缀 ⇒ 「裸文件名出现在 .rpy 字符串字面量」也算挂点（否则图鉴里的 CG 全被误判零引用）。
   实测该形态救回 17 张（如 cg_hisae_02_corridor_moonlight）。
4. `declare_cg_fit(src)`（systems/stage.rpy:784）只注册派生名 `fit_<src>`，**不注册 src 自己**
   ⇒ 本器不把 `declare_cg_fit("cg_x")` 当作 `cg_x` 的注册（否则又是「图在盘上没进游戏」漏检）。
5. **主人已终裁保留的死资产** ⇒ 状态记 `EXEMPT`（不是 RED、也不删条目）：`EXEMPT_RED`
   里按**名字精确匹配**登记，值必须写「判据锚 ＋ 裁定日期」；实测 1 条＝
   `cg_yugao_03_hall_cold_stare`（35pj 死资产留档 · 2026-10-25 03:40 主人终裁「03 维持 C 挂起」）。
   ⛔ 这**不是**「查不到就当没有」的白名单：新出现的未声明图仍判 RED；要豁免必须在
   `EXEMPT_RED` 里显式加一行并写理由，评审时一眼可辨。

⚠️ D2 挂点时机（图不得早于现象被旁白明写）
----------------------------------------------------------------------------
⑧ 合规席口径：图若能让人先看出「某个还没被说出的现象/假说」，就是用画面提前点破。
本器对 `ORDER_ANCHORS` 里**登记过的**图比对两行：该章内**首个上屏钩点行** vs **现象最早明写行**；
相距 ≤ `ORDER_GAP`(40) 行算「同拍」；钩点早于明写超容差 ⇒ `[ORDER] WARN`（不判红，交人复核）；
锚词在该章零命中 ⇒ WARN（图里的现象从未被写明，同样可疑）。实测样本＝
`bg_nohu_palace_clock`：钩点 `script/nohu_ch10.rpy:664` / 明写「宫殿里有时钟」`:667` ⇒ 差 −3 行＝同拍 OK。
⛔ 只登记「能举证锚词」的图；没有登记表的图不判时机（宁缺勿猜）。

⚠️ 挂点（scene/show）的真实形态 —— 直名只占一部分（2026-10-29 实测补）
----------------------------------------------------------------------------
只按 `scene <注册名>` 判会造出**大量假 WARN**（实测 26 条 WARN 里 21 条是这里漏的），
本仓实际有 3 类挂点，全部实测存在，照此认领（⛔ 不把「没写 scene 直名」直接判死）：
  D1. **直名**：`scene bg_x` / `show cg_x`。
  D2. **派生名（前缀族）**：CG 上屏写的是别名而不是基名 ——
      `script/nohu_ch17.rpy:186 scene frame_cg_nohu_kiss with dissolve`（基名 `cg_nohu_kiss`
      自己零 scene）、`script/nohu_ch09.rpy:319 scene frame_cg_nohu_doll_candle_at_ember`。
      别名由 `images_cg_spr.rpy:1153-1167` 从基名批量派生：
      `declare_cg_fit(_base, "fit_"+_base, ...)` / `declare_cg_frame(_base, "frame_"+_base, ...)`；
      另有 `_at_ember` 这类**后缀变体**（同上 :319）。
      ⇒ 认领规则：`frame_<名>` / `fit_<名>` 的**精确名＋前缀族**（`frame_<名>_*`）都算它的挂点。
  D3. **字符串级动态挂点**（弱证据，但本仓是**真接线**，实测 2 类）：
      ① 动态背景：`script/d1_arrival.rpy:1164 scene expression get_week2_bg_progressive("bg_greenhouse")`
         —— 名字以字符串传给解析器，解析表见 `script/week.rpy:119`（"bg_greenhouse"→
         "bg_greenhouse_ruins"）与 `script/week.rpy:147-161`（渐进变体逐个列出）；
         ⇒ `bg_greenhouse_81b` / `bg_raven_tower_63b` / `bg_rose_pergola_withered_v1` 等
         **只可能**这样上屏，零 scene 直名属正常。
      ② 画廊/解锁：`$ unlock_cg("cg_x")`（如 nohu_ch17.rpy:187）＋
         `systems/gallery.rpy:221-274 CG_CATALOG` 的键 ⇒ 图鉴里可见。
      ⇒ 规则：注册名作为**完整字符串字面量**出现在引用文件里，算「动态引用」挂点；
        ✅ 输出会显式标 `（动态引用）`、并在 RESULT 上一行统计条数 ⇒ 想只看硬挂点的人一眼可辨。
  D4. **数据表挂点**（`game/data/**` 里的「房间 → BG 名」映射，系统运行时按表取图）：
      `data/estate_scene.rpy` / `data/investigation_map.rpy` 存 `"bg_ito_room"`、`"bg_hall"` 等
      —— 由 `systems/estate_*` 走表 `renpy.show` 上屏，⛔ 剧本里因此没有 `scene bg_ito_room`。
      ⇒ 规则同上（名字作完整字符串字面量），但**单独扫 data/**、输出标 `（数据表挂点）`，
        免得把「数据表里躺着」和「剧本/屏里动态解析」混成一类。
  D5. **屏内 add**：`game/screens/estate_map_screen.rpy:254 add "bg_estate_plan"`、
      `screens/nohu_map_screen.rpy` 同族 —— 屏里直接把 image 名当字符串 add 上屏。
      ⇒ `add "<名>"` 算**硬挂点**，输出标 `（屏内 add）`。
  ⚠️ 扫描**文件范围**也照实测扩了（任务给的 script/＋screens.rpy＋systems/ 不够）：
      `game/screens/**`（40 个 rpy，屏的实际存放地）与 `game/data/**`（70 个）都算引用源；
      同时**排除**开发探针（`_*_probe.rpy` / `_*_shot.rpy` / `tests_*.rpy`）与声明文件
      （`images*.rpy`）—— 探针只在开发者跑测试时上屏、声明文件是登记不是引用，
      把它们算挂点会把真死图洗成绿的。

退出码：0=无 RED（WARN 可以有）｜1=有 RED｜3=环境不满足（目录不存在等）
用法：
  python tools/check_art_binding.py [--root <项目根或夹具根>] [--json] [--only bg|cg] [--no-ok]
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ---------------------------------------------------------------- 常量

ART_SUBDIRS = ("bg", "cg")                      # 只查这两类美术图（立绘/UI 另器）
ART_EXTS = {".jpg", ".jpeg", ".png"}            # ⛔ 别加 .svg/.webp：本仓这两类不是上屏原图
SKIP_TOKENS = ("_tmp", ".bak", "_archive", ".trash")   # 豁免 1：归档 / 临时
DERIVED_DIRS = {"thumbs"}                       # 豁免 2：派生缩略图
# declare_image() 找真图时的搜索顺序与扩展（镜像 YYZA/game/images.rpy:20 / :29）
DECLARE_DIRS = ("", "cg/", "bg/", "spr/", "ui/")
DECLARE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
# 引用扫描范围（任务规定的 script/ + screens.rpy + systems/，另补实测存在的两处真挂点源：
# `game/screens/**` 里 `add "bg_x"` 上屏、`game/data/**` 里房间→BG 名映射表由系统运行时取用）
REF_GLOBS = ("script/**/*.rpy", "screens.rpy", "screens/**/*.rpy",
             "systems/**/*.rpy", "data/**/*.rpy")
# 只扫「剧本/屏/系统/数据」四个区里**玩家会被带着走**的文件；开发探针（_probe/_shot/tests_）
# 与声明文件（images*.rpy）不算挂点：探针只在开发者跑测试时显示，声明文件是登记不是引用。
REF_SKIP_PREFIX = ("images", "_", "tests_")

RX_IMAGE_DECL = re.compile(r'^(\s*)image\s+([A-Za-z_][\w ]*?)\s*=\s*(.*)$')
RX_PATH_IN_RHS = re.compile(r'"([^"]+\.(?:jpg|jpeg|png|webp))"', re.I)
RX_DECLARE_DIRECT = re.compile(r'declare_image\(\s*"([A-Za-z_]\w*)"')
RX_DECLARE_LOOP = re.compile(r'for\s+_name\s+in\s*\((.*?)\)\s*:', re.S)
RX_STR = re.compile(r'"([^"]*)"')
RX_SCENE_SHOW = re.compile(r'(?:^|[\s:])(?:scene|show)\s+([A-Za-z_][\w]*)')
RX_ADD_NAME = re.compile(r'(?:^|[\s:])add\s+"([A-Za-z_]\w*)"')
RX_BARE_FILE = re.compile(r'^([\w\-]+\.(?:jpg|jpeg|png))$', re.I)
# D2 派生挂点：别名 = frame_<基名> / fit_<基名>（images_cg_spr.rpy:1153-1167 批量派生）
DERIVED_PREFIXES = ("frame_", "fit_")


# ---------------------------------------------------------------- 豁免与时机
# 豁免 RED：盘上有图、全仓零声明，但**主人已终裁保留为死资产** —— 名字精确匹配，
# 且必须写判据锚与裁定日期。⛔ 不许拿它当「顺手放过」的白名单（判据 35pj 死资产留档）。
EXEMPT_RED = {
    "cg_yugao_03_hall_cold_stare": (
        "35pj 死资产留档 · 2026-10-25 03:40 主人终裁「03 维持 C 挂起」"
        "（images_cg_spr.rpy:1238 有头注：未声明／未入图鉴／未接剧本，保留不删）"
    ),
}

# D2 挂点时机（⑧ 合规席口径：⛔ 图不得早于「该图呈现的现象」被旁白明写处上屏，
# 否则＝用画面提前点破一个还没被说出的假说）。只对**登记过的**图跑 ⇒ 新增一条＝加一行。
ORDER_ANCHORS = [
    {"name": "bg_nohu_palace_clock", "file": "script/nohu_ch10.rpy",
     "anchor": "宫殿里有时钟",
     "note": "⑧ A 档：钟面/报时属麦卡托的假说，须同拍或晚于该台词"},
    # ↓ 2026-10-29 按 ⑧ 合规席 A/B/C 三档补齐（每条都实测过钩点行与锚词行，见 note 里的行号）
    {"name": "bg_nohu_palace_far", "file": "script/nohu_ch02.rpy",
     "anchor": "很小的屋子",
     "note": "⑧ A 档：钩点 :530 / 锚 L535（+5 同拍）。外观须「小·朴素·木造·像神社」，"
             "⛔ 不得是重檐大殿/城墙垛口/楼阁/钟楼（会对 ch02 台本正面矛盾并提前点破钟楼）"},
    {"name": "bg_nohu_mask_corridor", "file": "script/nohu_ch09.rpy",
     "anchor": "封闭感",
     "note": "⑧ B 档：钩点 :495 / 锚 L497（+2 同拍）。⛔ 画成半敞开外廊（与台本「封闭感」相反）；"
             "⛔ 十余面画成同一张脸（＝替身/同一性线索），须异型多样且含般若"},
    {"name": "bg_nohu_ruin_door_rain", "file": "script/nohu_ch24.rpy",
     "anchor": "雨砸在",
     "note": "⑧ B 档：钩点 :173 / 锚 L176（+3 同拍）。⛔ 室内下雨、地面积水（雨丝穿透室内＝物理不可能，"
             "会被读作空间诡计＝伪造物证）；⛔ 实验室器物画成「齐备」形态"},
    {"name": "bg_nohu_ruin_snow", "file": "script/nohu_ch09.rpy",
     "anchor": "只有庚大人出入",
     "note": "⑧ C 档：钩点 :876 / 锚 L880（+4 同拍）。足迹须**单人单向**；⛔ 双向/多股/第二人足迹＝伪造物证；"
             "另：切镜点在菅平家庭院对话中，属视点跳切（观感问题，非合规）"},
    {"name": "bg_nohu_dorm_exterior", "file": "script/nohu_ch18.rpy",
     "anchor": "只有土间",
     "note": "⑧ C 档：钩点 :152 / 锚 L155（+3 同拍）。⛔ 画得堂皇，须与「只有土间和一间房间的小屋、"
             "比橘花家还小」同量级（豪华只在门/柱/地板的装饰上）"},
    {"name": "bg_nohu_east_hill_house", "file": "script/nohu_ch16.rpy",
     "anchor": "要塞",
     "note": "⑧ C 档：钩点 :730 / 锚 L736（+6 同拍）。要塞式构造与台本一致，⛔ 反着画成扁平/紧贴山腹"
             "（那是菅平家的对照项）"},
]
ORDER_GAP = 40      # 同段容差：钩点与锚词相距 ≤40 行算「同拍」，不判提前


# ---------------------------------------------------------------- 工具函数

def strip_comment(line):
    """剥掉行内注释（# 在字符串里不算）。"""
    out = []
    in_str = None
    i = 0
    while i < len(line):
        ch = line[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < len(line):
                out.append(line[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in "\"'":
                in_str = ch
                out.append(ch)
            elif ch == "#":
                break
            else:
                out.append(ch)
        i += 1
    return "".join(out)


def norm_rel(p):
    """'images/bg/x.jpg' / './images\\bg\\x.jpg' → 'bg/x.jpg'（统一成 images/ 之后的部分）。"""
    s = p.replace("\\", "/").strip()
    while s.startswith("./"):
        s = s[2:]
    if s.lower().startswith("images/"):
        s = s[len("images/"):]
    return s


def rel_posix(path, base):
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.as_posix()


def is_skipped(rel_parts, fname):
    """豁免 1 / 2：归档·临时区、派生缩略图 ⇒ 不是上屏资产。"""
    for part in rel_parts:
        low = part.lower()
        if any(tok in low for tok in SKIP_TOKENS):
            return True
        if low in DERIVED_DIRS:
            return True
    low = fname.lower()
    return any(tok in low for tok in SKIP_TOKENS)


def fmt_hours(sec):
    h = sec / 3600.0
    if h >= 48:
        return "%.1f 天" % (h / 24.0)
    return "%.1f 小时" % h


# ---------------------------------------------------------------- 声明收集

def collect_declarations(rpy_files, game_dir):
    """返回 (path_decls, name_decls)。

    path_decls: {'bg/x.jpg': [(image 名, 文件, 行号), ...]}
    name_decls: {image 名: (文件, 行号)}  ← 来自 declare_image() 登记
    """
    path_decls = {}
    name_decls = {}
    for f in rpy_files:
        text = f.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()

        # ---- 形态 A/B/C（image 声明，含跨行 Transform/Composite/cg_fit）
        for idx, line in enumerate(lines):
            m = RX_IMAGE_DECL.match(line)
            if not m:
                continue
            name = m.group(2).strip()
            rhs = m.group(3)
            depth = rhs.count("(") - rhs.count(")")
            j = idx
            while depth > 0 and j + 1 < len(lines):
                j += 1
                rhs += " " + strip_comment(lines[j]).strip()
                depth += lines[j].count("(") - lines[j].count(")")
            for pm in RX_PATH_IN_RHS.finditer(rhs):
                key = norm_rel(pm.group(1))
                path_decls.setdefault(key, []).append((name, f.name, idx + 1))

        # ---- 形态 C：declare_image("名") 直接登记
        for idx, line in enumerate(lines):
            for dm in RX_DECLARE_DIRECT.finditer(strip_comment(line)):
                name_decls.setdefault(dm.group(1), (f.name, idx + 1))

        # ---- 形态 C：循环登记（for _name in (...): declare_image(_name)）
        if "declare_image(_name)" in text:
            for bm in RX_DECLARE_LOOP.finditer(text):
                base_line = text.count("\n", 0, bm.start()) + 1
                for sm in RX_STR.finditer(bm.group(1)):
                    s = sm.group(1)
                    if re.fullmatch(r'[A-Za-z_]\w*', s):
                        name_decls.setdefault(s, (f.name, base_line))
    return path_decls, name_decls


def resolve_declare_names(name_decls, on_disk):
    """镜像 declare_image() 的搜索顺序，把「名字登记」解析成**唯一**文件。

    ⛔ 不无条件按 stem 认领：`images.rpy:29` 的搜索顺序是 "", cg/, bg/, spr/, ui/
       ⇒ 同名同时存在 bg/x.jpg 与 cg/x.jpg 时，运行时吃的是 cg/ 那张；本器不纠偏，
       只把**运行时真正会被加载的那张**算作已注册（另一张照旧报 RED/WARN）。
    """
    resolved = {}
    for name in name_decls:
        for d in DECLARE_DIRS:
            hit = None
            for ext in DECLARE_EXTS:
                cand = (d + name + ext)
                if cand in on_disk:
                    hit = cand
                    break
            if hit:
                resolved[name] = hit
                break
    return resolved


# ---------------------------------------------------------------- 引用收集

def collect_refs(game_dir):
    """返回 dict：{'name','add','path','basename','quoted','quoted_data'}，
    每个值都是 {键: [(文件, 行号), ...]}。

    name       : D1 `scene/show <名>`（含派生名 frame_x/fit_x，按整词收）
    add        : D5 屏内 `add "<名>"`（实测 game/screens/estate_map_screen.rpy:254 形态）
    path       : 字面路径直引（"images/cg/x.jpg" / "bg/x.jpg"）
    basename   : 裸文件名（"x.jpg"，豁免 3 的 CG_CATALOG 形态）
    quoted     : D3 名字作完整字符串字面量（动态解析/解锁/图鉴键）
    quoted_data: D4 同上但出现在 `game/data/**`（房间→BG 名映射表，系统运行时取）
    """
    out = {k: {} for k in ("name", "add", "path", "basename", "quoted", "quoted_data")}
    by_name, by_add = out["name"], out["add"]
    by_path, by_basename = out["path"], out["basename"]
    by_quoted, by_quoted_data = out["quoted"], out["quoted_data"]

    files = []
    for pat in REF_GLOBS:
        files.extend(sorted(game_dir.glob(pat)))
    seen = set()
    uniq = []
    for f in files:
        if not f.is_file() or f in seen or ".bak" in f.name:
            continue
        # 声明文件与开发探针不算挂点（见 REF_SKIP_PREFIX 注释）
        if f.name.startswith(REF_SKIP_PREFIX):
            continue
        seen.add(f)
        uniq.append(f)

    for f in uniq:
        rel = rel_posix(f, game_dir)
        in_data = rel.startswith("data/")
        for idx, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            code = strip_comment(line)
            if not code.strip():
                continue
            is_decl_line = bool(RX_IMAGE_DECL.match(code))
            if not is_decl_line:
                # ① D1 scene / show <名>
                for m in RX_SCENE_SHOW.finditer(code):
                    by_name.setdefault(m.group(1), []).append((rel, idx))
                # ② D5 add "<名>"（屏内直接上屏一张 image）
                for m in RX_ADD_NAME.finditer(code):
                    by_add.setdefault(m.group(1), []).append((rel, idx))
            # ③ 字面路径直引（豁免 3：add "images/…" / CG_CATALOG 里的裸文件名）
            for sm in RX_STR.finditer(code):
                s = sm.group(1)
                if re.search(r'\.(?:jpg|jpeg|png)$', s, re.I):
                    if "/" in s or "\\" in s:
                        by_path.setdefault(norm_rel(s), []).append((rel, idx))
                    else:
                        bm = RX_BARE_FILE.match(s)
                        if bm:
                            by_basename.setdefault(bm.group(1).lower(), []).append((rel, idx))
                    continue
                # ④ D3/D4 字符串级：名字作完整字符串字面量
                if re.fullmatch(r'[A-Za-z_]\w*', s):
                    target = by_quoted_data if in_data else by_quoted
                    target.setdefault(s, []).append((rel, idx))
    return out


# ---------------------------------------------------------------- 主逻辑

def collect_art_files(game_dir):
    """返回 (live_files, tmp_files, missing_dirs)。

    live_files: [(相对 images/ 的 key, Path)]
    tmp_files : [(相对 images/ 的 key, Path)]  ← 豁免 1 命中，但要在报告末尾单独列出
    """
    images = game_dir / "images"
    live, tmp = [], []
    missing = []
    for sub in ART_SUBDIRS:
        d = images / sub
        if not d.is_dir():
            missing.append(sub)
            continue
        for p in sorted(d.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in ART_EXTS:
                continue
            parts = p.relative_to(images).parts   # ('bg', 'x.jpg') / ('bg', '_tmp_regen', 'x.jpg')
            key = "/".join(parts)
            if any(any(tok in part.lower() for tok in SKIP_TOKENS) for part in parts[:-1]):
                tmp.append((key, p))
                continue
            if is_skipped(parts[:-1], p.name):
                continue
            live.append((key, p))
    return live, tmp, missing


def candidate_base(stem):
    """`bg_x_clean` / `bg_x_v3` / `bg_x_v2_final` → `bg_x`（只剥显式变体后缀）。"""
    prev = None
    cur = stem
    while cur != prev:
        prev = cur
        cur = re.sub(r'_(?:clean|new|final|fixed|fix|v\d+)$', '', cur)
    return cur


def check_candidates(tmp_files, live_by_key):
    """临时区未投放：比同名活文件更新的候选。"""
    warns, others = [], []
    for key, p in tmp_files:
        parent_key = key.rsplit("/", 1)[0]                 # 'bg/_tmp_regen'
        stem = p.stem
        base = candidate_base(stem)
        # 活文件位置 = 同一级美术目录（去掉 _tmp* 段）下的同名图
        live_prefix = "/".join(part for part in parent_key.split("/")
                               if not any(tok in part.lower() for tok in SKIP_TOKENS))
        live_key = (live_prefix + "/" + base + p.suffix.lower()).removeprefix("/")
        live = live_by_key.get(live_key)
        if live is None:                                    # 后缀不同的同基名也找一次
            for ext in ART_EXTS:
                if (live_prefix + "/" + base + ext).removeprefix("/") in live_by_key:
                    live_key = (live_prefix + "/" + base + ext).removeprefix("/")
                    live = live_by_key[live_key]
                    break
        if live is None:
            others.append((key, "无同名活文件"))
            continue
        dm = p.stat().st_mtime
        lm = live.stat().st_mtime
        if dm > lm:
            warns.append({
                "candidate": key,
                "live": live_key,
                "newer_hours": round((dm - lm) / 3600.0, 2),
                "candidate_size": p.stat().st_size,
                "live_size": live.stat().st_size,
            })
        else:
            others.append((key, "不新于活文件"))
    return warns, others


def check_order(game):
    """D2 挂点时机：登记表内每条比对「首个上屏钩点行」与「现象最早明写行」。"""
    rows = []
    for ent in ORDER_ANCHORS:
        f = game / ent["file"]
        if not f.is_file():
            rows.append({"name": ent["name"], "status": "SKIP",
                         "why": "判定文件不存在：%s" % ent["file"]})
            continue
        hook_line, anchor_line = None, None
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except Exception as e:                      # 读不动 ⇒ 报出来，⛔ 别静默当通过
            rows.append({"name": ent["name"], "status": "SKIP", "why": "读不了文件：%s" % e})
            continue
        rx_hook = re.compile(r'(?:^|[\s:])(?:scene|show)\s+%s\b' % re.escape(ent["name"]))
        for n, line in enumerate(text.splitlines(), 1):
            body = strip_comment(line)
            if not body.strip():
                continue
            if hook_line is None and rx_hook.search(body):
                hook_line = n
            if anchor_line is None and ent["anchor"] in body:
                anchor_line = n
        if hook_line is None:
            rows.append({"name": ent["name"], "status": "SKIP",
                         "why": "该文件内无上屏钩点（图在别章上屏）"})
            continue
        if anchor_line is None:
            rows.append({"name": ent["name"], "status": "WARN", "hook": hook_line,
                         "why": "「%s」在 %s 内零明写 ⇒ 图上屏了，但图里的现象从未被写明"
                                % (ent["anchor"], ent["file"])})
            continue
        gap = hook_line - anchor_line
        if gap < -ORDER_GAP:
            rows.append({"name": ent["name"], "status": "WARN", "hook": hook_line,
                         "anchor": anchor_line,
                         "why": "图上屏早于明写 %d 行（提前点破）：钩点 %d / 明写 %d"
                                % (-gap, hook_line, anchor_line)})
        else:
            rows.append({"name": ent["name"], "status": "OK", "hook": hook_line,
                         "anchor": anchor_line,
                         "why": "钩点 %d / 明写 %d（差 %+d 行，同段容差 %d）"
                                % (hook_line, anchor_line, gap, ORDER_GAP)})
    return rows


def run(root, only=None):
    root = Path(root)
    game = root / "YYZA" / "game"
    if not game.is_dir():
        game = root / "game"
    if not game.is_dir():
        game = root
    images = game / "images"
    if not images.is_dir():
        return {"rc": 3, "error": "找不到 %s" % images}

    rpy_files = sorted(p for p in game.glob("*.rpy") if ".bak" not in p.name)
    path_decls, name_decls = collect_declarations(rpy_files, game)
    live, tmp, missing = collect_art_files(game)
    if len(missing) == len(ART_SUBDIRS):
        return {"rc": 3, "error": "images/ 下 bg、cg 目录都不存在：%s" % images}

    on_disk = {key for key, _ in live}
    resolved = resolve_declare_names(name_decls, on_disk)
    refs = collect_refs(game)
    ref_by_name, ref_by_add = refs["name"], refs["add"]
    ref_by_path, ref_by_basename = refs["path"], refs["basename"]
    ref_by_quoted, ref_by_quoted_data = refs["quoted"], refs["quoted_data"]
    live_by_key = dict(live)

    def derived_hits(name):
        """D2：`frame_<名>` / `fit_<名>` 的精确名＋前缀族（`frame_<名>_at_ember` 等）。"""
        out = []
        for pref in DERIVED_PREFIXES:
            alias = pref + name
            for ref_name, sites in ref_by_name.items():
                if ref_name == alias or ref_name.startswith(alias + "_"):
                    out.extend(sites)
        return out

    items = []
    for key, p in live:
        sub = key.split("/")[0]
        if only and sub != only:
            continue
        stem = p.stem
        # ---- 注册判定
        decl_pairs = path_decls.get(key, [])
        reg_source = None
        if decl_pairs:
            name, src_file, src_line = decl_pairs[0]
            reg_source = "%s:%d" % (src_file, src_line)
            reg_names = sorted({n for n, _, _ in decl_pairs})
        else:
            reg_names = sorted(n for n, k in resolved.items() if k == key)
            if reg_names:
                src_file, src_line = name_decls[reg_names[0]]
                reg_source = "%s:%d（declare_image）" % (src_file, src_line)
        # ---- 挂点判定（D1 直名 / D2 派生名 / D5 add / 路径 为硬挂点；
        #      D4 data 映射表、D3 字符串级动态引用为**弱挂点**——本仓都是真接线，
        #      见模块头注，故仍算挂点，但输出显式标来源，只看硬挂点的人一眼可辨）。
        hard, kind = [], None
        for n in reg_names:
            direct = ref_by_name.get(n, [])
            if direct:
                hard.extend(direct)
                kind = kind or "direct"
            add_hit = ref_by_add.get(n, [])
            if add_hit:
                hard.extend(add_hit)
                kind = kind or "add"
            dh = derived_hits(n)
            if dh:
                hard.extend(dh)
                kind = kind or "derived"
        bypath = ref_by_path.get(key, [])
        if bypath:
            hard.extend(bypath)
            kind = kind or "path"
        # 豁免 3 的同族证据：裸文件名（"cg_x.jpg"）出现在 rpy 字符串里 —— 画廊
        # CG_CATALOG（systems/gallery.rpy:24）与 data/ 表就是这么存图的，显示时拼前缀
        # ⇒ 对**已注册**的图同样算硬挂点（否则图鉴里能看、剧本没 scene 的 CG 全被误判死图）。
        bybase = ref_by_basename.get(p.name.lower(), [])
        if bybase:
            hard.extend(bybase)
            kind = kind or "basename"
        hard = sorted(set(hard), key=lambda x: (x[0], x[1]))
        data_hits, dyn_hits = [], []
        for n in reg_names:
            data_hits.extend(ref_by_quoted_data.get(n, []))
            dyn_hits.extend(ref_by_quoted.get(n, []))
        already = set(hard)
        data_hits = sorted(set(data_hits) - already, key=lambda x: (x[0], x[1]))
        dyn_hits = sorted(set(dyn_hits) - already - set(data_hits), key=lambda x: (x[0], x[1]))
        if not reg_names:
            # 没登记任何 image 名 —— 但可能被字面路径/裸名直引（豁免 3）
            hooks = sorted(set(hard) | set(ref_by_basename.get(p.name.lower(), [])),
                           key=lambda x: (x[0], x[1]))
            if hooks:
                items.append({"sub": sub, "name": stem, "key": key, "status": "OK",
                              "reg": "字面量直引（无 image 名）", "hook": "%s:%d" % hooks[0],
                              "hooks": len(hooks)})
            else:
                items.append({"sub": sub, "name": stem, "key": key, "status": "RED",
                              "reg": "缺失（盘上无声明）", "hook": None, "hooks": 0})
            continue
        if hard or data_hits or dyn_hits:
            if hard:
                mark = {"direct": "", "add": "（屏内 add）", "derived": "（派生名）",
                        "path": "（字面路径）", "basename": "（裸文件名·图鉴）"}[kind]
                site, n_hooks = hard[0], len(hard) + len(data_hits) + len(dyn_hits)
                dynamic_only = False
            elif data_hits:
                site, n_hooks = data_hits[0], len(data_hits) + len(dyn_hits)
                mark, dynamic_only = "（数据表挂点）", True
            else:
                site, n_hooks = dyn_hits[0], len(dyn_hits)
                mark, dynamic_only = "（动态引用）", True
            items.append({"sub": sub, "name": stem, "key": key, "status": "OK",
                          "reg": reg_source, "hook": "%s:%d%s" % (site[0], site[1], mark),
                          "hooks": n_hooks, "hard": bool(hard),
                          "dynamic_only": dynamic_only,
                          "reg_name": ",".join(reg_names)})
        else:
            items.append({"sub": sub, "name": stem, "key": key, "status": "WARN",
                          "reg": reg_source, "hook": "缺失（图在盘上、剧本零引用）",
                          "hooks": 0, "reg_name": ",".join(reg_names)})

    cand_warns, cand_others = check_candidates(tmp, live_by_key)

    # 豁免：主人已终裁保留的死资产 ⇒ 从 RED 里摘出单列，⛔ 不是「查不到就当没有」
    for i in items:
        if i["status"] == "RED" and i["name"] in EXEMPT_RED:
            i["status"] = "EXEMPT"
            i["why"] = EXEMPT_RED[i["name"]]

    order = check_order(game)

    n_ok = sum(1 for i in items if i["status"] == "OK")
    n_red = sum(1 for i in items if i["status"] == "RED")
    n_warn = sum(1 for i in items if i["status"] == "WARN") + len(cand_warns)
    n_dyn = sum(1 for i in items if i.get("dynamic_only"))
    n_exempt = sum(1 for i in items if i["status"] == "EXEMPT")
    n_order_warn = sum(1 for o in order if o["status"] == "WARN")
    return {
        "rc": 1 if n_red else 0,
        "result": "FAIL" if n_red else "PASS",
        "counts": {"pass": n_ok, "red": n_red, "warn": n_warn,
                   "warn_unref": n_warn - len(cand_warns), "tmp": len(tmp),
                   "ok_dynamic_only": n_dyn, "exempt": n_exempt,
                   "order_ok": sum(1 for o in order if o["status"] == "OK"),
                   "order_warn": n_order_warn,
                   "order_skip": sum(1 for o in order if o["status"] == "SKIP")},
        "order": order,
        "game_dir": str(game),
        "items": items,
        "candidates": cand_warns,
        "tmp_others": [{"path": k, "why": w} for k, w in cand_others],
    }


def emit_text(res):
    counts = res["counts"]
    print("# 美术图「在盘上 → 进游戏」一致性检查 —— %s" % res["game_dir"])
    for sub in ART_SUBDIRS:
        rows = [i for i in res["items"] if i["sub"] == sub]
        if not rows:
            continue
        print("")
        hid = (res.get("ok_hidden") or {}).get(sub, 0)
        if hid:
            print("=== %s 段（共 %d 张，隐藏 %d 条 OK）===" % (sub.upper(), len(rows) + hid, hid))
        else:
            print("=== %s 段（%d 张）===" % (sub.upper(), len(rows)))
        for status in ("RED", "WARN", "EXEMPT", "OK"):
            for i in rows:
                if i["status"] != status:
                    continue
                pad = i["name"].ljust(34)
                hook = i["hook"] or ""
                if i["status"] == "OK" and i.get("hooks", 1) > 1:
                    hook += "（另 %d 处）" % (i["hooks"] - 1)
                print("[%-5s] %s 注册=%s  挂点=%s" % (status, pad, i["reg"], hook))

    if res.get("order"):
        print("")
        print("=== 挂点时机（D2：图不得早于现象被旁白明写，容差 %d 行）===" % ORDER_GAP)
        for o in res["order"]:
            print("[%-6s] %s %s" % (o["status"], o["name"].ljust(34), o["why"]))

    if res["candidates"]:
        print("")
        print("=== 临时区候选未投放（%d）===" % len(res["candidates"]))
        for c in res["candidates"]:
            print("[WARN ] 候选未投放：%s 比活文件新 %s（活文件 %s，%d B → %d B）"
                  % (c["candidate"], fmt_hours(c["newer_hours"] * 3600),
                     c["live"], c["live_size"], c["candidate_size"]))
    if res["tmp_others"]:
        print("")
        print("=== 临时区其余文件（%d，不计入 WARN）===" % len(res["tmp_others"]))
        for t in res["tmp_others"]:
            print("[TMP  ] %s（%s）" % (t["path"], t["why"]))

    print("")
    if counts.get("ok_dynamic_only"):
        print("说明：有 %d 条 OK 属 D3「动态引用」挂点（名字以字符串传给解析器/解锁/图鉴，"
              "模块头注 D3 有实测出处），行内已标「动态引用」，想要纯硬挂点可用 grep 反选。"
              % counts["ok_dynamic_only"])
    extra = ""
    if counts.get("exempt"):
        extra += " / 豁免 %d（主人终裁留档·见行内 why）" % counts["exempt"]
    if counts.get("order_warn"):
        extra += " / 时机 WARN %d" % counts["order_warn"]
    print("RESULT: %s（PASS %d / RED %d / WARN %d%s）"
          % (res["result"], counts["pass"], counts["red"], counts["warn"], extra))


def main(argv=None):
    ap = argparse.ArgumentParser(description="美术图注册/挂点一致性检查（只读）")
    ap.add_argument("--root", default=None, help="项目根（默认本脚本上一级；夹具测试可注入）")
    ap.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    ap.add_argument("--only", choices=ART_SUBDIRS, help="只查 bg 或 cg")
    ap.add_argument("--no-ok", action="store_true", help="只列 RED/WARN（省屏）")
    args = ap.parse_args(argv)

    root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent
    res = run(root, only=args.only)
    if res.get("rc") == 3:
        if args.json:
            print(json.dumps({"rc": 3, "result": "ENV", "error": res["error"]},
                             ensure_ascii=False, indent=2))
        else:
            print("[ENV  ] 环境不满足：%s" % res["error"])
        return 3
    if args.no_ok:
        # ⚠️ 隐藏 OK 后段头必须仍报**该段总数**：否则「BG 段（2 张）」会被读成「盘上只有 2 张」，
        # 而实际是 143 张里隐藏了 141 条 OK —— 这类「数字变小＝问题变少」的错觉正是本器要防的静默失效。
        # 按 sub 分别计数（全局总数会让另一段也报成 760 张）。
        hidden = {}
        keep = []
        for i in res["items"]:
            if i["status"] == "OK":
                hidden[i["sub"]] = hidden.get(i["sub"], 0) + 1
            else:
                keep.append(i)
        res["items"] = keep
        res["ok_hidden"] = hidden
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        emit_text(res)
    return res["rc"]


if __name__ == "__main__":
    sys.exit(main())
