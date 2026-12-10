# -*- coding: utf-8 -*-
import sys
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# tools/gen_u_index_table.py
# 从 clues.rpy CLUES_U ＋ 剧本文件 add_clue 调用 自动生成解答总索引 §五 速查投影表。
# 用法：python tools/gen_u_index_table.py
#   → stdout 输出 markdown 表格片段
#   → --write 模式：直接替换 解答总索引_20260929.md 中的速查投影表
import re, os, sys, glob

if sys.path and os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wb_io  # 行尾自适应的安全写盘（判据 35we）

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, 'docs', '00_看板与总览', '解答总索引_20260929.md')

def extract_clues_u():
    """从 clues.rpy 提取 CLUES_U 全部条目。"""
    path = os.path.join(ROOT, 'YYZA', 'game', 'data', 'clues.rpy')
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    start = content.find('define CLUES_U = {')
    if start == -1:
        return {}
    depth, end = 0, start
    for i, ch in enumerate(content[start:]):
        if ch == '{': depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                end = start + i + 1
                break
    block = content[start:end]
    result = {}
    for m in re.finditer(r'"(U\d+)":\s*dict\(([^)]+)\)', block):
        uid, params = m.group(1), m.group(2)
        result[uid] = {
            'title': (re.search(r'title="([^"]+)"', params) or [None,''])[1],
            'text':  (re.search(r'text="([^"]+)"',  params) or [None,''])[1],
            'src':   (re.search(r'src="([^"]+)"',   params) or [None,''])[1],
        }
    return result

def extract_days():
    """从剧本文件提取 U 线索的 add_clue 调用及所在日。"""
    script_dir = os.path.join(ROOT, 'YYZA', 'game', 'script')
    day_map = {}
    for fpath in sorted(glob.glob(os.path.join(script_dir, 'd*.rpy'))):
        if '.bak' in fpath:
            continue
        fname = os.path.basename(fpath)
        m = re.match(r'd(\d+)([a-z]?)_', fname)
        day_label = f'd{m.group(1)}{m.group(2)}' if m else fname.replace('.rpy', '')
        with open(fpath, 'r', encoding='utf-8') as f:
            content = f.read()
        for m2 in re.finditer(r'add_clue\("(U\d+)"', content):
            uid = m2.group(1)
            day_map.setdefault(uid, [])
            if day_label not in day_map[uid]:
                day_map[uid].append(day_label)
    return day_map

def sort_key(uid):
    m = re.search(r'\d+', uid)
    return int(m.group()) if m else 0

def gen_table():
    """生成 48 条 U 速查投影 markdown 表格。"""
    clues_u = extract_clues_u()
    day_map = extract_days()
    target_ids = [f'U{i:02d}' for i in range(1, 20)] + \
                 [f'U{i}' for i in range(53, 67)] + ['U72'] + \
                 [f'U{i}' for i in range(78, 80)] + ['U90'] + \
                 [f'U{i}' for i in range(92, 103)]
    lines = ['| ID | 标题 | 线索文本 | src 章 | 挂载日 |',
             '|---|---|---|:--:|:--:|']
    for uid in target_ids:
        c = clues_u.get(uid, {})
        title = c.get('title', '—')
        text = c.get('text', '—')
        src = c.get('src', '—')
        days = ', '.join(day_map.get(uid, [])) if uid in day_map else '—'
        lines.append(f'| {uid} | {title} | {text} | {src} | {days} |')
    return '\n'.join(lines)

def write_to_index():
    """把生成的表格写回解答总索引。"""
    table = gen_table()
    header = table.split('\n')[0]
    sep = table.split('\n')[1]
    data_rows = '\n'.join(table.split('\n')[2:])
    n = len(data_rows.split('\n'))
    with open(INDEX, 'r', encoding='utf-8') as f:
        content = f.read()
    pattern = r'(\| ID \| 标题 \| 线索文本 \| src 章 \| 挂载日 \|\n\|---\|---\|---\|:--:\|:--:\|\n)(.*?)(?=\n> 第三种状态)'
    new_content = re.sub(pattern, lambda m: header + '\n' + sep + '\n' + data_rows, content, flags=re.DOTALL)
    # 🔴 判据 35we：⛔ 用 open(...,'w') 的平台默认行尾（Windows ⇒ CRLF）；
    #    行尾自适应写盘（本文件当前是「CRLF 为主 + 1 个裸 LF」的混合态，
    #    真跑 --write 会把它归一为纯 CRLF ⇒ 属另一件事，见看板清单）。
    wb_io.write_auto(INDEX, new_content, backup_tag="genuidx")
    print(f'✅ 已写入 {INDEX}（{n} 条 U 条目）')

if __name__ == '__main__':
    guard(("--write",))   # 🔴 判据 36as
    if '--write' in sys.argv:
        write_to_index()
    else:
        print(gen_table())
