#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""兼容入口 —— `check_cg_gap_fill.py` 的阳性对照（2026-11-07 起只做转发）。

🔴 本文件**不再维护实现**。唯一实现是登记表 accept 登记件
`tools/ctrl_cg_gap_fill.py`（19 项）。历史命令

    python tools/ctrl_check_cg_gap_fill.py

仍可用，直接转发到那份实现，避免两份同源夹具各自演化：

  · 登记件 `ctrl_cg_gap_fill.py` 旧版长到 **17 项**，独有「⑰ 右缝独坏点名 C2R」
    （2026-10-29 加）与 finally 的 `rmtree_safe`（判据 35xs）；
  · 本文件旧版长到 **18 项**，独有「C5 左右异色面板各对齐／右缝错配」
    （2026-11-06 加，当时编号⑰⑱），却把上面两样丢了。

2026-11-07 主人点名授权「合并双夹具」⇒ 取**并集＝19 项**（只增不减），
编号统一为：⑰ 右缝独坏点名 C2R／⑱ 异色面板各对齐／⑲ 右缝错配点名 C5。
`TH_PANEL_DELTA=8.0` 与 `TH_EDGE_DELTA=8.0` 均未动（35jg）。

⛔ 别把实现写回这里 —— 要加用例请改 `ctrl_cg_gap_fill.py`，
   否则又会出现「登记件跑不到新用例」的分叉。
"""
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from ctrl_cg_gap_fill import main  # noqa: E402  （同目录唯一实现）

if __name__ == "__main__":
    sys.exit(main())
