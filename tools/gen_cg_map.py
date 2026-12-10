#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 `design/art-bible/cg_鸦DLC_资产映射表.csv`。

用途
----
鸦包 `docs/06_美术需求/鸦DLC_野户村篇_外发AI绘图说明包_20261013.md` 的 95 张 CG 卡
（CG-01 ~ CG-95）原先**只给编号 + Prompt，没有 `cg_` 资产名** ⇒ 美术总台账
`tools/gen_art_ledger.py` 无法逐卡核盘（只能按文件核总数）。

⚠️ 2026-10-24 起另收 **补卡 CG-96**（母本无此卡，出卡在 P1/P2 投喂单）⇒ 见 `EXTRA_CARDS`。

本生成器把「卡号 → 资产名」这条映射落成一张 CSV，并现算三列：
  · 卡片标题 / 依据 L  ← 从鸦包 .md 现抓（避免手抄漂移）
  · 上屏挂点            ← 扫 `YYZA/game/script/*.rpy` 的 `scene|show <资产名>` 现抓
  · 状态                ← 盘上实测（`YYZA/game/images/cg/<资产名>.jpg` 在否）

映射来源（逐条取证，见 docs/06_美术需求/美术需求与外发包总台账_20261020.md 与
`.workbuddy/memory/2026-10-21.md`）：
  ① 自动通道：挂点旁白（改写版）回查原作行号（L = 原始行号 − 3）落在卡依据 L 上
     ⇒ d=0 精确命中 24 条；
  ② 语义通道：逐个挂点读上下文旁白，据画面内容判定归属卡（补完 d=0 缺口）；
  ③ 缺口通道：盘上无图的卡，按 §5.1 `cg_nohu_<场景>.jpg` 规则**拟命名**，
     并优先沿用《美术缺口立项表》§四.1 P0 排产表与 `鸦DLC_P0_外发投喂单` 已定命名。

⛔ 本生成器**只读**工程文件（鸦包 .md / 脚本 / 盘上图片目录），只写一个 CSV。
⛔ 未出图的卡，状态恒为「⏳待出图」——⛔ 不得因「有拟命名」而计为已交付。
⚠️ 唯一例外＝`NO_CG` 里登记的「设计上不出 CG、由别的资产承担」的卡，状态为「➖不出CG」。
   ⛔ 该档**只认工程里已有的明文裁定**，⛔ 不许凭「懒得画」进这张表；进表须同时写清
   承担者资产名（真实存在、可核盘）与裁定出处（文件＋行/段）。下游按状态**精确串**匹配，
   ⚠️ 解析时⛔ 别用「含『已回图』子串」这类判定——档名已刻意避开该子串以免误计。

🔴 资产名硬闸（2026-11-01 主人裁「加一道真实校验」）—— `enforce_asset_names()`
------------------------------------------------------------------
`--check` 只比「生成器产出的文本 ↔ 已存的 CSV」，两边都写错名时它**永远一致**（判据 36an）。
本闸补的正是那半边：**表里的资产名 ↔ 盘上真名**。逐条 `MAP` / `NO_CG` 资产名必须满足
「在 `images/cg/` 真有这张图」**或**「在 `PLANNED` 里明确登记为拟命名（附命名依据）」，
两者皆无 ⇒ 中止，⛔ 不写盘。`PLANNED` 自身另有两条反向牙（登记过期、孤儿/无依据），
见 `asset_name_violations()`；阳性对照 `ctrl_gen_cg_map.py` 逐条注入验证。

CLI:
  python tools/gen_cg_map.py            # 写 CSV 到默认路径
  python tools/gen_cg_map.py --check    # 只比对，不写盘（rc=1 = 与 CSV 有漂移）
