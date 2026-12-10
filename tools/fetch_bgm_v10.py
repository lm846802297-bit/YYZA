#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（fetch_bgm 族）——已被 `fetch_bgm.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》BGM 扩库 v10 —— 21 个缺配场景的 8 首新曲下载
====================================================================
主人拍板"全做"后阶段 A：扩库到 32 首 BGM，覆盖 77/77 场景。
8 首新曲（Incompetech CC-BY 4.0，凭 pieces.json 精确匹配）：
  1. Despair and Triumph          -> bgm_ultimate_confront.mp3   极真对决
  2. Phantom from Space           -> bgm_dual_memory.mp3         双记忆（4 段复用）
  3. Hall of the Mountain King    -> bgm_dark_branch.mp3         暗黑分支
  4. Southern Gothic              -> bgm_secret_manor.mp3        密室庄主场景（7 段复用）
  5. Shadowlands 6 - The Pit      -> bgm_cellar.mp3              密室庄地窖
  6. Lamentation                  -> bgm_lament.mp3              对质失败/挫败
  7. The Path of the Goblin King v2 -> bgm_hall_gothic_v2.mp3    hall_gothic 变奏
  8. Death of Kings               -> bgm_queen.mp3               密室庄皇后/王室
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os, shutil, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BGM_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "bgm")
TMP = "C:/__yyza_bgm_tmp"
os.makedirs(TMP, exist_ok=True)
os.makedirs(BGM_DIR, exist_ok=True)

CURL = shutil.which("curl") or "curl"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
BASE = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/"

# (原始文件名, 落盘名)
FILES = [
    ("Despair and Triumph.mp3",          "bgm_ultimate_confront.mp3"),
    ("Phantom from Space.mp3",           "bgm_dual_memory.mp3"),
    ("Hall of the Mountain King.mp3",    "bgm_dark_branch.mp3"),
    ("Southern Gothic.mp3",              "bgm_secret_manor.mp3"),
    ("Shadowlands 6 - The Pit.mp3",      "bgm_cellar.mp3"),
    ("Lamentation.mp3",                  "bgm_lament.mp3"),
    ("The Path of the Goblin King v2.mp3", "bgm_hall_gothic_v2.mp3"),
    ("Death of Kings.mp3",               "bgm_queen.mp3"),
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
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        print("    [轮 %d] rc=%s，重下…" % (i + 1, r.returncode), flush=True)
    return False


def main():
    print("=== BGM 扩库 v10：下载 %d 首 ===" % len(FILES), flush=True)
    ok, fail = 0, 0
    for fname, outname in FILES:
        dst = os.path.join(BGM_DIR, outname)
        if os.path.exists(dst) and os.path.getsize(dst) > 1024:
            print("  [已存在] %s" % outname, flush=True)
            ok += 1
            continue
        url = BASE + fname.replace(" ", "%20")
        tmp = os.path.join(TMP, outname)
        print("  [下载] %s -> %s" % (fname, outname), flush=True)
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
