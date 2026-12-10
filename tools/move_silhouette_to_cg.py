# -*- coding: utf-8 -*-
"""
把 YYZA/game/images/bg/ 里的「雾中人影版」21 张（R 系列 silhouette_）移出 bg，
改作为 CG 存于 YYZA/game/images/cg/。

背景
----
R01-R21 是「有影版」空间：与无人版空间对应，但画面里有一处人影剪影。
它们只在 images_bg.rpy 被声明，**剧本零引用**（已 grep 确认），因此改名
不会破坏任何剧本，可安全迁移。

关键决策
--------
1. **只改命名前缀与路径，不改尺寸**：原图全部 1920x1080（16:9 横版）。
   项目 CG 规格文档写 1057x1400（3:4 竖版），但那是给**角色特写 CG**定的。
   雾中人影是**场景类 CG**（纵深构图、长影、空间关系是叙事核心），裁成
   3:4 会砍掉左右近半内容、毁掉构图。故保留 1920x1080，按全屏 CG 使用
   （Ren'Py 全屏 show 原生支持 1920x1080）。
2. **命名 `bg_silhouette_X` → `cg_silhouette_X`**：只换前缀，保留
   silhouette_ 中缀（与无人版空间区分）、地点码、时段、R 编号，
   与无人版空间仍可按码反查配对。
3. **不裁不压缩**：源文件本就是 JPEG q90 成品，直接 os.rename 移动，
   零二次编码损失。

产物
----
- YYZA/game/images/cg/cg_silhouette_*.jpg           21 张（从 bg 移出）
- YYZA/game/images_bg.rpy                            删 21 条 R 声明 + 改头计数
- YYZA/game/images_cg.rpy                            新建，21 条声明，init offset 0
- design/art-bible/bg_命名映射表_v4.csv               删 21 行 R 系列
- design/art-bible/cg_命名映射表.csv                  新建，21 行
- assets_archive/cg_silhouette_pre_20260912/         移动前备份

用法：python tools/move_silhouette_to_cg.py
幂等：已迁移则跳过移动，只重建声明与映射表。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import re
import shutil
import csv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BG_DIR = os.path.join(ROOT, 'YYZA', 'game', 'images', 'bg')
CG_DIR = os.path.join(ROOT, 'YYZA', 'game', 'images', 'cg')
RPY_BG = os.path.join(ROOT, 'YYZA', 'game', 'images_bg.rpy')
RPY_CG = os.path.join(ROOT, 'YYZA', 'game', 'images_cg.rpy')
MAP_BG = os.path.join(ROOT, 'design', 'art-bible', 'bg_命名映射表_v4.csv')
MAP_CG = os.path.join(ROOT, 'design', 'art-bible', 'cg_命名映射表.csv')
BAK = os.path.join(ROOT, 'assets_archive', 'cg_silhouette_pre_20260912')

PREFIX_RE = re.compile(r'^image bg_silhouette_([\w]+)\.jpg"')  # 占位，实际用 starts
IMG_PAT = re.compile(r'^image (bg_silhouette_[\w]+) = "images/bg/(bg_silhouette_[\w]+)\.jpg"\s*$')


def log(s):
    print('  ' + s)


# ── 阶段 1：备份 ──────────────────────────────────────────
def backup():
    moved = 0
    if os.path.isdir(BAK):
        log(f'备份目录已存在，跳过：{os.path.basename(BAK)}')
        return
    os.makedirs(BAK, exist_ok=True)
    for f in sorted(os.listdir(BG_DIR)):
        if f.startswith('bg_silhouette_') and f.lower().endswith('.jpg'):
            shutil.copy2(os.path.join(BG_DIR, f), os.path.join(BAK, f))
            moved += 1
    log(f'已备份 {moved} 张到 assets_archive/cg_silhouette_pre_20260912/')


# ── 阶段 2：移动改名 ──────────────────────────────────────
def move_files():
    os.makedirs(CG_DIR, exist_ok=True)
    moved, already, total = 0, 0, 0
    for f in sorted(os.listdir(BG_DIR)):
        if not (f.startswith('bg_silhouette_') and f.lower().endswith('.jpg')):
            continue
        total += 1
        new_name = 'cg_' + f[len('bg_'):]          # bg_silhouette_x.jpg -> cg_silhouette_x.jpg
        src, dst = os.path.join(BG_DIR, f), os.path.join(CG_DIR, new_name)
        if os.path.exists(dst) and not os.path.exists(src):
            already += 1
            continue
        shutil.move(src, dst)
        moved += 1
    log(f'移动 {moved} 张 / 已就位 {already} 张（bg 中 silhouette 共 {total} 张）')


# ── 阶段 3：从映射表提取 R 系列元数据 ─────────────────────
def load_rows():
    """返回 (bg_rows, cg_rows)：按编号首字母 R 分流。

    幂等：R 行在首轮已被移出 bg 映射表；重跑时若存在 cg_命名映射表.csv，
    从该文件读回 R 行（并把已改的 cg_ 前缀还原为 bg_ 以便后续再转换）。
    """
    bg_rows = []
    with open(MAP_BG, 'r', encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f)
        header = next(reader)
        for row in reader:
            if row and row[0].strip():
                bg_rows.append(row)

    cg_rows = []
    if os.path.exists(MAP_CG):
        with open(MAP_CG, 'r', encoding='utf-8-sig', newline='') as f:
            reader = csv.reader(f)
            cg_header = next(reader)
            icg = {name: i for i, name in enumerate(cg_header)}
            for row in reader:
                if not row or not row[0].strip():
                    continue
                cg_rows.append([
                    row[icg['编号']],
                    re.sub(r'^cg_', 'bg_', row[icg['ASCII 文件名']]),  # 还原前缀
                    row[icg['空间']], row[icg['时段']], row[icg['天气']],
                    '雾中人影版', row[icg['内容描述']], row[icg['源文件']], row[icg['落盘']],
                ])
    return header, bg_rows, cg_rows


# ── 阶段 4：重写 images_bg.rpy（剥离 R 声明）─────────────
def rewrite_rpy_bg(dropped):
    with open(RPY_BG, 'r', encoding='utf-8') as f:
        lines = f.read().split('\n')

    # 注释行属于其后的 image 行；命中 R 系列 image 行时丢弃待落盘的注释
    out, pending_comment = [], []
    for line in lines:
        if line.startswith('image bg_silhouette_'):
            pending_comment = []          # 丢弃属于被删 R 图的注释
            continue
        if line.startswith('# '):
            pending_comment.append(line)  # 暂存，可能属于下一条 image 行
            continue
        out.extend(pending_comment)
        pending_comment = []
        out.append(line)
    out.extend(pending_comment)

    # 头计数行不再自报张数（每次重跑数字会变），改为固定说明
    out = ['## v4 全量版：基础包 + 特殊场景（R 系列雾中人影已迁出至 images_cg.rpy），1920x1080 JPEG'
           if l.startswith('## v4 全量版') else l for l in out]

    with open(RPY_BG, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(out))
    n_img = sum(1 for l in out if l.startswith('image '))
    log(f'images_bg.rpy 已重写，现存 {n_img} 条 image 声明（本轮剥离 {dropped} 条 R）')


# ── 阶段 5：新建 images_cg.rpy ────────────────────────────
def write_rpy_cg(rows):
    rows = [r for r in rows if r[7].strip()]          # 有源文件 = 有落盘
    with open(RPY_CG, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# -*- coding: utf-8 -*-\n')
        f.write('## CG 雾中人影版 21 张声明 —— 由 tools/move_silhouette_to_cg.py 生成，勿手改\n')
        f.write('## 1920x1080 JPEG（场景类 CG，保留横版构图，不按角色 CG 的 3:4 裁切）\n')
        f.write('## init offset 0 > images.rpy 的 -4，与 BG 声明同层\n')
        f.write('init offset = 0\n')
        f.write('\n')
        f.write('## ---- 雾中人影版 R01-R21（有影版空间，与无人版空间按 R 编号配对）----\n')
        f.write('## image 名统一 cg_ 前缀；无人版配对空间仍在 images_bg.rpy（bg_ 前缀）\n')
        for r in rows:
            name = to_cg_name(r[1])
            f.write('# %s %s（%s/%s）%s\n' % (r[0], r[2], r[3] or '-', r[4] or '-', r[6][:36]))
            f.write('image %s = "images/cg/%s.jpg"\n' % (name, name))
        f.write('\n')
    log(f'images_cg.rpy 已生成，{len(rows)} 条声明')
    return len(rows)


def to_cg_name(ascii_name):
    """bg_silhouette_xxx → cg_silhouette_xxx（非 silhouette 名原样返回）。"""
    return 'cg_' + ascii_name[len('bg_'):] if ascii_name.startswith('bg_') else ascii_name


# ── 阶段 6：重写映射表 ────────────────────────────────────
def rewrite_maps(header, bg_rows, cg_rows):
    with open(MAP_BG, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(bg_rows)
    log(f'bg_命名映射表_v4.csv → {len(bg_rows)} 行（删 {len(cg_rows)} 行 R 系列）')

    # CG 映射表：去掉「分组/状态」列（CG 无常态/特殊区分），保留空间/时段/天气便于写剧本
    cg_header = [header[0], header[1], header[2], header[3], header[4],
                 header[6], header[7], header[8]]
    with open(MAP_CG, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(cg_header)
        for r in cg_rows:
            r = list(r)
            r[1] = to_cg_name(r[1])                    # ASCII 文件名同步改 cg_ 前缀
            w.writerow([r[0], r[1], r[2], r[3], r[4], r[6], r[7], r[8]])
    log(f'cg_命名映射表.csv → {len(cg_rows)} 行（新建，ASCII 名已改 cg_ 前缀）')


# ── 主流程 ────────────────────────────────────────────────
def main():
    print('=== 阶段 1：备份 ===')
    backup()
    print('=== 阶段 2：移动改名 ===')
    move_files()
    print('=== 阶段 3：提取映射表元数据 ===')
    header, bg_rows, cg_rows = load_rows()
    log(f'bg 表 {len(bg_rows)} 行 / cg 表 {len(cg_rows)} 行')
    print('=== 阶段 4：剥离 images_bg.rpy ===')
    rewrite_rpy_bg(len(cg_rows))
    print('=== 阶段 5：生成 images_cg.rpy ===')
    n = write_rpy_cg(cg_rows)
    print('=== 阶段 6：重写映射表 ===')
    rewrite_maps(header, bg_rows, cg_rows)

    # 收尾核对
    bg_left = sum(1 for f in os.listdir(BG_DIR) if f.startswith('bg_silhouette_'))
    cg_cnt = sum(1 for f in os.listdir(CG_DIR) if f.startswith('cg_silhouette_'))
    print('=== 核对 ===')
    log(f'bg/ 残留 silhouette：{bg_left}（应为 0）')
    log(f'cg/ 新增 silhouette：{cg_cnt}（应为 21）')
    assert bg_left == 0, 'bg/ 仍有 silhouette 残留'
    assert cg_cnt == 21, f'cg/ 数量异常：{cg_cnt}'
    print('✅ 完成')


if __name__ == '__main__':
    main()