"""
from __future__ import annotations
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径

import csv
import io
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(REPO, "docs", "06_美术需求", "鸦DLC_野户村篇_外发AI绘图说明包_20261013.md")
OUT = os.path.join(REPO, "design", "art-bible", "cg_鸦DLC_资产映射表.csv")
SCRIPT_DIR = os.path.join(REPO, "YYZA", "game", "script")
CG_DIR = os.path.join(REPO, "YYZA", "game", "images", "cg")

# ── 卡号 → (资产名, 备注) ────────────────────────────────────────────────
# 状态列由盘上实测现算，不在此手写（避免「已声明≠图在位」类漂移）。
MAP = {
    "CG-01": ("cg_nohu_crows", "鸦群素材另有一张 cg_nohu_massacre（村民奔逃）同事件"),
    "CG-02": ("cg_nohu_yuki_body_at_pond", "2026-10-29 正名（原 `cg_nohu_body`，提交 a98eef18「图名正名 + 老存档兼容」）；挂点 nohu_ch08.rpy:140 与 ending_main、ch24 复用；老存档 id 经 gallery.rpy `CG_ID_ALIASES` 映射回本名"),
    "CG-03": ("cg_nohu_attic_doll", ""),
    "CG-04": ("cg_nohu_bloody_handprint", "同场景另有 cg_nohu_fourfinger_hand（右手特写）已回图；W-D42 野长濑家血手印专用图 cg_nohu_handprint_naganase_wall 已于 2026-10-22 回图（此前拟复用本图）"),
    "CG-05": ("cg_nohu_well_woman", ""),
    "CG-06": ("cg_nohu_faceless", "ch26:129 另用 cg_nohu_fourfinger_hand（右手四指）"),
    "CG-07": ("cg_nohu_room_jacket", ""),
    "CG-08": ("cg_nohu_semiko_rabbit", "盘上另有 cg_nohu_semiko_pale（蝉子特写）无独立卡"),
    "CG-09": ("cg_nohu_toi_entry", ""),
    "CG-10": ("cg_nohu_bell", ""),
    "CG-11": ("cg_nohu_village_night_cg", ""),
    "CG-12": ("cg_nohu_backyard_cg", ""),
    "CG-13": ("cg_nohu_storehouse_door", ""),
    "CG-14": ("cg_nohu_doll_daylight", "同图兼 CG-71 人偶的肉色布料、CG-89 触到僵硬肩膀"),
    "CG-15": ("cg_nohu_doll_vs_semiko", ""),
    "CG-16": ("cg_nohu_kimono_sleeve", "同图兼 CG-71"),
    "CG-17": ("cg_nohu_doll_candle", ""),
    "CG-18": ("cg_nohu_attic_cell", ""),
    "CG-19": ("cg_nohu_doll_fading_candle", "拟命名·非投喂单指定"),
    "CG-20": ("cg_nohu_doll_bridal", ""),
    "CG-21": ("cg_nohu_kasumi_cg", ""),
    "CG-22": ("cg_nohu_no_path", ""),
    "CG-23": ("cg_nohu_ruin_exterior", ""),
    "CG-24": ("cg_nohu_ruin_clean", ""),
    "CG-25": ("cg_nohu_footprints", "序章坑洞暂代用此图，专用图为 CG-61"),
    "CG-26": ("cg_nohu_threecolor", ""),
    "CG-27": ("cg_nohu_ruin_kitchen_cg", "千本家厨房同图复用"),
    "CG-28": ("cg_nohu_jar_well", ""),
    "CG-29": ("cg_nohu_burial_well", ""),
    "CG-30": ("cg_nohu_firefestival", ""),
    "CG-31": ("cg_nohu_stairs_top", ""),
    "CG-32": ("cg_nohu_courtyard_view", ""),
    "CG-33": ("cg_nohu_noh_stage", "四色菱纹标志另用 cg_nohu_gate_crest（= CG-42）"),
    "CG-34": ("cg_nohu_corridor_sun", ""),
    "CG-35": ("cg_nohu_matsumushi_moon", ""),
    "CG-36": ("cg_nohu_kiss", ""),
    "CG-37": ("cg_nohu_doll_broken", ""),
    "CG-38": ("cg_nohu_hidden_door", ""),
    "CG-39": ("cg_nohu_shaft", ""),
    "CG-40": ("cg_nohu_tunnel", ""),
    "CG-41": ("cg_nohu_marsh", ""),
    "CG-42": ("cg_nohu_gate_crest", "同图兼 CG-33 能剧舞台四色菱纹标志"),
    "CG-43": ("cg_nohu_faceless", "同图兼 CG-06 帘幕后无脸人偶"),
    "CG-44": ("cg_nohu_model_room", ""),
    "CG-45": ("cg_nohu_red_green", ""),
    "CG-46": ("cg_nohu_maple_road", ""),
    "CG-47": ("cg_nohu_mercator", ""),
    "CG-49": ("cg_nohu_riverbed", "终局河底专用图为 CG-60（cg_nohu_riverbed_end）"),
    "CG-50": ("cg_nohu_fire", ""),
    "CG-51": ("cg_nohu_knife_no_blood", "命名沿用 P0 投喂单（W-D09）"),
    "CG-52": ("cg_nohu_mottled_arm", "命名沿用 P0 投喂单（W-D23）"),
    "CG-53": ("cg_nohu_hand_reach_throat", "命名沿用 P0 投喂单（W-D50）"),
    "CG-54": ("cg_nohu_bandaged_hand", "拟命名·非投喂单指定"),
    "CG-55": ("cg_nohu_bandaged_marked_hand", "拟命名·非投喂单指定"),
    "CG-56": ("cg_nohu_strangle_from_behind", "命名沿用 P0 投喂单（W-D59）"),
    "CG-57": ("cg_nohu_palace_fire", "拟命名·非投喂单指定"),
    "CG-58": ("cg_nohu_severed_fingers", "拟命名·非投喂单指定"),
    "CG-59": ("cg_nohu_riverside_identity_reveal", "命名沿用 P0 投喂单（W-D64）"),
    "CG-60": ("cg_nohu_riverbed_end", "命名沿用 P0 投喂单（W-D65）"),
    "CG-61": ("cg_nohu_road_pothole", "命名沿用 P0 投喂单（W-D01）；专用图已于 2026-10-22 回图（此前由 cg_nohu_footprints 代用）"),
    "CG-62": ("cg_nohu_mirror_shadow", "命名沿用 P0 投喂单（W-D14）"),
    "CG-63": ("cg_nohu_forged_note", "命名沿用 P0 投喂单（W-D37）"),
    "CG-64": ("cg_nohu_ebisu_body_by_lighter", "2026-10-31 正名（原 `cg_nohu_body_lighter`，提交 c2c4a561「cg_nohu_body_lighter 正名」）；命名源自 P0 投喂单 W-D38；挂点 nohu_ch14.rpy；老存档 id 经 gallery.rpy `CG_ID_ALIASES` 映射回本名"),
    "CG-65": ("cg_nohu_handprint_missing_ringfinger", "命名沿用 P0 投喂单（W-D40）；专用图已于 2026-10-22 回图（此前由 cg_nohu_fourfinger_hand 代用）"),
    "CG-66": ("cg_nohu_makkato_mark_deduction", "命名沿用 P0 投喂单（W-D55）"),
    "CG-67": ("cg_nohu_toi_pink_ears", "拟命名·非投喂单指定"),
    "CG-68": ("cg_nohu_otsukuni_workshop", "拟命名·非投喂单指定"),
    "CG-69": ("cg_nohu_youth_burst_in", "拟命名·非投喂单指定 ＝ 缺口 W-D12 青年闯进千本家怒骂"),
    "CG-70": ("cg_nohu_tokuro_fist", "拟命名·非投喂单指定 ＝ 缺口 W-D13 笃郎握拳逼近"),
    "CG-71": ("cg_nohu_doll_daylight", "同图兼 CG-14 / CG-16"),
    "CG-72": ("cg_nohu_rain_funeral", "拟命名·非投喂单指定"),
    "CG-73": ("cg_nohu_doll_cold_hand", "拟命名·非投喂单指定"),
    "CG-74": ("cg_nohu_white_hair_man", "拟命名·非投喂单指定"),
    "CG-75": ("cg_nohu_minookiya_shake_head", "拟命名·非投喂单指定"),
    "CG-76": ("cg_nohu_naiden_cg", ""),
    "CG-77": ("cg_nohu_shoji_hole_stone", "拟命名·非投喂单指定"),
    "CG-78": ("cg_nohu_doll_double_night", "拟命名·非投喂单指定"),
    "CG-79": ("cg_nohu_hand_behind_door", "拟命名·非投喂单指定"),
    "CG-80": ("cg_nohu_armor_in_vines", "拟命名·非投喂单指定"),
    "CG-81": ("cg_nohu_sashimi_chicken", "拟命名·非投喂单指定"),
    "CG-82": ("cg_nohu_mother_death_news", "拟命名·非投喂单指定"),
    "CG-83": ("cg_nohu_boy_cries_murder", "拟命名·非投喂单指定"),
    "CG-84": ("cg_nohu_sakura_at_door", "拟命名·非投喂单指定"),
    "CG-85": ("cg_nohu_wooden_key", "拟命名·非投喂单指定"),
    "CG-86": ("cg_nohu_childhood_flashback", "拟命名·非投喂单指定"),
    "CG-87": ("cg_nohu_highschool_reversal", "拟命名·非投喂单指定"),
    "CG-88": ("cg_nohu_white_robe_guard", "拟命名·非投喂单指定"),
    "CG-89": ("cg_nohu_doll_daylight", "同图兼 CG-14 / CG-71"),
    "CG-90": ("cg_nohu_bookstore_kayoko", "拟命名·非投喂单指定"),
    "CG-91": ("cg_nohu_beyond_fence", "拟命名·非投喂单指定"),
    "CG-92": ("cg_nohu_underfloor_stream", "拟命名·非投喂单指定"),
    "CG-93": ("cg_nohu_mirror_gold", "拟命名·非投喂单指定"),
    "CG-94": ("cg_nohu_ten_triangle_riceballs", "拟命名·非投喂单指定"),
    "CG-95": ("cg_nohu_hiding_closet", "拟命名·非投喂单指定"),
    # 2026-10-24 补卡：缺口 W-D24（L3739）。母本 §4.7/§4.8 **无此卡**，出卡在
    # `docs/06_美术需求/鸦DLC_P1P2_外发投喂单_20261020.md` CG-96（:951）⇒ 标题/依据 L
    # 走下方 EXTRA_CARDS 显式登记（⛔ 不能从母本现抓）。
    "CG-96": ("cg_nohu_lakeside_rope_site", "补卡（2026-10-24 新出·母本无此卡）＝ 缺口 W-D24"),
}

# ── 卡存在、但工程**设计上不出 CG**（由别的资产承担）────────────────────────
# 为什么单列：状态若一律按「盘上有没有 <资产名>.jpg」二元判，这类卡会被永久算成
# 「⏳ 待出图」，进而进「待外发」清单 —— 可它**本来就不该画**，外发出去只是白烧钱。
# ⛔ 登记前提：工程里**已有一条明确裁定**写明「此拍由谁承担」，不是随手说不用画。
# ⛔ `asset` 必须写**真实承担者**（可以是 BG），让核盘那列仍有落点、不指向不存在的 id（判据 29ey·补7）。
NO_CG = {
    "CG-48": (
        "bg_nohu_senbon_living_ruin",
        "⛔ 不出 CG：惨案现场由 `bg_nohu_senbon_living_ruin`（血染的房内）＋ 旁白承担"
        "——裁定见 `YYZA/game/script/nohu_ch24.rpy` 文件头 2026-10-18 段，"
        "接线见同文件 :222 `scene bg_nohu_senbon_living_ruin with dissolve`。"
        "⚠️ 建表（2026-10-24）时误挂 `cg_nohu_body`——那张图是「鹭之池畔俯卧的躯体」，"
        "与本卡的「墙上血迹·纸门割角·榻榻米鲜红·只露一双脚」不是同一画面；"
        "同段注释亦已否掉 `cg_nohu_massacre`（那是 ch07 村民奔逃，非室内惨案）。"
    ),
}

# ── 「拟命名」登记：盘上还没有图，但命名已定、有工程依据 ─────────────────────
# ⭐ 为什么需要这张表（2026-11-01 主人裁「加一道真实校验」）：
#    MAP 里一个资产名若**不在盘上**，它只有两种可能，而这两种过去的处理完全一样（都标
#    「⏳待出图」）：
#      ① 真·待出图 —— 卡在、图还没画，等外发；
#      ② **名字写错了** —— 比如正名前的 `cg_nohu_body`（真图叫 `cg_nohu_yuki_body_at_pond`）。
#    ② 的杀伤力：它会安安静静待在「待出图」里，等着被排进外发，白烧一次出图；
#    而 `--check` 只比「生成器 ↔ CSV」自洽，两边都写旧名 ⇒ 一路绿（判据 36an 的根源）。
#    ⇒ 把「没图」拆成两种，⛔ 不给默认宽容：想在「待出图」里待着，就得在此**逐条登记**。
#    ⛔ 不许因「懒得画」进来；进表须写清命名依据（出处锚：`W-Dxx` 编号或 `.md` 文件名）。
PLANNED: "dict[str, str]" = {
    # 例：'cg_nohu_xxx': '命名沿用 P0 投喂单 W-D09（鸦DLC_P0_外发投喂单_20261020.md）',
    # ⚠️ 当前为空：96 张卡的主资产**全部已在盘上**（2026-11-01 实测 95/95 MAP 命中 images/cg/，
    #    CG-48 走 NO_CG 由 BG 承担）⇒ 没有真正的「待出图」。
    # ⛔ 空表 ≠ 这道校验没用：它是「幽灵资产名」的拦网，见 `asset_name_violations()`。
}


# 为什么需要：`parse_cards()` 只读母本鸦包 .md；补卡出在 P1/P2 投喂单里 ⇒ 若不在此登记，
# `build_rows()` 会以「映射表有鸦包里不存在的卡」退出（SystemExit），整个映射表生成不了。
# ⛔ 只登记「已出卡、交付名已定」的补卡；标题与依据 L 须与投喂单该卡逐字一致。
EXTRA_CARDS = {
    "CG-96": {
        "title": "鹭之池畔的木桩粗绳与白沙（命案现场标记）",
        "ls": [3739],
        "src": "投喂单 `鸦DLC_P1P2_外发投喂单_20261020.md` CG-96 卡（:951）",
    },
}

HEAD = ["卡号", "卡片标题", "依据L", "资产名", "状态", "上屏挂点", "备注"]
CARD_RE = re.compile(r"^#### (?:\d+(?:\.\d+)*\s+)?(CG-\d+)\s*·\s*(.+?)\s*$")
TABLE_RE = re.compile(r"^\|\s*\*\*(CG-\d+)\*\*\s*\|\s*([^|]+?)\s*\|")
LREF_RE = re.compile(r"`L(\d+)`")


def read_text(path: str) -> str:
    with io.open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def _uniq(it) -> list:
    """去重保序（⛔ 不用 set：会打乱 L 的先后，掩盖「拍点/逐字」的对应关系）。"""
    seen, out = set(), []
    for x in it:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def parse_cards(text: str) -> "dict[str, dict]":
    """从鸦包 .md 抓 95 张卡的 卡号 / 标题 / 依据 L。"""
    cards: dict[str, dict] = {}
    lines = text.split("\n")
    for i, line in enumerate(lines):
        cid = title = None
        m = CARD_RE.match(line)
        if m:
            cid, title = m.group(1), m.group(2)
            # 依据 L：卡片块内首个含「**依据**」的行
            # ⛔ 去重保序：卡片「依据」行常同时含【拍点 L】与【逐字 L】，同一 L 会重复出现
            ls: list[int] = []
            for j in range(i, min(i + 12, len(lines))):
                if "**依据**" in lines[j]:
                    ls = _uniq(int(x) for x in LREF_RE.findall(lines[j]))
                    break
            cards[cid] = {"title": title, "ls": ls, "src": f"§4.x 卡片块"}
            continue
        m = TABLE_RE.match(line)
        if m:
            cid, title = m.group(1), m.group(2)
            ls = _uniq(int(x) for x in LREF_RE.findall(line))
            cards.setdefault(cid, {"title": title, "ls": ls, "src": "§4.x 表格行"})
    return cards


def scan_usages(names: "set[str]") -> "dict[str, list[str]]":
    """扫脚本里的 `scene|show <资产名>`，返回 资产名 → 挂点列表。

    ⚠️ 2026-11-01 放宽：原先正则写死 `cg_nohu_\\w+`，导致 `NO_CG` 里以 **BG** 承担的
    卡永远扫不到挂点（看起来像「没接线」，其实接了）。改为抓任意标识符、再按 `names`
    白名单收口 —— 名字不在白名单里的一律丢弃（含 `show expression …` 这类伪命中）。
    """
    out: dict[str, list[str]] = {n: [] for n in names}
    if not os.path.isdir(SCRIPT_DIR):
        return out
    for fn in sorted(os.listdir(SCRIPT_DIR)):
        if not fn.endswith(".rpy"):
            continue
        path = os.path.join(SCRIPT_DIR, fn)
        with io.open(path, "r", encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f, 1):
                m = re.search(r"\b(?:scene|show)\s+([A-Za-z_]\w*)", line)
                if not m:
                    continue
                nm = m.group(1)
                if nm in out and out[nm]:
                    continue
                if nm in out:
                    out[nm].append(f"{fn}:{i}")
    return out


def on_disk(name: str) -> bool:
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        if os.path.isfile(os.path.join(CG_DIR, name + ext)):
            return True
    return False


def cg_names_on_disk() -> "set[str]":
    """`images/cg/` 下**全部**图名（词干）。用于一次性对账，⛔ 别在循环里反复 `isfile`。"""
    if not os.path.isdir(CG_DIR):
        return set()
    names = set()
    for fn in os.listdir(CG_DIR):
        stem, ext = os.path.splitext(fn)
        if ext.lower() in IMG_EXTS:
            names.add(stem)
    return names


IMG_ROOT = os.path.join(REPO, "YYZA", "game", "images")
IMG_EXTS = (".jpg", ".jpeg", ".png", ".webp")

_IMG_INDEX = None


def image_index() -> "dict[str, list[str]]":
    """`images/` 全树一次遍历，返回 词干 → [路径…]。

    ⚠️ 判据 35ac 旁注：⛔ 别在逐卡循环里调 `os.walk` —— 96 张卡 × 全树遍历是纯浪费；
    索引只建一次，`find_asset()` 与资产名校验共用。
    """
    global _IMG_INDEX
    if _IMG_INDEX is None:
        idx: dict[str, list[str]] = {}
        if os.path.isdir(IMG_ROOT):
            for dirpath, _dirnames, filenames in os.walk(IMG_ROOT):
                for fn in filenames:
                    stem, ext = os.path.splitext(fn)
                    if ext.lower() in IMG_EXTS:
                        idx.setdefault(stem, []).append(os.path.join(dirpath, fn))
        _IMG_INDEX = idx
    return _IMG_INDEX


def find_asset(name: str):
    """在 `YYZA/game/images/` 全树里找同名图（任意子目录 / 任意受支持后缀）。

    为什么需要：`on_disk()` 只认 `images/cg/` —— 而 `NO_CG` 的承担者**通常是 BG**，
    走了另一条目录。用同一个函数会让「BG 到底在不在盘上」永远判 False。
    """
    paths = image_index().get(name)
    return paths[0] if paths else None


# 出处锚：拟命名登记里必须出现其一，才算「有工程依据」（⛔ 防「拟命名」变成藏缺口的抽屉）
_PLANNED_ANCHOR_RE = re.compile(r"(W-D\d+|§[\d.]|[A-Za-z_]+\.md|L\d+)")


def asset_name_violations(map_assets, no_cg_assets, planned, on_disk_names) -> "list[str]":
    """校验「表里的资产名 ↔ 盘上真名」，返回违例清单（空 ＝ 通过）。

    纯函数（⛔ 无 I/O、无全局副作用），供 `ctrl_gen_cg_map.py` 白盒喂参数自证。

    参数：
      · `map_assets`      {卡号: 资产名}          —— MAP 的逐卡主资产
      · `no_cg_assets`    {卡号: 承担者资产名}     —— NO_CG 的承担者
      · `planned`         {资产名: 依据说明}       —— PLANNED 拟命名登记
      · `on_disk_names`   set[str]                —— 盘上真实存在的图名（含全树）

    判据（三条，缺一条这张表就能藏缺口）：
      ① **幽灵依赖**：MAP 的资产名必须「在盘上」**或**「在 PLANNED 登记」——
         两者皆无 ⇒ 这个卡指向一个不存在的图，会被当成「待出图」排进外发白烧钱。
      ② **登记过期**：PLANNED 里的名字必须**不在盘上**——
         图都回来了还挂着拟命名，等于把「✅已回图」永久改成「⏳待出图」。
      ③ **孤儿登记 / 无依据**：PLANNED 的每个名字必须真被某张卡引用，且依据含出处锚
         （`W-Dxx` / `§x.y` / `xxx.md` / `Lnnn`）—— ⛔ 否则它就是抽什么都能塞的抽屉。
    """
    out: "list[str]" = []
    planned_refs = set(map_assets.values()) | set(no_cg_assets.values())

    # ① 幽灵依赖
    for cid in sorted(map_assets):
        asset = map_assets[cid]
        if asset in on_disk_names or asset in planned:
            continue
        out.append(
            "① 幽灵资产名：%s 指向 `%s` —— 盘上找不到，也未在 PLANNED 登记。"
            "⛔ 最常见原因是**图被正名过、表没跟上**（旧名）⇒ 会静静变成「⏳待出图」被排进外发。"
            % (cid, asset))
    # ② 登记过期
    for name in sorted(planned):
        if name in on_disk_names:
            out.append(
                "② 拟命名登记过期：`%s` 已在盘上，却仍挂在 PLANNED —— "
                "⛔ 请从 PLANNED 删除，否则这张卡会被永远算作「⏳待出图」。" % name)
    # ③ 孤儿登记 / 无依据
    for name in sorted(planned):
        if name not in planned_refs:
            out.append(
                "③ 孤儿拟命名：`%s` 写在 PLANNED 里，但**没有任何卡**用它 —— "
                "⛔ 疑似陈年残留，删掉或补上引用它的卡。" % name)
        if not _PLANNED_ANCHOR_RE.search(planned[name] or ""):
            out.append(
                "③ 拟命名无依据：`%s` 的依据「%s」里没有任何出处锚"
                "（需含 `W-Dxx` / `§x.y` / `xxx.md` / `Lnnn` 之一）—— "
                "⛔ 拟命名的准入条件是「命名已定且有据可查」，不是「先占个名字」。" % (name, planned[name]))
    return out



def enforce_asset_names() -> None:
    """🔴 生成前的硬闸：表里的资产名必须对得上盘上真名，否则中止（⛔ 不产出半对半错的表）。

    ⭐ 这道闸是本生成器**唯一**会碰「盘上真名」的地方。过去没有它，`--check` 只比
    「生成器 ↔ CSV」两边的自洽（旧名 vs 旧名，永远一致）⇒ 假缺口一路绿（判据 36an）。
    """
    on_disk_names = cg_names_on_disk()
    viol = asset_name_violations(
        {cid: v[0] for cid, v in MAP.items()},
        {cid: v[0] for cid, v in NO_CG.items()},
        PLANNED, on_disk_names,
    )
    if not viol:
        return
    # ── 分诊（判据 35vo：先分清「图不在」还是「图放错地方」，⛔ 一句「找不到」没法修）──
    hints: "list[str]" = []
    for cid in sorted(MAP):
        asset = MAP[cid][0]
        if asset in on_disk_names:
            continue
        p = find_asset(asset)          # 已在 images/ 全树找过；只可能在**别的目录**命中
        if p:
            rel = os.path.relpath(p, REPO).replace("\\", "/")
            hints.append("  · `%s` 全树能找到：%s ⇒ 疑似放错目录（CG 主资产须在 images/cg/ 下）"
                         % (asset, rel))
    raise SystemExit(
        "❌ 资产名校验失败（%d 条）：\n%s\n%s\n"
        "⛔ 未写盘。请修表（改正名 / 补 PLANNED 登记 / 把图放回 images/cg/）后重跑。"
        % (len(viol), "\n".join("  " + v for v in viol),
           ("\n分诊：\n" + "\n".join(hints)) if hints else ""))


def build_rows() -> "list[list[str]]":
    cards = parse_cards(read_text(PACK))
    # 补卡（母本无卡、投喂单出卡）：合并进 cards；⛔ 仅当母本确实没有该卡时才叠加，
    # 若哪天母本补上了同名卡，以母本为准并不再走 EXTRA_CARDS（避免双事实源）。
    for cid, spec in EXTRA_CARDS.items():
        cards.setdefault(cid, dict(spec))
    enforce_asset_names()     # 🔴 硬闸：资产名对不上盘上真名 ⇒ 直接中止，⛔ 不产出表
    usages = scan_usages({v[0] for v in MAP.values()} | {v[0] for v in NO_CG.values()})
    rows = []
    for cid in sorted(cards):
        if cid not in MAP and cid not in NO_CG:
            raise SystemExit(f"映射表缺卡：{cid}")
        c = cards[cid]
        ls = c["ls"]
        lref = "/".join(f"L{x}" for x in ls) if ls else ""
        if cid in NO_CG:
            # ⛔ 不出图的卡：状态**不按盘上实测**，而按「设计上由谁承担」定档；
            #    档名刻意不带「回图／待出图」字样，以免被下游按子串误计入任一侧。
            asset, note = NO_CG[cid]
            state = "➖不出CG"
            # ── 两条牙（缺一即中止）：⛔ 否则本档就是「把真缺口改个名字藏起来」的后门 ──
            #    ① 承担者必须真在盘上（判据 29ey·补7：⛔ 不许指向不存在的 id）；
            #    ② 承担者必须真有 scene/show 挂点（说「由它承担」就得真承担）。
            if find_asset(asset) is None:
                raise SystemExit(
                    f"NO_CG 准入失败：{cid} 的承担者 `{asset}` 不在盘上。"
                    f"⛔ 本档不许用不存在的资产名顶包——要么补图，要么如实标「⏳待出图」。")
        else:
            asset, note = MAP[cid]
            state = "✅已回图" if on_disk(asset) else "⏳待出图"
        hooks = "、".join(usages.get(asset, [])[:4])
        if len(usages.get(asset, [])) > 4:
            hooks += f" 等{len(usages[asset])}处"
        if cid in NO_CG and not usages.get(asset):
            raise SystemExit(
                f"NO_CG 准入失败：{cid} 的承担者 `{asset}` 在盘上但**零 scene/show 挂点**。"
                f"⛔ 「由它承担」必须真有接线；零挂点说明这张卡根本没人接——"
                f"那是缺口，不是设计。")
        title = re.sub(r"\s*🔴🔴.*$", "", c["title"]).strip()
        title = re.sub(r"（[^）]*）$", "", title).strip() or c["title"].strip()
        rows.append([cid, title, lref, asset, state, hooks, note])
    missing = (set(MAP) | set(NO_CG)) - set(cards)
    if missing:
        raise SystemExit(f"映射表有鸦包里不存在的卡：{sorted(missing)}")
    return rows


def render(rows: "list[list[str]]") -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(HEAD)
    w.writerows(rows)
    return buf.getvalue()


def write_csv(text: str) -> None:
    """安全写盘：走 tools/wb_io.py 的 write_checked（备份 → 原子写 → 校验 → 失败回滚）。

    ⚠️ 判据 35hz/35ia：⛔ 禁裸 io.open(...,"w") 直写。
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import wb_io
    wb_io.write_checked(
        OUT, text, eol="\n", backup_tag="cgmap",
        must_contain=("卡号,卡片标题,依据L,资产名,状态,上屏挂点,备注",),
        must_not_contain=("\r\n",),
    )


def main() -> int:
    # 🔴 判据 36as：⛔ 未知参数不得静默落进「裸跑＝写盘」分支
    guard(("--check", "--help", "-h"))
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    rows = build_rows()
    text = render(rows)
    if "--check" in args:
        if not os.path.isfile(OUT):
            print(f"❌ 缺文件：{OUT}")
            return 1
        cur = read_text(OUT)
        if cur != text:
            print("❌ 漂移：重跑 `python tools/gen_cg_map.py`")
            return 1
        print(f"✅ 无差异（{len(rows)} 行）")
        return 0
    write_csv(text)
    done = sum(1 for r in rows if r[4] == "✅已回图")
    nocg = sum(1 for r in rows if r[4] == "➖不出CG")
    print(f"✅ 写入 {OUT}（{len(rows)} 行；已回图 {done} ／ 待出图 {len(rows) - done - nocg}"
          f" ／ 不出CG {nocg}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
