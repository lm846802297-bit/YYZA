"""
将方案1（哥特华丽花体）的深色背景抠成透明，输出适合 Ren'Py 使用的标题PNG。
策略：以亮度为 alpha 掩码，暗背景透明、亮文字保留，边缘做柔化。
"""
from PIL import Image
import numpy as np
import os

SRC = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\outputs\字体备选1_哥特华丽花体.png"
DST = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game\images\ui\ui_title_logo_gothic.png"

img = Image.open(SRC).convert("RGBA")
arr = np.array(img)

# 计算亮度（RGB 均值）
rgb = arr[:, :, :3].astype(np.float32)
brightness = rgb.mean(axis=2)

# 背景亮度 ~10-25，文字亮度 ~100-230
# 用亮度做 alpha 掩码：
#   亮度 < 阈值_low  -> 完全透明
#   亮度 > 阈值_high -> 完全不透明
#   中间区间         -> 线性渐变，柔化边缘
thresh_low = 45.0
thresh_high = 110.0

alpha = np.clip((brightness - thresh_low) / (thresh_high - thresh_low), 0.0, 1.0)
alpha = (alpha * 255).astype(np.uint8)

# 保留原始 RGB，只替换 alpha
result = arr.copy()
result[:, :, 3] = alpha

# 转成 PIL 裁剪掉完全透明的边距
result_img = Image.fromarray(result, "RGBA")
bbox = result_img.getbbox()
if bbox:
    # 留一点边距
    pad = 15
    left = max(0, bbox[0] - pad)
    top = max(0, bbox[1] - pad)
    right = min(result_img.width, bbox[2] + pad)
    bottom = min(result_img.height, bbox[3] + pad)
    result_img = result_img.crop((left, top, right, bottom))

os.makedirs(os.path.dirname(DST), exist_ok=True)
result_img.save(DST, "PNG")
print(f"Saved: {DST}")
print(f"Size: {result_img.size}")
print(f"Non-transparent pixels: {(np.array(result_img)[:,:,3] > 0).sum()}")
