# -*- coding: utf-8 -*-
"""
《有翼之暗》立绘（既有 380 张人物美术）导入引擎
==============================================
来源：立绘/有翼之暗_立绘项目/17_立绘_去水印版/（按角色分箱，已去水印）
规格：design/art-bible/资产规格与命名规范.md §1 / §5
  - 既有图 1057×1400（3:4）JPEG，**无 alpha**
  - 主理人裁定：按「立绘」导入（而非 CG）
  - ⚠ 硬约束：无 alpha → 不能做真正叠加式立绘层。采用 §1.4「伪立绘」路线：
    缩放后贴角色位 + 边框遮矩形边，在透明底真立绘(PNG-24) 产出前先跑通对话闭环。
  - 游戏内命名 spr_{char}_{NN}.jpg，{char} 取 §5 角色码（全小写 ASCII）
  - 源命名 {中文角色}_{两位序号}_{中文场景}.jpg
  - ⚠ 双胞胎特例：万里绘/加奈绘 目录内 05/06/13/17 为双人同框图，
    两目录各存一份 → 只保留一份，命名 spr_twins_{NN}.jpg（双人共用）
  - ⚠ 日纱/绢代：同一目录（hiasa），立绘沿用 spr_hiasa_*；绢代真容是独立真立绘态
    （spr_kinuyo_*，待新增 PNG-24），不在此脚本范围
输出：YYZA/game/images/spr/*.jpg + images_spr.rpy 声明 + spr_命名映射表.csv

用法：
  <python> tools/spr_import.py
（幂等：重跑会覆盖已生成文件，不重复复制）
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import re
import csv
import shutil
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

SRC = os.path.join(ROOT, '立绘', '有翼之暗_立绘项目', '17_立绘_去水印版')
DST = os.path.join(ROOT, 'YYZA', 'game', 'images', 'spr')
RPY = os.path.join(ROOT, 'YYZA', 'game', 'images_spr.rpy')
MAP = os.path.join(ROOT, 'design', 'art-bible', 'spr_命名映射表.csv')

# ---------------------------------------------------------------- §5 角色码
# (中文文件夹名) -> (游戏内角色码)；与 assets 规格 §5 完全一致
CHAR_CODE = {
    '木更津悠也': 'kisarazu',
    '香月实朝':   'kozuki',
    '麦卡托鲇':   'makkato',
    '今镜伊都':   'ito',
    '今镜有马':   'arima',
    '今镜畝傍':   'unebi',
    '今镜菅彦':   'sugihiko',
    '今镜静马':   'shizuma',
    '今镜雾绘':   'mitsue',
    '今镜夕颜':   'yugao',
    '今镜椎月':   'shiizuki',
    '久保日纱':   'hiasa',
    '今镜多侍摩': 'tashima',
    '今镜万里绘': 'marie',
    '今镜加奈绘': 'kanae',
    '辻村警部':   'tsujimura',
    '堀井刑警':   'horii',
    '山部民生':   'yamabe',
    '河原町祗圆': 'kawaramachi',
}
# 生僻字（畝/椎/菅…）存在 Unicode 异体字码点差异，统一 NFKC 规范化后再比对
NORM_CODE = {unicodedata.normalize('NFKC', k): v for k, v in CHAR_CODE.items()}
# 双胞胎角色码（目录内 05/06/13/17 为双人同框，需去重为 spr_twins_*）
TWINS = {'marie', 'kanae'}
TWIN_NNS = {'05', '06', '13', '17'}

# 源文件名：{中文角色}_{NN}_{中文场景}.jpg（以角色名开头，序号在中间）
NN_RE = re.compile(r'^\d{2}$')


def main():
    if not os.path.isdir(SRC):
        raise SystemExit('缺少源目录: %s' % SRC)
    os.makedirs(DST, exist_ok=True)
    os.makedirs(os.path.dirname(MAP), exist_ok=True)

    rows = []
    done = 0
    skip = 0
    emitted_twins = set()
    # 按角色码稳定排序，保证 marie/kanae 之间 twins 只落一份
    for folder in sorted(os.listdir(SRC)):
        nk = unicodedata.normalize('NFKC', folder)
        if nk not in NORM_CODE:
            continue
        code = NORM_CODE[nk]
        fdir = os.path.join(SRC, folder)
        if not os.path.isdir(fdir):
            continue
        for fn in sorted(os.listdir(fdir)):
            if not re.search(r'\.jpe?g$', fn, re.IGNORECASE):
                continue
            base = re.sub(r'\.jpe?g$', '', fn, flags=re.IGNORECASE)
            parts = base.split('_')
            # parts = [中文角色, NN, 场景...]
            if len(parts) < 3 or not NN_RE.match(parts[1]):
                continue
            nn = parts[1]
            scene = '_'.join(parts[2:])  # 中文场景描述
            src = os.path.join(fdir, fn)

            # 双胞胎去重
            if code in TWINS and nn in TWIN_NNS:
                if nn in emitted_twins:
                    skip += 1
                    print('  跳过重复双人图: %s/%s（已作 spr_twins_%s）' % (folder, fn, nn))
                    continue
                emitted_twins.add(nn)
                dst_name = 'spr_twins_%s.jpg' % nn
                note = '双人同框（万里绘/加奈绘共用）'
            else:
                dst_name = 'spr_%s_%s.jpg' % (code, nn)
                note = ''

            dst = os.path.join(DST, dst_name)
            shutil.copy2(src, dst)
            done += 1
            rows.append([folder, nn, dst_name, scene, note])
            print('  %-22s <- %s/%s' % (dst_name, folder, fn))

    print('\n复制完成：%d 张（跳过重复双人图 %d 张）' % (done, skip))

    # ---- 写映射表 ----
    with open(MAP, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['源角色', '序号', '游戏内文件名', '中文场景', '备注'])
        w.writerows(rows)
    print('映射表:', MAP)

    # ---- 写 images_spr.rpy ----
    # init offset 0：晚于 images.rpy(-4)，同名 image 后声明覆盖其 Solid 占位
    with open(RPY, 'w', encoding='utf-8') as f:
        f.write('# -*- coding: utf-8 -*-\n')
        f.write('## 立绘（既有 380 张人物美术）声明 —— 由 tools/spr_import.py 生成，勿手改\n')
        f.write('## 共 %d 张，1057x1400 JPEG（无 alpha，伪立绘，见 art-bible §1.4）\n' % len(rows))
        f.write('## 命名 spr_{char}_{NN}.jpg，{char} 取 §5 角色码。\n')
        f.write('## init offset 0 > images.rpy 的 -4，故同名 image 会覆盖其 Solid 占位\n')
        f.write('init offset = 0\n\n')

        f.write('## ---- spr_fit：竖幅人物图适配立绘位（§1.4 伪立绘）----\n')
        f.write('## 1057x1400(3:4) → 缩放到高 1040、宽约 785，贴角色位下对齐；\n')
        f.write('## 无 alpha 故为矩形卡片，建议剧本里再镶边框遮边（见 §1.4 镶框示例）。\n')
        f.write('init python:\n')
        f.write('    def spr_fit(img, h=1040):\n')
        f.write('        from renpy.display.transform import Transform\n')
        f.write('        return Transform(img, size=(int(round(h * 1057.0 / 1400.0)), h))\n\n')

        f.write('## ---- 立绘图像声明 ----\n')
        for _, nn, dst_name, scene, note in rows:
            if note:
                f.write('# %s　%s\n' % (dst_name, note))
            else:
                f.write('# %s  %s\n' % (dst_name, scene))
            f.write('image %s = "images/spr/%s"\n' % (dst_name[:-4], dst_name))

    print('Ren\'Py 声明:', RPY)
    print('  立绘总数: %d（含 spr_twins 4 张双人共用图）' % len(rows))
    print('\n用法示例：show spr_kozuki_01   /  show spr_fit("spr_kozuki_01")')


if __name__ == '__main__':
    main()
