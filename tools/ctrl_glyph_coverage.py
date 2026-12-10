#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：字形覆盖扫描 check_glyph_coverage.py（判据 35dh④：每条判据都要阳性对照）。

门禁机制（见 tools/check_glyph_coverage.py）：
    · 扫 `YYZA/game/**/*.rpy` 的全部字符串字面量 → 唯一显示字符集
    · 解析 4 款内置字体的 cmap；「渲染面口径」逐条语句判有效字体
    · fatal ＝ 字体文件缺失 或 任一 P0 字体在**渲染面**有缺口 ⇒ rc=1

镜像输入＝`YYZA/game` 下**全部 .rpy**（运行时枚举，门禁真正读的就是这一面）
          ＋ 4 款字体（字体缺失也会 rc=1，属同一判据的另一分支）。
⚠️ 只镜像 `.rpy` 与字体（不含图片/音频）：本门禁只读文本与字体，其余资产无关。

锚点为何选 `screens/coverage_matrix_player.rpy:50`（探针实测，⛔ 不能随便挑一句旁白）：
    门禁的**渲染面口径**只对「能静态判定有效字体」的语句计入字符。脚本里的裸字符串旁白走
    `style default` → `gui.text_font`；而 `gui.text_font` 在本项目 gui.rpy 里**没有**
    `define gui.text_font = "…"` 形态（GUI_FONT_RE 匹配不到 ⇒ default_font=None）⇒ 这类语句
    被归到字体键 `None`、**不参与任何字体缺口判定**（实测：注入到 d1_arrival.rpy 旁白 ⇒ 门禁
    仍 rc=0，属**静默漏检**）。故锚点必须是「块内显式 font＝P0 字体」的 text 语句
    （该文件共 6 条，`text "你的归因":` 唯一）。

本对照注入：把该行改成含 `\\U00020BB7`（CJK Ext-B，四款字体必无）
⇒ 渲染面口径的 P0 字体出现真实缺口 ⇒
   `P0 fonts/SourceHanSansCN-Regular.otf … ✗ 渲染面缺 1: 𠮷`
   `⛔ 存在真实 P0 缺口（渲染面口径），发布前必须处理。` ⇒ rc 由 0 变 1。
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
TOOLS = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(TOOLS)

# 门禁的扫描面＝YYZA/game 下全部 .rpy（枚举保证与真实仓库同步，新增文件自动纳入）
RPY = sorted(
    str(p.relative_to(REPO_ROOT)).replace("\\", "/")
    for p in (Path(REPO_ROOT) / "YYZA" / "game").rglob("*.rpy")
)

FILES = RPY + [
    "YYZA/game/fonts/SourceHanSansCN-Regular.otf",
    "YYZA/game/fonts/simhei.ttf",
    "YYZA/game/fonts/SourceHanSerifSC-Regular.otf",
    "YYZA/game/fonts/SourceHanSerifSC-Light.otf",
    "YYZA/game/fonts/SourceHanSansLite.ttf",
]

if __name__ == "__main__":
    sys.exit(run_control(
        gate="check_glyph_coverage.py",
        files=FILES,
        injections=[{
            "rel": "YYZA/game/screens/coverage_matrix_player.rpy",
            "old": '        text "你的归因":',
            # 🔴 2026-10-12 m06545 实测订正：上一版把转义写成 `\\U00020BB7`（Python 值里
            #    实际是**两个反斜杠**）⇒ `unescape()` 还原成字面 `\` ＋ ASCII `U00020BB7`，
            #    **不产生任何缺口**、对照恒绿。现改为**直接写真实字符**（U+20BB7「𠮷」），
            #    ⛔ 不依赖任何转义层数（最稳）。
            "new": '        text "你的归因𠮷":',
        }],
        expect=["✗ 渲染面缺 1", "⛔ 存在真实 P0 缺口（渲染面口径），发布前必须处理。"],
        note="字形门禁：注入 CJK Ext-B 生僻字 ⇒ P0 渲染面缺口应红灯",
    ))
