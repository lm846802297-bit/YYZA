#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""gen_art_ledger.py —— 美术「需求／外发包／在位状态」总台账生成器（单一事实源）

背景（主人 m01713 要求）
----------------------------------------------------------------------------
「把所有的需求和外发包都登记起来，最后我能统计知道哪些还缺，哪些有外发包，哪些已经做好了」

此前痛点：美术需求散落在 **3 个外发包** ＋ 《美术缺口立项表》 ＋ 多份 art-bible 分册里，
条目靠**手抄**统计 ⇒ 数字与条目脱节、随时漂移（判据 35nb 族：「手抄即漂移」）。

本器的做法
----------------------------------------------------------------------------
① **条目登记**：三包的**逐条待出图资产名**集中定义在本文件 `GROUPS`（唯一事实源），
   每行＝(组名, 所属包, 类别, 资产名列表)。
② **状态现算**：按 Ren'Py **运行期语义双轨解析**（显式 `image <名> = "路径"` 声明优先 ⟷
   回落 `declare_image` 同名扫描 `_DIRS × _EXTS`）逐张实测真图在不在盘，
   再交叉「是否已 image 声明」＋「是否有 scene/show 挂点」⇒ 判三档。
   ⛔ 2026-10-24 修（假缺口事故）：只查同名文件会漏掉 `images_bg.rpy`(offset 0)
   对 `images.rpy`(offset −4) Solid 占位的**覆盖** ⇒ 误判 5 处「⏳ 缺」，
   实证：探索场景 14 地点双轨复算 14/14 有图（见看板 §七百七十·七 订正）。
③ **产出**：整份《美术需求与外发包总台账》由本器**全量生成**（幂等）⇒ 主人数一个数即知全局。

⚠️ 关键判据：⚠️ **「已声明」≠「图在位」**
    `declare_image(name)` 会按 `_ASSET_DIRS × _ASSET_EXTS` 逐个试真图；**全部 miss ⇒ 静默
    落 `Solid` 占位**，而 `renpy lint` **不校验 image 引用** ⇒ lint 全绿也照样过
    （判据 B-6b／35fm 族）。⇒ 本表「盘上落位」列才是铁证。

⚠️ **非文件型声明豁免**（本轮实证发现）
    `image X = Composite(...)` ／ ATL transform ／ `Solid(...)` 等**合成图声明本就不需要
    磁盘文件**（例：`images_cg.rpy:229` `image cg_ossuary_dark_vignette = Composite(...)`，
    盘上确无同名文件，但它是合法的、且 `epilogue.rpy:612` 注释记载其为「羽化版保留备查」）
    ⇒ 判「缺」时**只针对 `image X = "path"` 字面路径型**声明，合成型须**排除**，否则误报。
    ⛔ 因此本器的「缺」＝**盘上无真图**且**期待它是文件型资产**；合成型一律标 `—（合成／非文件型）`。

三档状态（判据＝《美术缺口立项表》§五 验收六步）
----------------------------------------------------------------------------
· ✅ 已做好      ：盘上有真图 ＋ 已声明 ＋ 有挂点（三项全中＝真正上屏）
· 🟡 在位未接线  ：盘上有真图，但**未声明**或**零挂点** ⇒ 「图在盘、全库零引用」缺陷
· ⏳ 缺          ：盘上无真图 ⇒ 待外发生图

用法
----------------------------------------------------------------------------
    python tools/gen_art_ledger.py            # 写入（幂等：同源必得同产物）
    python tools/gen_art_ledger.py --check    # 只比对，不改文件
    python tools/gen_art_ledger.py --help     # ⛔ 探测不得触发写盘（判据 35nq）
