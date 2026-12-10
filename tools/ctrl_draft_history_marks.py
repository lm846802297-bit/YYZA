#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照 · tools/check_draft_history_marks.py（第 87 条门禁）

5 注入（每个都必须让门禁转红，且命中预期的那一条断言）：
  INJ1 删 `ch01_v2.md` 顶部「⚠️ **历史底稿」状态行      ⇒ ① 目标失效未标注
  INJ2 删 `ch01_v2.md` 的「⛔ 订正（m02541／m03979）」注 ⇒ ② :283 两颗头句无就近订正注
  INJ3 删 `ch01_v2.md` 的「⛔ 订正（m03196）本簇」注     ⇒ ② :389 add_clue("H04") 无就近订正注
  INJ4 删 `ch02_v2.md` 顶部状态行                        ⇒ ① 目标失效未标注
  INJ5 往 `ch02_v2.md` 正文注入已裁定撤下短语            ⇒ ② 无就近订正注
做法：改前快照 → 注入 → 跑 → try/finally 复原 → md5 复验 → 复原后必须 rc=0。
"""
import hashlib
import io
import os
import subprocess
import sys
# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'design', 'script', '重写草案')
GATE = os.path.join(ROOT, 'tools', 'check_draft_history_marks.py')
FILES = ['ch01_v2.md', 'ch02_v2.md', 'ch03_v2.md']
STALE = '    kisarazu "辻村警部，那间屋子，现在裝着两颗头，和一具没有头的身体。"'


def rd(p):
    return open(p, encoding='utf-8').read()


def wr(p, s):
    assert '\r' not in s
    with io.open(p, 'w', encoding='utf-8', newline='') as f:
        f.write(s)


def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest()[:12]


def run():
    r = subprocess.run([sys.executable, GATE], capture_output=True)
    out = r.stdout.decode('utf-8', 'replace')
    return r.returncode, out


def drop_line(path, prefix):
    """删除以 prefix 开头的首行，返回原文本。"""
    s = rd(path)
    lines = s.split('\n')
    idx = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    assert len(idx) >= 1, '锚点未找到：' + prefix
    del lines[idx[0]]
    wr(path, '\n'.join(lines))


def inject_line(path, text):
    s = rd(path)
    lines = s.split('\n')
    lines.insert(1, text)
    wr(path, '\n'.join(lines))


base = {f: rd(os.path.join(D, f)) for f in FILES}
base_md5 = {f: md5(os.path.join(D, f)) for f in FILES}
rc0, out0 = run()
print('基线：rc=%d ｜ PASS 行=%s' % (rc0, [l for l in out0.split('\n') if l.startswith('汇总')]))
assert rc0 == 0, '基线不是 rc=0，先修门禁'

INJ = [
    ('INJ1 删 ch01 状态行', lambda: drop_line(os.path.join(D, 'ch01_v2.md'), '> ⚠️ **历史底稿'),
     '❌ ① ch01_v2.md 目标失效'),
    ('INJ2 删 ch01 订正注 m02541／m03979', lambda: drop_line(os.path.join(D, 'ch01_v2.md'), '#   ⛔ 订正（2026-10-12 m02541／m03979）'),
     '已裁定撤下短语「现在裝着两颗头」'),
    ('INJ3 删 ch01 订正注 m03196 本簇', lambda: drop_line(os.path.join(D, 'ch01_v2.md'), '#   ⛔ 订正（2026-10-11 m03196）：本簇'),
     '已裁定撤下短语「add_clue("H04"」'),
    ('INJ4 删 ch02 状态行', lambda: drop_line(os.path.join(D, 'ch02_v2.md'), '> ⚠️ **历史底稿'),
     '❌ ① ch02_v2.md 目标失效'),
    ('INJ5 往 ch02 注入已裁定撤下短语', lambda: inject_line(os.path.join(D, 'ch02_v2.md'), STALE),
     '❌ ② ch02_v2.md:2'),
]

hit = 0
try:
    for name, fn, expect in INJ:
        try:
            fn()
            rc, out = run()
            got = expect in out
            red = rc == 1
            print('%s %s ⇒ rc=%d（期望 1）｜ 命中预期断言=%s' % ('✅' if (red and got) else '❌', name, rc, got))
            if red and got:
                hit += 1
            else:
                for l in out.split('\n'):
                    if l.startswith('❌'):
                        print('     未预期失败：' + l[:150])
        finally:
            for f in FILES:
                wr(os.path.join(D, f), base[f])
finally:
    for f in FILES:
        wr(os.path.join(D, f), base[f])

same = all(md5(os.path.join(D, f)) == base_md5[f] for f in FILES)
rc1, out1 = run()
print('复原：3 文件 md5 一致=%s ｜ 复原后 rc=%d（期望 0）' % (same, rc1))
print('注入命中 %d/%d' % (hit, len(INJ)))
ok = same and rc1 == 0 and hit == len(INJ)
print('结论：%s' % ('✅ 通过' if ok else '❌ 失败'))
sys.exit(0 if ok else 1)
