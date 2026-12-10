# -*- coding: utf-8 -*-
"""扫描全部立绘场景名，标记剧透风险项，供人工改写。"""
import os, re, glob, json, io, sys

sys.stdout.reconfigure(encoding='utf-8')

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '17_立绘_去水印版')

# 剧透判据：命中任一即需改写
BAN = [
    # 身份 / 关系
    '真容', '安娜斯塔西亚', '公主', '皇族', '皇女', '绢代', '私生', '生母', '养女', '养父母',
    '孪生', '双胞胎婴儿', '姐姐', '妹妹', '姐妹', '母女', '父子', '母子', '亲子', '兄长',
    '曾孙', '乳母', '托付', '秘密', '真身', '另一面', '一人两',
    # 死亡 / 案件
    '死', '尸', '棺', '葬', '墓', '遗物', '绝笔', '遗书', '病榻', '病容', '凶手', '杀人',
    '谋杀', '遇害', '被害', '惨剧', '血', '断头', '斩', '解剖', '入殓', '置棺', '安眠',
    '崩溃', '绝望', '复仇', '憎', '恨', '疯',
    # 幽禁 / 束缚
    '地牢', '牢', '囚', '幽禁', '铁链', '束缚', '监禁',
    # 结局 / 真相
    '真相', '揭穿', '揭幕', '告白', '终', '最后', '尾声', '结局', '对峙', '认罪',
    # 诡计 / 物证
    '保险柜', '备用钥匙', '扶手', '栽赃', '伪装', '不在场', '伪造', '证据', '手印',
]

names = {}
for d in sorted(glob.glob(os.path.join(BASE, '*'))):
    role = os.path.basename(d)
    items = []
    for f in sorted(glob.glob(os.path.join(d, '*.jpg'))):
        stem = os.path.splitext(os.path.basename(f))[0]
        m = re.match(r'^(.*?)_(\d+)_(.*)$', stem)
        num = m.group(2) if m else '??'
        scene = m.group(3) if m else stem
        items.append((num, scene))
    names[role] = items

hits = {}
total = 0
for role, items in names.items():
    bad = []
    for num, scene in items:
        total += 1
        w = [k for k in BAN if k in scene]
        if w:
            bad.append((num, scene, w))
    if bad:
        hits[role] = bad

print(f'场景名总数: {total}')
print(f'命中角色数: {len(hits)}')
n = sum(len(v) for v in hits.values())
print(f'命中条目数: {n}\n')
for role, bad in hits.items():
    print(f'### {role}  ({len(bad)})')
    for num, scene, w in bad:
        print(f'  {num}  {scene}   <-- {"/".join(w)}')
    print()

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_scene_audit.json')
with io.open(out, 'w', encoding='utf-8') as f:
    json.dump(names, f, ensure_ascii=False, indent=1)
print('已导出全量场景名 ->', out)
