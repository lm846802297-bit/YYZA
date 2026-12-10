#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（fetch_bgm 族）——已被 `fetch_bgm.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》BGM / SFX 下载脚本 v4（全新下载 + 抗抖动，杜绝续传追加损坏）
========================================================================
v3 用 `curl -C -` 续传，遇到服务器返回 200（整文件）而非 206（续传）时，
curl 会把整文件追加到残档后面 → 产出 19MB 的损坏文件。
本版改为**每次全新下载**（覆盖写临时文件，不续传）：只要 curl 返回 0 且
文件 > 1KB，即为干净完整文件，直接 move 覆盖进最终目录。
落盘文件名与 YYZA/game/data/audio_map.rpy 完全一致，落盘即自动生效。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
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

# (url, 落盘文件名)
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


def fetch_fresh(url, tmp, max_tries=40, per_try=240):
    """全新下载（覆盖写），直到 curl 返回 0 且文件 > 1KB。"""
    for i in range(max_tries):
        cmd = [CURL, "-L", "--retry", "2", "--retry-delay", "1",
               "-o", tmp, url]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=per_try)
        except subprocess.TimeoutExpired:
            print("    [try %d] 超时，重下…" % (i + 1), flush=True)
            continue
        if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 1024:
            return True
        print("    [try %d] curl=%s size=%d，重下…" % (
            i + 1, r.returncode,
            os.path.getsize(tmp) if os.path.exists(tmp) else 0), flush=True)
    return False


def main():
    print("临时盘: %s" % TMP, flush=True)
    ok = fail = 0
    for url, name in FILES:
        dest_final = os.path.join(BGM_DIR if name.startswith("bgm_") else SFX_DIR, name)
        tmp = os.path.join(TMP, name)
        print("[%s] 全新下载…" % name, flush=True)
        if fetch_fresh(url, tmp):
            shutil.move(tmp, dest_final)  # 覆盖写，保证最终目录是干净完整文件
            print("  OK   %-26s %9d B" % (name, os.path.getsize(dest_final)), flush=True)
            ok += 1
        else:
            print("  FAIL %s（已达最大重试）" % name, flush=True)
            fail += 1
    print("\n完成 %d 成功 / %d 失败（共 %d）。" % (ok, fail, len(FILES)), flush=True)


if __name__ == "__main__":
    main()
