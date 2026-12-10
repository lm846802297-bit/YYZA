#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_estate_plan.py —— 苍鸦城馆内「剖面平面底图」（2026-10-23 · 探索玩法第 5 件套续）

为什么自己画（⛔ 不用 AI 生图）：
  · 底图必须与 **14 个图标坐标精确对位**。图标坐标是 `data/estate_map.rpy:ESTATE_PLACES`
    的 x,y（0–1 相对），上屏经 `screens/estate_map_screen.rpy:estate_map_x/estate_map_y`
    换算 —— 这是**数值契约**，AI 出图无法保证「画出来的房间正好落在那个点」；
  · 自己画 ⇒ 房间矩形**按同一套公式反算**，中心与图标中心逐像素相等（本脚本 --check 断言）；
  · 确定性产物：md5 与几何都复现得出，⛔ 不引入 AI 出图登记/漂移门禁。

形态（主人 2026-10-23 建议①：「出 1 张馆内剖面平面图，把 14 图标按其真实方位重排」）：
  · **剖面**（不是俯视四联）：三层竖向叠放 —— 自下而上 B1 → 1F → 2F，
    这样与地图屏现有的「二层／一层／地下」纵带布局**同向**，图标无需挪位；
  · 左侧＝馆体（墙线＋楼层分隔线＋楼梯符号），右侧＝园囿（围墙＋小径＋水面）；
  · 色值沿用 `gen_estate_icons.py`：纯黑底 ＋ 金线。图标上屏走 `blend="add"` 抠黑
    ⇒ 底图必须够暗（⛔ 不许有亮块），否则图标会被底图的黑块盖住。

产物：`YYZA/game/images/bg/bg_estate_plan.png`（1920×1080）
      `tools/_estate_plan_preview.png`（叠好图标的预演图，人工过目用）

用法：python tools/gen_estate_plan.py            # 出图 ＋ 预演 ＋ 对位断言
      python tools/gen_estate_plan.py --check     # 只核对产物规格与对位
