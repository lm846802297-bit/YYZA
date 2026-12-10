#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（fetch_bgm 族）——已被 `fetch_bgm.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》BGM 下载脚本 v8（替代曲：剩余 7 个缺口的 Incompetech 替代）
========================================================================
目标：把「纯魔王魂/DOVA 手动缺口」全部转成 Incompetech 可自动下载的替代曲。
7 首均经 pieces.json 确认真实 filename + HEAD 200 验证，场景氛围匹配理由见脚本注释。
落盘为 .mp3，并把 audio_map.rpy 对应 7 条 `.ogg` 引用改为 `.mp3`。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BGM_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "bgm")
TMP = "C:/__yyza_bgm_tmp"
os.makedirs(TMP, exist_ok=True)
os.makedirs(BGM_DIR, exist_ok=True)

CURL = shutil.which("curl") or "curl"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
BASE = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/"

# (源曲名 mp3, 落盘文件名, 匹配场景/理由)
FILES = [
    ("Zombie Hoodoo.mp3",                "bgm_hub_ambient.mp3",  "搜查枢纽环境铺底（Eerie 诡异环境）"),
    ("Vanishing.mp3",                    "bgm_void_mystery.mp3", "谱系图神秘留白（Dark/Eerie/Mysterious）"),
    ("Pop Goes the Weasel.mp3",          "bgm_twins_creepy.mp3", "双胞胎诡异童谣（童谣旋律变奏）"),
    ("Water Prelude.mp3",                "bgm_lake.mp3",         "湖边/湖心平静暗流（Calming+Mysterious）"),
    ("Ominous.mp3",                      "bgm_reveal.mp3",       "真相揭示压迫（曲名即不祥）"),
    ("Phantom from Space.mp3",           "bgm_illusion.mp3",     "第二层释义幻觉铺底（幽灵感）"),
    ("Touching Moments Four - Melody.mp3","bgm_testimony.mp3",   "木更津证词沉静钢琴"),
]

# audio_map.rpy 中把这几条 .ogg 引用改成 .mp3
AUDIO_MAP = os.path.join(ROOT, "YYZA", "game", "data", "audio_map.rpy")


def fetch_fresh(url, tmp, per_try=900, max_tries=40):
    for i in range(max_tries):
        cmd = [CURL, "-L", "-A", UA, "--retry", "2", "--retry-delay", "2",
               "-o", tmp, url]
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
    ok = fail = 0
    for src, name, reason in FILES:
        dest = os.path.join(BGM_DIR, name)
        if os.path.exists(dest) and os.path.getsize(dest) > 1024:
            print("跳过（已完好）: %s  # %s" % (name, reason), flush=True)
            ok += 1
            continue
        url = BASE + src.replace(" ", "%20")
        tmp = os.path.join(TMP, name)
        print("[%s] 下载…  # %s" % (name, reason), flush=True)
        if fetch_fresh(url, tmp):
            shutil.move(tmp, dest)
            print("  OK   %-24s %9d B" % (name, os.path.getsize(dest)), flush=True)
            ok += 1
        else:
            print("  FAIL %s（已达最大重试）" % name, flush=True)
            fail += 1

    # 改 audio_map.rpy：7 条 .ogg → .mp3
    if os.path.exists(AUDIO_MAP):
        with open(AUDIO_MAP, "r", encoding="utf-8") as f:
            c = f.read()
        olds = ["bgm_hub_ambient.ogg", "bgm_void_mystery.ogg", "bgm_twins_creepy.ogg",
                "bgm_lake.ogg", "bgm_reveal.ogg", "bgm_illusion.ogg", "bgm_testimony.ogg"]
        changed = 0
        for old in olds:
            new = old.replace(".ogg", ".mp3")
            if old in c:
                c = c.replace(old, new)
                changed += 1
        if changed:
            with open(AUDIO_MAP, "w", encoding="utf-8") as f:
                f.write(c)
            print("audio_map.rpy 已更新 %d 条 .ogg→.mp3" % changed, flush=True)
        else:
            print("audio_map.rpy 无需更新", flush=True)

    print("\n完成 %d 成功 / %d 失败。" % (ok, fail), flush=True)


if __name__ == "__main__":
    main()