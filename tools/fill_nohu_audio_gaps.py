# -*- coding: utf-8 -*-
"""【已退役 · QA239（2026-12-24）】《鸦》DLC 音频补全器 v1 原文件说明

原用途（2026-10-26）：按背景语义给换景/纯 BGM 段补 play_bg 与 MUSIC/AMBIENCE 条目。
为什么退役：
  · ±6 行窗口与子串判重已与现役写法脱节：QA239 重跑 --report 仍计划 92 项
    （74 个唯一 passage／11 个键重复共多出 18 项），其中 47 个键其实已在剧本别处调用；
    直接 --apply 会写出重复 play_bg 与重复 MUSIC/AMBIENCE 条目。
  · 旧 SCENE 表仍把 23 处户外环境音写成 `cicada`，与正式剧本的秋季设定
    （test_nohu_ambience.py 季节纪律：全表禁用 cicada）冲突。
  · 默认行为还会往 outputs/_audio_fill_plan.json 写副产物，已一并停止。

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
    print("⛔ tools/fill_nohu_audio_gaps.py 已退役（QA239）：旧计划 92 项中 47 键已在别处调用，")
    print("   --apply 会写入重复 play_bg / 过期 cicada 环境音，已永久禁用；本脚本不读表、不写任何文件。")
    print("   现役唯一入口：python tools/check_nohu_audio_wiring.py")
    return 2


if __name__ == "__main__":
    sys.exit(main())
