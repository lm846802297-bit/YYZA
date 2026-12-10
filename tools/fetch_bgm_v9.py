#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（fetch_bgm 族）——已被 `fetch_bgm.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》OP/ED 占位曲下载（v9）
====================================================================
主人授权先用 Incompetech 占位（后续可自行替换）：
  - bgm_op.mp3 ← Tempting Secrets（Dark/Epic/Uplifting/Somber，暗黑哥特开篇定调）
  - bgm_ed.mp3 ← Angels We Have Heard (piano)（温润钢琴+宗教余韵，呼应教堂真相收尾）
落盘即生效；OP/ED 接线方式由主菜单/片尾代码决定（当前 audio_map 注释占位）。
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

FILES = [
    ("Tempting Secrets.mp3", "bgm_op.mp3"),
    ("Angels We Have Heard (piano).mp3", "bgm_ed.mp3"),
]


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
    for src, name in FILES:
        dest = os.path.join(BGM_DIR, name)
        if os.path.exists(dest) and os.path.getsize(dest) > 1024:
            print("跳过（已完好）: %s" % name, flush=True)
            ok += 1
            continue
        url = BASE + src.replace(" ", "%20")
        tmp = os.path.join(TMP, name)
        print("[%s] 下载…" % name, flush=True)
        if fetch_fresh(url, tmp):
            shutil.move(tmp, dest)
            print("  OK   %-20s %9d B" % (name, os.path.getsize(dest)), flush=True)
            ok += 1
        else:
            print("  FAIL %s（已达最大重试）" % name, flush=True)
            fail += 1
    print("完成 %d 成功 / %d 失败。" % (ok, fail), flush=True)


if __name__ == "__main__":
    main()