"""
import io
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFilter

from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.path.join(ROOT, "YYZA", "game")
OUT = os.path.join(GAME, "images", "bg", "bg_estate_plan.png")
PREVIEW = os.path.join(HERE, "_estate_plan_preview.png")
MAPDATA = os.path.join(GAME, "data", "estate_map.rpy")
ICONDIR = os.path.join(GAME, "images", "ui")

W, H = 1920, 1080
SS = 2                      # 超采样（画 2 倍再缩回，线才抗锯齿）

# 色值沿用图标脚本（同一族暖金，⛔ 另起一套）
BG = (11, 9, 8)
WALL = (104, 86, 55)        # 墙体主色
WALL_DIM = (62, 52, 35)     # 次要线（楼层分隔／地脚）
GOLD = (206, 172, 104)      # 强调（楼梯／门洞／水面）
LABEL = (74, 64, 46)        # 楼层标注

# ⚠️ 与屏上换算公式必须逐字一致（判据 35lz：坐标是双事实源，本脚本 --check 会断言）
MAP_X_MIN, MAP_X_MAX = 0.06, 0.94
MAP_Y_BASE, MAP_Y_SPAN = 0.14, 0.74
CANVAS_W, CANVAS_H = 1920, 1080   # = gui.init(1920, 1080)


def map_x(v):
    return min(max(float(v), MAP_X_MIN), MAP_X_MAX) * CANVAS_W


def map_y(v):
    return (MAP_Y_BASE + float(v) * MAP_Y_SPAN) * CANVAS_H


def load_places():
    """从 estate_map.rpy 解析 pid → (x, y, floor)。⛔ 不手抄坐标（35lz 单一事实源）。"""
    src = io.open(MAPDATA, encoding="utf-8").read()
    body = re.search(r"define ESTATE_PLACES = \{(.*?)\n\}", src, re.S)
    if not body:
        raise RuntimeError("estate_map.rpy 里找不到 ESTATE_PLACES 定义")
    out = {}
    # 逐条： "pid": {...},
    for m in re.finditer(r'"(\w+)":\s*\{(.*?)\},', body.group(1), re.S):
        pid, blk = m.group(1), m.group(2)
        mx = re.search(r'"x":\s*([\d.]+)', blk)
        my = re.search(r'"y":\s*([\d.]+)', blk)
        mf = re.search(r'"floor":\s*"(\w+)"', blk)
        if mx and my and mf:
            out[pid] = (float(mx.group(1)), float(my.group(1)), mf.group(1))
    if len(out) != 14:
        raise RuntimeError("ESTATE_PLACES 解析到 %d 个地点（期望 14）" % len(out))
    return out


# ── 房间矩形（相对图标中心的半宽/半高，单位：屏幕像素）──
#   按楼层给不同尺码：房间小、通道细长、室外点大。
#   ⚠️ 1F 收到 86：`storage_room` 图标在 x=0.568（最右的房间），92 半宽会顶出馆体右墙
#      （实测 999~1183 > 墙 1170）⇒ 逐像素对位检查看不出来，得靠本文件 --check 的包含断言。
HALF = {
    "2F": (86, 52),
    "1F": (86, 50),
    "B1": (86, 46),
    "室外": (76, 44),
}
# 特例：走廊是「一条」，⛔ 不用房间尺码
CORRIDOR_HALF = (210, 34)


class Pen(object):
    """1920×1080 坐标系画笔（内部 ×SS 绘制）。"""

    def __init__(self, d, width, fill):
        self.d = d
        self.w = width
        self.f = fill

    def _s(self, p):
        return (p[0] * SS, p[1] * SS)

    def line(self, p1, p2, w=None, fill=None):
        self.d.line([self._s(p1), self._s(p2)], fill=fill or self.f,
                    width=int(round((w or self.w) * SS)))

    def rect(self, box, w=None, fill=None, r=0):
        b = [box[0] * SS, box[1] * SS, box[2] * SS, box[3] * SS]
        if r:
            self.d.rounded_rectangle(b, radius=int(r * SS), outline=fill or self.f,
                                     width=int(round((w or self.w) * SS)))
        else:
            self.d.rectangle(b, outline=fill or self.f,
                             width=int(round((w or self.w) * SS)))

    def poly(self, pts, w=None):
        self.d.line([self._s(p) for p in pts], fill=self.f,
                    width=int(round((w or self.w) * SS)), joint="curve")

    def ellipse(self, box, w=None, fill=None):
        b = [box[0] * SS, box[1] * SS, box[2] * SS, box[3] * SS]
        self.d.ellipse(b, outline=fill or self.f, width=int(round((w or self.w) * SS)))

    def dot(self, c, r, fill=None):
        b = [(c[0] - r) * SS, (c[1] - r) * SS, (c[0] + r) * SS, (c[1] + r) * SS]
        self.d.ellipse(b, fill=fill or self.f)


def room_boxes(places):
    """pid → (x0, y0, x1, y1)；中心严格等于 map_x/map_y（对位契约）。"""
    out = {}
    for pid, (rx, ry, fl) in places.items():
        cx, cy = map_x(rx), map_y(ry)
        if pid == "corridor":
            hw, hh = CORRIDOR_HALF
        else:
            hw, hh = HALF.get(fl, (86, 50))
        out[pid] = (cx - hw, cy - hh, cx + hw, cy + hh)
    return out


# 馆体与园囿外框（由 check_geometry 断言「所有房间都真的在里面」，
# ⛔ 不是照着观感随手写的数——实测按观感写的版本有 3 个房间出框）
# ⚠️ 2026-10-23 主人裁定「馆体加宽 20px」（storage_room 与右墙间距偏小二选一：
#    「storage_room 右移」会把间距挤得更小，故取加宽）⇒ bx1 1192→1212，
#    园囿整体右移 20px 保持馆体↔园囿的 12px 间隙（⛔ 不动 ESTATE_PLACES 坐标）。
BUILDING = (296, 180, 1212, 962)     # x0,y0,x1,y1
GROUNDS = (1224, 415, 1878, 940)


def floor_separators(places, boxes):
    """按楼层**自动**算两条楼板分隔线的 y（⛔ 不写死——写死会把走廊横切两半）。

    🔴 算法必须与 `screens/estate_map_screen.rpy:estate_floor_bands()` **逐字同源**：
       用**房间框**（含半高）在像素空间的上下沿，⛔ 不是地点坐标 y 本身。
       ⚠️ 2026-10-23 实测：只用地点 y 算得 576／730，而按房间框算得 **567／732**
          —— 差 9px 与 2px，人眼在截图上能看出标签与楼板线错开。
       2F 下沿 ＝ 该层所有房间 y1 的最大值；1F 上沿 ＝ 该层所有房间 y0 的最小值；
       分隔线落在两者之间 ⇒ 任何房间都不会被切成两段。
    """
    def span(fl):
        ys0 = [boxes[p][1] for p, (_x, _y, f) in places.items() if f == fl]
        ys1 = [boxes[p][3] for p, (_x, _y, f) in places.items() if f == fl]
        return (min(ys0), max(ys1)) if ys0 else (None, None)

    t2, b2 = span("2F")
    t1, b1 = span("1F")
    _tb, bb = span("B1")
    sep_a = (b2 + t1) / 2.0 if (b2 is not None and t1 is not None) else None
    sep_b = (b1 + _tb) / 2.0 if (b1 is not None and _tb is not None) else None
    return sep_a, sep_b


def draw_plan(places, boxes):
    im = Image.new("RGB", (W * SS, H * SS), BG)
    d = ImageDraw.Draw(im)
    p = Pen(d, 2.0, WALL)
    pd = Pen(d, 1.6, WALL_DIM)
    pg = Pen(d, 2.6, GOLD)

    # ── ① 馆体外墙（包住 2F/1F/B1）──
    bx0, by0, bx1, by1 = BUILDING
    p.rect((bx0, by0, bx1, by1), w=3.4)
    p.rect((bx0 + 16, by0 + 16, bx1 - 16, by1 - 16), w=1.4)   # 内墙皮

    # ── ② 楼板分隔（两条：2F|1F、1F|B1）──
    #   ⚠️ y 由 floor_separators() 按各层房间上下沿自动取中（⛔ 写死 ⇒ 会横切走廊）
    sep_a, sep_b = floor_separators(places, boxes)
    for yy in (sep_a, sep_b):
        if yy is None:
            continue
        pd.line((bx0 + 16, yy), (bx1 - 16, yy), w=2.2)
        # 楼板惯用斜线符号
        for xx in range(int(bx0 + 40), int(bx1 - 40), 54):
            pd.line((xx, yy), (xx + 26, yy - 11), w=1.3)

    # ── ③ 楼层名短引线（文字本身由屏上画，底图只留位置指示，⛔ 不烧字进图）──
    for yy in (sep_a, sep_b):
        if yy is not None:
            pd.line((bx0 - 26, yy), (bx0 - 8, yy), w=2.0)

    # ── ④ 房间框：**底图不画** ────────────────────────────────────────
    #   🔴 2026-10-23 真机截图实证（C1 不剧透）：底图若把 14 个房间框全画出来，
    #      而屏上只画**可见**地点的图标（`estate_visible_places()` 的 earliest_day 门控：
    #      portrait_hall=2／storage_room=3／ossuary=4／lakeboat=5／hisae_room=6…）
    #      ⇒ 空框本人就在说「这儿有个房间」——那是**提前揭示**，违 C1。
    #   ⇒ 房间框改由**屏**按当前可见集画（`estate_map_room_box()`，与图标同一套坐标），
    #      底图只负责**建筑外壳**：墙、楼板、园囿、小径、水面 —— 这些是「一栋房子」的
    #      稳态事实（玩家一进门厅就看得见楼梯与围墙），⛔ 不随剧情推进变化。
    #   ⚠️ 别把这条「优化」回去：底图画房间框看着更完整，但它会剧透。

    # ── ⑤ 竖直交通（门厅 ↔ 走廊）──
    #   ⚠️ 首版画了「踏步符号」，实测挤在 45px 的楼层间隙里糊成一团；改成**虚线连廊**
    #      ——底图只表达「这两处竖向相通」，⛔ 不复刻建筑制图的踏步细节（那是噪点）。
    hcx = (boxes["hall"][0] + boxes["hall"][2]) / 2.0
    ccy = boxes["corridor"][3]
    hcy = boxes["hall"][1]
    for yy in range(int(ccy) + 4, int(hcy) - 2, 8):
        pg.line((hcx - 3, yy), (hcx + 3, yy), w=2.0)
    pg.line((hcx - 26, ccy + 2), (hcx + 26, ccy + 2), w=1.6)
    pg.line((hcx - 26, hcy - 2), (hcx + 26, hcy - 2), w=1.6)

    # ── ⑥ 园囿（右侧）：只画**三段边界**，⛔ 不闭合右边（园子延伸到画面外）
    #   ⚠️ 首版画成闭合矩形框，实测与馆体右墙只隔 12px，两条线粘成一堵双线墙。
    gx0, gy0, gx1, gy1 = GROUNDS
    p.line((gx0, gy0), (gx0, gy1), w=3.0)          # 左界（与馆体之间留出空隙）
    p.line((gx0, gy0), (gx1, gy0), w=2.4)          # 上界
    p.line((gx0, gy1), (gx1, gy1), w=2.4)          # 下界
    for xx in range(int(gx0) + 14, int(gx1), 38):   # 铁艺围栏竖齿（只在上下界）
        pd.line((xx, gy0), (xx, gy0 + 13), w=1.2)
        pd.line((xx, gy1 - 13), (xx, gy1), w=1.2)
    for yy in range(int(gy0) + 14, int(gy1), 38):   # 左界竖齿
        pd.line((gx0, yy), (gx0 + 13, yy), w=1.2)
    # 小径：从馆体右墙穿出，连到园中三点（折线，⛔ 直线穿房）
    # ⚠️ 园囿各点坐标一律读 `places`（35lz：⛔ 写死——2026-10-23 园囿整体右移 20px
    #    时写死的 map_x(0.792) 等没跟着走，小径会通到旧坐标去）
    _rp = places["rose_pergola"]
    _gh = places["greenhouse"]
    _rt = places["raven_tower"]
    _lb = places["lakeboat"]
    path_y = map_y(_rp[1])
    pd.line((bx1, path_y), (gx0, path_y), w=2.4)
    pd.line((gx0, path_y), (map_x(_rp[0]), path_y), w=2.4)
    # 湖面（湖船二号所在）：椭圆形水线 ＋ 波纹
    lx, ly = map_x(_lb[0]), map_y(_lb[1])
    pg.ellipse((lx - 150, ly - 56, lx + 150, ly + 56), w=2.0)
    for i in range(3):
        yy = ly - 18 + i * 18
        pg.line((lx - 104 + i * 16, yy), (lx + 104 - i * 16, yy), w=1.3)
    pd.line((map_x(_rp[0]), path_y), (map_x(_gh[0]), map_y(_gh[1])), w=1.8)
    pd.line((map_x(_rp[0]), path_y), (map_x(_rt[0]), map_y(_rt[1])), w=1.8)

    # ── ⑦ 户外标注的短引线 ──
    pd.line((gx0 - 18, map_y(_rp[1])), (gx0, map_y(_rp[1])), w=2.0)

    # ── ⑧ 极轻的整体压暗（保证 blend="add" 的图标仍是最亮的东西）──
    im = im.resize((W, H), Image.LANCZOS)
    veil = Image.new("RGB", (W, H), (0, 0, 0))
    im = Image.blend(im, veil, 0.06)
    return im


def check_align(places, boxes):
    """对位断言：每个房间中心必须逐像素等于 estate_map_x/y(该点) —— 这就是「叠坐标」的判据。"""
    bad = []
    for pid, (rx, ry, _fl) in places.items():
        x0, y0, x1, y1 = boxes[pid]
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        if abs(cx - map_x(rx)) > 0.51 or abs(cy - map_y(ry)) > 0.51:
            bad.append("%s 中心 (%.1f,%.1f) ≠ 图标 (%.1f,%.1f)"
                       % (pid, cx, cy, map_x(rx), map_y(ry)))
    return bad


def check_geometry(places, boxes):
    """几何断言（判据 35qg）：**每个房间必须整个落在自己的外框内**，且楼层分隔线不切任何房间。

    ⚠️ 为什么必须有这条（2026-10-23 实测）：只做「中心对位」，中心是对的但**框会探出墙外**
      —— 首版 `storage_room` 右半截戳出馆体墙 13px、`hellgate` 底部戳出下沿、2F|1F 分隔线
      正好横切走廊。这三种都只在图上看得出来，肉眼不放大根本发现不了 ⇒ 必须机检。
    """
    bad = []
    bd = BUILDING
    gr = GROUNDS
    for pid, (x0, y0, x1, y1) in boxes.items():
        fl = places[pid][2]
        box = gr if fl == "室外" else bd
        if x0 < box[0] or x1 > box[2] or y0 < box[1] or y1 > box[3]:
            bad.append("%s(%s) 框 (%.0f,%.0f,%.0f,%.0f) 出框 %s"
                       % (pid, fl, x0, y0, x1, y1, box))
    # 分隔线不得穿过任何房间的 y 区间
    for yy in floor_separators(places, boxes):
        if yy is None:
            continue
        for pid, (x0, y0, x1, y1) in boxes.items():
            if places[pid][2] == "室外":
                continue
            if y0 < yy < y1:
                bad.append("楼板线 y=%.0f 横切 %s（%s）的 %.0f–%.0f"
                           % (yy, pid, places[pid][2], y0, y1))
    # 房间之间⛔ 重叠（重叠＝两个图标压在同一块墙上，视觉会糊）
    pids = sorted(boxes)
    for i in range(len(pids)):
        for j in range(i + 1, len(pids)):
            a, b = boxes[pids[i]], boxes[pids[j]]
            if places[pids[i]][2] != places[pids[j]][2]:
                continue
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                bad.append("同层房间重叠：%s ∩ %s" % (pids[i], pids[j]))
    # 🔴 房间框与内墙皮（±16px 那条）的**水平**净空 ≥ 12px（35oy：视觉承诺要机械断言）
    #   ⚠️ 为什么必须有这条：首版 storage_room 右缘 1176.6 正好压在内墙皮 1176 上
    #   （两条线并成一条）——「包含断言」看不出来（框确实在墙内），只有净空断言抓得到。
    #   只查水平不查垂直：hellgate 底缘与内墙皮 0 净空是既有设计（下沿贴墙），
    #   ⛔ 不在本次顺手改它（无授权不动手）。
    for pid, (x0, y0, x1, y1) in boxes.items():
        if places[pid][2] == "室外":
            continue
        _clr = min(x0 - (bd[0] + 16), (bd[2] - 16) - x1)
        if _clr < 12:
            bad.append("%s 与内墙皮水平净空 %.1fpx < 12（框贴墙线＝两条线并一条）" % (pid, _clr))
    return bad


def make_preview(plan, boxes):
    """预演图：把 14 个图标按 blend=add 的等效方式叠上去，人眼核「图标是否落在自己房间里」。"""
    base = plan.convert("RGB")
    for pid in boxes:
        ip = os.path.join(ICONDIR, "icon_estate_%s.png" % pid)
        if not os.path.exists(ip):
            continue
        ic = Image.open(ip).convert("RGB").resize((84, 84), Image.LANCZOS)
        cx, cy = map_x_by_pid(pid), map_y_by_pid(pid)
        px, py = int(cx - 42), int(cy - 42)
        # blend="add" 的等价：逐像素相加（图标纯黑底 ⇒ 黑处不改变底图）
        region = base.crop((px, py, px + 84, py + 84))
        import PIL.ImageChops as C
        merged = C.add(region, ic)
        base.paste(merged, (px, py))
    base.save(PREVIEW)
    return PREVIEW


def map_x_by_pid(pid):
    return map_x(PLACES_CACHE[pid][0])


def map_y_by_pid(pid):
    return map_y(PLACES_CACHE[pid][1])


PLACES_CACHE = {}


def main(argv):
    global PLACES_CACHE
    guard(("--check", "--help", "-h"))   # 判据 36as：⛔ 未知参数不得静默落进写盘路径
    if "--help" in argv or "-h" in argv:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    check = "--check" in argv
    places = load_places()
    PLACES_CACHE = places
    boxes = room_boxes(places)

    bad = check_align(places, boxes)
    if bad:
        print("⛔ 对位断言失败（房间中心与图标坐标不一致）：")
        for b in bad:
            print("   " + b)
        return 1
    print("✅ 对位断言：14/14 房间中心 == estate_map_x/y(图标)（逐像素）")

    geo = check_geometry(places, boxes)
    if geo:
        print("⛔ 几何断言失败（房间出框／楼板切线／同层重叠）：")
        for g in geo:
            print("   " + g)
        return 1
    print("✅ 几何断言：14/14 房间在各自外框内，楼板线不切房，同层无重叠，内墙皮水平净空 ≥12px")

    if check:
        if not os.path.exists(OUT):
            print("⛔ 产物缺失：%s" % OUT)
            return 1
        im = Image.open(OUT)
        ok = im.size == (W, H) and im.mode == "RGB"
        print("＝ 产物核对：%s %s %s" % (os.path.basename(OUT), im.size, im.mode))
        return 0 if ok else 1

    plan = draw_plan(places, boxes)
    plan.save(OUT)
    lit = sum(1 for v in plan.convert("L").getdata() if v > 40)
    print("＝ 已出底图 %s（%dx%d，亮像素 %.1f%%）"
          % (OUT, plan.width, plan.height, 100.0 * lit / (W * H)))
    if lit / float(W * H) > 0.16:
        print("⚠️ 亮像素偏多（%.1f%% > 16%%）——blend=\"add\" 图标可能被底图压过，建议再压暗"
              % (100.0 * lit / (W * H)))
    pv = make_preview(plan, boxes)
    print("＝ 预演图（叠好 14 图标）%s" % pv)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
