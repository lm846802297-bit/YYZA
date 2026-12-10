#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（fetch_bgm 族）——已被 `fetch_bgm.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》BGM / SFX 下载脚本 v5（分档超时 + 全新下载 + 跳过已完好文件）
========================================================================
实测结论（2026-09-11）：
  - Incompetech 限速严重（~17KB/s，且抖动大），且**不支持 Range 续传**
    （对 Range 请求返回 200 而非 206）→ 用 `curl -C -` 会整文件追加成损坏大文件。
  - 効果音ラボ 很快（74KB/3s）。
策略：
  - 仅做**全新下载**（覆盖写临时文件，绝不用 -C -），curl 返回 0 且 >1KB 即为干净完整文件。
  - BGM（6 首，源 Incompetech）用 900s/次 长超时 + 多次重试；SFX（3 个，源 効果音ラボ）用 120s/次。
  - 最终目录里**已存在且 >1KB 的文件跳过**（bgm_suspense_piano.mp3 已干净落盘，不再重下）。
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
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# (url, 落盘文件名, 目标目录, 每轮超时秒, 最大轮数)
FILES = [
    # ---------- SFX：効果音ラボ anime（快）----------
    ("https://soundeffect-lab.info/sound/anime/mp3/church-bell1.mp3",
     "sfx_church_bell.mp3", SFX_DIR, 120, 10,
     "https://soundeffect-lab.info/"),
    ("https://soundeffect-lab.info/sound/anime/mp3/heart1.mp3",
     "sfx_heartbeat.mp3", SFX_DIR, 120, 10,
     "https://soundeffect-lab.info/"),
    ("https://soundeffect-lab.info/sound/anime/mp3/clock-tower-bell1.mp3",
     "sfx_clock_tick.mp3", SFX_DIR, 120, 10,
     "https://soundeffect-lab.info/"),
    # ---------- BGM：Incompetech royalty-free（慢，长超时）----------
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Leaving%20Home.mp3",
     "bgm_journey.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Frost%20Waltz.mp3",
     "bgm_dawn.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Crusade.mp3",
     "bgm_return.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/The%20Complex.mp3",
     "bgm_hall_gothic.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
    ("https://incompetech.com/music/royalty-free/mp3-royaltyfree/Sneaky%20Snitch.mp3",
     "bgm_confront.mp3", BGM_DIR, 900, 40,
     "https://incompetech.com/"),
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


def main():
    print("临时盘: %s" % TMP, flush=True)
    # 先 SFX（快），后 BGM（慢）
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
    print("\n完成 %d 成功 / %d 失败（共 %d）。" % (ok, fail, len(FILES)), flush=True)


if __name__ == "__main__":
    main()
