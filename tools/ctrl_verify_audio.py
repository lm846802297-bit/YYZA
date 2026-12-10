#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：verify_audio.py（音频映射 ↔ 磁盘资产对账）

⚠️ 为什么这个对照特殊（必读）
----------------------------------------------------------------------------
真实音频目录体量：`YYZA/game/audio/bgm` 42 文件 **306.11 MB**、
`YYZA/game/audio/sfx` 61 文件 **55.11 MB** ⇒ 全量镜像 ≈ 361 MB，不可接受
（且任务硬性规定 ⑤：⛔ 不复制整个 YYZA 的图片/音频）。
因此本对照采取**折中**：
  · 沙箱里只镜像门禁要读的两个 .rpy（映射表／通道注册）＋报告落盘位置；
  · 用 `patch_gate` 把门禁里的 `BGM_DIR` / `SFX_DIR` 两行**定点改写**为
    真实仓库音频目录的**只读绝对路径** —— 只 `os.listdir`，⛔ 不复制、不写、不删。
  · 注入的是一条指向**不存在资产**的 MUSIC 表项 ⇒ 必须报 FATAL。
若 Lead 不接受「沙箱只读真实音频目录」这一折中，本对照可退化为 SKIP＋证据
（证据＝门禁源码行号 ＋ 上述体量实测），请由 Lead 处置。

注入：在 `YYZA/game/data/audio_map.rpy` 首行前置
      `MUSIC = {"ctrl_bogus_cue": "bgm_ctrl_missing_ctrl.mp3"}` ——
      门禁 `extract_table` 用 `re.search` 取**第一个** `MUSIC = {`，故它抢占正表。
期望：报出 `[MUSIC] 'ctrl_bogus_cue' 引用 bgm_ctrl_missing_ctrl.mp3 —— 磁盘缺失`（FATAL）⇒ rc=1。

⛔ 本文件只在 `_st_ctrl/` 沙箱里写副本；真实 `docs/03_质检与审计/_audio_audit_latest.md` 不被改动。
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
GATE = "verify_audio.py"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_ABS = ROOT.replace("\\", "/") + "/YYZA/game/audio"

FILES = [
    "YYZA/game/data/audio_map.rpy",
    "YYZA/game/systems/audio_system.rpy",
    # 兼作 `docs/03_质检与审计/` 目录占位（门禁会向该目录写报告）
    "docs/03_质检与审计/_audio_audit_latest.md",
]

INJECTIONS = [{
    "rel": "YYZA/game/data/audio_map.rpy",
    "prepend": 'MUSIC = {"ctrl_bogus_cue": "bgm_ctrl_missing_ctrl.mp3"}\n',
}]

# ⚠️ patch_gate 在「硬编码仓库根改写」之后应用 ⇒ new 里的真实仓库路径不会被改写
PATCH_GATE = [
    ('BGM_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "bgm")',
     'BGM_DIR = "%s/bgm"' % AUDIO_ABS),
    ('SFX_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "sfx")',
     'SFX_DIR = "%s/sfx"' % AUDIO_ABS),
]

EXPECT = [
    "[MUSIC] 'ctrl_bogus_cue' 引用 bgm_ctrl_missing_ctrl.mp3 —— 磁盘缺失",  # FATAL 条目本体
    "FATAL=1",                                                              # FATAL 计数
]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                         expect=EXPECT, base_rc=0, mut_rc=1,
                         args=["--stdout"], patch_gate=PATCH_GATE,
                         note="注入指向不存在音频资产的 MUSIC 表项（沙箱只读真实音频目录）"))
