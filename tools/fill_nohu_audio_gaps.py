# -*- coding: utf-8 -*-
"""《鸦》DLC 音频补全器 v1（2026-10-26）
=====================================================================
目标：把「换了景却没换乐」的 232 处补上，并给「只有 BGM」的段落补环境音。

设计原则（与 apply_nohu_audio_cues.py 一致，但更细）
------------------------------------------------------
1. **按背景语义配乐，不按章节**：同一背景在不同章的同一时刻应该听起来一致
   （`bg_nohu_storehouse` 在 ch09 与 ch17 都是「仓库·烛光人偶」）。
2. **不是所有换景都要换乐**：CG 特写（`cg_nohu_*`）多数是**镜头推近**，音乐应延续；
   只有 CG 表示「进入另一个空间/时间」时才换。故分三类：
     · SCENE_MUSIC  —— 硬换景（地点变了）⇒ 必换乐
     · CG_HOLD      —— 镜头推近（仍在同一场）⇒ ⛔ 不换乐
     · CG_SHIFT     —— CG 表示时空跳转（闪回/死亡/火海）⇒ 换乐
3. **环境音按空间给**：室内=心跳/无、户外=风、雨夜=雨、井底=滴水、
   夏末=蝉、夜=夜虫、祭典=人声。
4. **幂等**：已存在 passage 的段落跳过。

用法：
  python tools/fill_nohu_audio_gaps.py --report     # 只出计划表（默认）
  python tools/fill_nohu_audio_gaps.py --apply      # 真写
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import io
import os
import re
import glob
import json
import shutil
import argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "YYZA", "game", "script")
TAG = ".bak_audiofill_20261026"

# ---------------------------------------------------------------------------
# ① 硬换景 ⇒ 必换乐。键＝背景名（去 bg_/cg_ 前缀无关，按完整名匹配）
#    值＝(MUSIC 曲目, AMBIENCE 环境音 或 None)
# ---------------------------------------------------------------------------
SCENE = {
    # ---- 千本家（室内）----
    "bg_nohu_senbon_room":        ("bgm_nohu_unease.ogg", None),
    "bg_nohu_senbon_room_winter": ("bgm_nohu_unease.ogg", None),
    "bg_nohu_senbon_veranda":     ("bgm_nohu_village_calm.ogg", "cicada"),
    "bg_nohu_senbon_veranda_rain":("bgm_nohu_funeral_rain.ogg", "rain"),
    "bg_nohu_senbon":             ("bgm_nohu_village_calm.ogg", "cicada"),
    "bg_nohu_senbon_rain":        ("bgm_nohu_funeral_rain.ogg", "rain"),
    "bg_nohu_senbon_gate_rain":   ("bgm_nohu_funeral_rain.ogg", "rain"),
    "bg_nohu_senbon_courtyard_rain": ("bgm_nohu_funeral_rain.ogg", "rain"),
    "bg_nohu_senbon_kitchen":     ("bgm_nohu_village_calm.ogg", None),
    "bg_nohu_senbon_living_ruin": ("bgm_nohu_ruin.ogg", None),
    # ---- 村中户外 ----
    "bg_nohu_village":            ("bgm_nohu_village_calm.ogg", "cicada"),
    "bg_nohu_village_in":         ("bgm_nohu_village_calm.ogg", "cicada"),
    "bg_nohu_village_night":      ("bgm_nohu_night_creep.ogg", "night_insects"),
    "bg_nohu_villagers_lane":     ("bgm_nohu_village_calm.ogg", "cicada"),
    "bg_nohu_villagers_paddy":    ("bgm_nohu_village_calm.ogg", "cicada"),
    "bg_nohu_villagers_gather":   ("bgm_nohu_confront_low.ogg", None),
    "bg_nohu_kouyou_road":        ("bgm_nohu_mountain.ogg", "wind"),
    "bg_nohu_mountain_path":      ("bgm_nohu_mountain.ogg", "wind"),
    "bg_nohu_road_end":           ("bgm_nohu_dread.ogg", "wind"),
    "bg_nohu_kasumi":             ("bgm_nohu_forest.ogg", "wind"),
    "bg_nohu_rock_garden":        ("bgm_nohu_shrine_far.ogg", "wind"),
    "bg_nohu_sakura_riverbank":   ("bgm_nohu_sakura.ogg", "wind"),
    # ---- 水辺 ----
    "bg_nohu_river":              ("bgm_nohu_water_still.ogg", "wind"),
    "bg_nohu_river_dusk":         ("bgm_nohu_water_still.ogg", "wind"),
    "bg_nohu_river_rain":         ("bgm_nohu_funeral_rain.ogg", "rain"),
    "bg_nohu_heron_pond":         ("bgm_nohu_water_still.ogg", "wind"),
    "bg_nohu_heron_pond_dawn":    ("bgm_nohu_water_still.ogg", "wind"),
    "bg_nohu_heron_pond_dusk":    ("bgm_nohu_dread.ogg", "wind"),
    "bg_nohu_heron_pond_rain":    ("bgm_nohu_funeral_rain.ogg", "rain"),
    # ---- 废屋 ----
    "bg_nohu_ruin":               ("bgm_nohu_ruin.ogg", "wind"),
    "bg_nohu_ruin_kitchen":       ("bgm_nohu_ruin.ogg", None),
    "bg_nohu_ruin_lab":           ("bgm_nohu_ruin.ogg", None),
    "bg_nohu_ruin_snow":          ("bgm_nohu_death.ogg", "wind"),
    "bg_nohu_ruin_well":          ("bgm_nohu_well.ogg", "water_well"),
    "bg_nohu_ruin_dusk":          ("bgm_nohu_dread.ogg", "wind"),
    "bg_nohu_south_ruin_mansion": ("bgm_nohu_ruin.ogg", "wind"),
    "bg_nohu_south_ruin_mansion_dusk": ("bgm_nohu_dread.ogg", "wind"),
    # ---- 仓库 / 阁楼 ----
    "bg_nohu_storehouse":         ("bgm_nohu_doll.ogg", None),
    "bg_nohu_attic":              ("bgm_nohu_night_creep.ogg", "night_insects"),
    "bg_nohu_slatted_room":       ("bgm_nohu_ruin.ogg", None),
    "bg_nohu_backyard":           ("bgm_nohu_village_calm.ogg", "cicada"),
    "bg_nohu_backyard_night":     ("bgm_nohu_night_creep.ogg", "night_insects"),
    "bg_nohu_dorm_exterior":      ("bgm_nohu_night_creep.ogg", "night_insects"),
    "bg_nohu_dorm_mirror_crest":  ("bgm_nohu_mirror.ogg", None),
    "bg_nohu_gate_wrongroom":     ("bgm_nohu_dread.ogg", None),
    # ---- 宫殿 ----
    "bg_nohu_palace":             ("bgm_nohu_shrine_far.ogg", "wind"),
    "bg_nohu_palace_far":         ("bgm_nohu_shrine_far.ogg", "wind"),
    "bg_nohu_palace_dusk":        ("bgm_nohu_shrine_far.ogg", "wind"),
    "bg_nohu_palace_stairs":      ("bgm_nohu_mountain.ogg", "wind"),
    "bg_nohu_palace_courtyard":   ("bgm_nohu_shrine_far.ogg", "wind"),
    "bg_nohu_palace_corridor":    ("bgm_nohu_deduction.ogg", None),
    "bg_nohu_palace_naiden":      ("bgm_nohu_mirror.ogg", None),
    "bg_nohu_palace_clock":       ("bgm_nohu_mirror.ogg", None),
    "bg_nohu_mask_corridor":      ("bgm_nohu_noh_mask.ogg", None),
    "bg_nohu_kamiyashiro_stage":  ("bgm_nohu_kagura.ogg", "crowd_festival"),
    # ---- 井 ----
    "bg_nohu_old_well":           ("bgm_nohu_well.ogg", "water_well"),
    "bg_nohu_well_bottom":        ("bgm_nohu_well.ogg", "water_well"),
    # ---- 都市（回忆）----
    "bg_nohu_east_hill_house":    ("bgm_nohu_memory.ogg", None),
    "bg_nohu_shanping_":          ("bgm_nohu_memory.ogg", None),
}

# ---------------------------------------------------------------------------
# ② CG：默认「镜头推近」，⛔ 不换乐。只有下列 CG 表示时空跳转 ⇒ 换
# ---------------------------------------------------------------------------
CG_SHIFT = {
    "cg_nohu_childhood_flashback": ("bgm_nohu_memory.ogg", None),
    "cg_nohu_highschool_reversal": ("bgm_nohu_unease.ogg", None),
    "cg_nohu_bookstore_kayoko":    ("bgm_nohu_memory.ogg", None),
    "cg_nohu_body":                ("bgm_nohu_death.ogg", None),
    "cg_nohu_body_lighter":        ("bgm_nohu_death.ogg", None),
    "cg_nohu_rain_funeral":        ("bgm_nohu_funeral_rain.ogg", "rain"),
    "cg_nohu_massacre":            ("bgm_nohu_massacre.ogg", None),
    "cg_nohu_palace_fire":         ("bgm_nohu_fire.ogg", "fireplace"),
    "cg_nohu_strangle_from_behind":(None, None),      # 🔴 C1 静默（与既有 passage 一致）
    "cg_nohu_crows":               ("bgm_nohu_crows_swarm.ogg", None),
    "cg_nohu_well_woman":          ("bgm_nohu_well.ogg", "water_well"),
    "cg_nohu_burial_well":         ("bgm_nohu_well.ogg", "water_well"),
    "cg_nohu_jar_well":            ("bgm_nohu_well.ogg", "water_well"),
    "cg_nohu_riverbed_end":        ("bgm_nohu_death.ogg", "wind"),
    "cg_nohu_riverbed":            ("bgm_nohu_water_still.ogg", "wind"),
    "cg_nohu_maple_road":          ("bgm_nohu_mountain.ogg", "wind"),
    "cg_nohu_village_night_cg":    ("bgm_nohu_night_creep.ogg", "night_insects"),
    "cg_nohu_naiden_cg":           ("bgm_nohu_mirror.ogg", None),
    "cg_nohu_noh_stage":           ("bgm_nohu_kagura.ogg", "crowd_festival"),
    "cg_nohu_gate_crest":          ("bgm_nohu_mirror.ogg", None),
    "cg_nohu_ruin_exterior":       ("bgm_nohu_ruin.ogg", "wind"),
    "cg_nohu_ruin_clean":          ("bgm_nohu_ruin.ogg", None),
    "cg_nohu_otsukuni_workshop":   ("bgm_nohu_workshop.ogg", None),
    "cg_nohu_threecolor":          ("bgm_nohu_ruin.ogg", None),
    "cg_nohu_underfloor_stream":   ("bgm_nohu_well.ogg", "water_well"),
    "cg_nohu_shaft":               ("bgm_nohu_well.ogg", "water_well"),
    "cg_nohu_tunnel":              ("bgm_nohu_well.ogg", "water_well"),
    "cg_nohu_beyond_fence":        ("bgm_nohu_unease.ogg", "cicada"),
    "cg_nohu_courtyard_view":      ("bgm_nohu_village_calm.ogg", "cicada"),
    "cg_nohu_backyard_cg":         ("bgm_nohu_night_creep.ogg", "night_insects"),
}


def plan():
    """生成补全计划：[(file, line_no, bg, passage, music, amb)]"""
    out = []
    for f in sorted(glob.glob(os.path.join(SCRIPT, "nohu_ch*.rpy"))):
        ch = os.path.basename(f).replace(".rpy", "").replace("nohu_", "")
        lines = io.open(f, encoding="utf-8").read().split("\n")
        for i, l in enumerate(lines):
            m = re.match(r"^\s*scene\s+([A-Za-z0-9_]+)", l)
            if not m:
                continue
            bg = m.group(1)
            if bg == "black":
                continue
            win = lines[max(0, i - 6):i + 7]
            if any('play_bg("nohu' in w for w in win):
                continue
            # 决定配什么
            if bg in SCENE:
                music, amb = SCENE[bg]
            elif bg in CG_SHIFT:
                music, amb = CG_SHIFT[bg]
            else:
                continue      # CG 推近 ⇒ 不动
            passage = "nohu_%s_%s" % (ch.replace("-", ""), bg.replace("bg_nohu_", "").replace("cg_nohu_", "").replace("frame_cg_nohu_", ""))
            out.append(dict(file=os.path.basename(f), ch=ch, line=i + 1, bg=bg,
                            passage=passage, music=music, amb=amb))
    return out


def write_map_entries(plan_rows):
    """把计划里的 passage 写进 audio_map.rpy 的 MUSIC / AMBIENCE_CALLS。

    只追加新 passage（同名已在表里则跳过），不改任何既有条目。
    """
    mp = os.path.join(ROOT, "YYZA", "game", "data", "audio_map.rpy")
    s = io.open(mp, encoding="utf-8", newline="").read()
    eol = "\r\n" if "\r\n" in s else "\n"

    music_new, amb_new = [], []
    for r in plan_rows:
        key = r["passage"]
        if ('"%s"' % key) in s:
            continue
        val = "None" if r["music"] is None else '"%s"' % r["music"]
        music_new.append('        "%s": %s,   # %s（自动补全 · %s）'
                         % (key, val, r["bg"], r["file"]))
        if r["amb"]:
            amb_new.append('        "%s": "%s",   # %s' % (key, r["amb"], r["bg"]))

    def inject(text, block_name, rows):
        if not rows:
            return text, 0
        m = re.search(r"(^    %s = \{)" % block_name, text, re.M)
        if not m:
            raise SystemExit("找不到 %s 表" % block_name)
        ins = m.end()
        body = "\n" + "\n".join(rows)
        return text[:ins] + body + text[ins:], len(rows)

    s, n1 = inject(s, "MUSIC", music_new)
    s, n2 = inject(s, "AMBIENCE_CALLS", amb_new)

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from wb_io import write_checked
    write_checked(mp, s, eol, backup_tag="audiofill")
    return n1, n2


def apply_plan(plan_rows):
    """在脚本的 scene 行后插入 play_bg（从后往前插，防行号漂移）。"""
    by_file = {}
    for r in plan_rows:
        by_file.setdefault(r["file"], []).append(r)
    total = 0
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from wb_io import write_checked
    for fname, rows in sorted(by_file.items()):
        path = os.path.join(SCRIPT, fname)
        s = io.open(path, encoding="utf-8", newline="").read()
        eol = "\r\n" if "\r\n" in s else "\n"
        lines = s.replace("\r\n", "\n").split("\n")
        for r in sorted(rows, key=lambda x: -x["line"]):
            idx = r["line"] - 1
            if idx >= len(lines):
                continue
            if any(r["passage"] in l and "play_bg" in l for l in lines):
                continue
            lines.insert(idx + 1, '    $ play_bg("%s")' % r["passage"])
            total += 1
        write_checked(path, "\n".join(lines), eol, backup_tag="audiofill")
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    # 2026-10-28：docstring 一直写着 `--report`，但 argparse 里没有 ⇒ 照着文档敲会
    # `error: unrecognized arguments: --report`。补成显式开关（默认行为不变，只是不再报错）。
    ap.add_argument("--report", action="store_true",
                    help="只出计划表（＝默认行为，显式写更清楚）")
    args = ap.parse_args()
    if args.apply and args.report:
        print("⛔ --apply 与 --report 互斥")
        return 2
    p = plan()
    print("计划补 %d 处" % len(p))
    bych = {}
    for x in p:
        bych[x["ch"]] = bych.get(x["ch"], 0) + 1
    for ch, n in sorted(bych.items()):
        print("  %-10s %3d" % (ch, n))
    with io.open(os.path.join(ROOT, "outputs", "_audio_fill_plan.json"), "w",
                 encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=1)
    print("计划已写 outputs/_audio_fill_plan.json")
    if args.apply:
        n1, n2 = write_map_entries(p)
        n3 = apply_plan(p)
        print("已写入：MUSIC +%d ｜ AMBIENCE_CALLS +%d ｜ 脚本插入 %d 处" % (n1, n2, n3))
    return 0


if __name__ == "__main__":
    sys.exit(main())