退出码：0＝一致（或已写入）／1＝--check 发现差异／2＝解析异常
"""

import io
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_DECLARED = set()   # 由 collect_declared() 填充，供 scan_cg_actual() 复用
_REFS = set()       # 由 collect_refs() 填充
_DUP_STOCK = {}     # 由 build_dup_index() 填充：{资产名: [同字节资产名…]}


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
IMG = os.path.join(GAME, "images")
OUT = os.path.join(ROOT, "docs", "06_美术需求", "美术需求与外发包总台账_20261020.md")

# AI 出图真机产物登记表（由 tools/scan_ai_out.py --apply 追加，本器只读）
# 🔴 为什么读 CSV 而不直接扫像素目录：本文件是**入库产物**，check_gen_drift 会
#    「重跑生成器 ⟷ 比对已提交产物」；像素目录（tools/_archive_products_*/yuanbao_*）
#    不入 git ⇒ 缺这批文件的机器上重跑必得不同文本 ⇒ 漂移门禁恒红（判据 35pc 同族）。
AI_CSV = os.path.join(ROOT, "design", "art-bible", "AI出图产物登记.csv")

# ---------------------------------------------------------------- ⚪ 设计内闲置登记（豁免名单）
# 🔴 为什么需要（2026-10-24 主人裁定）：有些图**已交付落盘，但全项目没有合规图位**——
#    接上去会违宪（剧透／时序／归属），主人已裁定「不接线」。这类图若继续按
#    「盘上有图、零挂点」的机械口径算，会**永远**在报告里被当缺口反复提（判据 35ko：
#    只有昂贵的人工记忆能守的规则 ⇒ 必须下沉成廉价门禁）。
# ⛔ 本名单**不是销账**：资产一张不删（判据 35mz 美术不设上限、死资产留着）；CSV 里
#    「落盘／上位」的事实列**原样保留**，本名单只加一句**裁定批注**并改计数归属。
# ⛔ 入册门槛（缺一不可，否则就是拿豁免盖缺陷）：
#    ① 有裁定日期的**文档依据**（执行单／外发单 §几）② 写清「为什么无合规图位」
#    ③ 该资产确有真图在盘（对不上盘的走「⏳ 缺」，⛔ 别拿闲置掩盖没交付）。
# 先例＝多侍摩病榻服 `spr_tashima_cl_sickbed`（`服装差分补接屏执行单_20261024.md` §九
# 「⛔ 设计内闲置」）；本名单是该先例的**机器可读版**。
IDLE_BY_DESIGN = {
    "spr_nohu_matsumushi_live_kimono.png": {
        "label": "松虫 · 生者态和服版 D（CH-03）",
        "date": "2026-10-24",
        "basis": "`docs/06_美术需求/鸦DLC_外发通知_20261018.md` §三 ＋ "
                 "`服装差分补接屏执行单_20261024.md` §七（两份独立裁定一致：不接）",
        "why": "① 归属：青竹色＋红白梅花的和服在剧本里**只属人偶（A）**"
               "（`nohu_ch08:651/691`、`nohu_ending_main:374`），松虫唯一服装描写是"
               "`nohu_ch24` 的白和服；② 时序：`nohu_ch24:23` 才是她活人形态首次现身，"
               "`nohu_ch20:194` 玩家认定其已死 ⇒ 任何挂点都＝提前剧透（违 C1）",
    },
    # ── 2026-10-24「立绘接线审计单_三件」§四 批：B 类 3 张（设计内闲置）＋ C 类 1 张（冗余交付·并入 ⚪）
    #    B 类＝四查全过但**全剧找不到合规图位**；C 类＝同拍已有更强表现（CG）承担，再接即重复。
    "spr_nohu_tatsuto_01_an.png": {
        "label": "辰人 · 暴怒挥拳（B 设计内闲置）",
        "date": "2026-10-24",
        "basis": "`docs/06_美术需求/立绘接线审计单_三件_20261024.md` §四·补（35le 四查）",
        "why": "辰人全剧**只有一场**（`nohu_ch14:415`–`:441`，剧本明写「满面笑容地来到中州上」）；"
               "「动不动就喜欢挥舞拳头」仅出自 `nohu_ch03:606` 的旁白**人物设定**，台上从未发生 ⇒ 无合规图位",
    },
    "spr_nohu_tatsuto_01_su.png": {
        "label": "辰人 · 错愕（B 设计内闲置）",
        "date": "2026-10-24",
        "basis": "`docs/06_美术需求/立绘接线审计单_三件_20261024.md` §四·补（35le 四查）",
        "why": "同上唯一一场（`nohu_ch14:415`–`:441`）全程笑容，**无错愕拍**；全剧再无线索指向该情绪 ⇒ 无合规图位",
    },
    "spr_nohu_fuyuko_01_ti.png": {
        "label": "冬日 · 葬礼后憔悴（B 设计内闲置）",
        "date": "2026-10-24",
        "basis": "`docs/06_美术需求/立绘接线审计单_三件_20261024.md` §四·补（35le 四查）",
        "why": "冬日全剧仅 `nohu_ch00-01:217`（床边探视）与 `:588`（叫回蝉子）两处**日常**；"
               "葬礼发生在 ch08–09（菅平家），她在那两章**零出场** ⇒ 该情绪在原文无所属场景",
    },
    "spr_nohu_minookiya_01_ti.png": {
        "label": "蓑绪屋 · 寂寞摇头（C 冗余交付·并入 ⚪）",
        "date": "2026-10-24",
        "basis": "`docs/06_美术需求/立绘接线审计单_三件_20261024.md` §四·补（35le 四查）",
        "why": "**同拍已由 CG 承担**：`nohu_ch11:122` 挂主图后至 `:251` 无任何 `scene`/`hide`，"
               "`:251 scene cg_nohu_minookiya_shake_head` ＋ `:253`「老人看到我，寂寞地摇摇头」"
               "⇒ 再接立绘＝同拍重复表现（非缺口，故并入 ⚪ 而非新开桶）",
    },
    # ── 2026-10-25「立绘接线审计单_三件」§九·一 (a)(b) 批：主人点头后新增 3 条
    #    ⛔ 匹配的是**登记表「文件名」列**（`name in IDLE_BY_DESIGN`，精确匹配）
    #       ⇒ 写成 `spr_nohu_kozuki_01.png` 只命中本体 L259 一行，
    #         **不会**误吞 `_an`/`_co`/`_fe`/`_ne`/`_su`/`_ti` 六张表情差分（实测各 1 行精确匹配）。
    "spr_nohu_kozuki_01.png": {
        "label": "香月实朝 · 常态造型基准（设计内闲置）",
        "date": "2026-10-25",
        "basis": "`docs/06_美术需求/立绘接线审计单_三件_20261024.md` §九·一 (a)（主人裁定）",
        "why": "本 DLC 主角是叙述者「我」（`characters.rpy:50` define kozuki＝香月实朝，"
               "⛔ 非女佣）；活库唯一立绘挂点是 `nohu_ch00-01.rpy:199` 的 "
               "`spr_fit_alpha(\"spr_nohu_kozuki_red_coat_torn\")`＝**破损版**。"
               "常态版（`_01`）与 `_01_ne`／`red_coat` 同 md5（`81c83f9a3b58`），"
               "而 `_torn` 另为 `720eee90ad5b` ⇒ 常态/破损是**两套不同造型**。"
               "⛔ 常态造型何时露出属**剧本裁定**（35le ①查·形象此刻是否已揭示），"
               "非美术可自行决定 ⇒ 本轮只登记闲置，⛔ 不自行补图位（违 C1 剧透风险由剧本裁）",
    },
    "spr_nohu_kayoko_01.png": {
        "label": "茅子 · 主立绘（CG 垫图·设计内闲置）",
        "date": "2026-10-25",
        "basis": "`docs/06_美术需求/立绘接线审计单_三件_20261024.md` §九·一 (b)（主人裁定）",
        "why": "同拍**已由 CG 承担**：`images_cg.rpy:424` 声明 `cg_nohu_bookstore_kayoko`，"
               "`nohu_ch11.rpy:41` 挂 `scene cg_nohu_bookstore_kayoko`；"
               "该立绘活库全仓**零引用**（只在 `_SPR_FIG`/`_SPR_BBOX`/`_SPR_SERIES_DISP_H` "
               "三表里有数据条目，那不是引用）⇒ 再接＝同拍重复表现 ⇒ 非缺口",
    },
    "spr_nohu_seirei_01.png": {
        "label": "衬铃 · 主立绘（CG 垫图·设计内闲置）",
        "date": "2026-10-25",
        "basis": "`docs/06_美术需求/立绘接线审计单_三件_20261024.md` §九·一 (b)（主人裁定）",
        "why": "同拍**已由 CG 承担**（CG-87 `cg_nohu_highschool_reversal`）；"
               "该立绘活库全仓**零引用**（仅三表数据条目）⇒ 再接＝同拍重复表现 ⇒ 非缺口",
    },
}

# ── 「差分库存」名单（2026-10-25 主人裁 (c)）：已落位、无合规图位、**不是缺口也不批量接**
# ⛔ 匹配的是**资产名**（`_asset_of()` 解析出的真名），不是登记表文件名 ——
#    CD 类行的「文件名」是生图 prompt 名，直接拿它比对恒 False（判据 35kq）。
# ⛔ 这 22 张**不计入缺口**：理由＝`expr/` 整体接线率仅 40.4%，8 个主包角色整族 8 张 0%
#    ⇒ 差分库存是**规格库存**，为用而用＝违「美术自由增补」的本意
#    （前车：2026-10-23 自造 17 张图标被驳回）。
DIFF_STOCK = {
    # 主包 · 可接未接（主图在用，只差表情差分）
    "spr_kozuki_01_an", "spr_kozuki_01_cl", "spr_kozuki_01_co", "spr_kozuki_01_mk",
    "spr_kozuki_01_ne", "spr_kozuki_01_sm", "spr_kozuki_01_su", "spr_kozuki_01_ti",
    # nohu · 可接未接
    "spr_nohu_matsumushi_live_co", "spr_nohu_matsumushi_live_fe", "spr_nohu_matsumushi_live_sm",
    "spr_nohu_semiko_01_co", "spr_nohu_semiko_01_fe", "spr_nohu_semiko_01_sm",
    "spr_nohu_toi_01_co", "spr_nohu_toi_01_si", "spr_nohu_toi_01_ti",
    # nohu · 主图未用（连带）：主图 `spr_nohu_kozuki_01` 本体已进 IDLE_BY_DESIGN
    "spr_nohu_kozuki_01_an", "spr_nohu_kozuki_01_co", "spr_nohu_kozuki_01_fe",
    "spr_nohu_kozuki_01_su", "spr_nohu_kozuki_01_ti",
}

# ── 「真零挂点」名单（反对照锚点）：**必须保持红**，不许被别的桶吃掉
# ⛔ `bg_nohu_ruin_dusk` 是审计单 §六 的**反对照**（证明收集器没把一切都收进来），
#    一旦它被划进 idle/dup，§六 的证伪链就断了。
ZERO_MOUNT = {
    "bg_nohu_ruin_dusk",
}

# ⛔ 精确镜像 YYZA/game/images.rpy:20,29 —— 改那边必须同步这边
_EXTS = (".png", ".jpg", ".jpeg", ".webp")
_DIRS = ("", "cg/", "bg/", "spr/", "ui/")

# CG 包装显示名前缀（`systems/stage.rpy:714/774` 拼名）——扫挂点时须剥掉再比对。
# ⚠️ 增删这两个函数或改拼名规则 ⇒ 必须同步本表（否则 CG「有挂点」列会集体假黄）。
_WRAP_PREFIXES = ("frame_", "fit_")

# ── 引用收集射程（2026-10-24「立绘接线审计单_三件_20261024」§三 第一件）
# 排除探针件的规则**逐条镜像 .gitignore**，⛔ 不许按「以 _ 开头」一刀切：
#   .gitignore:63  `YYZA/game/_*.rpy`         ⇒ 仅 GAME **根层**、`_` 开头的 .rpy
#   .gitignore:74  `YYZA/game/**/*_probe.rpy` ⇒ **任意层**、`_probe.rpy` 结尾
#   .gitignore:78  `!YYZA/game/_voice_probe.rpy` ⇒ 反排除（全项目唯一定义 splashscreen，已入库）
# 另有 `systems/_test_state_machine.rpy` 已入库却**不匹配**上述两条 ⇒ 必须留在射程内。
# 实测（2026-10-24）：本规则排除集与 `git check-ignore --stdin` 真值逐项相等（35 vs 35）；
# 若按「_ 开头就跳」一刀切，会误排上面两个入库件。
# 为什么要排除：探针件不入库 ⇒ 纳入扫描 ⇒ refs 随机器变化 ⇒ `check_gen_drift` 换机恒红
# （与 load_ai_out() 头注同一条禁令；判据 35ra）。
_PROBE_VOICE_EXC = "_voice_probe.rpy"

# 消费形态正则（⛔ 标识符用显式字符类，不用 \w —— Python3 的 \w 吃汉字，判据 29d）
_RE_SCENE_SHOW = re.compile(r'^(scene|show)\s+([A-Za-z_][A-Za-z0-9_]*)')
_RE_FIT = re.compile(r'\bspr_fit(?:_alpha)?\(\s*"([A-Za-z0-9_]+)"')
_RE_ADD = re.compile(r'\badd\s+"([A-Za-z0-9_]+)"')
_RE_RENPY_SHOW = re.compile(r'\brenpy\.show\(\s*"([A-Za-z0-9_]+)"')
_RE_IMG_DECL = re.compile(r'^image\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*"([^"]+)"')
# 🔴 2026-10-29 补：`declare_cg_frame("src")` / `declare_cg_frame("src","alias",…)` /
#   `declare_cg_fit(…)` —— 函数式声明（走 renpy.image，⛔ 不是 `image X = "path"` 形态）。
#   g1=函数全名（用于判定拼 `frame_` 还是 `fit_`）；g2=源资产；g3=可选显式别名。
_RE_CG_WRAP = re.compile(
    r'\b(declare_cg_(?:frame|fit))\(\s*"([A-Za-z0-9_]+)"\s*(?:,\s*"([A-Za-z0-9_]+)")?')

_REFS_STAT = {}   # collect_refs() 填充，供 scope_selfcheck() 判「射程空转」（判据 35ny）


def _is_probe_rpy(rel):
    """是否 gitignore 的探针件。rel＝相对 YYZA/game 的路径（正/反斜杠均可）。"""
    p = rel.replace("\\", "/")
    base = p.rsplit("/", 1)[-1]
    if base == _PROBE_VOICE_EXC:
        return False
    if "/" not in p and base.startswith("_"):
        return True
    return base.endswith("_probe.rpy")


def _strip_comment(s):
    """剥行尾注释，只剥**引号外**的 `#`。

    调用方须先确认 `# in s`，否则不必付这个逐字符成本（判据 35mk：快是一等判据）。
    存在意义：`images_nohu_spr.rpy` 头注里写着 `spr_fit_alpha("spr_nohu_kikka_01")` 这类
    **说明性文字**；不剥会把注释里的旧名当成真挂点（假绿）。
    """
    q = None
    for i, ch in enumerate(s):
        if q:
            if ch == q:
                q = None
        elif ch in ('"', "'"):
            q = ch
        elif ch == "#":
            return s[:i]
    return s

B = "<!-- AUTO-ART-LEDGER-BEGIN -->"
E = "<!-- AUTO-ART-LEDGER-END -->"

PKG_MAIN = os.path.join(ROOT, "docs", "06_美术需求", "有翼之暗_外发AI绘图说明包_20261018.md")
PKG_MISHU = os.path.join(ROOT, "docs", "06_美术需求", "密室庄_外发AI绘图说明包_20261018.md")
PKG_CROW = os.path.join(ROOT, "docs", "06_美术需求", "鸦DLC_野户村篇_外发AI绘图说明包_20261013.md")

# ---------------------------------------------------------------- 条目登记（唯一事实源）
# 格式：(组名, 所属包, 类别, [资产名...])
# 来源：① 主包 §3.1~§3.5 规格表 ② 密室庄包 §一 场景清单 ③ 鸦包 §3.1~§3.3 ＋ §4.1~§4.8
GROUPS = [
    ("甲 · 绘本案件实景 BG（9 张）", "主包", "BG", [
        "bg_mephisto_corridor_4f", "bg_mephisto_prep_room", "bg_mephisto_office_1f",
        "bg_mephisto_classroom", "bg_mephisto_corridor_quake", "bg_mephisto_stairwell",
        "bg_mephisto_prep_room_day", "bg_mephisto_roof", "bg_mephisto_school_gate"]),
    ("乙 · 案发现场 CG（余 3 张）", "主包", "CG", [
        "cg_hisae_scene", "cg_ossuary_body", "cg_arima_hatstand"]),
    ("丙 · 麦卡托登场 CG（余 7 帧）", "主包", "CG", [
        "cg_makkato_arrive_04", "cg_makkato_arrive_05", "cg_makkato_arrive_06",
        "cg_makkato_arrive_07", "cg_makkato_arrive_08", "cg_makkato_arrive_09",
        "cg_makkato_arrive_10"]),
    ("丁 · 日纱房间 BG（1 张）", "主包", "BG", ["bg_hisae_room"]),
    ("戊 · UI 切图（12 项）", "主包", "UI", [
        "ui_chapter_bg", "ui_check", "ui_confirm_panel", "ui_genealogy_panel",
        "ui_history_panel", "ui_name_box", "ui_timeline_panel", "ui_pref_panel",
        "ui_scrollbar", "ui_slider", "ui_slot", "ui_bar"]),
    # 🔴 己组订正（2026-10-24）：本组系并行会话 §七百七十「5 处 BG Solid 缺口」登记，
    #   经双轨复算证伪——5 名全部有真图且已接线（显式 `image` 声明覆盖 declare_image
    #   占位；验收只查同名文件 ⇒ 假缺口）。组名带核验标注，状态列由 on_disk() 现算
    # （✅ 已做好）；完整证据见看板 §七百七十·七 订正节。
    ("己 · 探索玩法场景 BG（5 张）✅2026-10-24 核验：非缺口（假缺口订正，见看板 §七百七十·七）", "主包", "BG", [
        "bg_hall", "bg_ito_room", "bg_arima_room",
        "bg_hell_gate_exterior", "bg_rose_pergola"]),
    ("B 组 · 新绘 CG（7 张）", "密室庄包", "CG", [
        "cg_manor_cement_pour", "cg_manor_manuscript", "cg_manor_crack_light",
        "cg_manor_paper_name", "cg_manor_sealed_final", "cg_manor_kitchen_night",
        "cg_manor_stairs_corridor"]),
    ("C 组 · 新绘 BG（3 张）", "密室庄包", "BG", [
        "bg_manor_study", "bg_manor_stairwell", "bg_manor_living_night_final"]),
    ("A 组 · 核心 BG（13 张）", "鸦DLC包", "BG", [
        "bg_nohu_village", "bg_nohu_road_end", "bg_nohu_village_in",
        "bg_nohu_heron_pond", "bg_nohu_river", "bg_nohu_senbon",
        "bg_nohu_backyard", "bg_nohu_storehouse", "bg_nohu_attic",
        "bg_nohu_old_well", "bg_nohu_ruin", "bg_nohu_ruin_well",
        "bg_nohu_palace"]),
    ("B 组 · 时段／天气差分（9 张）", "鸦DLC包", "BG", [
        "bg_nohu_village_night", "bg_nohu_heron_pond_dusk", "bg_nohu_heron_pond_rain",
        "bg_nohu_backyard_night", "bg_nohu_palace_dusk", "bg_nohu_river_dusk",
        "bg_nohu_river_rain", "bg_nohu_ruin_dusk", "bg_nohu_senbon_rain"]),
    ("C 组 · 场景扩展（18 张）", "鸦DLC包", "BG", [
        "bg_nohu_senbon_room", "bg_nohu_senbon_kitchen", "bg_nohu_senbon_veranda",
        "bg_nohu_senbon_living_ruin", "bg_nohu_ruin_lab", "bg_nohu_ruin_kitchen",
        "bg_nohu_palace_corridor", "bg_nohu_palace_naiden", "bg_nohu_palace_courtyard",
        "bg_nohu_palace_stairs", "bg_nohu_kamiyashiro_stage", "bg_nohu_mountain_path",
        "bg_nohu_kouyou_road", "bg_nohu_kasumi", "bg_nohu_himatsuri",
        "bg_nohu_well_bottom", "bg_nohu_gate_wrongroom", "bg_nohu_sakura_riverbank"]),
    # 2026-10-21 P1/P2 立项外发 BG（投喂单 `docs/06_美术需求/鸦DLC_P1P2_外发投喂单_20261020.md`）：
    #   BG⑧（W-D06）＋ P1/P2 新定的 9 张 BG（BG③④⑤⑥⑦⑨⑩⑪⑬）；
    #   ⛔ 只登记**盘上无图、已定交付名**的条目（资产名⛔ 不带扩展名 —— `on_disk()` 按
    #   `_DIRS × _EXTS` 拼名，带 `.jpg` 会永远匹配不到真图）⇒ 回图后该行自动由「⏳ 缺」
    #   变「✅ 已做好」（判据同 §1.1 三档口径）。
    #   命名事实源＝`docs/06_美术需求/美术缺口立项表_20261018.md` §四.2（P1/P2 排产跟踪表）
    #   ＋ P1/P2 投喂单各卡「交付名」行；母本＝`docs/06_美术需求/鸦DLC_野户村篇_外发AI绘图说明包_20261013.md` §5.1 扩展表。
    #   ⛔ BG⑫ 复用既有 `bg_nohu_kasumi`（母本 C14 同一拍点）⇒ 已登记在 C 组，⛔ 不在此重复登记。
    #   2026-10-24 补卡 BG⑭（缺口 W-D44 · L6269）⇒ +2 个资产条目：主图 ＋ `_dusk` 黄昏差分
    #   （差分＝ch16:1164 图位连续性新增〔35mz〕，两个文件、两个落点名 ⇒ 逐文件登记，
    #     ⛔ 不合并成 1 条——本表的计数单位是「盘上文件」，合并会让 `on_disk()` 漏核一张）。
    ("D 组 · P1/P2 立项外发 BG（12 张）", "鸦DLC包", "BG", [
        "bg_nohu_palace_far",
        "bg_nohu_ruin_snow",
        "bg_nohu_slatted_room",
        "bg_nohu_east_hill_house",
        "bg_nohu_dorm_exterior",
        "bg_nohu_senbon_room_winter",
        "bg_nohu_mask_corridor",
        "bg_nohu_rock_garden",
        "bg_nohu_palace_clock",
        "bg_nohu_ruin_door_rain",
        "bg_nohu_south_ruin_mansion",       # BG⑭ 主图（W-D44 · L6269 · 挂 nohu_ch16.rpy:1149）
        "bg_nohu_south_ruin_mansion_dusk",  # BG⑭ dusk 黄昏差分（挂 nohu_ch16.rpy:1164）
    ]),
]

# 鸦包 CG 段（CG-01~CG-95 ＋ 补卡 CG-96）：卡号 → `cg_` 资产名的映射由
# `design/art-bible/cg_鸦DLC_资产映射表.csv`（生成器 tools/gen_cg_map.py）给出
# ⇒ 本器据此**逐卡**核盘，不再只能「按文件核总数」。
CROW_CG_TOTAL = 96  # 母本 95 张 ＋ 2026-10-24 补卡 CG-96（无 CSV 时的兜底值）
CG_MAP = os.path.join(ROOT, "design", "art-bible", "cg_鸦DLC_资产映射表.csv")


def load_cg_map():
    """读 CG 映射表：返回 [(卡号, 标题, 依据L, 资产名, 状态, 上屏挂点, 备注)]。

    ⛔ 该 CSV 由 tools/gen_cg_map.py 生成；本器只读，不写。
    """
    if not os.path.exists(CG_MAP):
        return []
    import csv as _csv
    with io.open(CG_MAP, "r", encoding="utf-8", newline="") as f:
        rows = list(_csv.reader(f))
    return [tuple(r) for r in rows[1:] if r]


def load_ai_out():
    """读 AI 出图真机产物登记表（`design/art-bible/AI出图产物登记.csv`）。

    返回 [(批次, 文件名, 宽, 高, 字节, 生成时间, 去水印版, 用途, 状态)]，表不存在 ⇒ []。
    ⛔ 只读登记表，**不现算盘上在位**：盘上有没有这张图属本地态，写进入库产物会让
       漂移门禁随机器变红（设计说明见 tools/scan_ai_out.py 头注）。
    """
    if not os.path.exists(AI_CSV):
        return []
    import csv as _csv
    with io.open(AI_CSV, "r", encoding="utf-8-sig", newline="") as f:
        rdr = _csv.DictReader(f)
        out = []
        for r in rdr:
            out.append((r.get("批次", ""), r.get("文件名", ""), r.get("宽", ""),
                        r.get("高", ""), r.get("字节", ""), r.get("生成时间", ""),
                        r.get("去水印版", ""), r.get("用途", ""), r.get("状态", "")))
    return out


_RE_IMG_PATH = re.compile(r"images/[A-Za-z0-9_/]*?([A-Za-z0-9_]+)\.(?:jpg|jpeg|png)", re.I)
_RE_ASSET_PFX = re.compile(r"^(spr|bg|cg|vfx|ui)_")
_IMG_SUBDIRS = ("spr", "spr/expr", "spr/cl", "bg", "cg", "ui")


def _asset_of(r):
    """登记行 → 真实资产名（image tag 形态，无扩展名）。

    ⚠️ 2026-10-25（审计单 §五 实测坑）：`文件名`列对 CD 类行是**生图 prompt 名**
    （`A_shallow_pothole_on_a_mountai_2026-10-22T11-07-30.png`），直接拿它查 refs 恒 False
    ⇒ 11 行 land 全被误判「零引用」。规范资产名有两条来源：
      ① 文件名本身带 `spr_`/`bg_`/`cg_` 前缀 ⇒ 取 stem；
      ② 否则从「状态」或「用途」列抓 `images/…/STEM.ext`。
    ⛔ 判「未接线」前必须先跑通这一层，否则数字全是假的（判据 35kq）。
    """
    stem = os.path.splitext((r[1] or "").strip())[0]
    if _RE_ASSET_PFX.match(stem):
        return stem
    for col in ((r[8] or ""), (r[7] or "")):
        m = _RE_IMG_PATH.search(col)
        if m:
            return m.group(1)
    return ""


def _image_file(name):
    """资产名 → 盘上真图路径（找不到返回 ""）。"""
    if not name:
        return ""
    for sub in _IMG_SUBDIRS:
        for ext in (".png", ".jpg", ".jpeg"):
            p = os.path.join(GAME, "images", sub.replace("/", os.sep), name + ext)
            if os.path.exists(p):
                return p
    return ""


def build_dup_index(ai):
    """找「字节完全相同」的资产组 ⇒ {资产名: [同图资产名…]}，用于判「冗余交付」。

    用途：区分「冗余交付」（同图多份，不接不算缺口）与「真未接线」——判据 35lf 的机器化。
    规则：**同一 md5 组里只保留 1 份作为基准**，其余全算冗余（dup）：
      · 组内有在用的份 ⇒ 用的是「在用份」，其余标 dup（在用份本身归 up，不进本索引）；
      · 组内全零引用   ⇒ 按字典序保留第一份（实测＝主图／造型基准）归 stock，其余标 dup。
    ⚠️ 2026-10-25 首版写错过：只标「组内至少一方在 refs」的组 ⇒ `spr_nohu_kozuki_01`
       三连图（全零引用）一个 dup 都没标出来。⛔ 判据条件写窄了等于假绿。
    ⚠️ 性能（判据 35mk）：先按**文件字节数**分组，只在同字节数组内算 md5。
       全量 md5 对 383 行要数秒；实测同字节数组极少 ⇒ 毫秒级（总 0.3s）。
    """
    import hashlib
    by_size = {}
    path_of = {}
    for r in ai:
        a = _asset_of(r)
        if not a or a in path_of:
            continue
        p = _image_file(a)
        if not p:
            continue
        path_of[a] = p
        by_size.setdefault(os.path.getsize(p), []).append(a)

    out = {}
    for names in by_size.values():
        if len(names) < 2:
            continue
        by_hash = {}
        for a in names:
            with open(path_of[a], "rb") as f:
                h = hashlib.md5(f.read()).hexdigest()
            by_hash.setdefault(h, []).append(a)
        for same in by_hash.values():
            if len(same) < 2:
                continue
            same = sorted(same)
            keep = [x for x in same if x in _REFS]
            baseline = keep if keep else same[:1]
            for a in same:
                if a in baseline:
                    continue
                out[a] = sorted(x for x in same if x != a)
    return out


def ai_bucket(r):
    """AI 登记行 → 计数桶（up 已上屏／stock 已落位未接线／dup 冗余交付／idle 设计内闲置／land／archive）。

    ⚠️ **idle 判定必须排在最前**：CSV 的「状态」列是**人工追加**的多行事实串，
    同一张图会有多行（原始落盘＋白边手术 v2 原地覆盖…）。实测坑：白边手术那行写着
    「✅ 已上位（…尺寸/挂点不变）」，而该图**零挂点** ⇒ 按字串判会把它算进「已上屏」
    ＝假绿（判据 35pd／35kb 同族）。裁定不接的图一律归 idle，⛔ 不看字串。

    🔴 2026-10-25 改（审计单 §五 第三件）：`up` 不再只认状态串，**必须同时 refs 命中**。
    理由＝「已上位（白边手术 v2 原地覆盖，尺寸/挂点不变）」这句里的「挂点不变」指的是
    「图上没改动挂点坐标」，**不是**「有挂点」。实测 222 行称已上位里 26 张零引用（假绿 12%）。
    改判后：
      · 状态串称已上位 ＋ refs 命中            ⇒ up（真上屏）
      · 状态串称已上位 ＋ 零引用 ＋ 有同图在用 ⇒ dup（冗余交付，⛔ 不计缺口）
      · 状态串称已上位 ＋ 零引用 ＋ 无同图     ⇒ stock（已落位未接线，逐条见审计单 §五）
    ⛔ `stock` 不是缺口也不等于可接：`expr/` 整体接线率仅 40.4%，绝大多数是规格库存。
    """
    name = (r[1] or "").strip()
    status = r[8] or ""
    if name in IDLE_BY_DESIGN:
        return "idle"
    if "已上位" in status:
        asset = _asset_of(r)
        if asset and asset in _REFS:
            return "up"
        if asset and asset in _DUP_STOCK:
            return "dup"
        # 🔴 2026-10-25 拆桶（主人裁 (c)）：`stock` 一刀切把两种性质不同的东西混在一起 ——
        #   ① 差分库存（22 张）：已落位、无合规图位，**不是缺口**；
        #   ② 真零挂点（`bg_nohu_ruin_dusk`）：审计单 §六 的**反对照锚点**，必须保持红。
        #    ⛔ 反对照必须单独成桶：一旦被并进 idle/diffstock，§六 的证伪链就断了。
        if asset and asset in ZERO_MOUNT:
            return "zero"
        if asset and asset in DIFF_STOCK:
            return "diffstock"
        return "stock"
    if "已回图" in status:
        return "land"
    return "archive"


def read(path):
    with open(path, "rb") as f:
        raw = f.read()
    return raw.decode("utf-8").replace("\r\n", "\n")


def write(path, text):
    """安全写盘：走 tools/wb_io.py 的 write_checked（备份 → 原子写 → 强制校验 → 失败回滚）。"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import wb_io
    wb_io.write_checked(path, text, eol="\n", backup_tag="artledger")


