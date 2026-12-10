#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验证 p18 CG 落位：文件/声明/画廊/演出/解锁 五链完整。"""
import io
import os
import re
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
G = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "YYZA", "game")

def rd(rel):
    return io.open(os.path.join(G, rel), encoding="utf-8", errors="replace").read()

C = []
def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))

IDS = ["cg_p18_spectator", "cg_p18_spectator_alt1",
       "cg_p18_spectator_alt2", "cg_p18_spectator_alt3"]

# ① 文件存在
for i in IDS:
    p = os.path.join(G, "images", "cg", i + ".jpg")
    ck("①文件 %s" % i, os.path.exists(p),
       "%.0fKB" % (os.path.getsize(p) / 1024) if os.path.exists(p) else "缺")

# ② images_cg.rpy 声明
cg = rd("images_cg.rpy")
for i in IDS:
    ck("②声明 %s" % i,
       re.search(r"^image\s+%s\s*=" % re.escape(i), cg, re.M) is not None)

# ③ 画廊登记
gal = rd(r"systems\gallery.rpy")
for i in IDS:
    ck("③画廊 %s" % i, '"%s":' % i in gal)

# ④ p18 演出接线
ep = rd(r"script\epilogue.rpy")
seg18 = ep.split("label p18_anti_ending:")[1].split("label ")[0]
scenes = re.findall(r"^\s*scene\s+(\S+)", seg18, re.M)
ck("④演出用 cg_p18_spectator", "cg_p18_spectator" in scenes, str(scenes))
ck("④占位已撤（无 corridor 占位）",
   "bg_corridor2f_deep_night_n02" not in scenes, str(scenes))

# ⑤ 解锁接线（4 张）
for i in IDS:
    ck("⑤解锁 %s" % i, 'unlock_cg("%s")' % i in seg18)

# ⑥ 画廊解锁 ID 必须都在 CG_CATALOG（防 unlock_cg 静默无效）
for i in IDS:
    ck("⑥ID 在 CG_CATALOG（防静默无效）", '"%s":' % i in gal)

# ⑦ 定稿=cand4（像素等价校验：cg_p18_spectator 应等于源 cand4）
try:
    import hashlib
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "美术", "CG", "cg_p18_看客_候选稿_去水印",
                       "cg_p18_spectator_cand4.jpg")
    dst = os.path.join(G, "images", "cg", "cg_p18_spectator.jpg")
    if os.path.exists(src) and os.path.exists(dst):
        h1 = hashlib.md5(open(src, "rb").read()).hexdigest()
        h2 = hashlib.md5(open(dst, "rb").read()).hexdigest()
        ck("⑦定稿＝cand4（md5 一致）", h1 == h2, "%s vs %s" % (h1[:8], h2[:8]))
except Exception as e:
    ck("⑦定稿 md5 校验", False, str(e))

ok = sum(1 for _, o, _ in C if o)
for t, o, d in C:
    print("%s %s%s" % ("PASS" if o else "FAIL", t, (" | " + d) if d else ""))
print("\n汇总: PASS=%d FAIL=%d" % (ok, len(C) - ok))
sys.exit(0 if ok == len(C) else 1)