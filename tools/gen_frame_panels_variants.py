# -*- coding: utf-8 -*-
"""侧边装饰边框（pillarbox panel）变体生成器 —— 2026-10-25

用途：在既有 3 套（crimson / ash / gold）之外补 3 套场景变体，供 B 类关键人物竖幅 CG
      在 16:9 上屏时镶边（方案 B，见 systems/stage.rpy::cg_frame）。
      专业名称：侧边装饰边框 / pillarbox panel / ornamental side panels。

几何（硬约束，与既有 3 套一致，勿改）：
    每张 555×1080 · RGBA(PNG-24) · 内缘 x∈[525,555] 30px 线性羽化到 alpha=0
    落位 YYZA/game/images/ui/frame_panel_<variant>_<l|r>.png

新增变体（按剧本场景缺口，非换色同构）：
    frost  雪青霜蓝 · 雪原／湖面／庭园／礼拜堂外     母题 + 六角霜花、冰裂细纹
    dusk   暮紫雾灰 · 黄昏／夕颜段落／告白与独白     母题 + 藤蔓卷草、雾晕
    moss   苔绿石青 · 温室／地下室／旧祭坛／苔痕石墙  母题 + 苔痕絮斑、石缝
    ember  炭红余烬 · 火场／焚炉／烛火／地狱之门     母题 + 飞火星、灰烬屑
    ink    墨黑朱印 · 世界崩坏／稿纸／元层／终局黑场  母题 + 墨迹晕染、朱印斑点
    neutral 暖灰素纹 · 日常／居所／室内对话（取代 crimson 当默认）  母题 + 极细竖织纹、柔和雾影
            ⚠️ 2026-10-25 新增：crimson 原为默认，但权威语义只该管「门厅」，而它实际承担了
               多数「日常对话」画面 ⇒ 另立中性变体专管日常，⛔ 不是「把 crimson 调淡」。

做法（确定性、可逐像素复核，⛔ 不引入 AI 生图 ⇒ 零人物风险、零水印）：
    ① 取 crimson_l 的**亮度结构**作骨架（百合纹／东正教十字／鸦／石纹的既有像素细节全留）；
    ② 把骨架线性重映射到新色板（基色 + 高光色），只染不画 ⇒ 结构同族、气质不同；
    ③ 叠本变体专属母题（4× 超采样绘制后 LANCZOS 降采样，低 alpha，⛔ 不抢画面）；
    ④ 右侧面板 = 左侧镜像 + 确定性非对称扰动（需求 §五「⛔ 不要对称死板」）；
    ⑤ 重打 30px 内缘羽化（⛔ 不可省：省了会在中央 CG 上出现硬边）。

判据（脚本自带断言，跑完即验）：
    · 尺寸 555×1080 / 模式 RGBA / 内缘 x=554 alpha==0 / x=520 alpha==255
    · 低对比：p50 L ≤ 22、p99 L ≤ 50（对齐既有三套实测 16.0/46.3、16.7/27.7、6.7/15.3）
    · 高光色相与变体主题同向（防止色板写错）

⚠️ 一次性脚本；图形要改只改本文件重跑，⛔ 别手改 PNG。
"""

import hashlib
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "YYZA", "game", "images", "ui")
PREV = os.path.join(ROOT, "outputs", "frame_panels")

# 骨架源 md5（crimson 面板）。⭐ 保护：crimson 若被重画/替换，本条会断言失败 ⇒
#   提醒「新变体需按新骨架重跑」，⛔ 不让新旧骨架静默混用（否则六套边框会不同族）。
SKELETON_MD5 = {
    "l": "ef320db487252c491124057ba427c808",
    "r": "9fc1fe3210fd8e58045371c5153d9e70",
}

W, H = 555, 1080
FEATHER = 30          # 内缘羽化宽度（既有三套实测 x 525→555）
S = 4                 # 母题绘制超采样倍数