def on_disk(name, declared_paths=None):
    """真图解析（双轨，镜像 Ren'Py 运行期语义；⛔ 2026-10-24 修假缺口事故）：

    ① 显式路径或静态 Transform 声明 ⇒ 以**声明指向的文件**为准（后声明者胜）。
       `images.rpy`(offset −4) 的 `declare_image` 查不到同名文件时落 Solid 占位，
       但 `images_bg.rpy`(offset 0) 的显式声明**后到覆盖** ⇒ 运行期玩家看到真图。
       只查同名文件会把这类判成「⏳ 缺」（实证：`bg_hall` 等 5 名，见看板 §七百七十·七）。
       声明指向的文件不在盘 ⇒ 报缺（⛔ **不回落同名**——Ren'Py 加载的是声明那条）。
    ② 无显式声明 ⇒ 回落 declare_image 口径（`_DIRS × _EXTS` 同名扫描）。
    """
    if declared_paths and name in declared_paths:
        rel = declared_paths[name]
        p = os.path.join(GAME, rel.replace("/", os.sep))
        if os.path.exists(p):
            # 显示口径统一：剥掉声明路径的 "images/" 前缀 ⇒ 与同名扫描列格式一致
            # （`bg/x.jpg` ⟷ `images/bg/x.jpg` 混显会误导「两个落点」，判据 35lz 族）
            return rel[len("images/"):] if rel.startswith("images/") else rel
        return None
    for d in _DIRS:
        for e in _EXTS:
            rel = "%s%s%s" % (d, name, e)
            if os.path.exists(os.path.join(IMG, rel)):
                return rel
    return None


