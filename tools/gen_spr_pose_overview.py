# -*- coding: utf-8 -*-
"""姿势图总览（硬链接版）：把 images/spr/ 下的编号姿势图（01~20）归集到单一文件夹。
⛔ 只链接不移动；JPG/PNG 混合（这批本来就是不透明底，单独放，⛔ 不混进透明底总览）。
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import os, re, shutil
from collections import defaultdict

GAME = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game"
SPR = os.path.join(GAME, "images", "spr")
OUT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\★姿势图总览_20261023"

# 角色标识 → 中文名（与 data/characters.rpy 对齐；查不到的用标识本身）
CN = {
    "arima": "今镜有马", "hiasa": "久保日纱", "horii": "堀井刑警", "ito": "今镜伊都",
    "kanae": "今镜加奈绘", "kawaramachi": "河原町祗圆", "kisarazu": "木更津悠也",
    "kozuki": "香月实朝", "makkato": "麦卡托鲇", "marie": "今镜万里绘",
    "mitsue": "今镜雾绘", "nakamori": "中森刑警", "shiizuki": "今镜椎月",
    "shizuma": "今镜静马", "sugihiko": "今镜菅彦", "tashima": "田岛",
    "tsujimura": "辻村警部", "twins": "双胞胎", "unebi": "今镜畝傍",
    "yamabe": "山部民生", "yugao": "今镜夕颜",
}

os.makedirs(OUT, exist_ok=True)

RE = re.compile(r"^spr_([a-z]+)_(\d{2})\.(png|jpg|jpeg)$", re.I)
linked, skipped = 0, []
stat = defaultdict(lambda: {"png": 0, "jpg": 0})

for f in sorted(os.listdir(SPR)):
    m = RE.match(f)
    if not m:
        continue
    key, num, ext = m.group(1).lower(), m.group(2), m.group(3).lower()
    cn = CN.get(key, key)
    dst = f"{cn}_{num}_姿势.{ext}"
    sp = os.path.join(SPR, f)
    dp = os.path.join(OUT, dst)
    if os.path.exists(dp):
        skipped.append(dst)
        continue
    try:
        os.link(sp, dp)
    except OSError:
        shutil.copy2(sp, dp)
    linked += 1
    stat[cn]["png" if ext == "png" else "jpg"] += 1

tot_png = sum(v["png"] for v in stat.values())
tot_jpg = sum(v["jpg"] for v in stat.values())
print(f"新链接 {linked} 个｜已存在跳过 {len(skipped)} 个")
print(f"合计：PNG {tot_png} ／ JPG {tot_jpg} ／ 共 {tot_png + tot_jpg} 张")
print(f"角色 {len(stat)} 名\n")
print(f"{'角色':<14}{'PNG':>5}{'JPG':>5}{'合计':>5}")
for cn in sorted(stat, key=lambda x: -(stat[x]["png"] + stat[x]["jpg"])):
    v = stat[cn]
    print(f"{cn:<14}{v['png']:>5}{v['jpg']:>5}{v['png'] + v['jpg']:>5}")
