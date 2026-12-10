# -*- coding: utf-8 -*-
"""《鸦》DLC 环境音／音效批量补全（2026-10-26）
=====================================================================
目标：把「只有 BGM、没有任何空间声」的段落补上环境音层；
      给明确动作/物件段落补一次性音效。

设计原则
--------
1. **按 passage 名推断空间**，而不是靠人工逐条标注——
   passage 命名规范是 `nohu_<章>_<背景语义>`，语义词已经在名字里。
2. **室内不给风**：室内段（room/veranda 无 rain/attic/storehouse 等）用 None 或心跳，
   ⛔ 不能一律加 wind（室内有风声＝出戏）。
3. **音效只加「有明确物件动作」的段**：门/纸门/锁/烛/纸/铃/太鼓/鸦/雪/人偶。
   ⛔ 不给纯对话段加音效（会变成背景噪音）。
4. **幂等**：已有条目跳过。

用法：
  python tools/fill_nohu_amb_sfx.py            # 只报计划
  python tools/fill_nohu_amb_sfx.py --apply    # 真写
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import io
import os
import re
import glob
import argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
MAPFILE = os.path.join(GAME, "data", "audio_map.rpy")

# ---------------------------------------------------------------------------
# ① passage 语义词 → 环境音（顺序敏感：先匹配更具体的）
# ---------------------------------------------------------------------------
AMB_RULES = [
    # (关键词正则, 环境音键)
    (r"rain|_wet_|_wetland", "rain"),
    (r"well|_well_|_bottom", "water_well"),
    (r"_attic|_storehouse|_dorm", "night_insects"),
    (r"night", "night_insects"),
    (r"festival|matsuri|stage|crowd", "crowd_festival"),
    (r"paddy|village_calm|veranda(?!_rain)|_lane$|courtyard", "cicada"),
    (r"mountain|_forest|torizo|hill|maple|road_end|kouyou|kasumi|_trail", "wind"),
    (r"_river|heron_pond|_lake|_islet|riverbank|_stream|_shaft|tunnel", "wind"),
    (r"ruin|palace|shrine|mask_corridor|naiden|confront|toi|endo|atsuro", "wind"),
]
# 纯室内且不该有 Environment 的（保持 None，避免室内风声）
INDOOR_NONE = re.compile(r"_room|_kitchen|_lab|_naiden|_corridor|_workshop|closet|cabin")

# ---------------------------------------------------------------------------
# ② passage 语义词 → 一次性音效（只挑「有明确物件动作」的）
# ---------------------------------------------------------------------------
# 🔴 2026-10-26 收紧（首版误判后）：只给「确实是该物件/动作」的段加音效。
#   首版踩的坑：
#     · `crow|crows` 误中 `nohu_ch07_crowd`（观众席）⇒ 观众席响起鸦叫，
#       既不合场景，也违反 C8「鸦鸣只作氛围、⛔ 不作线索」的精意。
#     · `gate` 误中 `nohu_ch07_gate_crest`（鸟居纹章特写）⇒ 纹章不是门。
#   ⇒ 改为白名单式：要求整词边界或明确场景词。
SFX_RULES = [
    (r"(^|_)crows?($|_)", "crow_cry"),     # ⛔ 必须整词：排除 crowd
    (r"(kagura|matsuri|festival|kamiyashiro_stage)", "taiko_hit"),
    (r"(^|_)(well|well_bottom|shaft|tunnel)($|_)", "water_drop"),
    (r"(doll|attic|storehouse)", "doll_creak"),
    (r"(snow|winter)", "snow_step"),
    (r"(shoji|door_open|gate_open|_in$)", "door_open"),   # ⛔ 去掉裸 gate（纹章）
    (r"(lock)", "lock"),
    (r"(note|letter)", "paper"),           # ⛔ 去掉 book/page（多数是叙述，不是翻页动作）
    (r"(^|_)bell($|_)", "bell_big"),       # ⛔ 整词，排除 umbrella 类
    (r"(thunder|storm)", "thunder"),
]


def load_map():
    s = io.open(MAPFILE, encoding="utf-8", newline="").read()
    return s


def grab(text, name):
    m = re.search(r"^    %s = \{(.*?)^    \}" % name, text, re.S | re.M)
    out = {}
    for line in (m.group(1) if m else "").split("\n"):
        mm = re.match(r'\s*"([^"]+)"\s*:\s*(None|"[^"]*")', line)
        if mm:
            out[mm.group(1)] = None if mm.group(2) == "None" else mm.group(2).strip('"')
    return out


def used_passages():
    out = set()
    for f in glob.glob(os.path.join(GAME, "script", "nohu_*.rpy")):
        for m in re.finditer(r'play_bg\("(nohu[^"]*)"\)',
                             io.open(f, encoding="utf-8").read()):
            out.add(m.group(1))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    text = load_map()
    MUSIC = grab(text, "MUSIC")
    AMB = grab(text, "AMBIENCE_CALLS")
    SFXC = grab(text, "SFX_CALLS")
    used = sorted(used_passages())

    amb_new, sfx_new = [], []
    for k in used:
        if not MUSIC.get(k):
            continue                      # 显式静默段（C1）不动
        tail = k[len("nohu_"):]

        # ---- 环境音 ----
        if k not in AMB:                  # 未声明 ⇒ 可以补
            pick = None
            for pat, amb in AMB_RULES:
                if re.search(pat, tail):
                    pick = amb
                    break
            if INDOOR_NONE.search(tail) and not re.search(r"rain|well|attic", tail):
                pick = None               # 纯室内：不加（避免室内风声出戏）
            if pick:
                amb_new.append((k, pick))

        # ---- 音效 ----
        if k not in SFXC:
            for pat, sname in SFX_RULES:
                if re.search(pat, tail):
                    sfx_new.append((k, sname))
                    break

    print("环境音可补 %d 条" % len(amb_new))
    print("音效可补   %d 条" % len(sfx_new))
    for k, v in amb_new[:10]:
        print("   AMB  %-34s → %s" % (k, v))
    for k, v in sfx_new[:10]:
        print("   SFX  %-34s → %s" % (k, v))

    if args.apply:
        def inject(txt, block, rows):
            if not rows:
                return txt, 0
            m = re.search(r"(^    %s = \{)" % block, txt, re.M)
            if not m:
                raise SystemExit("找不到 %s" % block)
            body = "\n" + "\n".join(rows)
            return txt[:m.end()] + body + txt[m.end():], len(rows)

        amb_lines = ['        "%s": "%s",   # 自动补全：按 passage 语义推断空间' % (k, v)
                     for k, v in amb_new]
        sfx_lines = ['        "%s": "%s",   # 自动补全：物件动作音效' % (k, v)
                     for k, v in sfx_new]
        text, n1 = inject(text, "AMBIENCE_CALLS", amb_lines)
        text, n2 = inject(text, "SFX_CALLS", sfx_lines)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from wb_io import write_checked
        eol = "\r\n" if "\r\n" in text else "\n"
        write_checked(MAPFILE, text, eol, backup_tag="fillsfx")
        print("已写入：AMBIENCE_CALLS +%d ｜ SFX_CALLS +%d" % (n1, n2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
