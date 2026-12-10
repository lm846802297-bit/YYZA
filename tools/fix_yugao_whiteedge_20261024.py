# -*- coding: utf-8 -*-
"""夕颜表情差分：缝隙白底（白边）修复 —— 定稿方案 v19

═══ 为什么这么修（本轮 9 版实测，免得重走）═══
原图症状：去背 flood fill 漏掉「被人物轮廓包住的纯白缝隙」，深底上一眼看到白边。
  · v1~v6 纯颜色阈值（含 tools/deback_whitebg.py --force）：按 JPEG 噪点切出锯齿/黑斑 ❌
  · v9 整体 rembg：干净但轮廓内缩 11~20%（表情切换会跳）❌
  · v12~v15 bbox/掩膜内 rembg：大缝隙干净，发丝间白条残留 ❌
  · v17 白底反预乘：缝隙转灰雾，反而更差 ❌
  · **v19（本文件）**＝封闭白块定位处理区（mask 膨胀 27px）
      + rembg(u2net) alpha<60 ⇒ 清透明
      + 中性色 luma>=185 ⇒ 清透明（rembg 有时判它半前景）
      + 中性色 140<=luma<185 ⇒ 保留 alpha，RGB 回填最近深色邻色（判据 35rb 修法）
      + 处理区内 alpha 形态学开运算 + 高斯 0.6 削毛刺
    ⇒ 白块消失、轮廓不内缩；**已知局限：发丝间隙处会留 1~2px 灰线**（06 最明显）

用法：
  python tools/fix_yugao_whiteedge_20261024.py            # dry-run
  python tools/fix_yugao_whiteedge_20261024.py --apply
"""
import hashlib
import os
import sys
from collections import deque

from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
WS = os.path.dirname(HERE)
D = os.path.join(WS, "美术", "透明底人物立绘", "夕颜_透明底_成果包", "表情差分")
E = os.path.join(WS, "YYZA", "game", "images", "spr", "expr")
PREV = os.path.join(HERE, "_preview_yugao_whiteedge")
TAG = ".bak_whiteedge_20261024"

DILATE = 27
ALPHA_BG = 60
PAIRS = [
    ("02_微笑_去背.png", "spr_yugao_01_sm.png"),
    ("03_悲伤_去背.png", "spr_yugao_01_sa.png"),
    ("04_愤怒_去背.png", "spr_yugao_01_an.png"),
    ("05_惊讶_去背.png", "spr_yugao_01_su.png"),
    ("06_娇羞_去背.png", "spr_yugao_01_sh.png"),
    ("07_恐惧_去背.png", "spr_yugao_01_fe.png"),
    ("08_冷静_去背.png", "spr_yugao_01_cl.png"),
]


