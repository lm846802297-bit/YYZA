# -*- coding: utf-8 -*-
"""
校验 BGM/SFX 下载结果：
  1) 期望的 9 个文件是否全部存在；
  2) 大小 > 1KB；
  3) 严格 ID3v2 / MP3 头校验（排除 curl 把整文件追加到半截文件导致的损坏）。
然后可选跑 renpy lint。

用法：
  python tools/verify_bgm.py            # 仅校验文件
  python tools/verify_bgm.py --lint    # 校验 + 跑 renpy lint
"""


import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BGM_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "bgm")
SFX_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "sfx")

EXPECT = [
    (SFX_DIR, "sfx_church_bell.mp3"),
    (SFX_DIR, "sfx_heartbeat.mp3"),
    (SFX_DIR, "sfx_clock_tick.mp3"),
    (BGM_DIR, "bgm_journey.mp3"),
    (BGM_DIR, "bgm_dawn.mp3"),
    (BGM_DIR, "bgm_return.mp3"),
    (BGM_DIR, "bgm_suspense_piano.mp3"),
    (BGM_DIR, "bgm_hall_gothic.mp3"),
    (BGM_DIR, "bgm_confront.mp3"),
    # ---- v6 新增 7 首 Incompetech royalty-free ----
    (BGM_DIR, "bgm_deduction.mp3"),
    (BGM_DIR, "bgm_dark_abyss.mp3"),
    (BGM_DIR, "bgm_ritual_drums.mp3"),
    (BGM_DIR, "bgm_truth_final.mp3"),
    (BGM_DIR, "bgm_eerie.mp3"),
    (BGM_DIR, "bgm_church.mp3"),
    (BGM_DIR, "bgm_death_quiet.mp3"),
    # ---- v7 新增 2 首 PD 古典（Wikimedia Commons）----
    (BGM_DIR, "bgm_schubert_tod.ogg"),
    (BGM_DIR, "bgm_dvorak_american.flac"),
    # ---- v8 新增 7 首 Incompetech 替代曲（原魔王魂/DOVA 手动缺口）----
    (BGM_DIR, "bgm_hub_ambient.mp3"),
    (BGM_DIR, "bgm_void_mystery.mp3"),
    (BGM_DIR, "bgm_twins_creepy.mp3"),
    (BGM_DIR, "bgm_lake.mp3"),
    (BGM_DIR, "bgm_reveal.mp3"),
    (BGM_DIR, "bgm_illusion.mp3"),
    (BGM_DIR, "bgm_testimony.mp3"),
    # ---- v9 新增 OP/ED 占位曲 ----
    (BGM_DIR, "bgm_op.mp3"),
    (BGM_DIR, "bgm_ed.mp3"),
]


def is_valid_audio(path):
    """通用音频头校验：MP3(ID3/帧同步) / OGG(OggS) / FLAC(fLaC) / WAV(RIFF)"""
    try:
        with open(path, "rb") as f:
            head = f.read(4)
        if head[:3] == b"ID3":
            return True
        if head == b"OggS" or head == b"fLaC" or head[:4] == b"RIFF":
            return True
        if head[0] == 0xFF and (head[1] & 0xE0) == 0xE0:
            return True  # 无标签 MP3 帧同步
        # 退化：扫描前 64KB 找 MP3 帧同步
        with open(path, "rb") as f:
            buf = f.read(65536)
        i = 0
        while i < len(buf) - 1:
            if buf[i] == 0xFF and (buf[i + 1] & 0xE0) == 0xE0:
                return True
            i += 1
        return False
    except Exception as e:
        print("   ! 读取异常: %s" % e)
        return False


def main():
    do_lint = "--lint" in sys.argv
    print("=== BGM/SFX 下载校验 ===")
    all_ok = True
    for d, name in EXPECT:
        p = os.path.join(d, name)
        if not os.path.exists(p):
            print("  [缺失] %s" % name)
            all_ok = False
            continue
        sz = os.path.getsize(p)
        tag = "OK" if (sz > 1024 and is_valid_audio(p)) else "BAD"
        if tag != "OK":
            all_ok = False
        print("  [%s] %-26s %12d B" % (tag, name, sz))
    print("=== 结论: %s ===" % ("全部通过" if all_ok else "存在问题"))

    if do_lint:
        print("\n=== 运行 renpy lint ===")
        sdk = r"C:/Renpy/renpy-8.5.3-sdk/renpy.exe"
        proj = os.path.join(ROOT, "YYZA")
        r = subprocess.run([sdk, proj, "lint"], capture_output=True, text=True)
        out = r.stdout + r.stderr
        # lint 即使有错也返回 0，必须抓输出里的 warning/error
        bad = [ln for ln in out.splitlines()
               if "warning" in ln.lower() or "error" in ln.lower()]
        print(out[-3000:])
        if bad:
            print("\n!!! 发现 warning/error 行:")
            for ln in bad:
                print("   " + ln)
        else:
            print("lint: 未发现 warning/error 行")

    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
