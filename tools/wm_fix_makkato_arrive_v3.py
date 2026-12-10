# -*- coding: utf-8 -*-
"""
麦卡托 arrive 三帧重修（最终版）
──────────────────────────────
诊断结论（已用逐像素差异证明）：
  · 原图 generated-images/16-9-*（2304x1728）该区域纹理清晰、无可见水印
  · 9/19 接入的成品被误做过"去水印涂抹"，留下大面积糊块（用户所指"去水印非常不完全"）
  · 修复 = 用原图按原派生方式（居中裁 16:9 → 1920x1080）重裁，不做任何 inpaint

流程：PIL 读原图 → 居中裁 16:9（修正裁切分支）→ LANCZOS 缩 1920x1080
      → 备份现有成品（仅一次）→ imencode+tofile 覆盖 → 导出四角核验图
"""
import os, sys, shutil
import numpy as np
import cv2
from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CG_DIR = os.path.join(BASE, 'YYZA', 'game', 'images', 'cg')
OUT = os.path.join(BASE, '_arrive_final_check')
os.makedirs(OUT, exist_ok=True)

PAIRS = [
    ('01', 'generated-images/16-9-cg-1990-4a5c6b-2a3540-3d-1789418842682-1.jpg', '远景·山道尽头黑点'),
    ('02', 'generated-images/16-9-cg-1990-4a5c6b-2a3540-3d-1789419062734-1.jpg', '中景·雾中走近'),
    ('03', 'generated-images/16-9-cg-1990-4a5c6b-2a3540-3d-1789418883530-1.jpg', '近景·门前特写'),
]

def crop_169_resize(img_bgr):
    """居中裁切到 16:9 后缩放 1920x1080（修正分支 bug）"""
    h, w = img_bgr.shape[:2]
    target_ar = 16.0 / 9.0
    if w / h > target_ar:
        # 太宽 → 裁左右
        tw = int(h * target_ar)
        ox = (w - tw) // 2
        crop = img_bgr[:, ox:ox+tw]
        print(f'    裁左右: {w}x{h} -> {tw}x{h}')
    else:
        # 太高 → 裁上下
        th = int(w / target_ar)
        oy = (h - th) // 2
        crop = img_bgr[oy:oy+th, :]
        print(f'    裁上下: {w}x{h} -> {w}x{th} (oy={oy})')
    return cv2.resize(crop, (1920, 1080), interpolation=cv2.INTER_LANCZOS4)

def safe_write_jpg(path, img):
    ok, buf = cv2.imencode('.jpg', img, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
    if not ok:
        raise RuntimeError(f'encode failed: {path}')
    buf.tofile(path)
    return os.path.getsize(path)

def scan_watermark(gray):
    """全图水印扫描：分块统计"低方差+中高亮"占比，返回最可疑块"""
    h, w = gray.shape[:2]
    bs = 200
    suspicious = []
    for y in range(0, h-bs+1, bs):
        for x in range(0, w-bs+1, bs):
            roi = gray[y:y+bs, x:x+bs].astype(np.float32)
            m = cv2.blur(roi, (9, 9))
            sq = cv2.blur(roi*roi, (9, 9))
            var = np.clip(sq - m*m, 0, None)
            ratio = float(((roi > 110) & (var < 20)).mean())
            if ratio > 0.05:
                suspicious.append((x, y, ratio))
    return sorted(suspicious, key=lambda t: -t[2])[:5]

def main():
    for tag, rel, desc in PAIRS:
        src = os.path.join(BASE, rel)
        dst = os.path.join(CG_DIR, f'cg_makkato_arrive_{tag}.jpg')
        print(f'\n=== arrive_{tag} ({desc}) ← {os.path.basename(src)}')
        if not os.path.exists(src):
            print('  [SKIP] 原图不存在')
            continue
        with Image.open(src) as im:
            im = im.convert('RGB')
            src_size = im.size
            arr = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)

        # 1. 原图水印扫描（全图）
        gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
        sus = scan_watermark(gray)
        print(f'  原图 {src_size[0]}x{src_size[1]}  水印可疑块: {len(sus)} 个' +
              (f' 最高占比={sus[0][2]:.2%}@({sus[0][0]},{sus[0][1]})' if sus else ' (无)'))

        # 2. 裁切（不做 inpaint）
        final = crop_169_resize(arr)

        # 3. 备份现有成品（仅一次）
        if os.path.exists(dst):
            bak = dst.replace('.jpg', '.bak_preclean2.jpg')
            if not os.path.exists(bak):
                shutil.copy2(dst, bak)
                print(f'  备份现有成品 -> {os.path.basename(bak)}')

        # 4. 覆盖
        size = safe_write_jpg(dst, final)
        print(f'  ✅ 覆盖: cg_makkato_arrive_{tag}.jpg ({size:,} bytes)')

        # 5. 与"原图重裁参考"做自校验（应为 0 差异）
        with Image.open(dst) as chk:
            chk = np.asarray(chk.convert('RGB'))
        ref = np.asarray(Image.fromarray(cv2.cvtColor(final, cv2.COLOR_BGR2RGB)))
        maxd = int(np.abs(chk.astype(np.int16) - ref.astype(np.int16)).max())
        print(f'  自校验: 与重裁参考最大差异={maxd} (JPEG 压缩允许)')

        # 6. 导出成品四角核验图
        with Image.open(dst) as im2:
            im2 = im2.convert('RGB')
            w2, h2 = im2.size
            CW, CH = 340, 220
            canvas = Image.new('RGB', (CW*2+30, CH*2+60), (30,30,30))
            d = ImageDraw.Draw(canvas)
            for idx, (nm, (cx, cy)) in enumerate({
                'TL': (0,0), 'TR': (w2-CW,0), 'BL': (0,h2-CH), 'BR': (w2-CW,h2-CH)}.items()):
                c = im2.crop((cx, cy, cx+CW, cy+CH))
                X = 10 + (idx%2)*(CW+10)
                Y = 30 + (idx//2)*(CH+20)
                canvas.paste(c, (X, Y))
                d.text((X+4, Y-18), f'{nm}', fill=(255,255,0))
            canvas.save(os.path.join(OUT, f'arrive_{tag}_4corners.png'))

    print(f'\n核验图 -> {OUT}')

if __name__ == '__main__':
    sys.exit(main())
