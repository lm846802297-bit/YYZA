# -*- coding: utf-8 -*-
"""同步基线：epilogue.rpy 2453 -> 2458（CG1 碎镜挂入 P16）"""
import io
import os
import shutil

TARGET = os.path.join(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）",
                      "tools", "_verify_progress_doc.py")
BAK = TARGET + ".bak_20261014_shattered"
if not os.path.exists(BAK):
    shutil.copy2(TARGET, BAK)
    print("备份 ->", os.path.basename(BAK))

text = io.open(TARGET, encoding="utf-8").read()
OLD = '("epilogue.rpy", 2453, "🔄 **2026-10-14 觉醒资产入画廊（EVA）**'
n = text.count(OLD)
print("锚点命中 =", n)
if n != 1:
    i = text.find('("epilogue.rpy"')
    print("实际：%r" % text[i:i + 80])
    raise SystemExit("FATAL %d" % n)

NOTE = ("🔄 **2026-10-14 CG1 碎镜挂入 P16（EVA）**：`cg_shattered_mirror`（523KB）此前"
        "**仅 images_cg.rpy:277 有定义、全库零 scene/show 调用＝死资产**（文档 §十 原写"
        "「已入库并挂接」与实测不符，已订正）。挂在 P16 `bg_infinite_mirror`→heartbeat→"
        "`pause 2.5` 之后、头句台词「你把香月读成了主谋。」之前——视觉逻辑＝递归镜像→"
        "**碎裂镜面（每块碎片一个读法）**→「你读出了另一个人」。⛔ **零时长成本**（不加 pause）；"
        "⛔ 只加画面不改事实、⛔ 非自拟文本（35gp 射程是台词/旁白/环境描写）。"
        "碎裂声复用 `sfx_glass_shatter.ogg`（P15 S2 在用，语义不同）。"
        "同时入画廊（CG_CATALOG「碎镜回廊」＋ unlock 埋点）。净 +5 行 ⇒ **2453→2458**"
        "（R 挂点零漂移：R11:1005/R12:849/R13:1161/R14:938/R18:483/R23:1138 "
        "均在插入点 :1990 之上）。⭐ 首次用 `tools/wb_io.py` 的 write_checked 落盘"
        "（expect_delta 强校验＋自动 .bak＋写完 git diff 自检）——判据 35ic。"
        "lint rc=0。🔄 **2026-10-14 觉醒资产入画廊（EVA）**")

NEW = "(" + chr(34) + "epilogue.rpy" + chr(34) + ", 2458, " + chr(34) + NOTE
text2 = text.replace(OLD, NEW, 1)
assert text2 != text
tmp = TARGET + ".tmp_sh"
with io.open(tmp, "wb") as f:
    f.write(text2.encode("utf-8"))
os.replace(tmp, TARGET)
t = io.open(TARGET, encoding="utf-8").read()
for kw in ('("epilogue.rpy", 2458,', '("epilogue.rpy", 2453,'):
    print("  %-28s %d 次" % (kw, t.count(kw)))