def collect_declared():
    """收集全项目已声明的 image 名，区分「文件型」与「合成／非文件型」。

    返回 (all_names, file_backed, declared_paths)
      · 文件型：字符串路径，或首个参数为字符串路径的静态 Transform。
      · 合成型：`image X = Composite(...)` / ATL / Solid(...) 等 ⇒ ⛔ 判「缺」时须排除
      · declared_paths：文件型 name → 声明指向的相对路径（供 `on_disk()` 双轨解析①）。
        ⛔ 2026-10-24 修（假缺口事故）：原 `on_disk()` 只按 declare_image 口径查
        **同名文件**，漏掉 `images_bg.rpy`(offset 0) 显式声明对 `images.rpy`
        (offset −4) Solid 占位的**覆盖** ⇒ `bg_hall` 等 5 名被误判「⏳ 缺」
        （双轨复算实证：探索场景 14 地点 14/14 有图）。判「后声明者胜」＝镜像
        Ren'Py 同 offset 后到覆盖语义；⚠️ os.walk 顺序随文件系统变动 ⇒
        **必须 sorted** 保确定性，否则产物随机器漂移（35nb 族）。
    """
    all_names, file_backed = set(), set()
    declared_paths, decl_order = {}, {}
    rpys = []
    for root, _, files in os.walk(GAME):
        for fn in files:
            if fn.endswith(".rpy"):
                rpys.append(os.path.join(root, fn))
    for fidx, fp in enumerate(sorted(rpys)):
        t = read(fp)
        for m in re.finditer(r'^\s*image\s+([A-Za-z_][A-Za-z0-9_ ]*?)\s*=\s*(.+?)\s*$', t, re.M):
            nm = m.group(1).strip()
            rhs = m.group(2)
            all_names.add(nm)
            # A static single-image Transform still loads its literal child.
            q = re.match(r"""^(?:Transform\(\s*)?(["'])([^"']+)\1(?=\s*(?:[,\)#]|$))""", rhs)
            if q:
                file_backed.add(nm)
                key = (fidx, m.start())
                if nm not in decl_order or key > decl_order[nm]:
                    decl_order[nm] = key
                    declared_paths[nm] = q.group(2)
        for m in re.finditer(r'declare_image\(\s*["\']([^"\']+)["\']', t):
            all_names.add(m.group(1))
        for m in re.finditer(r'renpy\.image\(\s*["\']([^"\']+)["\']', t):
            all_names.add(m.group(1))
        for m in re.finditer(r'for\s+\w+\s+in\s*\((.*?)\)\s*:', t, re.S):
            for q in re.findall(r'["\']([^"\']+)["\']', m.group(1)):
                all_names.add(q)
    return all_names, file_backed, declared_paths


