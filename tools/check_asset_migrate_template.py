# -*- coding: utf-8 -*-
"""`tools/template_asset_migrate.py` 自检守夜器（screen 组 · 只读）

为什么要有它：模板脚本是「给下一次用的」，没人跑就会悄悄腐坏
（alpha 判据失效、mtime 比较方向反了、版式闸门被删）。
本器只做一件事：跑模板的 `--selftest`，把它自己的 4 条阴性/阳性对照结论转成 rc。

退出码：0 = 4/4 通过｜1 = 有用例失败（review，模板已不可信）｜2 = 找不到模板／环境不满足
"""
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

TEMPLATE = 'tools/template_asset_migrate.py'


# 辅助解释器（判据 35hx：主解释器缺库 ≠ 本机没装）；TTS env 实测带 PIL。
AUX_PY = r"C:\yyza_tts\.venv\Scripts\python.exe"


def _run(py):
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    return subprocess.run([py, TEMPLATE, '--selftest'],
                          capture_output=True, text=True, encoding='utf-8',
                          errors='replace', env=env)


def main():
    if not os.path.exists(TEMPLATE):
        print('[ENV] 找不到 %s' % TEMPLATE)
        return 2
    pys = [sys.executable]
    if (os.path.isfile(AUX_PY)
            and os.path.abspath(AUX_PY) != os.path.abspath(sys.executable)):
        pys.append(AUX_PY)
    missing = []
    for py in pys:
        r = _run(py)
        out = (r.stdout or '') + (r.stderr or '')
        for ln in out.splitlines():
            if re.search(r'PASS|FAIL|通过|失败|用例', ln):
                print(ln.strip()[:160])
        print('模板 rc=%d（%s）' % (r.returncode, os.path.basename(py)))
        if r.returncode == 0:
            print('✅ 模板自检通过（alpha 闸门 / 版式闸门 / mtime 两问 均有效）')
            return 0
        if 'No module named' in out or 'ModuleNotFoundError' in out:
            tail = out.strip().splitlines()[-1] if out.strip() else '缺依赖'
            missing.append((py, tail[:120]))
            continue
        print('❌ 模板自检失败 —— 别用它迁移素材，先修模板')
        return 1
    # 🔴 2026-12-10：缺 PIL 不是模板坏（实测主解释器 ModuleNotFoundError: PIL，
    #    TTS env 有 PIL 12.3.0）⇒ 必须归 ENV(rc=2)，⛔ 不许报「模板自检失败」。
    print('[ENV] 模板自检缺依赖（主/辅解释器都不满足）：')
    for py, msg in missing:
        print('   · %s：%s' % (py, msg))
    print('   ⇒ 换装了 requirements.txt 的解释器复跑（python tools/env_doctor.py【5】）')
    return 2


if __name__ == '__main__':
    sys.exit(main())
