# -*- coding: utf-8 -*-
"""美术源目录「备份／旧批」体检（只读 · screen 组）

为什么要有它：`tools/spr_png_import.py` 会把扫描到的 `NN_…_去背.png` / `NN_主图…`
按版式**覆盖**到游戏目录同名图。2026-10-25 实证：一张放在「重出」目录里的
整幅白底 PNG 就是这样被当成立绘换版源件（判据 35ta 的事故源头）。
⇒ 本器只回答一个问题：**美术/ 下哪些目录看起来是「备份／旧批／重出」，它们里
面有多少图，以及最危险的那种——落在导入器扫描面内、却**没被**任何 SKIP 规则
排除的目录——有哪些。**

用法：`python tools/check_art_backup_dirs.py`（默认扫 `美术/`）
      `--art <目录>` / `--src <扫描面根>` 可覆盖（自测与排障用）
      `--selftest` 造临时目录自证「红→绿」（判据 35km「恒绿不可信」）

退出码：0 = 无高危目录（其余仅作清单展示）｜1 = 存在高危目录（review，需人工裁定）
      2 = 找不到 `美术/`（环境不满足，非违规）
⛔ 纯只读：不删、不移、不改。
"""
import importlib.util
import os
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ART = '美术'
IMPORTER = 'tools/spr_png_import.py'

# ① 明确的备份类（措辞里就写了「备份／旧版／修复前」）
KNOWN = ('备份', '_bak', 'bk_', '修复前', '旧版')
# ② 疑似「新一批覆盖旧批」的批次目录（本轮事故就藏在这里）
SUSPECT = ('重出', '再出', '重制', '换版', '新版', '批')

IMG_EXT = ('.png', '.jpg', '.jpeg', '.webp')


def load_skip_logic():
    """复用导入器自己的 SKIP 判据——⛔ 不在这里复制一份（双事实源必漂）。"""
    if not os.path.exists(IMPORTER):
        return None
    spec = importlib.util.spec_from_file_location('spi', IMPORTER)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except ImportError as e:
        # 依赖缺失 ⇒ **环境不满足**（rc=2，checkers.json 已登记 env_rc=[2]），⛔ 不是违规。
        # 2026-11-06 实证：托管 python 缺 Pillow，spr_png_import 第 32 行 `from PIL import Image`
        # 抛出后没人接，traceback 让整个器以 rc=1 退出 ⇒ 被算成「存在高危目录」。
        # 只捕 ImportError：exec_module 撞上语法错等真问题仍应崩（⛔ 别把真错静音）。
        print('[ENV] 复用导入器 SKIP 判据失败：%s' % e)
        print('      ⇒ 环境不满足（缺依赖），非布局违规；换带该库的解释器复跑即可')
        sys.exit(2)
    return mod


def classify(name):
    if any(k in name for k in KNOWN):
        return 'K'
    if any(k in name for k in SUSPECT):
        return 'S'
    return None


def scan(mod, art, src=None):
    src_abs = os.path.abspath(src or mod.SRC).replace('\\', '/')
    rows = []
    for dirpath, dirnames, filenames in os.walk(art):
        dirnames.sort()
        kind = classify(os.path.basename(dirpath))
        if not kind:
            continue
        imgs = [f for f in filenames if f.lower().endswith(IMG_EXT)]
        if not imgs:
            continue
        size = 0
        for f in imgs:
            try:
                size += os.path.getsize(os.path.join(dirpath, f))
            except OSError:
                pass
        d_abs = os.path.abspath(dirpath).replace('\\', '/')
        # ⚠️ 必须用**绝对路径**比对：os.walk(art) 给的是相对路径，而 mod.SRC 是
        #   绝对路径 —— 直接 startswith 会全判「扫描面外」（本轮自测踩到）。
        in_scan = d_abs == src_abs or d_abs.startswith(src_abs + '/')
        skipped = any(mod._is_skipped_dir(seg)
                      for seg in d_abs.split('/')) if in_scan else None
        rows.append({'path': dirpath, 'kind': kind, 'n': len(imgs),
                     'mb': size / 1048576.0, 'in_scan': in_scan,
                     'skipped': skipped})
    return rows