def collect_refs():
    """收集剧本/屏幕对 image tag 的实际引用（六种消费形态，见下注）。

    ⚠️ 2026-10-24 补（动态挂点盲区）：探索场景屏走**变量式动态显示**
    （`screens/estate_scene_screen.rpy:54-61` `$ _bg = estate_scene_bg(_pid)` → `add _bg`）
    ⇒ 字面 scene/show 扫不到这 14 个地点 BG ⇒ 补析 `data/estate_scene.rpy` 的
    `ESTATE_SCENE_BG` 值（二周目异变同源 `systems/week.rpy:get_week2_bg()`，⛔ 不另登记）。

    ⚠️ 2026-10-24 补（**射程缺口**，见「立绘接线审计单_三件_20261024」§三）：原实现只认字面
    `scene/show <tag>`，实测漏三种**真实**消费形态，且每种漏法后果不同：

      b) `spr_fit_alpha("名")`（340 处）／`spr_fit("名")`（1 处）—— 131 个去重名。
         立绘**全靠这种写法挂**：`show expression spr_fit_alpha("spr_nohu_xxx") as …`。
         漏了 ⇒ 立绘整体被判「零挂点」⇒ 台账 🟡 假黄的主因。
      d) `add "名"`（screen 内，实测 5 处，全是 bg_）—— 立绘 0 处，留着防将来 screen 化。
      f) `renpy.show("字面tag")`（全仓 18 处，扣除注释行与探针件后 8 个去重名：
         `cg_silhouette_spire_night_r08`／`vfx_*` 五个／`contradiction_hint_edge`／`mm_nameplate`）。
         这三个 consumer 族**都不查台账**（GROUPS 与 cg_map 只含 bg_／cg_ 的鸦 DLC 名），
         但漏了它们射程就不完整 ⇒ 一并收。⛔ 变量式 `renpy.show(tag)` 仍属盲区（§五 e 类）。
      c) `image <tag> = "images/…/STEM.ext"`（1319 条）⇒ 只做**反向传播**，⛔ 不把声明当引用。
         理由：1319 条里 **1289 条 tag==STEM**（声明即自证）。收进来等于「有声明＝已接线」，
         会把零挂点资产洗成绿（判据 35jg：假阳假阴同批看）。真正改过名的只有 30 条，
         其中被 a/b/d 消费命中的 13 条才需要这一跳（实测 c_back=13）。

    ⛔ 排除探针件（规则见 `_is_probe_rpy`）：探针件不入库，纳入扫描 ⇒ refs 随机器变化。
       实测 `spr_nohu_tatsuto_01` 主图 2 处挂点里 1 处来自 `_probe_spr_wire.rpy:56`，
       排除后真实生产挂点只剩 `nohu_ch14.rpy:415` 一处。

    射程统计写入 `_REFS_STAT`，由 `scope_selfcheck()` 断言「射程空转」（判据 35ny）。
    """
    out = set()
    decls = []
    st = {"files": 0, "excluded": 0, "a": 0, "b": 0, "d": 0, "f": 0,
          "c_decl": 0, "c_renamed": 0, "c_back": 0, "estate": 0, "total": 0}
    for root, _, files in os.walk(GAME):
        for fn in files:
            if not fn.endswith(".rpy"):
                continue
            full = os.path.join(root, fn)
            if _is_probe_rpy(os.path.relpath(full, GAME)):
                st["excluded"] += 1
                continue
            st["files"] += 1
            for ln in read(full).splitlines():
                s = ln.strip()
                if not s or s.startswith("#"):
                    continue
                if "#" in s:
                    s = _strip_comment(s)
                m = _RE_IMG_DECL.match(s)
                if m:
                    # c) 只登记映射，不当引用（tag==STEM 的自证循环下面统一滤掉）
                    decls.append((m.group(1),
                                  os.path.splitext(os.path.basename(m.group(2)))[0]))
                    continue
                # c2) 🔴 2026-10-29 补：**函数式别名声明**（假黄实证 CG-17，详见本文件头注）
                #   只补采集面 ⇒ 交给下面 c) 的 `t2s`/`back` 别名反向传播，⛔ 别处不动。
                m = _RE_CG_WRAP.match(s)
                if m:
                    _fn, _src, _alias = m.group(1), m.group(2), m.group(3)
                    _pre = "frame_" if _fn == "declare_cg_frame" else "fit_"
                    decls.append((_alias if _alias else (_pre + _src), _src))
                    continue
                if not s.startswith("$"):
                    m = _RE_SCENE_SHOW.match(s)
                    if m:
                        tag = m.group(2)
                        out.add(tag)
                        st["a"] += 1
                        # 🔴 2026-10-24 补（**包装显示名**，实测假黄事故）：竖幅 CG 改走
                        #    「方案 B 侧边哥特边框」/「方案 A 模糊放大填充」后，剧本写的不再是
                        #    `scene cg_xxx`，而是 `scene frame_cg_xxx`／`scene fit_cg_xxx`
                        #    ——名字由 `declare_cg_frame`/`declare_cg_fit` 拼：
                        #    `systems/stage.rpy:714 "fit_" + src_name`、`:774 "frame_" + src_name`。
                        #    ⛔ 不剥前缀 ⇒ 该 CG 被判「零挂点·🟡 在位未接线」（假黄）；
                        #    实测同批 8 张 CG 中招（cg_nohu_kiss／semiko_rabbit／toi_entry／
                        #    kimono_sleeve／doll_vs_semiko／doll_candle／matsumushi_moon／
                        #    cg_nohu_mercator）。剥了才是真挂点（判据 35qu 族：在位≠被引用≠看得见）。
                        for _p in _WRAP_PREFIXES:
                            if tag.startswith(_p):
                                out.add(tag[len(_p):])
                for mm in _RE_FIT.finditer(s):
                    out.add(mm.group(1))
                    st["b"] += 1
                for mm in _RE_ADD.finditer(s):
                    out.add(mm.group(1))
                    st["d"] += 1
                for mm in _RE_RENPY_SHOW.finditer(s):
                    out.add(mm.group(1))
                    st["f"] += 1
    # estate 动态 BG（`screens/estate_scene_screen.rpy:54-61` 走 `$ _bg = estate_scene_bg(_pid)`
    #   → `add _bg`，字面 scene/show 扫不到）——🔴 2026-10-25 修**顺序 bug**：
    #   旧实现把本段放在 c) 别名反向**之后**，而别名传播只扫当时的 `out`
    #   ⇒ estate 值永远赶不上这一跳（判据 35nw：静态门禁先建作用域模型，再比先后）。
    #   实证：`images_bg.rpy:544 image bg_ito_room = "images/bg/bg_room_ito_study.jpg"`
    #   而仅有的消费方全是 estate／investigation 的**变量式**（`estate_scene.rpy:38
    #   "ito_room": "bg_ito_room"`）⇒ `bg_room_ito_study` 被判「零挂点」＝假黄。
    es = os.path.join(GAME, "data", "estate_scene.rpy")
    if os.path.exists(es):
        t = read(es)
        m = re.search(r"define ESTATE_SCENE_BG = \{(.*?)\n\}", t, re.S)
        if m:
            ev = {v for _k, v in re.findall(r'"([^"]+)":\s*"([^"]+)"', m.group(1))}
            out |= ev
            st["estate"] = len(ev)
    # c) 别名反向：仅 tag != STEM（真正改过名）才映射；tag == STEM 属自证循环，⛔ 不收
    t2s = {t: s for t, s in decls if t != s}
    back = {t2s[t] for t in out if t in t2s}
    out |= back
    st.update(c_decl=len(decls), c_renamed=len(t2s), c_back=len(back), total=len(out))
    _REFS_STAT.clear()
    _REFS_STAT.update(st)
    return out


def scan_cg_actual():
    """扫描盘上 cg_nohu_* 实况（鸦包 CG 段的真实交付面）。

    ⚠️ 为何单列：鸦包 CG 段卡片（CG-01~CG-95）内**只给编号＋Prompt、未给 `cg_` 资产名**
    ⇒ 无法把盘上文件对应回编号 ⇒ ⛔ 不能并入 §三 逐条表（否则编号与文件对不上＝双事实源漂移）。
    ⇒ 这里按「盘上实际有什么、有没有接线」如实登记，供主人核「回了多少、还差多少」。
    """
    cgdir = os.path.join(IMG, "cg")
    if not os.path.exists(cgdir):
        return []
    out = []
    for fn in sorted(os.listdir(cgdir)):
        if not fn.startswith("cg_nohu_"):
            continue
        n = fn.rsplit(".", 1)[0]
        dec = n in _DECLARED
        rf = n in _REFS
        if dec and rf:
            st = "✅ 已做好"
        elif dec or rf:
            st = "🟡 在位未接线"
        else:
            st = "🟡 在位未接线（未声明且零挂点）"
        out.append((n, dec, rf, st))
    return out


def gallery_ids():
    g = os.path.join(GAME, "systems", "gallery.rpy")
    if not os.path.exists(g):
        return set()
    txt = read(g)
    if "CG_CATALOG = {" not in txt:
        return set()
    seg = txt.split("CG_CATALOG = {", 1)[1]
    return set(re.findall(r'["\']([a-z0-9_]+)["\']\s*:', seg))


# ---------------------------------------------------------------- 生成整份台账

