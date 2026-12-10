# -*- coding: utf-8 -*-
"""tools/check_vfx_wiring.py ｜ vfx 粒子挂载顺序门禁（2026-10-15 升格自 _check_vfx_order.py）

判定三类（判定面与 tools/_clean_dead_vfx_wrap_20261015.py 一致）：
  🔴 REAL      —— vfx_*_on 之后首个可执行语句是 `scene`（清 main layer），粒子零渲染帧＝死挂载。
  🔴 DEAD-WRAP —— vfx_*_on 之后首个可执行语句是 movie_cutscene，且 movie 之后、同 tag off 之前
                  没有任何交互窗（say 台词 / menu / pause / call screen）⇒ 视频包裹死对：
                  movie 全屏独立渲染、视频期间粒子不存在、off 又立即关闭 ⇒ 从未显示。
  🟢 续氛围     —— on 之后遇 movie，但 movie 段后有交互窗才 off（或 off 远在段末）＝设计内
                  「视频前开、视频后 AVG 继续渲染」的合法续段（如 d4 开棺雪，off 在段末 1011）。
退出码：REAL>0 或 DEAD-WRAP>0 ⇒ rc=1（门禁红）；否则 rc=0。
用法：python tools/check_vfx_wiring.py [script_dir]
"""
import os, re, sys, glob

DEFAULT = r'C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game\script'
MOVIE_RE = re.compile(r'^\$ renpy\.movie_cutscene')
ON_RE = re.compile(r'^\$ vfx_(snow|rain|fog|spark|noise)_on\(')
OFF_RE = re.compile(r'^\$ vfx_(snow|rain|fog|spark|noise)_off\(')
TAG = re.compile(r'vfx_(snow|rain|fog|spark|noise)')
INTERACTION_RE = re.compile(r'^("|“|menu:|pause |call )')


def _tag(line):
    m = TAG.search(line)
    return m.group(1) if m else None


def _is_interaction(s):
    return bool(INTERACTION_RE.match(s))


def scan(lines):
    """返回 (real, deadwrap, ok_cont) 三个列表，每项 (file_line_idx, 说明)。"""
    n = len(lines)
    real, deadwrap, okcont = [], [], []
    for i in range(n):
        s = lines[i].strip()
        if not ON_RE.match(s):
            continue
        tag = _tag(s)
        # 向后找首个可执行语句
        j = i + 1
        while j < n and (not lines[j].strip() or lines[j].strip().startswith('#')):
            j += 1
        if j >= n:
            continue
        first = lines[j].strip()
        if first.startswith('scene '):
            real.append((i, 'on→scene'))
            continue
        if MOVIE_RE.match(first):
            # 视频包裹：movie 之后找同 tag off 与交互窗的先后
            k = j + 1
            off_line = None
            hit_interaction = False
            while k < n:
                t = lines[k].strip()
                if not t or t.startswith('#'):
                    k += 1
                    continue
                if t.startswith('scene '):
                    break
                if OFF_RE.match(t) and _tag(t) == tag:
                    off_line = k
                    break
                if MOVIE_RE.match(t):
                    k += 1
                    continue
                if _is_interaction(t):
                    hit_interaction = True
                    break
                if t.startswith('$') or t.startswith('play ') or t.startswith('stop '):
                    k += 1
                    continue
                # 未知语句：保守视为交互窗
                hit_interaction = True
                break
            if off_line is not None and not hit_interaction:
                deadwrap.append((i, 'on→movie→off(无交互窗)'))
            else:
                okcont.append((i, 'on→movie→续氛围(有交互窗后收束)'))
            continue
        # 其他情况（on 后是对话/menu/pause/call 等交互）→ 正常挂载，忽略
    return real, deadwrap, okcont


def main(argv):
    script_dir = argv[1] if len(argv) > 1 else DEFAULT
    real, deadwrap, okcont = [], [], []
    for fpath in sorted(glob.glob(os.path.join(script_dir, '*.rpy'))):
        with open(fpath, encoding='utf-8') as f:
            lines = f.readlines()
        r, d, o = scan(lines)
        real += [(os.path.basename(fpath), x) for x in r]
        deadwrap += [(os.path.basename(fpath), x) for x in d]
        okcont += [(os.path.basename(fpath), x) for x in o]
    for fname, (ln, desc) in real:
        print('REAL      %s: on@%d  %s' % (fname, ln + 1, desc))
    for fname, (ln, desc) in deadwrap:
        print('DEAD-WRAP %s: on@%d  %s' % (fname, ln + 1, desc))
    for fname, (ln, desc) in okcont:
        print('OK-CONT   %s: on@%d  %s' % (fname, ln + 1, desc))
    print('SUMMARY: REAL=%d DEAD-WRAP=%d OK-CONT=%d' % (len(real), len(deadwrap), len(okcont)))
    return 1 if (real or deadwrap) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))