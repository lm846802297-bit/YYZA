# -*- coding: utf-8 -*-
"""
★ 当前版本（fetch_sfx 族）——改本族请改这里；历史版本仅存档，⛔ 勿改。
《有翼之暗》SFX 下载 v2（2026-09-14 · 音频系统 v1.0 资产补齐）
=====================================================================
从 Wikimedia Commons 下载纪实类 SFX（效果音ラボ/Wikimedia DNS 恢复后复用）。
只下合成器覆盖不到的 4 个（翻书/水流/水滴/风铃），真实扩展名落盘。

用法：
  python tools/fetch_sfx_v2.py
"""


import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import urllib.request
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "sfx")
BASE = "https://commons.wikimedia.org/wiki/Special:FilePath/"
UA = {"User-Agent": "YYZA-audio-fetch/1.0 (research)"}

# (Wikimedia 文件名, 目标映射名) —— 目标名与 audio_map.rpy SFX 表对齐
FILES = [
    ("Turning a page.ogg",                  "sfx_book_flip"),
    ("Water flowing pouring trickling.ogg", "sfx_water"),
    ("Water drops dripping.ogg",            "sfx_water_drop"),
    ("Sound of Wind chime in slight breeze include daily life noises.ogg", "sfx_wind_chime"),
]


def fetch(url, dst, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
        ctype = resp.headers.get("Content-Type", "")
        if not ctype.startswith("audio/") and not ctype.startswith("application/ogg"):
            print("    ⚠ 非音频 content-type: %s（仍落盘，供人工核查）" % ctype)
        if len(data) < 1024:
            print("    ⚠ 文件过小 %d B" % len(data))
    with open(dst, "wb") as fh:
        fh.write(data)
    return len(data), ctype


def main():
    os.makedirs(SFX_DIR, exist_ok=True)
    # 目标扩展名从 audio_map.rpy 的表决定（wav/ogg/mp3 按实际格式）
    targets = {"sfx_book_flip": "ogg", "sfx_water": "ogg",
               "sfx_water_drop": "ogg", "sfx_wind_chime": "ogg"}
    ok, fail = 0, 0
    for fname, key in FILES:
        ext = targets[key]
        dst = os.path.join(SFX_DIR, key + "." + ext)
        if os.path.exists(dst) and os.path.getsize(dst) > 1024:
            print("  [已存在] %s" % os.path.basename(dst))
            ok += 1
            continue
        url = BASE + urllib.parse.quote(fname)
        print("  [下载] %s → %s" % (fname[:60], os.path.basename(dst)))
        try:
            size, ctype = fetch(url, dst)
            print("    OK %d B  (%s)" % (size, ctype))
            ok += 1
        except Exception as exc:  # noqa: BLE001
            print("    FAIL  %s" % exc)
            try:
                os.remove(dst)
            except OSError:
                pass
            fail += 1
    print("=== 完成: OK=%d FAIL=%d → %s ===" % (ok, fail, SFX_DIR))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
