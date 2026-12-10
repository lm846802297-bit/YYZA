"""立绘收口：把生成模型渲成实体的近白背景转为真透明 + 裁底部水印条 + 归一 1024x1400 透明 PNG。

只做「边缘连通近白域 → 透明」，不碰人物内部浅色（白衬衫与背景不连通，不会被误抠）。
用法：
  python tools/finalize_sprite.py --in assets/generated/spr_kisarazu_01_an.png --out 美术/.../02_定稿成品_1024x1400/spr_kisarazu_01_an.png --dry
"""
import sys, os, argparse
import numpy as np
from PIL import Image
from collections import deque

TARGET_W, TARGET_H = 1024, 1400


def make_transparent(a, white_thr=232, tol=18):
    """从四角 floodfill 连通近白域 → 透明。a 为 RGBA uint8。返回新 RGBA。"""
    h, w = a.shape[:2]
    rgb = a[..., :3].astype(np.int16)
    lum = rgb.mean(axis=2)
    near_white = (lum >= white_thr) & (rgb.std(axis=2) <= tol)

    visited = np.zeros((h, w), dtype=bool)
    q = deque()
    # 四角 + 四边中点作种子
    for (y, x) in [(0,0),(0,w-1),(h-1,0),(h-1,w-1),(0,w//2),(h-1,w//2),(h//2,0),(h//2,w-1)]:
        if near_white[y, x]:
            q.append((y, x)); visited[y, x] = True
    while q:
        y, x = q.popleft()
        for dy, dx in ((1,0),(-1,0),(0,1),(0,-1)):
            ny, nx = y+dy, x+dx
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and near_white[ny, nx]:
                visited[ny, nx] = True; q.append((ny, nx))

    out = a.copy()
    out[visited, 3] = 0
    return out, visited


def find_bar_top(a):
    """从底向上找连续纯背景行（近白 + alpha 全不透明 + 低方差）的上界。"""
    h = a.shape[0]
    rgb = a[..., :3].astype(np.int16)
    bar_top = h
    for y in range(h-1, h-260, -1):
        row = rgb[y]
        if row.mean() > 238 and row.std() < 20:
            bar_top = y
        else:
            break
    return bar_top


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", dest="dst", required=True)
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    im = Image.open(args.src).convert("RGBA")
    a = np.array(im)
    h, w = a.shape[:2]

    bar_top = find_bar_top(a)
    a2 = a[:bar_top, :, :]           # 先裁水印条
    a3, mask = make_transparent(a2)  # 再转透明
    transp_frac = (a3[..., 3] < 10).mean()
    print(f"[{os.path.basename(args.src)}] {w}x{h} → 裁条@{bar_top} → 透明占比 {transp_frac:.3f}")

    if args.dry:
        print("[DRY] 不写盘")
        return

    out = Image.fromarray(a3)
    # 先裁到人物包围盒，再保持比例归一到 1024x1400
    bbox = Image.fromarray(a3).getbbox()
    if bbox:
        out = out.crop(bbox)
    # 归一：按高度缩放到 TARGET_H，宽度等比，再 pad 到 TARGET_W 居中
    bw, bh = out.size
    scale = TARGET_H / bh
    nw = max(1, int(round(bw * scale)))
    out = out.resize((nw, TARGET_H), Image.LANCZOS)
    canvas = Image.new("RGBA", (TARGET_W, TARGET_H), (0, 0, 0, 0))
    canvas.paste(out, ((TARGET_W - nw) // 2, 0))

    os.makedirs(os.path.dirname(args.dst), exist_ok=True)
    canvas.save(args.dst, "PNG")
    chk = np.array(Image.open(args.dst))
    print(f"[OK] {args.dst}  {chk.shape[1]}x{chk.shape[0]}  透明占比 {(chk[...,3]<10).mean():.3f}")


if __name__ == "__main__":
    main()
