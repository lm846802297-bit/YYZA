import os, glob, json
import numpy as np
from PIL import Image
import cv2

BASE = '/data/workspace/pack/有翼之暗_立绘项目/05_现有立绘全量'
paths = sorted(glob.glob(os.path.join(BASE, '*', '*.jpg')))
print('total:', len(paths))

rows = []
for p in paths:
    im = Image.open(p).convert('RGB')
    a = np.asarray(im).astype(np.float32) / 255.0
    hsv = cv2.cvtColor((a * 255).astype(np.uint8), cv2.COLOR_RGB2HSV)
    H, S, V = hsv[..., 0].astype(np.float32), hsv[..., 1].astype(np.float32), hsv[..., 2].astype(np.float32)

    # 亮度/对比度
    lum = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    luma_mean = float(lum.mean() * 255)
    luma_std = float(lum.std() * 255)

    # 色温：R-B 均值
    warm = float((a[..., 0].mean() - a[..., 2].mean()) * 255)
    sat_mean = float(S.mean())
    val_mean = float(V.mean())

    # 色相直方（36 bin，只计有饱和度像素）
    mask = S > 40
    hist = np.zeros(36)
    if mask.sum() > 0:
        hist = np.histogram(H[mask], bins=36, range=(0, 180))[0].astype(np.float32)
        hist /= hist.sum()

    # 边缘密度（作画精细度代理）
    gray = cv2.cvtColor((a * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    edge = cv2.Canny(gray, 80, 180)
    edge_density = float(edge.mean())

    # 上/中/下三段亮度（检查"暖黄灯光与深色阴影对比"）
    h3 = gray.shape[0] // 3
    top = float(gray[:h3].mean())
    bot = float(gray[2 * h3:].mean())

    role = os.path.basename(os.path.dirname(p))
    name = os.path.basename(p)
    rows.append(dict(role=role, name=name, path=p,
                     luma=luma_mean, contrast=luma_std, warm=warm,
                     sat=sat_mean, val=val_mean, edge=edge_density,
                     top=top, bot=bot, hist=hist.tolist()))

np.save('/data/workspace/style_rows.npy', np.array([1]))
with open('/data/workspace/style_rows.json', 'w') as f:
    json.dump(rows, f)
print('done', len(rows))