def render(declared, file_backed, refs, gal, cg_scan=None, cg_map=None, ai=None,
           declared_paths=None):
    tally = {"done": 0, "loose": 0, "miss": 0}
    by_pkg = {}
    sec_rows = {}

    for gname, pkg, kind, names in GROUPS:
        rows = []
        for n in names:
            path = on_disk(n, declared_paths)
            dec = n in declared
            ref = n in refs
            if path and dec and ref:
                st = "✅ 已做好"
                tally["done"] += 1
            elif path:
                st = "🟡 在位未接线"
                tally["loose"] += 1
            else:
                st = "⏳ 缺"
                tally["miss"] += 1
            gal_mark = ("✅" if n in gal else "❌") if kind == "CG" else "—"
            rows.append("| `%s` | %s | %s | %s | %s | %s | %s |" % (
                n, kind,
                "`%s`" % path if path else "—",
                "✅" if dec else "❌",
                "✅" if ref else "❌",
                gal_mark, st))
            d = by_pkg.setdefault(pkg, {"done": 0, "loose": 0, "miss": 0})
            d["done" if st.startswith("✅") else ("loose" if st.startswith("🟡") else "miss")] += 1
        sec_rows[gname] = rows

    total = sum(tally.values())
    asset_total = sum(len(g[3]) for g in GROUPS)

    L = []
    A = L.append

    A("# 《有翼之暗》美术需求与外发包总台账 · 2026-10-20")
    A("")
    A("> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）")
    A("> 🔗 **关联**：`docs/00_看板与总览/有翼之暗_开发要求_20261010.md` §〇 美术准则 ｜ "
      "`docs/06_美术需求/美术缺口立项表_20261018.md`（条目编号 W-D##／W-M##）")
    A("")
    A("> 🔴 **本文件由 `tools/gen_art_ledger.py` 全量生成**（幂等）⇒ ⛔ 手改会在下次重跑时被覆盖。")
    A("> 要改内容 ⇒ 改生成器里的 `GROUPS` 条目登记，再跑一次。")
    A("")
    A("---")
    A("")

    # ---- §一 三包总表
    A("## 一、三包总表（需求都登记在哪）")
    A("")
    A("> 主人 m10674 裁定：「密室庄美术单独一个包，有翼之暗单独一个，鸦 dlc 一个」"
      "⇒ **三包各自独立发包，⛔ 不混包**（画风锚点／时代设定／世界观不同）。")
    A("")
    A("| 包 | 发包件 | 条目数 | 发包状态 |")
    A("|---|---|---:|---|")

    # 鸦包 CG 现况（逐卡口径；⛔ 不手抄数——读 cg_鸦DLC_资产映射表.csv 现算，
    #   与下文 §1.1「鸦 DLC · CG 逐卡核盘」行同源；2026-10-22 把 10-20 的硬编码
    #   旧数「盘上 51 张（44 在用／7 待接线）」改为现算——那 7 张已由批 A 补接）
    _cg_total = len(cg_map) if cg_map else CROW_CG_TOTAL
    # ➖不出CG：卡存在、但工程裁定由别的资产（可为 BG）承担 ⇒ ⛔ 既不进「已回图」，
    # 也⛔ 不进「待出图」（否则会被当成缺口去外发，白烧一次出图）。
    # 档名由 gen_cg_map.py 的 NO_CG 给出，此处按**精确串**匹配
    # （⛔ 别用「含『已回图』子串」这类判定——档名已刻意避开该子串，就是为了不被误计）。
    _cg_nocg = (sum(1 for r in cg_map if len(r) > 4 and r[4] == "➖不出CG")
                if cg_map else 0)
    _cg_back = (sum(1 for r in cg_map
                    if len(r) > 4 and r[4] == "✅已回图")
                if cg_map else 0)
    _cg_todo = _cg_total - _cg_back - _cg_nocg
    _cgdir = os.path.join(IMG, "cg")
    _cg_files = (len([f for f in os.listdir(_cgdir) if f.startswith("cg_nohu")])
                 if os.path.isdir(_cgdir) else 0)

    # 2026-10-24 订正：并行会话加「己」组时漏改本串（仍写 32）⇒ 补「己 5」＝37，
    # 与 §1.1 表现算对齐（手抄即漂移，判据 35nb 族）。
    pkg_rows = [
        ("《有翼之暗》主包", "`docs/06_美术需求/有翼之暗_外发AI绘图说明包_20261018.md`",
         "甲 9 ＋ 乙 3 ＋ 丙 7 ＋ 丁 1 ＋ 戊 12 ＋ 己 5 ＝ **37**", "🆕 已建立 · 待交付"),
        ("密室庄包", "`docs/06_美术需求/密室庄_外发AI绘图说明包_20261018.md`",
         "B 组 CG 7 ＋ C 组 BG 3 ＝ **10**（＋ A 组立绘挂接 8 点＝零新绘 ✅ 已落地）",
         "🆕 已建立 · **待外发**（投喂单已生成）"),
        ("《鸦》DLC 包", "`docs/06_美术需求/鸦DLC_野户村篇_外发AI绘图说明包_20261013.md`",
         "bg 43 ＋ CG %d ＋ 立绘 ~26" % _cg_total,
         "✅ 既有 · 🟢 **部分已交付**：bg 43 张全在位且已接线（i2i 重制落位）；"
         "CG 逐卡口径＝✅已回图 %d（含 CG-71/76/89 三张复用既有）／⏳待出图 %d%s；"
         "盘上 %d 个 `cg_nohu_*` 文件全部在用（10-20 批 A 补接 7 张后零待接线；"
         "2026-10-22 全盘核验：待出图均不在盘）。⛔ 已回盘部分**不得重复外发**"
         % (_cg_back, _cg_todo,
            ("／➖不出CG %d" % _cg_nocg) if _cg_nocg else "",
            _cg_files)),
    ]
    for r in pkg_rows:
        A("| %s | %s | %s | %s |" % r)
    A("")
    A("### 1.1 可机器判定的资产条目：%d 张" % asset_total)
    A("")
    A("| 所属包 | 组数 | 条目 | ✅ 已做好 | 🟡 在位未接线 | ⏳ 缺 |")
    A("|---|---|---:|---:|---:|---:|")
    for pkg in ("主包", "密室庄包", "鸦DLC包"):
        gs = [g for g in GROUPS if g[1] == pkg]
        d = by_pkg.get(pkg, {"done": 0, "loose": 0, "miss": 0})
        A("| **%s** | %d | %d | %d | %d | %d |" % (
            pkg, len(gs), sum(len(g[3]) for g in gs),
            d["done"], d["loose"], d["miss"]))
    A("| **合计** | %d | **%d** | **%d** | **%d** | **%d** |" % (
        len(GROUPS), asset_total, tally["done"], tally["loose"], tally["miss"]))
    A("")
    A("> ✅ **鸦包 CG 段（CG-01 ~ CG-96）已有卡号 → `cg_` 资产名映射表**"
      "（`design/art-bible/cg_鸦DLC_资产映射表.csv`，由 `tools/gen_cg_map.py` 生成）"
      "⇒ 可**逐卡**核盘，见 §四。")
    A("")
    if cg_map:
        m_hit = sum(1 for r in cg_map if on_disk(r[3], declared_paths))
        A("| **鸦 DLC · CG 逐卡核盘** | — | %d | %d | %d | %d |" % (
            len(cg_map), m_hit, len(cg_map) - m_hit, 0))
    elif cg_scan:
        n_done = sum(1 for r in cg_scan if r[3].startswith("✅"))
        A("| **鸦 DLC · CG 盘上实况** | — | %d | %d | %d | %d |" % (
            len(cg_scan), n_done, len(cg_scan) - n_done, 0))
    A("")
    A("> 📌 读法：**上表 §1.1 是「发包条目」**（按三个外发包逐条登记）；"
      "**§四是「鸦包 CG 逐卡核盘」**（卡号 ↔ 资产名 ↔ 盘上实况）。"
      "两者是**两套口径**（发包条目数 vs 逐卡回图数）⇒ ⛔ 不可混加。")
    A("")
    A("---")
    A("")

    # ---- §二 状态口径
    A("## 二、三档状态怎么判")
    A("")
    A("| 档位 | 判据 | 意味着 |")
    A("|---|---|---|")
    A("| ✅ **已做好** | 盘上有真图 **且** 已 `image` 声明 **且** 代码里有 `scene`/`show` 挂点 | 真正上屏、玩家看得到 |")
    A("| 🟡 **在位未接线** | 盘上有真图，但**未声明**或**零挂点** | ⚠️ 「图在磁盘、全库零引用」缺陷 ⇒ 玩家看不到，须补声明／挂点 |")
    A("| ⏳ **缺** | 盘上**无**真图 | 待外发生图；`declare_image` 会**静默落 Solid 占位**，lint 全绿也照样过 |")
    A("")
    A("> 🔴 **核心陷阱（判据 B-6b／35fm 族）**：`renpy lint` **不校验 image 引用**。")
    A("> `declare_image(name)` 按 `_ASSET_DIRS × _ASSET_EXTS` 逐个试真图，全 miss ⇒ **静默** 落 `Solid` 占位。")
    A("> ⇒ 「已声明」**不等于**「图在位」。本表「盘上落位」列才是铁证，绝不能只看 lint 绿。")
    A("")
    A("> ⚠️ **非文件型声明豁免**：`image X = Composite(...)`／ATL／`Solid(...)` 等**合成图本就不需要磁盘文件**")
    A("> （实证：`images_cg.rpy:229` `image cg_ossuary_dark_vignette = Composite(...)`，盘上无同名文件但合法，")
    A("> `epilogue.rpy:612` 注释记载其为「羽化版保留备查」）⇒ 判「缺」时须排除合成型，否则误报。")
    A("")
    A("---")
    A("")

    # ---- §三 逐条明细（AUTO）
    A(B)
    A("")
    A("## 三、逐条在位状态（AUTO · 现算 · ⛔ 勿手改）")
    A("")
    A("> 重建：`python tools/gen_art_ledger.py`｜复核：`--check`")
    A("> 现算源＝三份外发包条目 ＋ `YYZA/game/images/` 实盘 ＋ 全项目 `image` 声明 ＋ `scene/show` 引用扫描。")
    A("")
    A("### 3.0 总览")
    A("")
    A("| 档位 | 数量 | 占比 |")
    A("| --- | ---: | ---: |")
    for k, label in (("done", "✅ 已做好（在位＋已声明＋有挂点）"),
                     ("loose", "🟡 在位未接线（缺声明或零挂点）"),
                     ("miss", "⏳ 缺（待外发生图）")):
        A("| %s | %d | %.0f%% |" % (label, tally[k],
                                    100.0 * tally[k] / total if total else 0))
    A("| **合计登记条目** | **%d** | 100%% |" % total)
    A("")
    for gname, pkg, kind, names in GROUPS:
        A("### 3.%d %s · %s" % (
            [g[0] for g in GROUPS].index(gname) + 1, pkg, gname))
        A("")
        A("| 资产名 | 类 | 盘上落位 | 已声明 | 有挂点 | 画廊 | 状态 |")
        A("|---|---|---|---|---|---|---|")
        L.extend(sec_rows[gname])
        A("")
    A("> ⚠️ **CG 另查画廊 `CG_CATALOG`**（`systems/gallery.rpy:24`）："
      "`unlock_cg()` 内有 `if cg_id in CG_CATALOG` ⇒ **不进表＝静默无效**，玩家画廊永远看不到。")
    A("")
    A(E)
    A("")
    A("---")
    A("")

    # ---- §四 鸦包 CG 逐卡核盘（卡号 ↔ 资产名 ↔ 盘上实况）
    A("## 四、鸦 DLC CG 段 · 逐卡核盘（CG-01 ~ CG-96）")
    A("")
    A("> ✅ 卡号 → `cg_` 资产名的映射表已建立（`design/art-bible/cg_鸦DLC_资产映射表.csv`，"
      "生成器 `tools/gen_cg_map.py`）⇒ 本节**逐卡**核盘，判据与 §1.1 同口径"
      "（盘上有真图 ＋ 已 `image` 声明 ＋ 有 `scene`/`show` 挂点＝✅ 已做好）。")
    A("")
    A("> ℹ️ **两节口径分工**（⛔ 不可混加）：本节只管 **CG 卡**（CG-01~CG-96）；"
      "P1/P2 立项外发的 **BG**（BG③~BG⑭，含 BG⑭ 的 dusk 差分）登记在 §1.1 的「D 组」"
      "（⛔ 两套口径不可相加）。2026-10-24 起投喂单 13 个 BG 落点名已收齐：D 组 12 ＋"
      "BG⑫ 走 C 组复用 `bg_nohu_kasumi`（13 ＝ BG③~BG⑭ 十二张卡 ＋ BG⑭ dusk 差分）"
      "⇒ ⛔ 不再有「未命名故未计入」的豁免项。")
    A("")
    if cg_map:
        n_nocg = sum(1 for r in cg_map if len(r) > 4 and r[4] == "➖不出CG")
        n_hit = sum(1 for r in cg_map
                    if not (len(r) > 4 and r[4] == "➖不出CG")
                    and on_disk(r[3], declared_paths))
        A("| 指标 | 数 |")
        A("|---|---:|")
        A("| CG 卡总数 | %d |" % len(cg_map))
        A("| ✅ 已回图（盘上有真图） | %d |" % n_hit)
        A("| ⏳ 待出图（盘上无图） | %d |" % (len(cg_map) - n_hit - n_nocg))
        if n_nocg:
            A("| ➖ 不出 CG（卡存在·由别的资产承担，见下表注） | %d |" % n_nocg)
        A("")
        A("| 卡号 | 卡片标题 | 资产名 | 盘上 | 已声明 | 有挂点 | 状态 |")
        A("|---|---|---|---|---|---|---|")
        for card, title, lref, asset, _st, _hook, note in cg_map:
            p = on_disk(asset, declared_paths)
            dec = asset in declared
            ref = asset in refs
            if _st == "➖不出CG":
                # ⛔ 不参与「已做好／在位未接线／缺」三档：它不是 CG，是三档之外的设计态。
                st = "➖ 不出 CG（BG 承担）"
            elif p and dec and ref:
                st = "✅ 已做好"
            elif p:
                st = "🟡 在位未接线"
            else:
                st = "⏳ 缺"
            A("| %s | %s | `%s` | %s | %s | %s | %s |" % (
                card, title, asset,
                "✅" if p else "—",
                "✅" if dec else ("—" if not p else "❌"),
                "✅" if ref else ("—" if not p else "❌"),
                st))
        A("")
        if cg_scan:
            mapped = set(r[3] for r in cg_map)
            extra = [r for r in cg_scan if r[0] not in mapped]
            A("> 📎 另有 **%d 张**盘上 `cg_nohu_*` 未列为任何卡的**主资产**"
              "（一图多卡／同图复用关系见映射表备注列）：" % len(extra))
            A("> ")
            for n, d, r, s in extra:
                A("> · `%s`（已声明 %s／有挂点 %s）" % (
                    n, "✅" if d else "❌", "✅" if r else "❌"))
            A("")
    else:
        A("> ⚠️ 未找到映射表 `design/art-bible/cg_鸦DLC_资产映射表.csv`"
          "⇒ 请先运行 `python tools/gen_cg_map.py`。")
        A("")
    A("---")
    A("")

    # ---- §五 AI 出图真机产物候选池
    A("## 五、AI 出图真机产物候选池（元宝 t2i 等 · 登记表现算）")
    A("")
    A("> 🔴 **像素文件不入库**（单张 3–5MB，一批 8 张≈30MB）；入的是**登记行**——"
      "`design/art-bible/AI出图产物登记.csv`（由 `tools/scan_ai_out.py --apply` 追加，"
      "带尺寸／字节／生成时间／去水印版／出处路径）。本表只读该 CSV。")
    A("> ⚠️ **「已入账」≠「已上位」**：候选图仍要人工筛 → 挑中的移入 `YYZA/game/images/` "
      "→ 在 `images_*.rpy` 声明 → 剧本挂点 ⇒ 才会变成 §三 的 ✅ 已做好。")
    A("")
    if not ai:
        A("> ⚠️ 未找到登记表 `design/art-bible/AI出图产物登记.csv`。")
        A("> 有真机出图产物时跑：`python tools/scan_ai_out.py --apply`。")
        A("")
    else:
        batches = []
        for r in ai:
            if r[0] not in batches:
                batches.append(r[0])
        A("| 批次目录 | 张数 | 尺寸 | 合计 | 生成时间 | 去水印版 |")
        A("|---|---:|---|---:|---|---|")
        for b in batches:
            rs = [r for r in ai if r[0] == b]
            total = sum(int(r[4]) for r in rs if str(r[4]).isdigit())
            sizes = sorted(set("%sx%s" % (r[2], r[3]) for r in rs if r[2]))
            stamps = sorted(set(r[5] for r in rs if r[5]))
            cleans = sorted(set(r[6] for r in rs if r[6]))
            A("| `%s` | %d | %s | %.1f MB | %s | %s |" % (
                b, len(rs), "／".join(sizes) or "—", total / 1048576.0,
                "／".join(stamps) or "—", "／".join(cleans) or "—"))
        A("| **合计** | **%d** | — | **%.1f MB** | — | — |" % (
            len(ai), sum(int(r[4]) for r in ai if str(r[4]).isdigit()) / 1048576.0))
        A("")
        A("### 5.1 逐张明细（人工列：用途／状态）")
        A("")
        A("| 批次 | 文件名 | 尺寸 | 大小 | 生成时间 | 去水印版 | 用途 | 状态 |")
        A("|---|---|---|---:|---|---|---|---|")
        for b, name, w, h, size, stamp, clean, usage, status in ai:
            mb = ("%.1f MB" % (int(size) / 1048576.0)) if str(size).isdigit() else "—"
            disp = status or "—"
            _idle = IDLE_BY_DESIGN.get((name or "").strip())
            if _idle:
                disp += " ｜ ⚪ **设计内闲置**（%s 裁定·⛔ 不计缺口·资产不删）" % _idle["date"]
            A("| `%s` | `%s` | %s | %s | %s | %s | %s | %s |" % (
                b, name, ("%sx%s" % (w, h)) if w else "—", mb,
                stamp or "—", clean or "—", usage or "—", disp))
        A("")
        if IDLE_BY_DESIGN:
            A("> ⚪ **设计内闲置 %d 张（⛔ 不计入缺口）**：图**已在盘、已交付**，"
              "但**全项目没有合规图位**——两类：①**设计内闲置**（接上去违宪／剧透／与时间线打架）；"
              "②**冗余交付**（同拍已有 CG 或更强表现承担，再接即重复）。主人均已裁定不接线。"
              "本节把它们从「🟡 已落盘未挂点」里**单独摘出**并改计数归属。"
              "⚠️ 这**不是销账**：① 资产一张不删（判据 35mz）② 上表状态列原样保留事实串。"
              "③ 将来若真有合规图位，**先删本名单条目再接线**（判据 35mm：豁免＝债务，"
              "修好即删），⛔ 不许留着一份「已接线」的豁免盖住新缺口。"
              % len(IDLE_BY_DESIGN))
            A("> ")
            A("> | 文件 | 定名 | 裁定日 | 依据 | 为什么无合规图位 |")
            A("> |---|---|---|---|---|")
            for _n, _d in sorted(IDLE_BY_DESIGN.items()):
                A("> | `%s` | %s | %s | %s | %s |" % (
                    _n, _d["label"], _d["date"], _d["basis"], _d["why"]))
            A("")
        A("> 📌 读法：本表是**候选池**口径，⛔ 不可与 §1.1「发包条目」或 §四「逐卡核盘」相加——"
          "它们是三套口径（发包需求／回图核对／AI 候选）。")
        A("")
    A("---")
    A("")

    # ---- §六 一句话结论
    A("## 六、一句话结论")
    A("")
    miss_parts = " ＋ ".join(
        "%s %d" % (pkg, by_pkg.get(pkg, {}).get("miss", 0))
        for pkg in ("主包", "密室庄包", "鸦DLC包")
        if by_pkg.get(pkg, {}).get("miss", 0))
    A("- **还缺（§1.1 发包条目口径）**：⏳ **%d 项**（%s；均为盘上无真图 ⇒ 待外发生图）"
      % (tally["miss"], miss_parts))
    if cg_map:
        n_miss_card = sum(1 for r in cg_map if not on_disk(r[3], declared_paths))
        A("- **还缺（鸦包 CG 逐卡口径）**：⏳ **%d 张**（CG-01~CG-96 中盘上无图的卡，见 §四）"
          % n_miss_card)
        A("  ⛔ 上述两条是**两套口径**（§1.1 的「发包条目」vs §四 的「逐卡」）⇒ **不可直接相加**；"
          "要一个总数请取 **%d ＋ %d**（含鸦包 CG 逐卡）。"
          % (tally["miss"], n_miss_card))
    A("- **有外发包**：**3 份**（主包／密室庄包／鸦 DLC 包，见 §一）；"
      "密室庄包已生成可直接投喂的执行单。")
    A("- **已做好**：✅ **%d 项**（鸦 DLC bg A/B/C 组，在位＋已声明＋有挂点）"
      % tally["done"])
    if cg_map:
        n_nocg = sum(1 for r in cg_map if len(r) > 4 and r[4] == "➖不出CG")
        _cg_rows = [r for r in cg_map if not (len(r) > 4 and r[4] == "➖不出CG")]
        n_hit = sum(1 for r in _cg_rows if on_disk(r[3], declared_paths))
        n_done = sum(1 for r in _cg_rows
                     if on_disk(r[3], declared_paths) and r[3] in declared and r[3] in refs)
        A("- **鸦 DLC CG 段**：%d 张卡逐卡核盘 ⇒ ✅ 已回图 **%d**／⏳ 待出图 **%d**%s"
          "（其中 %d 张已声明且有挂点＝真·上屏；🟡 %d 张已回图未接线）" % (
              len(cg_map), n_hit, len(_cg_rows) - n_hit,
              ("／➖ 不出 CG **%d**" % n_nocg) if n_nocg else "",
              n_done, n_hit - n_done))
    elif cg_scan:
        nd = sum(1 for r in cg_scan if r[3].startswith("✅"))
        A("- **鸦 DLC CG 段**：盘上 %d 张已回图，其中 ✅ %d 张在用、🟡 %d 张未接线"
          % (len(cg_scan), nd, len(cg_scan) - nd))
    if ai:
        _bk = [ai_bucket(r) for r in ai]
        n_up, n_land = _bk.count("up"), _bk.count("land")
        n_stock, n_dup = _bk.count("stock"), _bk.count("dup")
        n_diff, n_zero = _bk.count("diffstock"), _bk.count("zero")
        # ⚠️ 本行的计数主体是**登记行**（同一张图有多行事实串：原始落盘／白边手术原地覆盖…）；
        #    设计内闲置额外的「张」＝去重文件名，两个数都给，⛔ 不让人以为一行一张。
        n_idle_rows = _bk.count("idle")
        n_idle_files = len({(r[1] or "").strip() for r in ai
                            if ai_bucket(r) == "idle"})
        A("- **AI 出图产物**：🖼 登记 **%d 张**（%d 批，见 §五）⇒ ✅ 已上屏 **%d**／"
          "📦 差分库存 **%d**／🔺 真零挂点 **%d**／🟡 已落位未接线 **%d**／"
          "♻️ 冗余交付 **%d**／⚪ 设计内闲置 **%d 行／%d 张**／"
          "🗄️ 存证或未采用 **%d**／📥 已回图待接线 **%d**（上位＝已按同名落盘进 "
          "`YYZA/game/images/` **且** 全库有 `scene`/`show` 挂点；"
          "**差分库存＝已落位、零挂点，但属规格库存（`expr/` 整体接线率 40.4%%，"
          "8 个主包角色整族 0%%）⇒ ⛔ 不计缺口、不批量接**，逐条见审计单 §五·三；"
          "**真零挂点＝零挂点且非库存（当前仅 `bg_nohu_ruin_dusk`）⇒ 是审计单 §六 的"
          "反对照锚点，⛔ 必须保持红**，一旦被划进其它桶则证伪链断；"
          "已落位未接线＝其余零挂点件；"
          "冗余交付＝与在用件字节完全相同，⛔ 不计缺口；"
          "**设计内闲置／冗余交付＝已落盘但无合规图位（违宪·剧透·时序冲突，或同拍已有 CG 承担）、"
          "主人裁定不接，⛔ 不计缺口**，逐条见 §五 注；"
          "存证＝带水印原图或未采用的尝试稿）"
          % (len(ai), len(set(r[0] for r in ai)), n_up, n_diff, n_zero,
             n_stock, n_dup,
             n_idle_rows, n_idle_files, _bk.count("archive"), n_land))

    return "\n".join(L).rstrip("\n") + "\n"


