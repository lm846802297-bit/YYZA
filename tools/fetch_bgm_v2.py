#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（fetch_bgm 族）——已被 `fetch_bgm.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》BGM / SFX 本机下载脚本 v2（流式 + 断点续传 + 中文路径搬家）
========================================================================
v1 把整文件缓冲进内存才落盘，慢速连接下会卡死在首首。
本版改为：
  - curl 流式写入临时盘（C:/__yyza_bgm_tmp/，无全角括号，避免 curl 路径解析故障）
  - 每首带 300s 超时与 -C - 断点续传
  - 下完用 shutil.move 搬进项目目录（Python 原生处理 Unicode 全角括号路径）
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

# (url, 落盘文件名) —— 文件名必须与 audio_map.rpy 中的键一致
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


def fetch_one(url, name):
    dest_final = os.path.join(BGM_DIR if name.startswith("bgm_") else SFX_DIR, name)
    if os.path.exists(dest_final) and os.path.getsize(dest_final) > 1024:
        print("  跳过（已存在）: %s" % name)
        return True
    tmp = os.path.join(TMP, name)
    cmd = [CURL, "-L", "--retry", "3", "--retry-delay", "2", "-C", "-",
           "-o", tmp, url]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        print("  FAIL（超时 300s）: %s" % name)
        return False
    if r.returncode != 0:
        print("  FAIL: %s | %s" % (name, (r.stderr or "")[-200:]))
        return False
    if not os.path.exists(tmp) or os.path.getsize(tmp) < 1024:
        print("  FAIL（文件过小/为空）: %s" % name)
        return False
    shutil.move(tmp, dest_final)
    print("  OK   %-26s %9d B" % (name, os.path.getsize(dest_final)))
    return True


def main():
    print("临时盘: %s" % TMP)
    print("目标盘: %s" % BGM_DIR)
    ok = fail = 0
    for url, name in FILES:
        print("[%s]" % name)
        if fetch_one(url, name):
            ok += 1
        else:
            fail += 1
    print("\n完成 %d 成功 / %d 失败（共 %d）。" % (ok, fail, len(FILES)))


if __name__ == "__main__":
    main()
