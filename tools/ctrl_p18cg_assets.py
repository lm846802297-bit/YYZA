#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_p18cg_assets.py —— 门禁 `tools/check_p18cg_assets.py` 的**沙箱式阳性对照**（判据 35ek／35fg①）

做法：
    驱动器把门禁 ＋ 它读的 **7 个输入**（3 个 .rpy ＋ 4 张 p18 CG，≈3.18 MB）复制到
    `_st_ctrl/check_p18cg_assets/`，只改沙箱副本，跑门禁，断言：
      ⓪ 基线 rc=0（23 项全 PASS）
      ① 往沙箱副本的 **定稿 CG 副本 `YYZA/game/images/cg/cg_p18_spectator.jpg` 尾追加 8 字节**
         ⇒ 第 ⑦ 项「定稿＝cand4（md5 一致）」应 FAIL，rc=1，
            且必须打印出该违规行（含两段不同 md5 前缀）
    跑完自动删除沙箱（⛔ 全程未触碰真实仓库文件；⛔ 未镜像 1.33 GB 的整个 YYZA）。

⚠️ 为什么只镜像这 7 个输入：
    门禁源码只读 `images_cg.rpy`／`systems/gallery.rpy`／`script/epilogue.rpy`／
    `images/cg/cg_p18_*.jpg`（①文件⑤链）＋ `美术/CG/cg_p18_看客_候选稿_去水印/cg_p18_spectator_cand4.jpg`（⑦核 md5）
    ⇒ 其余 5000+ 个图片/音频文件**与本门禁无关**（⛔ 不复制）。

⚠️ 为什么改「定稿」而不是删 cand4 源件：
    ⑦ 项是**像素等价**断言（md5(src cand4) == md5(dst 定稿)），
    改任一侧都能翻红；改**游戏内那一侧**更贴近真实事故形态（CG 被替换/串档），
    且门禁会把两段 md5 都打出来（可读性更好）。

用法：python tools/ctrl_p18cg_assets.py    （退出码 0＝对照成立／1＝抓不到）
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "check_p18cg_assets.py"

FILES = ["YYZA/game/images_cg.rpy",
         r"YYZA/game/systems/gallery.rpy",
         r"YYZA/game/script/epilogue.rpy",
         r"YYZA/game/images/cg/cg_p18_spectator.jpg",
         r"YYZA/game/images/cg/cg_p18_spectator_alt1.jpg",
         r"YYZA/game/images/cg/cg_p18_spectator_alt2.jpg",
         r"YYZA/game/images/cg/cg_p18_spectator_alt3.jpg",
         r"美术/CG/cg_p18_看客_候选稿_去水印/cg_p18_spectator_cand4.jpg"]

# 尾追加 8 字节 ⇒ 定稿副本 md5 必变（⛔ 只动沙箱副本）
INJECTIONS = [{"rel": r"YYZA/game/images/cg/cg_p18_spectator.jpg",
               "append": "CTRLINJ8"}]

EXPECT = ["FAIL ⑦定稿＝cand4（md5 一致）"]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         base_rc=0, mut_rc=1,
                         note="定稿 CG 副本尾追加 8 字节 ⇒ md5 核对应翻红"))
