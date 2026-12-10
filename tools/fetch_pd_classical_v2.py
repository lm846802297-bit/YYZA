#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
★ 当前版本（fetch_pd_classical 族）——改本族请改这里；历史版本仅存档，⛔ 勿改。
《有翼之暗》PD 古典录音下载 v2（Wikimedia Commons，HEAD 定位真实 URL + 流式 GET）
==================================================================================
坑（2026-09-11 实测）：
  1. 手动拼 upload.wikimedia.org 哈希路径 → 404/超时；必须先用 HEAD 打
     commons.wikimedia.org/wiki/Special:FilePath/<文件名>，取 302 后的
     **完整最终 URL**（带 ?utm_source= 参数）再 GET。
  2. curl 对 Wikimedia 大文件 GET 不稳（curl=28 超时、0 字节），改用 urllib
     流式读取（边读边写，不限超时，只测连接后持续读）。
  3. 探测太频繁会 429（Too Many Requests）——重试间隔 15s 起。
落盘：
  - bgm_schubert_tod.ogg    ← Schubert《死神与少女》D.810 Mvt1（Yorkside Quartet，11.9MB）
  - bgm_dvorak_american.flac ← Dvořák《美国》Op.96 III. Molto vivace（Musopen，38MB）
  Ren'Py 原生支持 ogg/flac；audio_map.rpy 已指向同名文件，落盘即生效。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import shutil
import ssl
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BGM_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "bgm")
TMP = "C:/__yyza_bgm_tmp"
os.makedirs(TMP, exist_ok=True)
os.makedirs(BGM_DIR, exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0"}
CTX = ssl.create_default_context()

FILES = [
    ("File:Yorkside Quartet Death and the Maiden Mvt 1.ogg", "bgm_schubert_tod.ogg"),
    ("File:Dvořák - String Quartet No. 12 in F major, Op. 96 'American' - III. Molto vivace (Musopen String Quartet).flac",
     "bgm_dvorak_american.flac"),
]


def resolve_real_url(file_title, tries=6):
    """HEAD Special:FilePath 取 302 后完整 URL（带 utm 参数）"""
    fp = "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(file_title, safe="")
    for i in range(tries):
        try:
            req = urllib.request.Request(fp, method="HEAD", headers=UA)
            r = urllib.request.urlopen(req, timeout=30, context=CTX)
            return r.geturl()
        except Exception as e:
            print("    resolve 失败(%d/%d): %s" % (i + 1, tries, repr(e)[:100]), flush=True)
            time.sleep(15)
    return None


def stream_get(url, dest):
    """流式 GET：只对连接设超时，读取不设（避免大文件限速中断）"""
    req = urllib.request.Request(url, headers=UA)
    r = urllib.request.urlopen(req, timeout=60, context=CTX)
    sz = 0
    with open(dest, "wb") as f:
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            f.write(chunk)
            sz += len(chunk)
    return sz


def main():
    print("PD 古典下载 v2 → %s" % BGM_DIR, flush=True)
    ok = fail = 0
    for title, name in FILES:
        dest = os.path.join(BGM_DIR, name)
        if os.path.exists(dest) and os.path.getsize(dest) > 1024:
            print("跳过（已完好）: %s" % name, flush=True)
            ok += 1
            continue
        print("[%s] 解析真实 URL…" % name, flush=True)
        real = resolve_real_url(title)
        if not real:
            print("  FAIL %s（无法解析 URL）" % name, flush=True)
            fail += 1
            continue
        print("  URL: %s" % real[:110], flush=True)
        tmp = os.path.join(TMP, name)
        try:
            sz = stream_get(real, tmp)
            if sz > 1024:
                shutil.move(tmp, dest)
                print("  OK   %-24s %9d B" % (name, sz), flush=True)
                ok += 1
            else:
                print("  FAIL %s（文件过小 %dB）" % (name, sz), flush=True)
                fail += 1
        except Exception as e:
            print("  FAIL %s: %s" % (name, repr(e)[:120]), flush=True)
            fail += 1
    print("完成 %d 成功 / %d 失败。" % (ok, fail), flush=True)


if __name__ == "__main__":
    main()
