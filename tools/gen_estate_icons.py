#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_estate_icons.py —— 探索地图 14 个地点的图标（2026-10-23 · 第 5 件套）

为什么自己画（⛔ 不用 AI 生图）：
  · 图标＝**UI 几何符号**，不是画。96px 上金线要 1.5–2px 才看得见，AI 出图缩到 96
    线宽不可控（鸦的 icon 是 1536px 大图，缩小后线宽常不足一像素）；
  · 自己画＝**确定性产物**：md5 与坐标都复现得出，⛔ 不引入 AI 产物登记/漂移门禁
    （`design/art-bible/AI出图产物登记.csv` 管的是 AI 出图，本脚本产物不在射程）；
  · 风格沿用鸦侧：纯黑底 ＋ 金线（金值取样自 `icon_nohu_palace.png`：均值 194,163,99／
    峰值 242,213,144）＋ 一圈弱辉光；上屏走 `Transform(..., blend="add")` 抠黑。

产物：`YYZA/game/images/ui/icon_estate_<pid>.png`（96×96 RGB）
      `tools/_estate_icons_preview.png`（联系表，人工过目用）

用法：python tools/gen_estate_icons.py            # 出图 + 预览
      python tools/gen_estate_icons.py --check     # 只核对产物是否齐全/尺寸对不对
