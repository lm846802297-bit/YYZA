"""
收口管线：裁底部「AI 生成」白条 → 归一 1920×1080 → JPEG q90 → 落位 assets/generated/delivered/

用法：
  python tools/finalize_bg.py                 # 处理所有已出图未收口的 BG
  python tools/finalize_bg.py --name bg_xxx   # 只处理指定资产
  python tools/finalize_bg.py --dry           # 只预览，不写盘
"""
import sys, os, json, glob, argparse
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, 'assets', 'generated')
DST_DIR = os.path.join(SRC_DIR, 'delivered')
os.makedirs(DST_DIR, exist_ok=True)

WHITE_THR = 245   # 近白阈值
BAR_MIN_FRAC = 0.90  # 整行近白占比 ≥ 0.90 视为白条行
TARGET_W, TARGET_H = 1920, 1080


def find_bar_bottom(im: Image.Image) -> int:
    """逐行扫描，找到连续近白条的上界 y（即内容区的下边界）。"""
    a = np.asarray(im.convert('RGB'), dtype=np.uint8)
    h, w, _ = a.shape
    row_near_white = ((a >= WHITE_THR).all(axis=2)).mean(axis=1)  # 每行近白占比
    # 从底部往上找，直到遇到非白条行
    bar_top = h
    for y in range(h - 1, -1, -1):
        if row_near_white[y] >= BAR_MIN_FRAC:
            bar_top = y
        else:
            break
    return bar_top


def finalize(name: str, dry: bool = False):
    src = os.path.join(SRC_DIR, name + '.png')
    if not os.path.exists(src):
        print(f'[SKIP] {name}: 源文件不存在')
        return False
    im = Image.open(src).convert('RGB')
    w, h = im.size
    bar_top = find_bar_bottom(im)
    content = im.crop((0, 0, w, bar_top))
    cw, ch = content.size
    # 内容区应正好 16:9（2048×1152）
    ratio = cw / ch
    if abs(ratio - 16 / 9) > 0.01:
        print(f'[WARN] {name}: 内容区 {cw}×{ch}，比例 {ratio:.4f} ≠ 16:9（{16/9:.4f}），仍继续归一')
    if dry:
        print(f'[DRY] {name}: {w}×{h} → 裁条 bar_top={bar_top} → 内容 {cw}×{ch} → 1920×1080')
        return True
    final = content.resize((TARGET_W, TARGET_H), Image.LANCZOS)
    dst = os.path.join(DST_DIR, name + '.jpg')
    final.save(dst, 'JPEG', quality=90)
    size_kb = os.path.getsize(dst) / 1024
    print(f'[OK] {name}: {w}×{h} → 裁条@{bar_top} → 归一 1920×1080 → {os.path.basename(dst)} {size_kb:.1f} KB')
    return True


def verify(name: str) -> bool:
    """像素验收：尺寸、近白条残留、四角亮度（水印检查）、alpha 通道。"""
    dst = os.path.join(DST_DIR, name + '.jpg')
    if not os.path.exists(dst):
        print(f'[FAIL] {name}: 未找到交付文件')
        return False
    im = Image.open(dst)
    ok = True
    if im.size != (TARGET_W, TARGET_H):
        print(f'[FAIL] {name}: 尺寸 {im.size} ≠ 1920×1080')
        ok = False
    if im.mode != 'RGB':
        print(f'[FAIL] {name}: mode={im.mode} ≠ RGB')
        ok = False
    a = np.asarray(im.convert('RGB'), dtype=np.float32)
    near_white = ((a >= 245).all(axis=2)).mean()
    if near_white > 0.001:
        print(f'[WARN] {name}: 整图近白占比 {near_white:.4f} > 0.001')
    # 四角 100×100 patch 平均亮度（若有水印残留，角部会偏高）
    corners = []
    for (x0, y0) in [(0, 0), (TARGET_W-100, 0), (0, TARGET_H-100), (TARGET_W-100, TARGET_H-100)]:
        patch = a[y0:y0+100, x0:x0+100]
        corners.append(patch.mean())
    if min(corners) > 200:
        print(f'[WARN] {name}: 四角亮度偏高 {[f"{c:.1f}" for c in corners]}，可能残留水印')
    if ok:
        print(f'[PASS] {name}: 1920×1080 RGB | 近白 {near_white:.4f} | 四角 lum min={min(corners):.1f}')
    return ok


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', help='只处理该资产（不带扩展名）')
    ap.add_argument('--dry', action='store_true', help='只预览不写盘')
    ap.add_argument('--verify-only', action='store_true', help='只验收已交付文件')
    args = ap.parse_args()

    if args.verify_only:
        targets = [args.name] if args.name else [os.path.splitext(f)[0] for f in sorted(glob.glob(os.path.join(DST_DIR, '*.jpg')))]
        all_ok = all(verify(n) for n in targets)
        sys.exit(0 if all_ok else 1)

    if args.name:
        names = [args.name]
    else:
        # 找所有源 PNG，排除已交付的
        src_names = {os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(SRC_DIR, '*.png'))}
        done_names = {os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(DST_DIR, '*.jpg'))}
        names = sorted(src_names - done_names)

    for n in names:
        finalize(n, dry=args.dry)
