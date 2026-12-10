#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（fetch_bgm 族）——已被 `fetch_bgm.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》BGM / SFX 下载脚本 v3（断点续传 + 抗抖动 + 实时刷新）
========================================================================
实测网络抖动严重：单发 curl 常在中途断开（exit 18 partial），导致文件残缺。
本版对每个文件循环 `curl -C -` 续传，直到 curl 返回 0 且文件 > 1KB，
再 shutil.move 进项目目录（Python 原生处理 Unicode 全角括号路径）。
落盘文件名与 YYZA/game/data/audio_map.rpy 完全一致，落盘即自动生效。
"""


import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BGM_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "bgm")
SFX_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "sfx")
TMP = "C:/__yyza_bgm_tmp"

os.makedirs(TMP, exist_ok=True)
os.makedirs(BGM_DIR, exist_ok=True)
os.makedirs(SFX_DIR, exist_ok=True)

CURL = shutil.which("curl") or "curl"

FILES = [
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Moonlight%20Hall.mp3",
     "bgm_suspense_piano.mp3"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Leaving%20Home.mp3",
     "bgm_journey.mp3"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Frost%20Waltz.mp3",
     "bgm_dawn.mp3"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Crusade.mp3",
     "bgm_return.mp3"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/The%20Complex.mp3",
     "bgm_hall_gothic.mp3"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Sneaky%20Snitch.mp3",
     "bgm_confront.mp3"),
    ("https://soundeffect-lab.info/sound/anime/mp3/church-bell1.mp3",
     "sfx_church_bell.mp3"),
    ("https://soundeffect-lab.info/sound/anime/mp3/heart1.mp3",
     "sfx_heartbeat.mp3"),
    ("https://soundeffect-lab.info/sound/anime/mp3/clock-tower-bell1.mp3",
     "sfx_clock_tick.mp3"),
]


def fetch_resilient(url, tmp, max_tries=30):
    """循环续传直到完整下载（curl 返回 0 且文件 > 1KB）。"""
    for i in range(max_tries):
        cmd = [CURL, "-L", "-C", "-", "--retry", "2", "--retry-delay", "1",
               "-o", tmp, url]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        except subprocess.TimeoutExpired:
            print("    [try %d] 超时，继续续传…" % (i + 1), flush=True)
            continue
        if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 1024:
            return True
        sz = os.path.getsize(tmp) if os.path.exists(tmp) else 0
        print("    [try %d] curl=%s size=%d，续传中…" % (i + 1, r.returncode, sz),
              flush=True)
    return False


def main():
    print("临时盘: %s" % TMP, flush=True)
    ok = fail = 0
    for url, name in FILES:
        dest_final = os.path.join(BGM_DIR if name.startswith("bgm_") else SFX_DIR, name)
        if os.path.exists(dest_final) and os.path.getsize(dest_final) > 1024:
            print("跳过（已完成）: %s" % name, flush=True)
            ok += 1
            continue
        tmp = os.path.join(TMP, name)
        if os.path.exists(tmp):
            print("[%s] 续传残档 %d B…" % (name, os.path.getsize(tmp)), flush=True)
        else:
            print("[%s] 开始下载…" % name, flush=True)
        if fetch_resilient(url, tmp):
            shutil.move(tmp, dest_final)
            print("  OK   %-26s %9d B" % (name, os.path.getsize(dest_final)), flush=True)
            ok += 1
        else:
            print("  FAIL %s（已达最大续传次数）" % name, flush=True)
            fail += 1
    print("\n完成 %d 成功 / %d 失败（共 %d）。" % (ok, fail, len(FILES)), flush=True)


if __name__ == "__main__":
    main()