def report(mod, art, src=None, quiet=False):
    rows = scan(mod, art, src)
    known = [r for r in rows if r['kind'] == 'K']
    suspect = [r for r in rows if r['kind'] == 'S']
    hot = [r for r in rows if r['in_scan'] and r['skipped'] is False]
    if not quiet:
        print('扫描面 = %s' % (src or mod.SRC))
        print('SKIP_SUB = %s' % sorted(mod.SKIP_SUB))
        print('SKIP_SEG = %s\n' % list(mod.SKIP_SEG))
        for title, group in (('① 备份／旧版类', known), ('② 疑似批次类', suspect)):
            print('%s：%d 个目录，共 %d 张图（%.1f MB）'
                  % (title, len(group), sum(r['n'] for r in group),
                     sum(r['mb'] for r in group)))
            for r in sorted(group, key=lambda x: -x['mb'])[:12]:
                flag = ('高危·扫描面内未排除' if r['in_scan'] and not r['skipped']
                        else ('扫描面内·已排除' if r['in_scan'] else '扫描面外'))
                print('   %-40s %3d 张 %7.1f MB  %s'
                      % (r['path'][-40:], r['n'], r['mb'], flag))
            print()
        print('=' * 72)
    if hot:
        if not quiet:
            print('❌ 高危 %d 个：落在导入器扫描面内、却没有任何 SKIP 规则排除'
                  % len(hot))
            for r in sorted(hot, key=lambda x: -x['mb']):
                print('   ⛔ %s  （%d 张 / %.1f MB）' % (r['path'], r['n'], r['mb']))
            print('   ⇒ 处置：① 目录名加「备份」等词（进 SKIP_SEG）② 或移出 美术/')
            print('   ⛔ 别直接删——先按判据 35ta／35ti 验 alpha 与 mtime。')
        return 1, hot
    if not quiet:
        print('✅ 无高危：所有备份／批次目录要么在扫描面外，要么已被 SKIP 规则排除')
    return 0, hot


def selftest():
    """自证一波：造 3 个目录，断言「没备份词的批次目录被判红、加了词的判绿」。"""
    mod = load_skip_logic()
    if mod is None:
        print('[ENV] 找不到导入器，无法自测')
        return 2
    base = tempfile.mkdtemp(prefix='cabd_')
    src = os.path.join(base, 'src')
    ok = True

    def mk(sub, names):
        d = os.path.join(src, sub)
        os.makedirs(d)
        for nm in names:
            with open(os.path.join(d, nm), 'wb') as fh:
                fh.write(b'\x89PNG\r\n\x1a\n' + b'0' * 64)

    mk('角色A/_重出_20261023', ['01_a_去背.png', '02_b_去背.png'])
    mk('角色A/_旧版备份_20261023', ['01_a_去背.png'])
    rc, hot = report(mod, base, src, quiet=True)
    case1 = rc == 1 and len(hot) == 1 and '_重出_' in hot[0]['path']
    print('① 造「_重出_」目录（无 SKIP 词）⇒ rc=%d 高危=%d  %s'
          % (rc, len(hot), 'PASS' if case1 else 'FAIL'))
    ok = ok and case1

    rc2, hot2 = report(mod, base, src, quiet=True)
    case2 = rc2 == 1
    print('② 复跑同树 ⇒ 仍 rc=1（不因跑两次变绿）  %s' % ('PASS' if case2 else 'FAIL'))
    ok = ok and case2

    mk('角色B/_新版全身_20261023', ['01_a_去背.png'])
    rc3, hot3 = report(mod, base, src, quiet=True)
    case3 = rc3 == 1 and all('_新版全身_' not in h['path'] for h in hot3)
    print('③ 加「_新版全身_」（SKIP_SEG 内）⇒ 它不算高危  %s'
          % ('PASS' if case3 else 'FAIL'))
    ok = ok and case3

    rc4, hot4 = report(mod, base, os.path.join(base, 'nowhere'), quiet=True)
    case4 = rc4 == 0 and hot4 == []
    print('④ 扫描面指到空目录 ⇒ 全部「扫描面外」rc=0（不误报）  %s'
          % ('PASS' if case4 else 'FAIL'))
    ok = ok and case4

    print('自测：%d/4 通过' % (4 if ok else 0))
    return 0 if ok else 1


def main(argv):
    art, src, want_self = ART, None, False
    for i, a in enumerate(argv):
        if a == '--selftest':
            want_self = True
        elif a == '--art' and i + 1 < len(argv):
            art = argv[i + 1]
        elif a == '--src' and i + 1 < len(argv):
            src = argv[i + 1]
    if want_self:
        return selftest()
    if not os.path.isdir(art):
        print('[ENV] 找不到 %s/ —— 跳过' % art)
        return 2
    mod = load_skip_logic()
    if mod is None:
        print('[ENV] 找不到 %s —— 无法判定扫描面' % IMPORTER)
        return 2
    rc, _ = report(mod, art, src)
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
