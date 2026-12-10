# -*- coding: utf-8 -*-
"""批量清除图片右下角的半透明「AI 生成 / WORKBUDDY / 元宝」水印。

原理
----
水印是叠加在画面右下角的半透明浅色文字，暗部会漏检——不依赖像素检测，
改为**按已知 ROI 全覆盖打掩膜**，再 OpenCV INPAINT_TELEA 内容感知填充 +
局部双边滤波柔化接缝。

两批水印按图像宽高比自动分流（可覆写）：

  · 旧批（元宝 / AI生成）     1057×1400  宽高比 0.755  ROI=(0.87, 0.915, 1.00, 1.00)
  · 新批（AI生成 / WORKBUDDY）933×1400   宽高比 0.666  ROI=(0.66, 0.845, 1.00, 1.00)
  · 重画小角标                 933×1400   宽高比 0.666  ROI=(0.85, 0.93,  1.00, 1.00)

用法
----
  # 批量处理（自动分流，输出到新目录）
  python clean_watermark.py --src ./raw --dst ./clean

  # 只处理部分子目录
  python clean_watermark.py --src ./raw --dst ./clean --roles 麦卡托鲇,今镜夕颜

  # 强制整块 ROI 修复（最彻底）
  python clean_watermark.py --src ./raw --dst ./clean --mode full

  # 自定义 ROI 与阈值（新批次）
  python clean_watermark.py --src ./raw --dst ./clean --roi 0.70,0.80,1.00,1.00

不改动原始文件；输出到新目录，保留原图。
"""
import os
import sys
import glob
import argparse

import cv2
import numpy as np

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass


# ---- 两批水印的区域（相对宽高比例），留约 1% 余量 ----
ROI_SMALL = (0.87, 0.915, 1.00, 1.00)   # 旧批：小水印，贴右下角
ROI_LARGE = (0.66, 0.845, 1.00, 1.00)   # 新批：大水印，占右下大块
# 宽高比阈值：w/h < 0.70 判为大水印，否则为小水印
AR_THRESHOLD = 0.70

# 判定阈值
BRIGHT_DELTA = 22      # 高于局部背景的亮度差
BRIGHT_MIN = 108       # 绝对亮度下限
# 掩膜稀疏度阈值：低于 ROI 面积 0.4% 则回退整块
SPARSE_RATIO = 0.004

# 修复半径与滤波参数
INPAINT_RADIUS = 5
DILATE = 4
BILATERAL_D = 5
BILATERAL_SIGMA = 30
# 双边滤波只做 ROI 邻域，避免糊全图
PAD_RATIO = 0.03


# ============== 中文路径兼容 ==============