def apply_block(text, new_block):
    """把 AUTO 块写入/替换到位，且**幂等**（同源必得逐字节同产物）。"""
    nb = new_block.rstrip("\n")
    if B in text:
        head, tail = text.split(B, 1)[0], text.split(E, 1)[1]
    else:
        head, tail = text.rstrip("\n"), ""
    head, tail = head.rstrip("\n"), tail.strip("\n")
    out = head + "\n\n" + nb + ("\n\n" + tail if tail else "")
    return out.rstrip("\n") + "\n"


# ── 射程自检（判据 35ny／35rb）────────────────────────────────────────
# 为什么需要：本器本轮的 `--check` 曾报「✅ 无差异」，但 CG-96／BG⑭ 两卡**根本没进任何
# 输入清单** —— 绿是真绿（产物确实等于现算），可现算的**射程本身漏了**。
# 这是 35ny「rc=0 ≠ 射程里还有东西」的经典形态：检查器对被检集合是诚实的，
# 对被检集合**是否完整**完全盲。
# ⇒ 补一条**机器可读的超集断言**：投喂单里每一张已定名的 BG 卡，
#   其交付名必须能在本器 `GROUPS` 的 BG 组里找到（⛔ 不放过「新加卡没登记」）。
#   ⭐ 为何用「超集」而不是「D 组数量 == 投喂单 BG 数」：
#     后者会把「BG⑫ 复用既有、登记在 C 组」算成差额，逼出一张手工豁免表；
#     超集断言天然容纳「同名资产归在别的组」，同时仍然抓得住真漏登记。
FEED_TICKET = os.path.join(ROOT, "docs", "06_美术需求",
                           "鸦DLC_P1P2_外发投喂单_20261020.md")


