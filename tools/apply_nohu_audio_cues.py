# -*- coding: utf-8 -*-
"""【已退役 · QA239（2026-12-24）】《鸦》DLC 音频埋点器 v2 原文件说明

原用途（2026-10-25）：按《鸦DLC_配乐蓝图》的段标记把策划 passage 插进 nohu_ch*.rpy。
为什么退役：
  · 旧策划 passage 与现役 scene 语义键是两套体系。QA239 逐键对账：旧表 132 个键中
    仅 11 个与当前剧本实际调用一致；其余 121 个从未被调用，直接 --apply 会写出
    111 处过期 play_bg，打乱现役 QA234–QA236 已达成的 213 键接线。
  · 现役接线已由只读门禁统一兜底，不再需要自动改写剧本的埋点器。

现役唯一入口（只读）：
  python tools/check_nohu_audio_wiring.py
新增/调整场景音效请按现役 `scene` 语义直接写 `$ play_bg("...")` 并跑该门禁。
旧表只保留在 git 历史（2026-12-23 及之前的提交）；本文件不再读表、不再写盘。
"""
import sys


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if "--help" in args or "-h" in args:
        print(__doc__)
        return 0
    print("⛔ tools/apply_nohu_audio_cues.py 已退役（QA239）：旧策划键 132 个仅 11 个仍现役，")
    print("   --apply 会写出过期/重复 play_bg，已永久禁用；本脚本不读表、不写任何文件。")
    print("   现役唯一入口：python tools/check_nohu_audio_wiring.py")
    return 2


if __name__ == "__main__":
    sys.exit(main())
