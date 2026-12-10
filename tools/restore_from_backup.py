# -*- coding: utf-8 -*-
"""按与 batch_repair 相同的口径，把正式立绘从整目录备份还原到目标目录（覆盖）。"""
import os, shutil

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘"
BAK  = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘_修复前备份_20260914"
EXCLUDE = {"_checks", "_修复前备份", "透明底人物立绘_修复前备份_20260914"}

files = []
for dp, dns, fns in os.walk(ROOT):
    dns[:] = [d for d in dns if d not in EXCLUDE]
    for n in fns:
        if n.lower().endswith(".png"):
            files.append(os.path.join(dp, n))
files.sort()

n_ok = n_miss = 0
for fp in files:
    rel = os.path.relpath(fp, ROOT)
    src = os.path.join(BAK, rel)
    if not os.path.exists(src):
        print("MISSING IN BACKUP:", rel); n_miss += 1; continue
    shutil.copy2(src, fp); n_ok += 1
print(f"restore done: copied {n_ok}, missing {n_miss}, total {len(files)}")