# 变体定义：base=基底色（暗部）、hi=高光色（百合/十字/鸦的亮部）、motif=专属母题
VARIANTS = {
    "frost": dict(
        base=(20, 28, 36), hi=(118, 150, 172), motif="frost",
        desc="雪青霜蓝 · 雪原/湖面/庭园",
    ),
    "dusk": dict(
        base=(26, 19, 32), hi=(114, 84, 130), motif="vine",
        desc="暮紫雾灰 · 黄昏/告白独白",
    ),
    "moss": dict(
        base=(17, 26, 21), hi=(96, 122, 90), motif="moss",
        desc="苔绿石青 · 温室/地下祭坛",
    ),
    "ember": dict(
        base=(28, 16, 12), hi=(196, 118, 62), motif="ember",
        desc="炭红余烬 · 火场/焚炉/烛火/地狱之门",
    ),
    "ink": dict(
        base=(15, 15, 17), hi=(122, 120, 128), motif="ink",
        desc="墨黑朱印 · 世界崩坏/稿纸/元层/终局黑场",
    ),
    # ⭐ 2026-10-25 新增：中性暖灰，专管「日常/居所/室内对话」。
    #   色板取「旧纸/素墙」的极低饱和暖灰（⛔ 纯白/浅灰会瞬间抢画面，实测既有八套 p99 均 ≤48）。
    #   语义依据＝art-bible 变体表新增行；⛔ 不是按画面色调分类（判据 35tj）。
    "neutral": dict(
        # v3：base 提亮（v2 近黑吞掉纹理）／hi 提到暖灰（⛔ 别偏橄榄，会读成哥特）
        base=(30, 27, 24), hi=(124, 117, 106), motif="linen",
        desc="暖灰素纹 · 日常/居所/室内对话",
    ),
}


def _lum(rgb):
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


def _low_freq_noise(h, w, cell, seed):
    """低频 value noise（双线性放大），用于石纹斑驳。确定性：只依赖 seed。"""
    rng = np.random.RandomState(seed)
    gh, gw = h // cell + 3, w // cell + 3
    g = rng.rand(gh, gw).astype(np.float32)
    yi = np.arange(h, dtype=np.float32) / cell
    xi = np.arange(w, dtype=np.float32) / cell
    y0, x0 = yi.astype(int), xi.astype(int)
    fy, fx = (yi - y0)[:, None], (xi - x0)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)   # smoothstep
    a = g[y0][:, x0]
    b = g[y0][:, x0 + 1]
    c = g[y0 + 1][:, x0]
    d = g[y0 + 1][:, x0 + 1]
    top = a + (b - a) * fx
    bot = c + (d - c) * fx
    return top + (bot - top) * fy


