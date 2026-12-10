# -*- coding: utf-8 -*-
"""同步基线：pattern_theatre.rpy 907 -> 913（echo 版 Act1 补环境音）＋ 订正上轮误判"""
import io
import os
import shutil

TARGET = os.path.join(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）",
                      "tools", "_verify_progress_doc.py")
BAK = TARGET + ".bak_20261014_echo_act1"
if not os.path.exists(BAK):
    shutil.copy2(TARGET, BAK)
    print("备份 ->", os.path.basename(BAK))

text = io.open(TARGET, encoding="utf-8").read()
OLD = '("pattern_theatre.rpy", 907, \'🔄 **2026-10-14 通道改写 audio⇒sound（EVA）**'
n = text.count(OLD)
print("锚点命中 =", n)
if n != 1:
    i = text.find('("pattern_theatre.rpy"')
    print("实际：%r" % text[i:i + 70])
    raise SystemExit("FATAL %d" % n)

NOTE = ("🔄 **2026-10-14 echo 版 Act1 补壁炉环境音（EVA）**：echo 版（回响页「⟳ 重演这段演出」"
        "入口，`screens/hypothesis_ui.rpy:666` 条件 `len(store.hs_reflect_fired) >= 10` ⇒ "
        "`Function(_pattern_echo_trigger)` ⇒ `pattern_theatre.rpy:417` `renpy.jump(\"pattern_theatre_echo\")`）"
        "Act1 与觉醒版 Act1 **等长 15.0s** 却只有瞬时点烛音 ⇒ 按同法补 "
        "`ambience_fireplace`（loop/vol 0.12/fadein 3.0），`pause 15.0` 拆为 "
        "**12.0 + stop fadeout 3.0 + 3.0**（时长守恒 15.0，与觉醒版 Act1 完全一致）。"
        "⛔ 不动 Act2（echo 10s vs 觉醒 25s，已减半的精简版）／Act3。"
        "🔴 **订正上轮误判**：上轮我曾据「全库零 `pattern_theatre_echo` 字面量」判它是死代码——"
        "错在①只扫 label 字面量、漏了**函数间接跳转**（入口用函数名、jump 在被我 grep -v 滤掉的文件里）"
        "②首次还把 `hypothesis_ui.rpy` 路径猜成 systems/（实际 screens/）、报了 No such file 却没深究。"
        "判据 35hl 第三次现场。净 +6 行 ⇒ **907→913**（纯 CRLF）。"
        "⭐ 第二次用 `tools/wb_io.py` 落盘。备份 `pattern_theatre.rpy.bak_20261014_echo_act1`；"
        "lint rc=0 零 error。🔄 **2026-10-14 通道改写 audio⇒sound（EVA）**")

NEW = "(" + '"pattern_theatre.rpy", 913, \'' + NOTE
text2 = text.replace(OLD, NEW, 1)
assert text2 != text
tmp = TARGET + ".tmp_echo"
with io.open(tmp, "wb") as f:
    f.write(text2.encode("utf-8"))
os.replace(tmp, TARGET)
t = io.open(TARGET, encoding="utf-8").read()
for kw in ('("pattern_theatre.rpy", 913,', '("pattern_theatre.rpy", 907,'):
    print("  %-36s %d 次" % (kw, t.count(kw)))
