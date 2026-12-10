# -*- coding: utf-8 -*-
"""
[2026-10-14 v2] echo 版 Act1 补壁炉环境音（纠正上一轮「echo 是死代码」的误判）

误判复盘（判据 35hl 第三次现场）：
  上轮我用 `grep pattern_theatre_echo` + `grep -v pattern_theatre.rpy` 判定「零调用」，
  但真实入口是**两级间接**：
      screens/hypothesis_ui.rpy:674  action Function(_pattern_echo_trigger)   ← 函数名，不含 label 字面量
      pattern_theatre.rpy:417       renpy.jump("pattern_theatre_echo")        ← 在我 grep -v 滤掉的文件里
  ⇒ 字面量扫描漏掉函数间接跳转；且我首次还把 hypothesis_ui.rpy 的路径猜成 systems/
     （实际在 screens/），报了 "No such file or directory" 却没深究。

✅ 入口实证（已读源码确认）：
  · screens/hypothesis_ui.rpy:666  `if len(store.hs_reflect_fired) >= 10:`（觉醒阈值）
  ·                             `textbutton "⟳ 重演这段演出": action Function(_pattern_echo_trigger)`
  · pattern_theatre.rpy:417       `renpy.hide_screen(...)` + `renpy.jump("pattern_theatre_echo")`

修复：echo 版 Act1 与觉醒版 Act1 **等长（15.0s）**却只有瞬时点烛音 ⇒ 按同法补 ambience_fireplace。
     ⛔ 不动 Act2（echo 10s vs 觉醒 25s，已减半的精简版，保持豁免）／Act3。
     时长守恒：15.0 = 播 12.0 + stop fadeout 3.0 + pause 3.0（与觉醒版 Act1 完全一致）。
"""
import io
import os
import sys

sys.path.insert(0, os.path.join(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）", "tools"))
from wb_io import read_norm, write_checked, splice_lines

PAT = os.path.join(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）",
                   "YYZA", "game", "systems", "pattern_theatre.rpy")

text, eol, raw = read_norm(PAT)
lines = text.split("\n")
print("pattern_theatre.rpy eol=%r 行数=%d" % (eol, len(lines)))

i_lbl = next((i for i, l in enumerate(lines) if l.startswith("label pattern_theatre_echo:")), None)
if i_lbl is None:
    raise SystemExit("FATAL 找不到 label pattern_theatre_echo")

# 校验 echo Act1 结构：candle → show screen act1 → pause 15.0 → hide screen act1
assert "pfx_candle_light" in lines[i_lbl + 2], "L+2 应点烛音"
assert "show screen pattern_theatre_act1_screen" in lines[i_lbl + 3], "L+3 应 show act1"
assert lines[i_lbl + 4].strip() == "pause 15.0", "L+4 应 pause 15.0，实际 %r" % lines[i_lbl + 4]
assert "hide screen pattern_theatre_act1_screen" in lines[i_lbl + 5], "L+5 应 hide act1"
print("echo Act1 结构校验 OK（L%d 起）" % (i_lbl + 1))

BLOCK = [
    '    # ↓ [2026-10-14] echo 版 Act1 与觉醒版 Act1 等长（15.0s）却只有瞬时点烛音 ⇒',
    '    #   补壁炉环境音（同觉醒版 Act1：ambience_fireplace，时长守恒 15.0=12+3+3）。',
    '    #   ⛔ 不动 Act2（echo 10s vs 觉醒 25s，已减半的精简版）／Act3。',
    '    play sound "audio/sfx/ambience_fireplace.mp3" loop volume 0.12 fadein 3.0',
]
SPLIT = [
    '    pause 12.0',
    '    stop sound fadeout 3.0',
    '    pause 3.0',
]

new_lines = splice_lines(lines, [
    (i_lbl + 3, "\n".join(BLOCK)),          # 在 show screen act1 之前插入环境音
    (i_lbl + 5, "\n".join(SPLIT)),          # 把原 pause 15.0 位置换成 12+stop+3
])
# 删掉原来的 pause 15.0（它现在位于 i_lbl+5+len(SPLIT) 之后？不——上面插入发生在它之前，
# 原 pause 15.0 索引随之前插入而后移。用内容定位删除最稳。
out = [l for l in new_lines if not (l.strip() == "pause 15.0"
                                    and new_lines.index(l) > i_lbl + 8)]
# ↑ 不可靠，改为：只删 echo Act1 段内那一个 pause 15.0
seg_end = next(i for i in range(i_lbl + 6, len(new_lines))
               if "hide screen pattern_theatre_act1_screen" in new_lines[i])
cleaned = new_lines[:seg_end]
for l in new_lines[seg_end:]:
    cleaned.append(l)
# 在 seg_end 之前若有 pause 15.0 则删除
cleaned = new_lines[:seg_end] + [l for l in new_lines[seg_end:]
                                 if True]
final = []
for i, l in enumerate(new_lines):
    if i < seg_end and l.strip() == "pause 15.0":
        continue
    final.append(l)

write_checked(PAT, "\n".join(final), eol, expect_delta=len(BLOCK) + len(SPLIT) - 1,
              backup_tag="echo_act1",
              must_contain=('play sound "audio/sfx/ambience_fireplace.mp3" loop volume 0.12 fadein 3.0',
                            'pause 12.0', 'stop sound fadeout 3.0'),
              must_not_contain=('pause 15.0',))

print("\n=== echo Act1 改后实况 ===")
t = io.open(PAT, encoding="utf-8").read().split(eol)
s = next(i for i, l in enumerate(t) if l.startswith("label pattern_theatre_echo:"))
for i in range(s, s + 14):
    print("  %4d: %s" % (i + 1, t[i][:100]))
print("\n  全文件 pause 15.0 残留：%d" % sum(1 for l in t if l.strip() == "pause 15.0"))
