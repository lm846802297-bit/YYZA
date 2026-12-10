#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（fetch_pd_classical 族）——已被 `fetch_pd_classical_v2.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》PD 古典录音下载（ch2_hisae_room A/B 面留声机）
================================================================
来源：Wikimedia Commons（公共版权录音，作者逝世 >70 年，PD 录音）
  - bgm_schubert_tod.ogg  ← Yorkside Quartet, Death and the Maiden Mvt 1
    https://commons.wikimedia.org/wiki/File:Yorkside_Quartet_Death_and_the_Maiden_Mvt_1.ogg
    （Schubert《死神与少女》D.810 弦乐四重奏，A 面，11.9MB ogg）
  - bgm_dvorak_american.flac ← Musopen String Quartet, Op.96 III. Molto vivace
    （Dvořák《美国》四重奏 B 面，38MB flac；Ren'Py 原生支持 flac）
落盘即生效（audio_map.rpy 已指向同名文件）。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import shutil
import subprocess
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BGM_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "bgm")
TMP = "C:/__yyza_bgm_tmp"
os.makedirs(TMP, exist_ok=True)
os.makedirs(BGM_DIR, exist_ok=True)

CURL = shutil.which("curl") or "curl"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

FILES = [
    ("https://upload.wikimedia.org/wikipedia/commons/4/42/Yorkside_Quartet_Death_and_the_Maiden_Mvt_1.ogg",
     "bgm_schubert_tod.ogg", 600),
    ("https://upload.wikimedia.org/wikipedia/commons/2/22/Dvo%C5%99%C3%A1k_-_String_Quartet_No._12_in_F_major%2C_Op._96_%27American%27_-_III._Molto_vivace_%28Musopen_String_Quartet%29.flac",
     "bgm_dvorak_american.flac", 900),
]


def main():
    print("PD 古典下载 → %s" % BGM_DIR, flush=True)
    ok = fail = 0
    for url, name, timeout in FILES:
        dest = os.path.join(BGM_DIR, name)
        if os.path.exists(dest) and os.path.getsize(dest) > 1024:
            print("跳过（已完好）: %s" % name, flush=True)
            ok += 1
            continue
        tmp = os.path.join(TMP, name)
        cmd = [CURL, "-L", "-A", UA, "--retry", "3", "--retry-delay", "2",
               "-o", tmp, url]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            print("  FAIL %s（超时）" % name, flush=True)
            fail += 1
            continue
        if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 1024:
            shutil.move(tmp, dest)
            print("  OK   %-26s %9d B" % (name, os.path.getsize(dest)), flush=True)
            ok += 1
        else:
            print("  FAIL %s（curl=%s）" % (name, r.returncode), flush=True)
            fail += 1
    print("完成 %d 成功 / %d 失败。" % (ok, fail), flush=True)


if __name__ == "__main__":
    main()
