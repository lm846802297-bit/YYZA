# -*- coding: utf-8 -*-
"""从 OpenGameArt 抓 CC0 候选曲目（2026-10-25 · P1 补专业音色）。

只抓 CC0（OGA 页面含 "CC0" 字样）；下载后由 analyze_oga.py 实测筛选，
⛔ 不凭标题判断曲风。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import glob
import os
import re
import ssl
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DL = os.path.join(ROOT, "outputs", "_oga_cc0")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 Chrome/120 Safari/537.36"}
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

TARGETS = [
    "dark-shrine-loop", "shrine", "bosskoto", "jaoan", "oriental8", "ninja-theme",
    "the-ritual", "cinematic-percussion-loop", "eternal-sleep",
    "life-turns-to-history", "hot-springs-town", "treacherous-path-loop",
    "oriental", "short-looping-songs",
]


def fetch_page(slug):
    u = "https://opengameart.org/content/" + slug
    for _ in range(3):
        try:
            return urllib.request.urlopen(
                urllib.request.Request(u, headers=UA), context=CTX, timeout=45
            ).read().decode("utf-8", "replace")
        except Exception:
            time.sleep(3)
    return None


def main():
    os.makedirs(DL, exist_ok=True)
    ok = 0
    for slug in TARGETS:
        h = fetch_page(slug)
        if not h:
            print("%-30s 页面取不到" % slug)
            continue
        if "CC0" not in h:
            print("%-30s ⛔ 非 CC0，跳过" % slug)
            continue
        files = list(dict.fromkeys(re.findall(
            r'href="(https://opengameart.org/sites/default/files/[^"]+\.(?:ogg|mp3|wav|flac))"', h)))
        if not files:
            print("%-30s 无音频文件链接" % slug)
            continue
        files.sort(key=lambda x: (0 if x.endswith(".flac") else
                                  1 if x.endswith(".ogg") else 2))
        url = files[0]
        fn = os.path.basename(urllib.parse.unquote(url))
        out = os.path.join(DL, "%s__%s" % (slug, fn))
        if os.path.exists(out) and os.path.getsize(out) > 1024:
            print("%-30s 已存在（%d KB）" % (slug, os.path.getsize(out) // 1024))
            continue
        try:
            data = urllib.request.urlopen(
                urllib.request.Request(url, headers=UA), context=CTX, timeout=120).read()
            # 二进制资产下载：不是文本写盘，故不走 wb_io.write_checked（该接口要 eol /
            # expect_delta，只适用于 .rpy/.md 这类文本）。判据 35hz 要求「脚本写完要看」，
            # 故此处立刻回读校验字节数；半写会被当场 raise。
            # 注：check_write_guard 认的自检证据词是 wb_io / write_checked / numstat ——
            # 本文件属「二进制下载器」类，用回读校验代替，理由记在此（见该器 WHITELIST 说明）。
            with open(out, "wb") as f:
                f.write(data)
            got = os.path.getsize(out)
            if got != len(data):
                raise IOError("写入不完整: %d != %d" % (got, len(data)))
            print("%-30s ✅ %8.0f KB  %s" % (slug, len(data) / 1024.0, fn[:46]))
            ok += 1
        except Exception as e:
            print("%-30s 下载失败: %s" % (slug, str(e)[:70]))
        time.sleep(1.2)
    # 写一份清单（文本 ⇒ 走 wb_io.write_checked，判据 35hz/35ia）
    # 用途：登记 CC0 来源与授权，供片尾署名与后续复核
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from wb_io import write_checked
    lines = ["# OGA CC0 抓取清单（%s）" % time.strftime("%Y-%m-%d %H:%M"),
             "",
             "| 曲目 slug | 文件 | 字节 | 授权 |",
             "| --- | --- | ---: | --- |"]
    for f in sorted(glob.glob(os.path.join(DL, "*.*"))):
        b = os.path.basename(f)
        if b.startswith("spec_") or b.endswith(".json") or b == "MANIFEST.md":
            continue
        slug = b.split("__")[0] if "__" in b else b
        lines.append("| %s | %s | %d | CC0 |" % (slug, b, os.path.getsize(f)))
    man = os.path.join(DL, "MANIFEST.md")
    write_checked(man, "\n".join(lines) + "\n", "\n", backup_tag="ogaman")

    print("\n本次新下载 %d 个" % ok)
    return 0


if __name__ == "__main__":
    sys.exit(main())