"""
import io
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUTDIR = os.path.join(ROOT, "YYZA", "game", "images", "ui")
PREVIEW = os.path.join(HERE, "_estate_icons_preview.png")

SIZE = 96          # 上屏尺寸（地图屏当点在 96、可去点 72）
SS = 5             # 超采样倍数（画 480 再缩回 96，线才有抗锯齿）
GOLD = (206, 172, 104)
GOLD_HI = (242, 213, 144)
GLOW = (86, 68, 34)

PIDS = ["hall", "corridor", "portrait_hall", "ito_room", "arima_room", "hisae_room",
        "chapel", "storage_room", "ossuary", "hellgate", "rose_pergola",
        "greenhouse", "raven_tower", "lakeboat"]

# 中文名只用于预览联系表（⛔ 不进游戏；游戏里地名取 ESTATE_PLACES）
NAMES = {"hall": "门厅", "corridor": "走廊", "portrait_hall": "肖像廊",
         "ito_room": "伊都房", "arima_room": "有马房", "hisae_room": "日纱房",
         "chapel": "礼拜堂", "storage_room": "储藏室", "ossuary": "入殓所",
         "hellgate": "地狱之门", "rose_pergola": "蔷薇园", "greenhouse": "温室",
         "raven_tower": "鸦舍塔", "lakeboat": "湖船"}


class Pen(object):
    """96 单位坐标系里的画笔（内部一律 ×SS）。line 宽度用 96 单位，÷ 时自动换算。"""

    def __init__(self, d, width, fill):
        self.d = d
        self.w = width
        self.f = fill

    def _s(self, p):
        return (p[0] * SS, p[1] * SS)

    def line(self, p1, p2, w=None):
        self.d.line([self._s(p1), self._s(p2)], fill=self.f,
                    width=int(round((w or self.w) * SS)))

    def poly(self, pts, w=None):
        self.d.line([self._s(p) for p in pts], fill=self.f,
                    width=int(round((w or self.w) * SS)), joint="curve")

    def rect(self, box, w=None, r=0):
        b = [box[0] * SS, box[1] * SS, box[2] * SS, box[3] * SS]
        self.d.rounded_rectangle(b, radius=int(r * SS), outline=self.f,
                                 width=int(round((w or self.w) * SS)))

    def ellipse(self, box, w=None):
        b = [box[0] * SS, box[1] * SS, box[2] * SS, box[3] * SS]
        self.d.ellipse(b, outline=self.f, width=int(round((w or self.w) * SS)))

    def arc(self, box, a0, a1, w=None):
        b = [box[0] * SS, box[1] * SS, box[2] * SS, box[3] * SS]
        self.d.arc(b, a0, a1, fill=self.f, width=int(round((w or self.w) * SS)))

    def dot(self, c, r, fill=None):
        b = [(c[0] - r) * SS, (c[1] - r) * SS, (c[0] + r) * SS, (c[1] + r) * SS]
        self.d.ellipse(b, fill=fill or self.f)


# ────────────────────────────────────────────────────────── 14 个地点
def ic_hall(p):
    p.rect((22, 24, 74, 84))             # 门框
    p.rect((28, 32, 68, 78))             # 门扇
    p.line((48, 32), (48, 78))           # 双开缝
    p.line((22, 38), (74, 38), w=1.4)    # 门楣横档
    p.dot((43, 56), 1.4)
    p.dot((53, 56), 1.4)
    p.line((14, 88), (82, 88))
    p.line((20, 92), (76, 92))


def ic_corridor(p):
    p.rect((12, 26, 56, 86))
    p.rect((24, 34, 68, 80))
    p.rect((36, 42, 80, 74))
    p.line((80, 42), (80, 74), w=1.4)


def ic_portrait_hall(p):
    p.rect((22, 18, 74, 78))
    p.rect((30, 26, 66, 70))
    p.ellipse((41, 33, 55, 47))          # 头
    p.arc((34, 46, 62, 74), 180, 360)    # 肩
    p.line((18, 84), (78, 84))


def ic_ito_room(p):
    p.rect((16, 30, 28, 82))             # 床头板
    p.rect((28, 52, 80, 74))             # 床垫
    p.ellipse((31, 55, 45, 66))          # 枕头
    p.line((28, 74), (28, 84))
    p.line((80, 74), (80, 84))
    p.line((44, 52), (44, 74))


def ic_arima_room(p):
    p.line((16, 56), (80, 56))           # 桌面
    p.line((20, 56), (20, 86))
    p.line((76, 56), (76, 86))
    p.rect((30, 44, 48, 56))             # 纸
    p.line((33, 49), (45, 49))
    p.ellipse((56, 47, 64, 55))          # 墨水瓶
    p.line((24, 62), (40, 62))


def ic_hisae_room(p):
    p.ellipse((34, 14, 62, 50))          # 镜
    p.ellipse((39, 19, 57, 45))
    p.line((48, 50), (48, 62))
    p.line((26, 62), (70, 62))           # 台面
    p.line((30, 62), (30, 86))
    p.line((66, 62), (66, 86))
    p.line((26, 70), (70, 70))


def ic_chapel(p):
    p.poly([(26, 86), (26, 48), (38, 30), (48, 20), (58, 30), (70, 48), (70, 86)])
    p.line((48, 34), (48, 64))
    p.line((38, 44), (58, 44))
    p.line((20, 88), (76, 88))


def ic_storage_room(p):
    p.rect((14, 50, 52, 86))
    p.line((16, 52), (50, 84))
    p.line((50, 52), (16, 84))
    p.rect((42, 30, 76, 64))
    p.line((44, 32), (74, 62))
    p.line((74, 32), (44, 62))


def ic_ossuary(p):
    p.poly([(38, 16), (58, 16), (66, 36), (66, 52), (56, 86), (40, 86), (30, 52), (30, 36)],
           w=3.2)
    p.poly([(40, 22), (56, 22), (61, 38), (61, 50), (53, 80), (43, 80), (35, 50), (35, 38)],
           w=1.4)
    p.line((48, 40), (48, 70), w=1.4)
    p.line((41, 52), (55, 52), w=1.4)


def ic_hellgate(p):
    p.poly([(24, 88), (24, 46)])
    p.arc((24, 26, 72, 70), 180, 360)
    p.line((72, 46), (72, 88))
    for x in (34, 44, 54, 64):
        p.line((x, 40 if x in (44, 54) else 46), (x, 88), w=2.0)
    p.line((24, 66), (72, 66), w=2.0)
    p.line((18, 92), (78, 92))


def ic_rose_pergola(p):
    p.poly([(22, 88), (22, 52)])
    p.arc((22, 26, 74, 74), 180, 360)
    p.line((74, 52), (74, 88))
    for i in range(3):                       # 格架斜线
        p.line((22 + i * 8, 88), (22 + i * 8 - 10, 60), w=1.3)
        p.line((74 - i * 8, 88), (74 - i * 8 + 10, 60), w=1.3)
    p.poly([(30, 56), (36, 48), (42, 56), (50, 42), (58, 50), (66, 44)], w=1.4)  # 藤蔓
    for c in ((36, 48), (50, 42), (58, 50)):
        p.dot(c, 2.2)
    p.line((16, 90), (80, 90), w=2.0)


def ic_greenhouse(p):
    p.rect((12, 50, 84, 86))
    p.poly([(12, 50), (48, 20), (84, 50)])
    for x in (34, 48, 62):
        p.line((x, 50), (x, 86), w=1.4)
        p.line((x, 50), (48 + (x - 48) * 0.55, 30), w=1.2)
    p.line((12, 66), (84, 66), w=1.4)
    p.line((10, 90), (86, 90), w=2.0)


def ic_raven_tower(p):
    p.rect((32, 42, 64, 88))                 # 塔身
    p.poly([(26, 42), (48, 14), (70, 42)])   # 尖顶
    p.rect((43, 78, 53, 88), w=1.6)          # 塔门
    p.rect((45, 52, 51, 62), w=1.6)          # 窗
    p.line((32, 70), (64, 70), w=1.4)        # 腰线
    p.arc((38, 8, 58, 24), 200, 340, w=1.4)  # 尖顶上的鸦（弧＝展翼）
    p.dot((48, 12), 1.2)
    p.line((26, 90), (76, 90), w=2.0)


def ic_lakeboat(p):
    p.poly([(18, 56), (78, 56)])
    p.arc((18, 52, 78, 84), 0, 180)
    p.line((48, 56), (48, 22))               # 桅
    p.poly([(48, 24), (66, 50), (48, 50)])   # 帆
    p.line((20, 86), (52, 86), w=1.4)        # 水波
    p.line((36, 92), (76, 92), w=1.4)
    p.line((52, 86), (60, 86), w=1.4)


ICONS = {"hall": ic_hall, "corridor": ic_corridor, "portrait_hall": ic_portrait_hall,
         "ito_room": ic_ito_room, "arima_room": ic_arima_room, "hisae_room": ic_hisae_room,
         "chapel": ic_chapel, "storage_room": ic_storage_room, "ossuary": ic_ossuary,
         "hellgate": ic_hellgate, "rose_pergola": ic_rose_pergola,
         "greenhouse": ic_greenhouse, "raven_tower": ic_raven_tower,
         "lakeboat": ic_lakeboat}


def draw_icon(pid):
    """返回 96×96 RGB（纯黑底金线＋辉光），⛔ 无 alpha ⇒ 上屏必须 blend="add"。"""
    big = Image.new("RGB", (SIZE * SS, SIZE * SS), (0, 0, 0))
    glow = Image.new("RGB", (SIZE * SS, SIZE * SS), (0, 0, 0))
    fn = ICONS[pid]
    fn(Pen(ImageDraw.Draw(big), 2.6, GOLD))
    fn(Pen(ImageDraw.Draw(glow), 7.0, GLOW))
    glow = glow.filter(ImageFilter.GaussianBlur(5))
    out = Image.new("RGB", (SIZE * SS, SIZE * SS), (0, 0, 0))
    out = Image.blend(out, glow, 0.9)
    out = Image.composite(big, out, big.convert("L").point(lambda v: 255 if v > 8 else 0))
    # 金线峰值提亮：高光只落在已有金线上
    out = Image.blend(out, big, 0.0)
    out = Image.composite(big.point(lambda v: min(255, int(v * 1.12))), out,
                          big.convert("L").point(lambda v: 255 if v > 8 else 0))
    return out.resize((SIZE, SIZE), Image.LANCZOS)


def main(argv):
    check = "--check" in argv
    if check:
        bad = []
        for pid in PIDS:
            p = os.path.join(OUTDIR, "icon_estate_%s.png" % pid)
            if not os.path.exists(p):
                bad.append(pid + ":缺文件")
                continue
            im = Image.open(p)
            if im.size != (SIZE, SIZE) or im.mode != "RGB":
                bad.append("%s:%s/%s" % (pid, im.size, im.mode))
        print("＝ 图标产物核对：%d/%d 齐全%s" % (len(PIDS) - len(bad), len(PIDS),
                                          "，异常 " + str(bad) if bad else " ✅"))
        return 0 if not bad else 1

    ims = []
    for pid in PIDS:
        im = draw_icon(pid)
        p = os.path.join(OUTDIR, "icon_estate_%s.png" % pid)
        im.save(p)
        ims.append((pid, im))
        lit = sum(1 for v in im.convert("L").getdata() if v > 16)
        print("  %-14s %s 亮像素 %4d (%.1f%%)" % (pid, p, lit, 100.0 * lit / (SIZE * SIZE)))

    # 联系表：4 列 × 4 行，暖黑底 + 中文名（人工过目用）
    cell = 150
    sheet = Image.new("RGB", (cell * 4, cell * 4), (18, 15, 12))
    dr = ImageDraw.Draw(sheet)
    for i, (pid, im) in enumerate(ims):
        cx, cy = (i % 4) * cell, (i // 4) * cell
        sheet.paste(im.resize((120, 120), Image.LANCZOS), (cx + 15, cy + 5))
        dr.text((cx + 10, cy + 130), NAMES[pid], fill=(200, 172, 104))
        dr.text((cx + 78, cy + 130), pid, fill=(90, 84, 72))
    sheet.save(PREVIEW)
    print("＝ 已出 %d 个图标 ＋ 联系表 %s" % (len(ims), PREVIEW))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