def _imread_unicode(path):
    """OpenCV imread 在 Windows 不支持中文路径。"""
    data = np.fromfile(path, dtype=np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def _imwrite_unicode(path, img, quality=92):
    ext = os.path.splitext(path)[1].lower() or '.jpg'
    params = [cv2.IMWRITE_JPEG_QUALITY, int(quality)] if ext in ('.jpg', '.jpeg') else []
    ok, buf = cv2.imencode(ext, img, params)
    if not ok:
        return False
    try:
        buf.tofile(path)
    except OSError:
        return False   # 目录不存在/磁盘满等：返回 False 让调用方计入 WRITE_FAIL
    return True


# ============== ROI 与掩膜 ==============

def pick_roi(img, custom_roi=None):
    """按图像宽高比选 ROI；可外部覆写。"""
    if custom_roi:
        return tuple(custom_roi)
    h, w = img.shape[:2]
    return ROI_LARGE if (w / h) < AR_THRESHOLD else ROI_SMALL


def build_mask(img, dilate=DILATE, custom_roi=None):
    """在 ROI 内检测水印像素；过稀则回退为全 ROI 掩膜。"""
    h, w = img.shape[:2]
    rx0, ry0, rx1, ry1 = pick_roi(img, custom_roi)
    x0, y0 = int(w * rx0), int(h * ry0)
    x1, y1 = int(w * rx1), int(h * ry1)
    roi = img[y0:y1, x0:x1]

    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY).astype(np.float32)
    k = max(15, (min(roi.shape[:2]) // 5) | 1)   # 奇数核
    bg = cv2.medianBlur(gray.astype(np.uint8), k).astype(np.float32)

    m = (((gray - bg) > BRIGHT_DELTA) & (gray > BRIGHT_MIN)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))

    # 面积太少 → 水印与背景融合（或本来就淡），直接用整个 ROI
    area = m.sum()
    if area < roi.shape[0] * roi.shape[1] * SPARSE_RATIO:
        m = np.ones(roi.shape[:2], np.uint8)

    m = cv2.dilate(m, np.ones((dilate, dilate), np.uint8), iterations=1)

    full = np.zeros((h, w), np.uint8)
    full[y0:y1, x0:x1] = m
    return full, (x0, y0, x1, y1)


def full_roi_mask(img, custom_roi=None):
    """整块 ROI 掩膜（mode=full）。"""
    h, w = img.shape[:2]
    rx0, ry0, rx1, ry1 = pick_roi(img, custom_roi)
    x0, y0 = int(w * rx0), int(h * ry0)
    x1, y1 = int(w * rx1), int(h * ry1)
    mask = np.zeros((h, w), np.uint8)
    mask[y0:y1, x0:x1] = 1
    return mask, (x0, y0, x1, y1)


# ============== 核心处理 ==============

def clean_one(src, dst, mode='auto', maxedge=0, quality=90,
              custom_roi=None, save_check=True, check_dir=None, check_tag=None):
    """对单张图去水印。

    返回 (状态字符串, 掩膜像素数)。
    check_tag：核验图名用的标识（默认取 dst 文件名；传入子目录名可防跨子目录同名互覆盖）。
    """
    img = _imread_unicode(src)
    if img is None:
        return 'READ_FAIL', 0

    if mode == 'full':
        mask, roi_box = full_roi_mask(img, custom_roi)
    else:
        mask, roi_box = build_mask(img, custom_roi=custom_roi)

    n = int(mask.sum())
    if n == 0:
        # 无水印：直接保存（可选缩放）
        out = img
    else:
        out = cv2.inpaint(img, mask, INPAINT_RADIUS, cv2.INPAINT_TELEA)
        # 仅在 ROI 邻域做双边滤波，柔化接缝
        x0, y0, x1, y1 = roi_box
        pad = int(min(out.shape[:2]) * PAD_RATIO)
        yy0 = max(0, y0 - pad)
        xx0 = max(0, x0 - pad)
        yy1 = min(out.shape[0], y1)
        xx1 = min(out.shape[1], x1)
        sub = out[yy0:yy1, xx0:xx1]
        sub = cv2.bilateralFilter(sub, BILATERAL_D, BILATERAL_SIGMA, BILATERAL_SIGMA)
        out[yy0:yy1, xx0:xx1] = sub

    # 缩放
    if maxedge and maxedge > 0:
        h2, w2 = out.shape[:2]
        s = maxedge / max(h2, w2)
        if s < 1:
            out = cv2.resize(out, (int(round(w2 * s)), int(round(h2 * s))),
                             interpolation=cv2.INTER_AREA)

    # 导出（2026-10-17 修 W3：检查写盘结果——此前 imencode/tofile 失败仍计入 OK）
    wrote = _imwrite_unicode(dst, out, quality=quality)

    # 角部核验图（2026-10-17 修 W4：文件名带子目录名，防不同子目录同名图互覆盖）
    if save_check and check_dir:
        os.makedirs(check_dir, exist_ok=True)
        ch, cw = out.shape[:2]
        # 核验区：右下 25% × 15%
        crop = out[int(ch * 0.85):, int(cw * 0.75):]
        crop = cv2.resize(crop, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
        tag = check_tag or os.path.splitext(os.path.basename(dst))[0]
        check_name = '_check_' + tag + '_corner.png'
        check_path = os.path.join(check_dir, check_name)
        _imwrite_unicode(check_path, crop)

    if not wrote:
        return 'WRITE_FAIL', n
    return ('OK(%d)' % n) if n > 0 else 'NO_WM(0)', n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='.', help='源目录（含子目录）')
    ap.add_argument('--dst', default='./cleaned', help='目标目录（不覆盖源）')
    ap.add_argument('--mode', default='auto', choices=['auto', 'full'])
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--roles', default='', help='逗号分隔的子目录白名单')
    ap.add_argument('--maxedge', type=int, default=1400, help='最长边缩放目标，0=不缩放')
    ap.add_argument('--quality', type=int, default=90)
    ap.add_argument('--roi', default='',
                    help='自定义 ROI x0,y0,x1,y1（相对比例，覆写自动分流）')
    ap.add_argument('--no-check', action='store_true', help='不生成角部核验图')
    args = ap.parse_args()

    custom_roi = None
    if args.roi:
        parts = [float(x) for x in args.roi.split(',')]
        if len(parts) != 4:
            print('ERROR: --roi 需要 4 个数：x0,y0,x1,y1')
            sys.exit(1)
        custom_roi = tuple(parts)

    roles_filter = [x.strip() for x in args.roles.split(',') if x.strip()]
    exts = ('*.jpg', '*.jpeg', '*.png', '*.bmp', '*.webp')
    files = []
    for ext in exts:
        files.extend(glob.glob(os.path.join(args.src, '*', ext)))
        # 2026-10-17 修 W1：原 recursive=False 使 '**' 退化成 '*'（与上一行重复），
        # 源目录根层图与 >=2 层子目录图被静默漏掉（且计数 1/1 掩盖漏扫）⇒ 改全层级。
        files.extend(glob.glob(os.path.join(args.src, '**', ext), recursive=True))
    # 去重并排序
    files = sorted(set(files))
    if roles_filter:
        files = [f for f in files
                 if os.path.basename(os.path.dirname(f)) in roles_filter]
    if args.limit:
        files = files[:args.limit]

    if not files:
        print('未找到图片：', args.src)
        return

    # 2026-10-17 修 W1 观测点：候选总数＋根层占比显式打印，漏扫从「不可见」变「可见」
    # （relpath 的根层文件 dirname 是 '' 而非 '.'，⛔ 别写成 == '.'——第一版就数成 0 了）
    n_root = sum(1 for f in files
                 if not os.path.dirname(os.path.relpath(f, args.src)))
    print('候选图片 %d 张（根层 %d ＋ 子目录 %d，递归全部层级）：%s'
          % (len(files), n_root, len(files) - n_root, args.src))

    os.makedirs(args.dst, exist_ok=True)
    stats = {}
    seen = {}   # 输出名(小写) -> 源路径：检测映射冲突
    for i, f in enumerate(files, 1):
        rel = os.path.relpath(f, args.src)
        # 输出保留相对路径结构；扩展名统一归一到 .jpg（项目约定：不透明图 JPEG q90）
        base, _ext = os.path.splitext(rel)
        out_rel = base + '.jpg'
        # 2026-10-17 修 W3：同目录 a.png + a.jpg（或 a.jpeg）映射到同一输出名时，
        # 报警并给后者加 _dupN 后缀保留双方，⛔ 不允许静默覆盖。
        key = out_rel.replace(os.sep, '/').lower()
        if key in seen:
            n_dup = 2
            while True:
                cand = '%s_dup%d.jpg' % (base, n_dup)
                if cand.replace(os.sep, '/').lower() not in seen:
                    break
                n_dup += 1
            print('⚠️ 输出名冲突：%s 与已登记的 %s 都映射到 %s ⇒ 本张改写为 %s'
                  % (f, seen[key], out_rel, cand))
            out_rel = cand
            key = out_rel.replace(os.sep, '/').lower()
        seen[key] = f
        out = os.path.join(args.dst, out_rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        check_dir = args.dst if not args.no_check else None
        # 2026-10-17 修 W4：核验图名带子目录名、且跟**最终输出名**（含 _dup2 后缀）走，
        # 冲突对两张的核验图也不互覆盖（角色A/a.png → _check_角色A_a_corner.png），
        # 与 references/watermark-params.md §五「_check_<role>_<name>_corner」口径一致。
        check_tag = os.path.splitext(out_rel.replace(os.sep, '_'))[0]
        r, _ = clean_one(f, out, args.mode, args.maxedge, args.quality,
                         custom_roi, save_check=not args.no_check, check_dir=check_dir,
                         check_tag=check_tag)
        k = r.split('(')[0]
        stats[k] = stats.get(k, 0) + 1
        if i % 40 == 0 or i == len(files):
            print('  已处理 %d / %d' % (i, len(files)))

    print('完成：', stats)
    print('输出：', args.dst)


if __name__ == '__main__':
    main()