def _feed_ticket_bg_names():
    """从投喂单现抓「每张 BG 卡交付名」→ 资产名（去扩展名）集合。

    ⛔ 只认卡块内的「交付名」行（BG 卡），不扫正文里的任何 `bg_nohu_*` 出现——
       正文常把「代用图」也写成反引号（如「现由 `bg_nohu_ruin` 代用」），
       那会污染集合、把真漏报掩成命中。
    """
    import re as _re
    if not os.path.exists(FEED_TICKET):
        return None
    t = io.open(FEED_TICKET, "r", encoding="utf-8", newline="").read()
    names = set()
    # 按卡标题切块：`## BG…` 到下一个 `## `
    blocks = _re.split(r"^## ", t, flags=_re.M)
    for b in blocks:
        if not b.startswith("BG"):
            continue
        for line in b.split("\n"):
            if not line.startswith("> **交付名**"):
                continue
            for m in _re.finditer(r"`(bg_[a-z0-9_]+)\.(?:jpg|jpeg|png|webp)`", line):
                names.add(m.group(1))
    return names


def scope_selfcheck():
    """返回 (problems, info)。problems 非空 ⇒ 射程有漏，必须判红。"""
    problems, info = [], []
    # ── refs 射程自检（判据 35ny：rc=0 ≠ 射程里还有东西；35pd：UNKNOWN 必须判红）
    #    b 形态（spr_fit_alpha）与 c 反向（改名映射）是 2026-10-24 新补的射程：
    #    命中为 0 ⇒ 正则失配或调用形态变了 ⇒ 必须判红，⛔ 不许静默通过。
    if not _REFS_STAT:
        problems.append("引用收集器未被调用（_REFS_STAT 空）⇒ 射程未知")
    else:
        info.append("refs 射程：文件 %d｜跳过探针 %d｜a 字面 %d｜b spr_fit %d｜d add %d｜"
                    "f renpy.show %d｜c 声明 %d（改名 %d／反向命中 %d）｜estate %d｜合计 %d"
                    % (_REFS_STAT["files"], _REFS_STAT["excluded"], _REFS_STAT["a"],
                       _REFS_STAT["b"], _REFS_STAT["d"], _REFS_STAT["f"],
                       _REFS_STAT["c_decl"],
                       _REFS_STAT["c_renamed"], _REFS_STAT["c_back"],
                       _REFS_STAT["estate"], _REFS_STAT["total"]))
        if _REFS_STAT["b"] <= 0:
            problems.append("引用射程空转：b 形态 spr_fit* 零命中（立绘挂点全靠它）")
        if _REFS_STAT["c_back"] <= 0:
            problems.append("引用射程空转：c 反向映射零命中（改过名的资产会被判假黄）")
    fed = _feed_ticket_bg_names()
    if fed is None:
        problems.append("投喂单不存在，无法核射程：%s" % FEED_TICKET)
        return problems, info
    registered = set()
    for _gname, _pkg, kind, names in GROUPS:
        if kind == "BG":
            registered.update(names)
    missing = sorted(fed - registered)
    info.append("投喂单 BG 交付名 %d 个 ｜ 台账 BG 组登记 %d 个 ｜ 交集中漏登记 %d"
                % (len(fed), len(registered), len(missing)))
    if missing:
        problems.append("投喂单有、台账 BG 组无（新加卡未登记）: %s" % "、".join(missing))
    # CG 侧：映射表必须收全投喂单的 CG 卡号（补卡走 EXTRA_CARDS，⛔ 不许漏）
    cg_map = load_cg_map()
    if cg_map:
        mapped = {r[0] for r in cg_map if r}
        import re as _re2
        if os.path.exists(FEED_TICKET):
            t = io.open(FEED_TICKET, "r", encoding="utf-8", newline="").read()
            fed_cg = set(_re2.findall(r"^## (CG-\d+)", t, flags=_re2.M))
            miss_cg = sorted(fed_cg - mapped)
            info.append("投喂单 CG 卡 %d 张 ｜ 映射表已收 %d 张 ｜ 漏 %d"
                        % (len(fed_cg), len(fed_cg & mapped), len(miss_cg)))
            if miss_cg:
                problems.append("CG 映射表漏卡: %s" % "、".join(miss_cg))
    return problems, info


def main():
    # 🔴 判据 36as：⛔ 未知参数不得静默落进「裸跑＝写盘」分支
    guard(("--check", "--help", "-h"))
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    check = "--check" in args
    for p in (PKG_MAIN, PKG_MISHU, PKG_CROW):
        if not os.path.exists(p):
            print("❌ 缺外发包：%s" % p)
            return 2

    # ── 射程自检（判据 35ny／35rb）：⛔ 不是可选项，--check 也要过这一关。
    #    顺序刻意放在「比对产物」**之前**：射程都不全，比对出来的「无差异」毫无意义
    #    （本轮实证：--check 曾报绿，而两卡根本没进任何输入清单）。
    #    ⚠️ 2026-10-24：collect_refs() 提到这里**之前**，因为 scope_selfcheck() 要读它的
    #    射程统计 `_REFS_STAT`。⛔ 别把这两行对调，否则射程自检拿不到数据只能判红。
    refs = collect_refs()
    _prob, _info = scope_selfcheck()
    for _l in _info:
        print("[scope] " + _l)
    if _prob:
        print("❌ 射程自检 FAIL（产物内容可能正确，但**被检集合缺项**）：")
        for _l in _prob:
            print("   · " + _l)
        print("⇒ 修复：把缺项登记进本器 GROUPS（BG）或 gen_cg_map.py 的 EXTRA_CARDS/MAP（CG）；"
              "refs 射程问题见 collect_refs() 头注")
        return 1

    declared, file_backed, declared_paths = collect_declared()
    _DECLARED.update(declared)
    _REFS.update(refs)
    gal = gallery_ids()
    cg_scan = scan_cg_actual()
    cg_map = load_cg_map()
    ai = load_ai_out()
    # ⚠️ 顺序：必须在 `_REFS.update(refs)` 之后 —— 本索引只保留「至少一方在 refs」的同图组。
    _DUP_STOCK.update(build_dup_index(ai))
    new = render(declared, file_backed, refs, gal, cg_scan, cg_map, ai, declared_paths)

    old = read(OUT) if os.path.exists(OUT) else None
    if old == new:
        print("✅ 美术需求与外发包总台账 无差异")
        return 0
    if check:
        if old is None:
            print("❌ 台账文档不存在，需先生成：python tools/gen_art_ledger.py")
        print("❌ 美术需求与外发包总台账 需重跑（产物与现算不一致）")
        return 1
    write(OUT, new)
    print("✍️  美术需求与外发包总台账 已写入（%s → %s 字符）" % (
        "-" if old is None else len(old), len(new)))

    # 解析自证
    def st(n):
        p = on_disk(n, declared_paths)
        if p and n in declared and n in refs:
            return "done"
        return "loose" if p else "miss"

    c = {"done": 0, "loose": 0, "miss": 0}
    for g in GROUPS:
        for n in g[3]:
            c[st(n)] += 1
    print("   登记 %d 项：已做好 %d／在位未接线 %d／缺 %d" % (
        sum(len(g[3]) for g in GROUPS), c["done"], c["loose"], c["miss"]))
    print("\n✅ 完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())
