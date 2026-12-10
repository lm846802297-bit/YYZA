# -*- coding: utf-8 -*-
"""
《有翼之暗》伪立绘（JPEG，1057×1400）转正为 B 类人物特写 CG
=============================================================
来源：YYZA/game/images/spr/spr_{char}_{NN}.jpg（376 张，无 alpha 伪立绘）
去向：YYZA/game/images/cg/cg_{char}_{NN}.jpg（art-bible §4.3 既定命名）
规范：design/art-bible/资产规格与命名规范.md
  - §1.4：B 类人物特写 CG（1057×1400）→ 方案 B（关键）/ 方案 A（次级）
  - §4.3：B 类人物 CG 命名 `cg_{char}_{NN}.jpg`，映射只靠序号 1:1
  - §5.1：双胞胎 05/06/13/17 双人同框图只保留一份 → `cg_twins_{NN}.jpg`

接入声明：YYZA/game/images_cg_spr.rpy（生成，勿手改）
  裸图   : image cg_{char}_{NN}                    → scene cg_*（全屏竖幅，仍 1057×1400，不建议直放）
  方案 A : declare_cg_fit("cg_{char}_{NN}") → fit_cg_{char}_{NN}    （模糊放大填充，次级/对话态）
  方案 B : declare_cg_frame("cg_{char}_{NN}") → frame_cg_{char}_{NN}（侧边哥特边框，关键/对质/终局）
  剧本侧按场景气质选择：scene fit_cg_kisarazu_10 或 scene frame_cg_kisarazu_10

用法：<python> tools/spr_to_cg_import.py
（幂等：重跑覆盖已生成文件，不重复复制）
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

SRC = os.path.join(ROOT, 'YYZA', 'game', 'images', 'spr')
DST = os.path.join(ROOT, 'YYZA', 'game', 'images', 'cg')
RPY = os.path.join(ROOT, 'YYZA', 'game', 'images_cg_spr.rpy')
MAP = os.path.join(ROOT, 'design', 'art-bible', 'cg_伪立绘转正映射表.csv')

# ---------------------------------------------------------------- 角色码（§5）
CHAR_CODE = {
    '木更津悠也': 'kisarazu', '香月实朝': 'kozuki', '麦卡托鲇': 'makkato',
    '今镜伊都': 'ito', '今镜有马': 'arima', '今镜畝傍': 'unebi',
    '今镜菅彦': 'sugihiko', '今镜静马': 'shizuma', '今镜雾绘': 'mitsue',
    '今镜夕颜': 'yugao', '今镜椎月': 'shiizuki', '久保日纱': 'hiasa',
    '今镜多侍摩': 'tashima', '今镜万里绘': 'marie', '今镜加奈绘': 'kanae',
    '辻村警部': 'tsujimura', '堀井刑警': 'horii', '山部民生': 'yamabe',
    '河原町祗圆': 'kawaramachi',
}
# 生僻字（畝/椎/菅…）异体字码点差异，NFKC 规范后再比对
NORM_CODE = {unicodedata.normalize('NFKC', k): v for k, v in CHAR_CODE.items()}

# 双胞胎：spr_twins_{NN}.jpg（双人同框，只保留一份）
TWINS_RE = re.compile(r'^spr_twins_(\d{2})\.jpg$')
# 普通人物：spr_{char}_{NN}.jpg
SPR_RE = re.compile(r'^spr_([a-z]+)_(\d{2})\.jpg$')

# 已存在的角色码集合（校验用）
KNOWN_CODES = set(CHAR_CODE.values()) | {'twins'}


def main():
    if not os.path.isdir(SRC):
        raise SystemExit('缺少源目录: %s' % SRC)
    os.makedirs(DST, exist_ok=True)

    rows = []
    done = skip = 0
    seen_twins = set()

    for fn in sorted(os.listdir(SRC)):
        if not fn.lower().endswith('.jpg'):
            continue
        # ---- 双胞胎双人同框图：cg_twins_{NN}.jpg（只保留一份）----
        m = TWINS_RE.match(fn)
        if m:
            nn = m.group(1)
            if nn in seen_twins:
                skip += 1
                continue
            seen_twins.add(nn)
            dst_name = 'cg_twins_%s.jpg' % nn
            src = os.path.join(SRC, fn)
            dst = os.path.join(DST, dst_name)
            shutil.copy2(src, dst)
            done += 1
            rows.append(['双胞胎', 'twins', nn, dst_name, '双人同框（万里绘/加奈绘共用）'])
            print('  %-22s <- %s' % (dst_name, fn))
            continue
        # ---- 普通人物：cg_{char}_{NN}.jpg ----
        m = SPR_RE.match(fn)
        if not m:
            print('  [WARN] 无法识别文件名，跳过: %s' % fn)
            skip += 1
            continue
        code, nn = m.group(1), m.group(2)
        if code not in KNOWN_CODES:
            print('  [WARN] 未知角色码 %s，跳过: %s' % (code, fn))
            skip += 1
            continue
        dst_name = 'cg_%s_%s.jpg' % (code, nn)
        src = os.path.join(SRC, fn)
        dst = os.path.join(DST, dst_name)
        shutil.copy2(src, dst)
        done += 1
        rows.append(['人物 CG', code, nn, dst_name, 'B 类人物特写（原伪立绘转正）'])
        print('  %-22s <- %s' % (dst_name, fn))

    print('\n复制完成：%d 张（跳过 %d）' % (done, skip))

    # ---- 映射表 ----
    with open(MAP, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['类别', '角色码', '序号', '游戏内文件名', '备注'])
        w.writerows(sorted(rows, key=lambda r: r[3]))
    print('映射表:', MAP)

    # ---- images_cg_spr.rpy ----
    _rewrite_rpy(RPY, rows)

    print('Ren\'Py 声明:', RPY)
    print('  人物 CG %d + 双胞胎 %d' % (
        sum(1 for r in rows if r[0] == '人物 CG'),
        sum(1 for r in rows if r[0] == '双胞胎')))
    print('\n用法示例：')
    print('  scene fit_cg_kisarazu_10                    # 方案A 次级/对话态')
    print('  scene frame_cg_kisarazu_10                  # 方案B 关键/对质/终局（crimson）')
    print('  scene frame_cg_kisarazu_10_at_ash           # 方案B ash 变体（雪地/死亡现场）')


def _rewrite_rpy(RPY, rows):
    """生成 images_cg_spr.rpy：裸图 + 方案A/B 两套声明。"""
    with open(RPY, 'w', encoding='utf-8') as f:
        f.write('# -*- coding: utf-8 -*-\n')
        f.write('## B 类人物特写 CG（原伪立绘转正）声明 —— 由 tools/spr_to_cg_import.py 生成，勿手改\n')
        f.write('## 共 %d 张 1057×1400 JPEG（人物特写，art-bible §1.4）。init offset=0 晚于 stage.rpy(-1)。\n' % len(rows))
        f.write('## 裸图 cg_*（scene 直放仍竖幅，不建议）；fit_cg_* 方案A 模糊填充（次级）；\n')
        f.write('## frame_cg_* 方案B 侧边哥特边框（关键）；frame_cg_*_at_{variant} 为变体版。\n')
        f.write('init offset = 0\n\n')
        f.write('## ---- 裸图声明（供 cg_fit/cg_frame 引用 + 兜底直放）----\n')
        for cat, code, nn, dst_name, note in sorted(rows, key=lambda r: r[3]):
            base = dst_name[:-4]
            f.write('# [%s] %s  %s\n' % (cat, dst_name, note))
            f.write('image %s = "images/cg/%s"\n' % (base, dst_name))
        f.write('\n')
        f.write('## ---- 方案 A（模糊放大填充，次级）＋ 方案 B（侧边哥特边框，关键）----\n')
        f.write('init python:\n')
        f.write('    for _base, _code in [\n')
        for cat, code, nn, dst_name, note in sorted(rows, key=lambda r: r[3]):
            base = dst_name[:-4]
            f.write('        ("%s", "%s"),\n' % (base, code))
        f.write('    ]:\n')
        f.write('        declare_cg_fit(_base, "fit_" + _base)\n')
        f.write('        declare_cg_frame(_base, "frame_" + _base, variant="crimson")\n')
        f.write('        declare_cg_frame(_base, "frame_" + _base + "_at_ash", variant="ash")\n')
        f.write('        declare_cg_frame(_base, "frame_" + _base + "_at_gold", variant="gold")\n')


if __name__ == '__main__':
    main()