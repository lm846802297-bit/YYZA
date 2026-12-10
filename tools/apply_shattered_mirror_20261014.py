# -*- coding: utf-8 -*-
"""
[2026-10-14] cg_shattered_mirror 挂进 P16 ＋ 入画廊（主人「按你建议」）

位置：P16 `bg_infinite_mirror` → heartbeat → pause 2.5 → **【CG1 碎裂镜面 + 碎裂声】**
      → 头一句台词「你把香月读成了主谋。」
      ⇒ 视觉逻辑：递归镜像 → 碎裂（每块碎片一个读法）→ "你读出了另一个人"

⛔ 零时长成本：不加 pause，只加 3 行（scene + unlock + 音效）。
⛔ 宪法合规：只加画面不改事实；⛔ 非自拟文本（35gp 射程是台词/旁白/环境描写）。

⭐ 本脚本是 `tools/wb_io.py` 的**第一次实战**（write_checked 带 expect_delta 强校验）。
"""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wb_io import read_norm, write_checked, splice_lines

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
EPI = os.path.join(ROOT, "YYZA", "game", "script", "epilogue.rpy")
GAL = os.path.join(ROOT, "YYZA", "game", "systems", "gallery.rpy")

# ================================================================== A. epilogue.rpy
text, eol, raw = read_norm(EPI)
lines = text.split("\n")
print("epilogue.rpy eol=%r 行数=%d" % (eol, len(lines)))

ANCHOR_SCENE = ("    scene bg_infinite_mirror with Dissolve(3.0)"
                "          # B7 无限递归镜像·献祭纵深")
idx_scene = next((i for i, l in enumerate(lines) if l == ANCHOR_SCENE), None)
if idx_scene is None:
    raise SystemExit("FATAL 找不到 P16 无限镜像 scene")
# 其后：heartbeat(1) / pause 2.5(2) / 台词(3)
assert "ambience_heartbeat" in lines[idx_scene + 1], "anchor+1 不是心跳"
assert lines[idx_scene + 2].strip() == "pause 2.5", "anchor+2 不是 pause 2.5"
assert "你把香月读成了主谋" in lines[idx_scene + 3], "anchor+3 不是头句台词"
print("锚点定位 OK：L%d 无限镜像，台词在 L%d" % (idx_scene + 1, idx_scene + 4))

BLOCK = [
    "    # ↓ [2026-10-14] CG1 碎镜（523KB 死资产转在用）：递归镜像 → 碎裂镜面，",
    "    #   每块碎片一个读法，紧接「你读出了另一个人」；⛔ 不加 pause（零时长成本）。",
    '    scene cg_shattered_mirror with Dissolve(2.5)'
    '         # CG1 碎裂镜面·献祭纵深',
    '    $ unlock_cg("cg_shattered_mirror")'
    '   # [2026-10-14] 画廊解锁（已入 CG_CATALOG）',
    '    play sound "audio/sfx/sfx_glass_shatter.ogg"'
    '         # 碎裂声（复用 P15 S2）',
]
new_lines = splice_lines(lines, [(idx_scene + 3, "\n".join(BLOCK))])
write_checked(EPI, "\n".join(new_lines), eol, expect_delta=len(BLOCK),
              backup_tag="shattered",
              must_contain=('scene cg_shattered_mirror with Dissolve(2.5)',
                            'unlock_cg("cg_shattered_mirror")',
                            'sfx_glass_shatter.ogg'),
              must_not_contain=("play audio",))

# ================================================================== B. gallery.rpy
text2, eol2, raw2 = read_norm(GAL)
print("\ngallery.rpy eol=%r 行数=%d" % (eol2, text2.count("\n") + 1))

cg_anchor = ('        # 2026-09-13 主人裁定：雾中人影 R01-R21 不再进入档案'
             '（仍可在剧本中 unlock 但档案不显示）')
cg_new = "\n".join([
    '        # 2026-10-14 · CG1 碎裂镜面入画廊：P16 无限镜像段 scene 演出（此前',
    '        #   仅 images_cg.rpy 有定义、全库零 scene 调用＝死资产）。',
    '        #   标题 ⛔ 不写「镜／元层」等机制词 ⇒ 取画面特征；日期栏「尾声」。',
    '        "cg_shattered_mirror":    ("碎镜回廊",             "尾声",  "cg_shattered_mirror.jpg"),',
])
if text2.count(cg_anchor) != 1:
    raise SystemExit("FATAL CG 锚点 %d" % text2.count(cg_anchor))
text2 = text2.replace(cg_anchor, cg_new + "\n" + cg_anchor, 1)
write_checked(GAL, text2, eol2, expect_delta=4, backup_tag="shattered",
              must_contain=('"cg_shattered_mirror"', '"碎镜回廊"'))

print("\n=== 落盘结果 ===")
t = io.open(EPI, encoding="utf-8").read()
for kw in ("scene cg_shattered_mirror", "unlock_cg(\"cg_shattered_mirror\")",
           "sfx_glass_shatter.ogg", "renpy.music.play("):
    print("  %-38s %d 次" % (kw, t.count(kw)))
g = io.open(GAL, encoding="utf-8").read()
print("  gallery CG_CATALOG 新增条目：%d" % g.count('"cg_shattered_mirror"'))