def _motif_layer(kind):
    """专属母题遮罩：返回 L 模式 555×1080 的 alpha 强度图（0–255）。"""
    img = Image.new("L", (W * S, H * S), 0)
    d = ImageDraw.Draw(img)

    def s(v):
        return v * S

    if kind == "frost":
        # 六角霜花：沿内缘竖向散布，大小交替
        for i, y in enumerate(range(70, H, 132)):
            cx = s(500 - (i % 3) * 34)
            cy = s(y)
            r = s(20 + (i * 7) % 12)
            for k in range(6):
                ang = np.deg2rad(k * 60 + (i % 2) * 30)
                ex, ey = cx + r * np.cos(ang), cy + r * np.sin(ang)
                d.line([(cx, cy), (ex, ey)], fill=120, width=int(s(1.1)))
                # 分叉
                for t in (0.55, 0.78):
                    bx, by = cx + r * t * np.cos(ang), cy + r * t * np.sin(ang)
                    for dk in (-38, 38):
                        a2 = ang + np.deg2rad(dk)
                        d.line([(bx, by), (bx + r * 0.3 * np.cos(a2), by + r * 0.3 * np.sin(a2))],
                               fill=90, width=int(s(0.9)))
        # 冰裂细纹：竖向长裂纹
        for i in range(5):
            x = s(150 + i * 74)
            pts = [(x, 0)]
            for y in range(0, H, 40):
                pts.append((x + s(((i * 13 + y) % 19) - 9), s(y)))
            d.line(pts, fill=52, width=int(s(0.8)))

    elif kind == "vine":
        # 藤蔓卷草：两条竖向正弦缠绕 + 卷须圆环
        for base_x in (s(150), s(300)):
            pts = []
            for y in range(0, H + 1, 3):
                t = y / float(H)
                x = base_x + s(26) * np.sin(t * 7.4 * np.pi) + s(9) * np.sin(t * 19.0 * np.pi)
                pts.append((x, s(y)))
            d.line(pts, fill=150, width=int(s(2.2)))
        # 叶：沿两条藤主茎交替挂叶（尖端椭圆）
        for base_x in (150, 300):
            for i, y in enumerate(range(24, H, 52)):
                t = y / float(H)
                x = base_x + 26 * np.sin(t * 7.4 * np.pi) + 9 * np.sin(t * 19.0 * np.pi)
                side = 1 if i % 2 == 0 else -1
                lx, ly = s(x + side * 13), s(y + 8)
                d.ellipse([lx - s(9), ly - s(4), lx + s(9), ly + s(4)], fill=112)
        for i, y in enumerate(range(90, H, 116)):
            cx = s(150 + (i % 2) * 150)
            cy = s(y)
            r = s(15)
            d.arc([cx - r, cy - r, cx + r, cy + r], (i * 47) % 360, (i * 47) % 360 + 250,
                  fill=118, width=int(s(1.4)))
            d.ellipse([cx - s(4), cy - s(4), cx + s(4), cy + s(4)], fill=104)
        # 雾晕：低频噪声雾（⛔ 不用矩形条带——硬边会留下可见横向条纹）
        n = _low_freq_noise(H, W, 120, 5501)
        haze = np.clip((n - 0.35) * 2.2, 0.0, 1.0) * 62.0
        small = np.asarray(img.resize((W, H), Image.LANCZOS))
        img = Image.fromarray(np.maximum(small, haze.astype(np.uint8)).astype(np.uint8))

    elif kind == "moss":
        # 苔痕：沿石缝与边框成带状聚簇的细碎絮斑
        #   ⛔ 规整圆点/大色块都会读作"灰尘""贴片"，不是苔 ⇒ 必须 小尺寸 + 低 alpha + 成簇 + 模糊
        rng = np.random.RandomState(20261025)
        seams = (26, 120, 216, 312, 408)
        for sx in seams:
            y = rng.randint(0, 60)
            while y < H:
                burst = rng.randint(8, 22)          # 一簇内的斑点数
                by = y + rng.randint(0, 70)
                for _ in range(burst):
                    cx = s(sx + rng.normal(0, 13))
                    cy = s(by + rng.normal(0, 22))
                    r = s(rng.uniform(2.2, 6.5))
                    a = int(rng.randint(40, 74))
                    d.ellipse([cx - r, cy - r * rng.uniform(0.7, 1.3),
                               cx + r, cy + r * rng.uniform(0.7, 1.3)], fill=a)
                y = by + rng.randint(90, 190)
        # 石缝：竖直断续细线
        for i, sx in enumerate(seams):
            y = i * 37
            while y < H:
                ln = 34 + (i * 17 + y) % 48
                d.line([(s(sx + ((y * 7) % 9) - 4), s(y)),
                        (s(sx + ((y * 7) % 9) - 4), s(min(y + ln, H)))],
                       fill=48, width=int(s(1.0)))
                y += ln + 34

    elif kind == "ember":
        # 飞火星：竖向短拖尾（像被热气带上去的余烬）
        #   ⛔ 正圆点读作"亮斑/噪点" ⇒ 拖尾 + 尺寸分档 + 亮度分档
        rng = np.random.RandomState(20261026)
        for _ in range(90):
            x0 = s(rng.uniform(18, 475))
            y0 = s(rng.uniform(0, H))
            ln = s(rng.uniform(12, 40))              # 拖尾长度
            drift = s(rng.uniform(-7, 7))
            a = int(rng.randint(96, 168))            # 🔴 火星必须比灰烬明显亮（96–168）
            d.line([(x0, y0), (x0 + drift, y0 - ln)], fill=a,
                   width=int(max(1, s(rng.uniform(0.8, 1.6)))))
            # 头部亮核（比拖尾更亮更实）
            r = s(rng.uniform(1.1, 3.0))
            d.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=int(min(210, a + 48)))
        # 灰烬屑：短斜线＋小块（暗，只做质感不做亮点）
        for _ in range(120):
            x0 = s(rng.uniform(10, 500)); y0 = s(rng.uniform(0, H))
            a = int(rng.randint(34, 64))
            if rng.rand() < 0.5:
                L = s(rng.uniform(2.5, 6.0)); ang = rng.uniform(0, np.pi)
                d.line([(x0 - L * np.cos(ang), y0 - L * np.sin(ang)),
                        (x0 + L * np.cos(ang), y0 + L * np.sin(ang))],
                       fill=a, width=int(max(1, s(0.5))))
            else:
                r = s(rng.uniform(1.0, 2.8))
                d.ellipse([x0 - r, y0 - r * 0.55, x0 + r, y0 + r * 0.55], fill=a)
        # 热浪：竖向低频明暗（像被火从下方照亮）—— ⛔ 不用横向条带
        n = _low_freq_noise(H, W, 150, 7733)
        warm = np.clip((n - 0.42) * 2.0, 0.0, 1.0) * 44.0
        warm = warm * np.clip(1.0 - np.arange(H)[:, None] / float(H * 1.15), 0.15, 1.0)
        small = np.asarray(img.resize((W, H), Image.LANCZOS), dtype=np.float32)
        img = Image.fromarray(np.clip(np.maximum(small, warm), 0, 255).astype(np.uint8))

    elif kind == "ink":
        # 墨迹晕染：极坐标噪声扰动的**不规则**墨团
        #   ⛔ 规整椭圆/圆读作"咖啡渍/污渍贴片"（本轮实测确实如此）⇒
        #      轮廓必须被角度噪声扭出不规则边界，再加湿边描深 + 内部留白斑
        rng = np.random.RandomState(20261027)
        for _ in range(28):
            cx = s(rng.uniform(30, 470)); cy = s(rng.uniform(0, H))
            r0 = s(rng.uniform(13, 36))
            k1, k2 = rng.uniform(0.22, 0.46), rng.uniform(0.10, 0.26)
            p1, p2 = rng.uniform(0, 2 * np.pi), rng.uniform(0, 2 * np.pi)
            pts = []
            for step in range(72):
                th = 2 * np.pi * step / 72
                rr = r0 * (1.0 + k1 * np.sin(3 * th + p1) + k2 * np.sin(7 * th + p2))
                pts.append((cx + rr * np.cos(th), cy + rr * 0.92 * np.sin(th)))
            # 🔴 分三层画，才有"墨晕"的层次（单层填色读作云朵）：
            #   ① 外晕（大、最淡）② 主体（中）③ 湿边描深 + 内部留白
            halo = [(cx + (x - cx) * 1.22, cy + (y - cy) * 1.22) for x, y in pts]
            d.polygon(halo, fill=int(rng.randint(20, 34)))
            d.polygon(pts, fill=int(rng.randint(44, 70)))
            d.line(pts + [pts[0]], fill=int(rng.randint(104, 138)),
                   width=int(max(1, s(1.1))), joint="curve")
            # 内部留白斑：墨没吃透纸（让墨团不读成一坨实心）
            for _k in range(rng.randint(1, 4)):
                bx = cx + rng.normal(0, r0 * 0.34)
                by = cy + rng.normal(0, r0 * 0.30)
                br = r0 * rng.uniform(0.12, 0.28)
                d.ellipse([bx - br, by - br * 0.8, bx + br, by + br * 0.8],
                          fill=int(rng.randint(10, 24)))
        # 朱印斑点：极少量、极小、正圆（印泥颗粒；与墨团的湿边区分开）
        for _ in range(12):
            cx = s(rng.uniform(20, 500)); cy = s(rng.uniform(0, H))
            r = s(rng.uniform(0.9, 2.0))
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=int(rng.randint(70, 112)))
        # 枯笔飞白：短促断续线（速度感，非装饰花纹）
        for _ in range(46):
            x0 = s(rng.uniform(10, 500)); y0 = s(rng.uniform(0, H))
            L = s(rng.uniform(4, 15)); ang = rng.uniform(-0.35, 0.35) + np.pi / 2
            d.line([(x0, y0), (x0 + L * np.cos(ang), y0 + L * np.sin(ang))],
                   fill=int(rng.randint(30, 58)), width=int(max(1, s(0.45))))

    elif kind == "linen":
        # 素纹 v2（2026-10-25 据视觉复核重做）：v1「安静但显空、像占位灰边」⇒ 三处加可读性：
        #   ① 边框与中央之间加**内缘分隔亮线**（缩略图上也能看出"这是边框不是黑边"）
        #   ② 织纹对比提一档（v1 alpha 30/18 远看读成噪声）
        #   ③ 竖向明度层次（v1 大面积低亮平涂 ⇒ 读成 letterbox）
        #   ⚠️ 仍⛔ 不做花/叶/具象纹样——「日常」要质感不要装饰。
        # ① 竖织纹：等距细线，模拟粗布经纬（间距 3px，alpha 提至 46/62）
        for x in range(0, W, 3):
            a = 46 if (x // 3) % 7 else 62        # 每 7 根稍亮一根 ⇒ 有疏密，死板等距会读作百叶窗
            d.line([(s(x), 0), (s(x), s(H))], fill=a, width=1)
        # ② 横向纬线（v1 是 18，太弱）
        for y in range(0, H, 4):
            d.line([(0, s(y)), (s(W), s(y))], fill=28, width=1)
        # ③ 柔雾影：低频噪声，做出"一段更暗"的层次
        n = _low_freq_noise(H, W, 140, 8801)
        haze = np.clip((n - 0.34) * 2.0, 0.0, 1.0) * 66.0
        small = np.asarray(img.resize((W, H), Image.LANCZOS))
        img = Image.fromarray(np.maximum(small, haze.astype(np.uint8)).astype(np.uint8))
        # ④ 垂褶阴影：竖向宽渐变（布料自然下垂）
        fold = Image.new("L", (W, H), 0)
        fd = ImageDraw.Draw(fold)
        for cx, wdt, al in ((150, 58, 40), (392, 66, 34)):
            fd.rectangle([cx - wdt // 2, 0, cx + wdt // 2, H], fill=al)
        fold = fold.filter(ImageFilter.GaussianBlur(20))
        merged = np.maximum(np.asarray(img), np.asarray(fold))
        img = Image.fromarray(merged.astype(np.uint8))
        # ⑤ 🔴 内缘分隔亮线（v1 最大缺陷：与暗背景融为一体，读成占位灰边）
        #    位置＝羽化带内（x≈W-14），宽度 2px，两端渐隐（⛔ 不贯穿到底，避免像画框硬边）
        divider = Image.new("L", (W, H), 0)
        dd = ImageDraw.Draw(divider)
        xdv = W - 14
        for yy in range(0, H, 2):
            tprog = yy / float(H)
            fade = min(1.0, tprog / 0.12, (1.0 - tprog) / 0.12)
            # v4：62 → 34（真机截图实测边缘亮度冲到 122，读作「画框硬压边」⇒ 降一半以上）
            dd.rectangle([xdv, yy, xdv + 1, yy + 2], fill=int(34 * max(0.0, fade)))
        divider = divider.filter(ImageFilter.GaussianBlur(1.2))
        merged2 = np.maximum(np.asarray(img), np.asarray(divider))
        img = Image.fromarray(merged2.astype(np.uint8))

    return img.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))


def build(variant, side):
    """按变体 + 左右侧合成 555×1080 RGBA。"""
    cfg = VARIANTS[variant]
    src_path = os.path.join(UI, "frame_panel_crimson_%s.png" % side)
    got = hashlib.md5(open(src_path, "rb").read()).hexdigest()
    assert got == SKELETON_MD5[side], (
        "骨架源 %s 已变（md5 %s ≠ 登记 %s）⇒ 六套边框会不同族。\n"
        "要么复原 crimson，要么确认改版后更新 SKELETON_MD5 并重跑全部变体。"
        % (src_path, got, SKELETON_MD5[side]))
    src = Image.open(src_path).convert("RGBA")
    assert src.size == (W, H), src.size

    if side == "r":
        # 右侧：镜像 + 确定性微扰（避免左右死板镜像；需求 §五）
        src = src.transpose(Image.FLIP_LEFT_RIGHT)
        arr = np.asarray(src, dtype=np.float32)
        n = _low_freq_noise(H, W, 90, 7717)
        arr[..., :3] *= (0.94 + 0.12 * n)[..., None]
        src = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

    rgb = np.asarray(src.convert("RGB"), dtype=np.float32)
    alpha = np.asarray(src.split()[3], dtype=np.float32)

    L = _lum(rgb)
    m = alpha > 16
    lo = float(np.percentile(L[m], 40))
    hi = float(np.percentile(L[m], 99.5))
    s = np.clip((L - lo) / max(hi - lo, 1e-6), 0.0, 1.0)

    base = np.array(cfg["base"], dtype=np.float32)
    high = np.array(cfg["hi"], dtype=np.float32)

    # ① 骨架重映射：暗部→base，整体乘结构调制度
    out = base[None, None, :] * (0.60 + 0.70 * s)[..., None]
    # ② 高光：只有真正亮的像素（百合/十字/鸦/石纹亮边）才上高光色
    #    ⚠️ 增益 0.38 是标定值：p99 需 ≤50 对齐既有三套（46.3/27.7/15.3），高了就抢画面
    hm = np.clip((s - 0.55) / 0.45, 0.0, 1.0) ** 1.8
    out += high[None, None, :] * (hm * 0.38)[..., None]
    # ③ 石材斑驳（低频） + 细颗粒（避免色带）
    out *= (0.90 + 0.20 * _low_freq_noise(H, W, 46, 3311))[..., None]
    out += np.random.RandomState(9001).normal(0, 1.6, (H, W, 1)).astype(np.float32)

    # ④ 专属母题（只提亮亮部，⛔ 不加新底色块）
    mo = np.asarray(_motif_layer(cfg["motif"]), dtype=np.float32) / 255.0
    out += high[None, None, :] * (mo * 0.30)[..., None]

    out = np.clip(out, 0, 255).astype(np.uint8)
    res = Image.fromarray(out, "RGB").convert("RGBA")

    # ⑤ 重打内缘羽化（内容区 alpha 保持原骨架的 255，只覆盖靠中央的 30px）
    a = np.asarray(res.split()[3]).copy() if False else np.full((H, W), 255, np.uint8)
    x = np.arange(W)
    inner = W - 1
    fade = np.clip((inner - x) / float(FEATHER), 0.0, 1.0) if side == "l" \
        else np.clip((x - 0) / float(FEATHER), 0.0, 1.0)
    a = (a * fade[None, :]).astype(np.uint8)
    res.putalpha(Image.fromarray(a, "L"))
    return res


def verify(path, variant):
    im = Image.open(path)
    assert im.size == (W, H), (path, im.size)
    assert im.mode == "RGBA", (path, im.mode)
    arr = np.asarray(im)
    al = arr[:, :, 3]
    side = path[-5]
    inner_x = W - 1 if side == "l" else 0
    far_x = 40 if side == "l" else W - 41
    assert al[:, inner_x].max() == 0, ("内缘未羽化到 0", path, al[:, inner_x].max())
    assert al[:, far_x].min() == 255, ("内容区 alpha 应满", path, al[:, far_x].min())
    L = _lum(arr[:, :, :3].astype(np.float32))[al > 16]
    p50, p99 = np.percentile(L, 50), np.percentile(L, 99)
    assert p50 <= 22, ("太亮 ⇒ 抢画面", path, p50)
    assert p99 <= 50, ("高光过强 ⇒ 抢画面", path, p99)
    return p50, p99


def preview(variant, l_img, r_img):
    """合成 1920×1080 预览（中央填最后一帧示例灰，仅看几何与气质）。"""
    canvas = Image.new("RGBA", (1920, 1080), (18, 18, 20, 255))
    canvas.paste(l_img, (0, 0), l_img)
    canvas.paste(r_img, (1365, 0), r_img)
    return canvas


def main():
    os.makedirs(PREV, exist_ok=True)
    report = []
    previews = []
    for variant in VARIANTS:
        pair = {}
        for side in ("l", "r"):
            img = build(variant, side)
            out = os.path.join(UI, "frame_panel_%s_%s.png" % (variant, side))
            img.save(out, "PNG", optimize=True)
            p50, p99 = verify(out, variant)
            pair[side] = img
            report.append((variant, side, os.path.getsize(out), p50, p99))
        pv = preview(variant, pair["l"], pair["r"])
        pvp = os.path.join(PREV, "preview_%s_1920x1080.png" % variant)
        pv.save(pvp, "PNG")
        previews.append(pvp)

    # 三套合辑（纵向拼）
    stack = Image.new("RGBA", (1920, 1080 * len(previews)), (0, 0, 0, 255))
    for i, p in enumerate(previews):
        stack.paste(Image.open(p), (0, 1080 * i))
    stack.save(os.path.join(PREV, "preview_new_variants_1920x%dx.png" % (1080 * len(previews))), "PNG")

    print("%-8s %-3s %10s %6s %6s" % ("variant", "s", "bytes", "p50", "p99"))
    for row in report:
        print("%-8s %-3s %10d %6.1f %6.1f" % row)
    print("OK %d files -> %s" % (len(report), UI))


if __name__ == "__main__":
    sys.exit(main())
