# -*- coding: utf-8 -*-
"""把 9 张重画版覆盖回 17_立绘_去水印版/（先备份原图）。"""
import os, shutil

PROJ = r"c:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
SRC  = os.path.join(PROJ, "21_重画结果_去水印")
DST  = os.path.join(PROJ, "17_立绘_去水印版")
BAK  = os.path.join(DST, "_备份_原版_20260910")

# (源角色子目录, 源文件名, 目标角色子目录, 目标文件名)
MAP = [
    ("麦卡托鲇", "麦卡托鲇_03_沙龙壁炉讥诮.jpg",      "麦卡托鲇", "麦卡托鲇_03_沙龙壁炉讥诮.jpg"),
    ("麦卡托鲇", "麦卡托鲇_04_中庭喷水池.jpg",        "麦卡托鲇", "麦卡托鲇_04_中庭喷水池.jpg"),
    ("麦卡托鲇", "麦卡托鲇_06_雪地查脚印.jpg",        "麦卡托鲇", "麦卡托鲇_06_雪地查脚印.jpg"),
    ("麦卡托鲇", "麦卡托鲇_08_礼拜堂长椅.jpg",        "麦卡托鲇", "麦卡托鲇_08_礼拜堂长椅.jpg"),
    ("麦卡托鲇", "麦卡托鲇_10_塔顶血月俯瞰.jpg",      "麦卡托鲇", "麦卡托鲇_10_塔顶血月俯瞰.jpg"),
    ("麦卡托鲇", "麦卡托鲇_17_湖畔望向小船.jpg",      "麦卡托鲇", "麦卡托鲇_17_湖畔望向小船.jpg"),
    ("麦卡托鲇", "麦卡托鲇_19_房间内独坐沉思.jpg",    "麦卡托鲇", "麦卡托鲇_19_房间内独坐沉思.jpg"),
    ("麦卡托鲇", "麦卡托鲇_20_礼拜堂十字架前惊愕.jpg","麦卡托鲇", "麦卡托鲇_20_礼拜堂十字架前惊愕.jpg"),
    ("今镜夕颜", "今镜夕颜_14_v2备选.jpg",           "今镜夕颜", "今镜夕颜_14_静马死后卧床憔悴.jpg"),
]

for s_role, s_name, d_role, d_name in MAP:
    src = os.path.join(SRC, s_role, s_name)
    dst = os.path.join(DST, d_role, d_name)
    bak = os.path.join(BAK, d_role, d_name)
    if not os.path.exists(src):
        print("SRC_MISS", src); continue
    if not os.path.exists(dst):
        print("DST_MISS", dst); continue
    os.makedirs(os.path.dirname(bak), exist_ok=True)
    if not os.path.exists(bak):
        shutil.copy2(dst, bak)            # 备份原图
    shutil.copy2(src, dst)               # 覆盖
    sz = os.path.getsize(dst)
    print("OK  %-40s <- %-34s  (%dKB)" % (d_role + "/" + d_name, s_role + "/" + s_name, sz // 1024))

print("\n备份目录：", BAK)
print("共处理 %d 张" % len(MAP))