def closed_white_blocks(px, W, H):
    white = bytearray(W * H)
    for y in range(H):
        base = y * W
        for x in range(W):
            r, g, b, a = px[x, y]
            if a >= 150 and min(r, g, b) >= 195:
                white[base + x] = 1
    outside = bytearray(W * H)
    q = deque()

    def push(x, y):
        i = y * W + x
        if white[i] and not outside[i]:
            outside[i] = 1
            q.append((x, y))
    for x in range(W):
        push(x, 0); push(x, H - 1)
    for y in range(H):
        push(0, y); push(W - 1, y)
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H:
                push(nx, ny)
    seen = bytearray(W * H)
    out = []
    for y in range(H):
        for x in range(W):
            i = y * W + x
            if not white[i] or outside[i] or seen[i]:
                continue
            q = deque([(x, y)]); seen[i] = 1
            pts = []
            while q:
                cx, cy = q.popleft(); pts.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < W and 0 <= ny < H:
                        j = ny * W + nx
                        if white[j] and not outside[j] and not seen[j]:
                            seen[j] = 1; q.append((nx, ny))
            if len(pts) < 15:
                continue
            ch = sorted(max(px[p][:3]) - min(px[p][:3]) for p in pts)
            mn = sorted(min(px[p][:3]) for p in pts)
            # 中性纯白才判背景残留（白蕾丝带暖色/纹理 ⇒ 中位 chroma 高）
            if ch[len(ch) // 2] > 8 or mn[len(mn) // 2] < 200:
                continue
            out.append(pts)
    return out


def dark(im, bg=(20, 22, 30)):
    b = Image.new("RGBA", im.size, bg + (255,))
    b.alpha_composite(im)
    return b.convert("RGB")


def process(path, session, remove, apply):
    src = Image.open(path).convert("RGBA")
    W, H = src.size
    blocks = closed_white_blocks(src.load(), W, H)
    name = os.path.basename(path)
    if not blocks:
        print("  %-24s 无封闭白块，跳过" % name)
        return 0
    flat = Image.new("RGB", src.size, (255, 255, 255))
    flat.paste(src, (0, 0), src)
    matte = remove(flat, session=session).convert("RGBA")

    m = Image.new("L", (W, H), 0)
    mm = m.load()
    for pts in blocks:
        for x, y in pts:
            mm[x, y] = 255
    mm = m.filter(ImageFilter.MaxFilter(DILATE)).load()

    out = src.copy()
    op, mt = out.load(), matte.load()
    n_clear = n_fill = 0
    pending = []
    for y in range(H):
        for x in range(W):
            if not mm[x, y]:
                continue
            r, g, b, a = op[x, y]
            if a == 0:
                continue
            lum = 0.114 * r + 0.587 * g + 0.299 * b
            ch = max(r, g, b) - min(r, g, b)
            ma = mt[x, y][3]
            if ma < ALPHA_BG or (ch <= 14 and lum >= 185):
                op[x, y] = (0, 0, 0, 0); n_clear += 1
            elif ch <= 14 and lum >= 140:
                pending.append((x, y))
    for x, y in pending:
        best = None
        for rad in range(2, 14):
            for dx in range(-rad, rad + 1):
                for dy in (-rad, rad):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < W and 0 <= ny < H and op[nx, ny][3] >= 200:
                        rr, gg, bb, _ = op[nx, ny]
                        if 0.114 * rr + 0.587 * gg + 0.299 * bb < 110:
                            best = (rr, gg, bb); break
                if best:
                    break
            if best:
                break
        if best:
            _, _, _, a0 = op[x, y]
            op[x, y] = (best[0], best[1], best[2], a0)
            n_fill += 1
    # 处理区 alpha 开运算 + 轻高斯：削掉噪点毛刺
    sm = out.split()[3].filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    sp = sm.load()
    for y in range(H):
        for x in range(W):
            if mm[x, y]:
                r0, g0, b0, a0 = op[x, y]
                na = sp[x, y] if a0 > 0 else 0
                if na != a0:
                    op[x, y] = (r0, g0, b0, na)
    out = out.filter(ImageFilter.GaussianBlur(0.6))

    print("  %-24s 块 %2d ｜ 清零 %5d px ｜ RGB 回填 %4d px%s"
          % (name, len(blocks), n_clear, n_fill, "" if apply else "  [dry]"))
    if apply:
        import wb_io
        wb_io.backup(path, "whiteedge_20261024")   # 备份走项目统一机制（同 tag 只留最近一次）
        prev = hashlib.md5(open(path, "rb").read()).hexdigest()
        tmp = path + ".tmp_write"
        out.save(tmp, format="PNG")
        os.replace(tmp, path)
        chk = Image.open(path)
        md5 = hashlib.md5(open(path, "rb").read()).hexdigest()
        assert tuple(chk.size) == (W, H) and chk.mode == "RGBA" and md5 != prev
        print("       [自检] numstat 等价 size=%dx%d px=%d mode=RGBA md5 %s→%s 文件=%d B"
              % (W, H, W * H, prev[:8], md5[:8], os.path.getsize(path)))
    # 对照图（before | after）
    cmp_im = Image.new("RGB", (W * 2, H), (90, 60, 60))
    cmp_im.paste(dark(src), (0, 0))
    cmp_im.paste(dark(out), (W, 0))
    cmp_im.resize((W, H // 2), Image.LANCZOS).save(
        os.path.join(PREV, "cmp_%s.jpg" % os.path.splitext(name)[0]), quality=88)
    return n_clear + n_fill


def main():
    apply = "--apply" in sys.argv
    os.makedirs(PREV, exist_ok=True)
    from rembg import new_session, remove
    session = new_session("u2net")
    print("模型 u2net 就绪 ｜ 模式 %s\n" % ("APPLY" if apply else "DRY-RUN"))
    tot = 0
    for art, game in PAIRS:
        print("[美术侧]")
        tot += process(os.path.join(D, art), session, remove, apply)
        print("[游戏侧]")
        tot += process(os.path.join(E, game), session, remove, apply)
    print("\n合计处理 %d px ｜ 对照图 %s" % (tot, PREV))


if __name__ == "__main__":
    main()
