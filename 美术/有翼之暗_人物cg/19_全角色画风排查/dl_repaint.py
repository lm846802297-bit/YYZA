# -*- coding: utf-8 -*-
"""
重画拉取 + 质检 · 通用版（取代 dl_batch5_mccato.py）
覆盖：麦卡托 8 张（B1 换脸 / B2 重构图）+ 今镜夕颜 14（BEAUTY 美观重画）

用法：
  1. 把网关短链填进 JOBS（替换 PASTE_URL_HERE）
  2. 运行：
     C:/Users/84680/.workbuddy/binaries/python/envs/default/Scripts/python.exe dl_repaint.py
  3. 脚本：curl 拉图 → 最长边缩 1400 → 存 21_重画结果/<角色>/ → 自动质检

不覆盖原图。
"""
import os, subprocess, sys, glob
import numpy as np
import cv2
from PIL import Image

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
SRC = os.path.join(ROOT, "17_立绘_去水印版")
OUTROOT = os.path.join(ROOT, "21_重画结果")
TMP = os.path.join(ROOT, "19_全角色画风排查", "_tmp_dl")
os.makedirs(OUTROOT, exist_ok=True)
os.makedirs(TMP, exist_ok=True)

# ====== 待填：网关短链 ======
# 格式：(角色, 编号, 场景, 类型, URL)   类型 ∈ {B1 换脸, B2 重构图, BEAUTY 美观重画}
JOBS = [
    # --- 麦卡托鲇（主人确认优先）---
    ("麦卡托鲇", "03", "沙龙壁炉讥诮",     "B1", "PASTE_URL_HERE"),
    ("麦卡托鲇", "04", "中庭喷水池",       "B2", "PASTE_URL_HERE"),
    ("麦卡托鲇", "06", "雪地查脚印",       "B2", "PASTE_URL_HERE"),
    ("麦卡托鲇", "08", "礼拜堂长椅",       "B1", "PASTE_URL_HERE"),
    ("麦卡托鲇", "10", "塔顶血月俯瞰",     "B2", "PASTE_URL_HERE"),
    ("麦卡托鲇", "17", "湖畔望向小船",     "B2", "PASTE_URL_HERE"),
    ("麦卡托鲇", "19", "房间内独坐沉思",   "B1", "PASTE_URL_HERE"),
    ("麦卡托鲇", "20", "礼拜堂十字架前惊愕", "B1", "PASTE_URL_HERE"),
    # --- 今镜夕颜（神态丑 -> 美化重画）---
    ("今镜夕颜", "14", "静马死后卧床憔悴", "BEAUTY", "PASTE_URL_HERE"),
]

SUBJ_MIN = 0.10          # B2 主体占比下限
LUM_TOL, SAT_TOL = 15.0, 25.0   # B1/BEAUTY 面部明度、饱和度容差


def rd(p):
    return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)


def baseline_path(role):
    g = sorted(glob.glob(os.path.join(SRC, role, role + "_01_*.jpg")))
    return g[0] if g else None


def face_stats(img):
    """返回 (lum, sat, skin_ratio)；未检出返回 (None, None, ratio)"""
    h, w = img.shape[:2]
    top = img[:int(h * 0.55)]
    ycrcb = cv2.cvtColor(top, cv2.COLOR_BGR2YCrCb)
    Y, Cr, Cb = [ycrcb[:, :, i] for i in range(3)]
    m = ((Cr >= 133) & (Cr <= 180) & (Cb >= 77) & (Cb <= 132) & (Y > 50)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    ratio = float(m.mean())
    if ratio < 0.002:
        return None, None, ratio
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    lum = float(g[m.astype(bool)].mean())
    sat = float(cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[:, :, 1][m.astype(bool)].mean())
    return lum, sat, ratio


def subject_ratio(img):
    h, w = img.shape[:2]
    ycrcb = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)
    Y, Cr, Cb = [ycrcb[:, :, i] for i in range(3)]
    sk = ((Cr >= 133) & (Cr <= 180) & (Cb >= 77) & (Cb <= 132) & (Y > 50)).astype(np.uint8)
    sk = cv2.morphologyEx(sk, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, st, ce = cv2.connectedComponentsWithStats(sk, 8)
    if n <= 1:
        return 0.0
    return float(st[1 + int(np.argmax(st[1:, 4]))][4]) / (h * w)


def fetch(role, num, scene, url):
    if "PASTE_URL_HERE" in url:
        return "SKIP", "URL 未填"
    d = os.path.join(OUTROOT, role)
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(TMP, "%s_%s.bin" % (role, num))
    r = subprocess.run(["curl", "-sSL", "--max-time", "180", "-o", tmp, url],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return "FAIL", "curl %d" % r.returncode
    if os.path.getsize(tmp) < 10000:
        return "FAIL", "small %d" % os.path.getsize(tmp)
    with open(tmp, "rb") as f:
        if f.read(3) != b"\xff\xd8\xff":
            return "FAIL", "not jpg"
    im = Image.open(tmp).convert("RGB")
    if max(im.size) != 1400:
        s = 1400.0 / max(im.size)
        im = im.resize((round(im.size[0] * s), round(im.size[1] * s)), Image.LANCZOS)
    out = os.path.join(d, "%s_%s_%s.jpg" % (role, num, scene))
    im.save(out, "JPEG", quality=90)
    return "OK", out


def verify(role, num, scene, klass):
    out = os.path.join(OUTROOT, role, "%s_%s_%s.jpg" % (role, num, scene))
    if not os.path.exists(out):
        return "N/A", "未生成"
    img = rd(out)
    if klass == "B2":
        sr = subject_ratio(img)
        return ("PASS" if sr > SUBJ_MIN else "WARN",
                "主体占比 %.1f%% (需 >%.0f%%)" % (sr * 100, SUBJ_MIN * 100))
    bp = baseline_path(role)
    if not bp:
        return "N/A", "缺基准图 %s_01_*" % role
    bl, bs, _ = face_stats(rd(bp))
    lum, sat, ratio = face_stats(img)
    if lum is None:
        return "WARN", "未检出面部 (skin=%.4f)" % ratio
    dl, ds = abs(lum - bl), abs(sat - bs)
    ok = dl < LUM_TOL and ds < SAT_TOL
    tag = "BEAUTY" if klass == "BEAUTY" else "B1"
    return ("PASS" if ok else "WARN",
            "[%s] 明度 %.1f(基准%.1f,Δ%.1f) 饱和 %.1f(基准%.1f,Δ%.1f)"
            % (tag, lum, bl, dl, sat, bs, ds))


print("=== 拉取 ===")
fails = 0
for role, num, scene, klass, url in JOBS:
    st, msg = fetch(role, num, scene, url)
    if st == "FAIL":
        fails += 1
    print("%-6s %s  %-5s %s" % (role, num, st, msg))

print("\n=== 质检 ===")
warns = 0
for role, num, scene, klass, url in JOBS:
    st, msg = verify(role, num, scene, klass)
    if st == "WARN":
        warns += 1
    print("%-6s %s  %-5s %s" % (role, num, st, msg))

print("\n拉取失败: %d | 质检告警: %d" % (fails, warns))
sys.exit(1 if fails else 0)
