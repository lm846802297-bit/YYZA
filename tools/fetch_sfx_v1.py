#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（fetch_sfx 族）——已被 `fetch_sfx_v2.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》SFX 音效下载 v1（2026-09-12）
====================================================================
从 Wikimedia Commons 下载 PD 音效，落 YYZA/game/audio/sfx/。
主人开代理（127.0.0.1:10090）后效果音ラボ SSL 失败，改用 Wikimedia。
Ren'Py 8.5.3 支持 .mp3/.ogg/.wav/.flac，全部兼容。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os, shutil, subprocess, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "sfx")
TMP = "C:/__yyza_sfx_tmp"
os.makedirs(TMP, exist_ok=True)
os.makedirs(SFX_DIR, exist_ok=True)

CURL = shutil.which("curl") or "curl"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
PROXY = "http://127.0.0.1:10090"
BASE = "https://commons.wikimedia.org/wiki/Special:FilePath/"

# (Wikimedia 文件名, 落盘名) —— 对应 audio_map.rpy 的 SFX 表
FILES = [
    # 心跳（现有已下，但用 Wikimedia 版本替换以更清晰）
    ("Heartbeat speedsup.wav", "sfx_heartbeat.mp3"),  # 保留 .mp3 名（转换格式待做）
    
    # 玻璃破碎
    ("Glass breaking (Gravity Sound).wav", "sfx_glass_break.mp3"),
    
    # 脚步
    ("Footstep on Gravel (Gravity Sound).mp3", "sfx_footsteps.mp3"),
    
    # 风
    ("Wind in Swedish pine forest at 25 mps.ogg", "sfx_wind.mp3"),
    
    # 雷
    ("Thunder 01.ogg", "sfx_thunder.mp3"),
    
    # 鸟鸣
    ("Birds Perungalathur Reserved Forest.wav", "sfx_bird.mp3"),
    
    # 雨
    ("Sound of light rainfall.ogg", "sfx_rain.mp3"),
    
    # 纸张翻动
    ("Book paper pages assorted.ogg", "sfx_paper.mp3"),
    
    # 钟声
    ("Klang der Glocke des Schlosses Winsen.ogg", "sfx_bell_big.mp3"),
    
    # 时钟
    ("Grandfather Clock Ticking.ogg", "sfx_clock_tick.mp3"),
    
    # 教堂钟（小）
    ("Bytom Assumption church bell ringing 2021.ogg", "sfx_bell_small.mp3"),
    
    # 火（Blaze Type 可能不是音效，先试）
    ("Blaze Type.ogg", "sfx_fire.mp3"),
    
    # 水
    ("Rain (1).ogg", "sfx_water.mp3"),
]


def fetch_fresh(url, tmp, per_try=60, max_tries=3):
    for i in range(max_tries):
        cmd = [CURL, "-L", "-A", UA, "--proxy", PROXY,
               "--retry", "2", "--retry-delay", "2",
               "-o", tmp, url]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=per_try)
        except subprocess.TimeoutExpired:
            print("    [轮 %d] 超时，重下…" % (i + 1), flush=True)
            continue
        if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 1024:
            return True
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        print("    [轮 %d] rc=%s，重下…" % (i + 1, r.returncode), flush=True)
    return False


def main():
    print("=== SFX 下载 v1：下载 %d 个 ===" % len(FILES), flush=True)
    ok, fail = 0, 0
    for fname, outname in FILES:
        dst = os.path.join(SFX_DIR, outname)
        if os.path.exists(dst) and os.path.getsize(dst) > 1024:
            print("  [已存在] %s" % outname, flush=True)
            ok += 1
            continue
        url = BASE + urllib.parse.quote(fname)
        tmp = os.path.join(TMP, outname)
        print("  [下载] %s -> %s" % (fname[:50], outname), flush=True)
        if fetch_fresh(url, tmp):
            shutil.move(tmp, dst)
            sz = os.path.getsize(dst)
            print("    OK  %d B" % sz, flush=True)
            ok += 1
        else:
            print("    FAIL", flush=True)
            fail += 1
    print("=== 完成: OK=%d  FAIL=%d ===" % (ok, fail), flush=True)


if __name__ == "__main__":
    main()
