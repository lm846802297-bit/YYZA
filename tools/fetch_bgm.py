#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
★ 当前版本（fetch_bgm 族）——改本族请改这里；历史版本仅存档，⛔ 勿改。
《有翼之暗》BGM / SFX 本机一键下载脚本
========================================
用途：把可直链获取的音频落到 YYZA/game/audio/ 下，文件名与
      YYZA/game/data/audio_map.rpy 完全对应，落盘即自动生效。

为什么需要本机跑：WorkBuddy 沙箱会拦截「响应体下载」（握手/响应头可达、
文件体被网络层丢弃），故在本机执行本脚本。

覆盖范围（直链可达，自动下载）：
  - 6 首 Incompetech royalty-free 区 BGM
  - 3 个 効果音ラボ（anime 分类）音效
其余 JS 门控来源（魔王魂 / DOVA / Incompetech 非商用区 / 公共版权古典）
见 docs/05_音频/BGM下载清单_20260911.md，需在本机浏览器手动补。

运行：
  在项目根目录执行  python tools/fetch_bgm.py
  （用系统 Python 或 Ren'Py 自带 Python 均可；需能联网）
"""


import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BGM_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "bgm")
SFX_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "sfx")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# (url, 落盘文件名) —— 文件名必须与 audio_map.rpy 中的键一致
FILES = [
    # ---------- BGM：Incompetech royalty-free 直链 ----------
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
    # ---------- SFX：効果音ラボ anime 分类 ----------
    ("https://soundeffect-lab.info/sound/anime/mp3/church-bell1.mp3",
     "sfx_church_bell.mp3"),
    ("https://soundeffect-lab.info/sound/anime/mp3/heart1.mp3",
     "sfx_heartbeat.mp3"),
    ("https://soundeffect-lab.info/sound/anime/mp3/clock-tower-bell1.mp3",
     "sfx_clock_tick.mp3"),
]


def fetch(url, dest):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": "https://incompetech.com/",
    })
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = resp.read()
    with open(dest, "wb") as f:
        f.write(data)
    return len(data)


def main():
    os.makedirs(BGM_DIR, exist_ok=True)
    os.makedirs(SFX_DIR, exist_ok=True)
    ok = 0
    fail = 0
    for url, name in FILES:
        dest = os.path.join(BGM_DIR if name.startswith("bgm_") else SFX_DIR, name)
        if os.path.exists(dest) and os.path.getsize(dest) > 1024:
            print("跳过（已存在） : %s" % name)
            ok += 1
            continue
        try:
            sz = fetch(url, dest)
            print("OK   %-26s %9d B" % (name, sz))
            ok += 1
        except Exception as e:  # noqa: BLE001
            print("FAIL %-26s %s" % (name, e))
            fail += 1
    print("\n完成 %d 成功 / %d 失败（共 %d）。" % (ok, fail, len(FILES)))
    print("剩余曲库按 docs/05_音频/BGM下载清单_20260911.md 手动补（魔王魂/DOVA 等 JS 门控源）。")


if __name__ == "__main__":
    main()
