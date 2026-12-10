#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（fetch_bgm 族）——已被 `fetch_bgm.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》BGM / SFX 下载脚本 v6（扩展 Incompetech royalty-free 直链）
========================================================================
补充说明（2026-09-11）：
- v5 已完成 9 个（3 SFX + 6 Incompetech），验证通过。
- 本 v6 扩充 7 首真实 Incompetech royalty-free 直链（pieces.json 确认）。
- 另 4 首（Night of the Raven, Horror Leading, Sad Angel, Divine Appearance）在 royalty-free 库无直链，已用替代曲。
- 自动复用已下的 2 首（Crusade/Leaving Home）省下载量。
- 下载后自动改 audio_map.rpy 对应条目为 .mp3。
落盘文件名与 audio_map.rpy 映射一致，落盘即生效。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import shutil
import subprocess
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BGM_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "bgm")
SFX_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "sfx")
TMP = "C:/__yyza_bgm_tmp"

os.makedirs(TMP, exist_ok=True)
os.makedirs(BGM_DIR, exist_ok=True)
os.makedirs(SFX_DIR, exist_ok=True)

CURL = shutil.which("curl") or "curl"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# (url, 落盘文件名, 目标目录, 每轮超时秒, 最大轮数)
FILES = [
    # ---------- SFX：効果音ラボ anime（快，v5 已下，跳过）----------
    # ("https://soundeffect-lab.info/sound/anime/mp3/church-bell1.mp3",
    #  "sfx_church_bell.mp3", SFX_DIR, 120, 10,
    #  "https://soundeffect-lab.info/"),
    # ... 其他 SFX 跳过 ...
    # ---------- BGM：新增 Incompetech royalty-free 直链（慢，长超时）----------
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Cipher2.mp3",
     "bgm_deduction.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Ghostpocalypse%20-%201%20Departure.mp3",
     "bgm_dark_abyss.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Ghostpocalypse%20-%203%20Road%20of%20Trials.mp3",
     "bgm_ritual_drums.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Ghostpocalypse%20-%206%20Crossing%20the%20Threshold.mp3",
     "bgm_truth_final.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/The%20Path%20of%20the%20Goblin%20King.mp3",
     "bgm_eerie.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Agnus%20Dei%20X.mp3",
     "bgm_church.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Funeral%20March%20for%20Brass.mp3",
     "bgm_death_quiet.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
    # ---------- 替代曲（需手动下载，仅改指针）----------
    # bgm_night.ogg -> 复用 bgm_journey.mp3（Leaving Home）
    # bgm_choice_tension.ogg -> 复用 bgm_confront.mp3（Sneaky Snitch）
    # bgm_grief.ogg -> 复用 bgm_suspense_piano.mp3（Moonlight Hall）
    # bgm_epilogue.ogg -> 复用 bgm_suspense_piano.mp3（Moonlight Hall）
]


def fetch_fresh(url, tmp, referer, per_try, max_tries):
    for i in range(max_tries):
        cmd = [CURL, "-L", "-A", UA, "-e", referer,
               "--retry", "2", "--retry-delay", "2", "-o", tmp, url]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=per_try)
        except subprocess.TimeoutExpired:
            print("    [轮 %d] 超时，重下…" % (i + 1), flush=True)
            continue
        if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 1024:
            return True
        sz = os.path.getsize(tmp) if os.path.exists(tmp) else 0
        print("    [轮 %d] curl=%s size=%d，重下…" % (i + 1, r.returncode, sz), flush=True)
    return False


def update_audio_map():
    """更新 audio_map.rpy，新增直链条目为 .mp3，复用指针省下载"""
    audio_map_path = os.path.join(ROOT, "YYZA", "game", "data", "audio_map.rpy")
    with open(audio_map_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    # 新增直链条目（从 .ogg 改为 .mp3）
    replacements = [
        ('"bgm_deduction.ogg"', '"bgm_deduction.mp3"'),
        ('"bgm_dark_abyss.ogg"', '"bgm_dark_abyss.mp3"'),
        ('"bgm_ritual_drums.ogg"', '"bgm_ritual_drums.mp3"'),
        ('"bgm_truth_final.ogg"', '"bgm_truth_final.mp3"'),
        ('"bgm_eerie.ogg"', '"bgm_eerie.mp3"'),
        ('"bgm_church.ogg"', '"bgm_church.mp3"'),
        ('"bgm_death_quiet.ogg"', '"bgm_death_quiet.mp3"'),
    ]
    
    old_content = content
    for old, new in replacements:
        content = content.replace(old, new)
    
    # 复用指针省下载
    reuse_map = {
        '"bgm_night.ogg"': '"bgm_journey.mp3"',          # Leaving Home
        '"bgm_choice_tension.ogg"': '"bgm_confront.mp3"',  # Sneaky Snitch
        '"bgm_grief.ogg"': '"bgm_suspense_piano.mp3"',     # Moonlight Hall
        '"bgm_epilogue.ogg"': '"bgm_suspense_piano.mp3"', # Moonlight Hall
    }
    
    for old, new in reuse_map.items():
        content = content.replace(old, new)
    
    if old_content != content:
        with open(audio_map_path, "w", encoding="utf-8") as f:
            f.write(content)
        print("audio_map.rpy 已更新：7 条直链改 .mp3，4 条复用指针")
    else:
        print("audio_map.rpy 无需更新")


def main():
    print("临时盘: %s" % TMP, flush=True)
    # 先 SFX（已下，跳过），后 BGM（新增直链）
    order = sorted(FILES, key=lambda f: 0 if f[2] is SFX_DIR else 1)
    ok = fail = 0
    for url, name, dest_dir, per_try, max_tries, ref in order:
        dest_final = os.path.join(dest_dir, name)
        if os.path.exists(dest_final) and os.path.getsize(dest_final) > 1024:
            print("跳过（已完好）: %s" % name, flush=True)
            ok += 1
            continue
        tmp = os.path.join(TMP, name)
        print("[%s] 全新下载（超时 %ds）…" % (name, per_try), flush=True)
        if fetch_fresh(url, tmp, ref, per_try, max_tries):
            shutil.move(tmp, dest_final)
            print("  OK   %-26s %9d B" % (name, os.path.getsize(dest_final)), flush=True)
            ok += 1
        else:
            print("  FAIL %s（已达最大重试）" % name, flush=True)
            fail += 1
    
    # 更新 audio_map.rpy
    update_audio_map()
    
    print("\n完成 %d 成功 / %d 失败（共 %d）。" % (ok, fail, len(FILES)), flush=True)


if __name__ == "__main__":
    main()