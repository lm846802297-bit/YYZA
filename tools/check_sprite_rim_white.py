#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_sprite_rim_white.py —— 立绘「纯中性白残留」门禁（判据 35rb）

🔴 为什么需要它（2026-10-24 香月实朝事故）：
  六个官方白边判据（semi_white / outer_white / hard_white / luma_edge ...）**全部判绿**
  （hard_white 仅 55、outer_white 0.007），但主人在深底 1:1 上仍能一眼看到沿轮廓的
  灰白亮线 ⇒ **指标全绿 ≠ 干净**。这个盲区必须由专门判据兜住。

判据（香月实朝 8 张实测定型；对浅色暖发区同样成立，因为不依赖参照色）：
  纯中性白 = alpha>=1 且 RGBmin>=200 且 chroma<=55 且 |R−B|<=15
      ⭐ 暖度 R−B 是唯一可靠分离量：皮肤高光 +51 ／ 粉白烟 +25 ／ 中性白残留 +1~2
  残留块   = 纯中性白连通块，同时满足
      · 面积 <= MAX_AREA       —— 排除白烟最白高光(296px)、皮肤高光(318px)
      · 贴透明比例 contact >= MIN_CONTACT —— 内容白 p50=0.00 vs 轮廓白线 p50=1.00
      · **内侧邻色 luma <= MAX_INNER_LUMA** —— 最终判别量（2026-10-24 实测，暗芯同源）
           只在「不贴透明的内侧」取邻色（⛔ 不能把透明侧算进来，否则参照被拉成 0）
           烟身内缘的合法白：中位 **214**，<=140 占 **0%**
           深色大衣白边：**61**（92%<=140）／ 鱼尾裙白边 **136**（56%<=140）
         ⛔ 少这条会把烟雾内缘整片误判（实测 06 图 76px、加奈绘 131px 误报）

退出码：0 = 无残留 ｜ 1 = 有残留（有候选） ｜ 2 = 目录/射程为空 ｜ 3 = 环境缺失（缺 numpy/cv2）
  ⚠️ 2026-10-25（判据 35st）：「环境缺失」从 2 改为 **3**，与「射程为空(2)」区分；
     runner 见 `env_rc: [3]` ⇒ 判 ENV（⛔ 不计 FAIL），不再每次回归都多一个假红灯。
用法：
  python tools/check_sprite_rim_white.py                    # 全库
  python tools/check_sprite_rim_white.py --dir 美术/透明底人物立绘/本轮成果-麦卡托-香月
  python tools/check_sprite_rim_white.py --bare             # 只打总数，不逐张列
"""
import argparse
import os
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)
ROOT = os.path.join(WS, '美术', '透明底人物立绘')

sys.path.insert(0, HERE)
import wb_io          # 缓存写盘也走安全写盘（check_write_guard 的全仓判据）

# 目录/文件名黑名单（备份、预览、分析报告、总览拼图 —— 都不是成品）
# ⛔ 必须含「备份」子串（不能只写 `_备份`）：真实目录名是
#    `表情差分_毛领大衣版备份_20260915`（备份在中间）⇒ 旧备份版 5284~6497px/张，
#    正式版仅 113~158px ⇒ 混进来会让报告严重失真（2026-10-24 实测）
SKIP_DIR = ('_checks', '_preview', '_预览', '_旧版', '_发色分析', '★', '_archive',
            '_bak', '_修复前', '备份', '_出图原件', '_重出', '表情差分_20261023重出', '定稿成品')
SKIP_NAME = ('.bak', '_bak', '总览', '_sheet', '_预览')

ALPHA_MIN = 128     # alpha 门槛（🔴 2026-10-24 新增：alpha=1~7 的幽灵点视觉权重 <3%，不算白边）
MN_MIN = 200.0      # RGBmin 门槛（270 度中性白的下限；白烟 p90=158 在此之下）
CH_MAX = 55.0       # chroma 上限
WARMTH_MAX = 15.0   # |R-B| 上限（皮肤高光 +51 / 白烟 +25 / 残留 +1~2）
MAX_AREA = 200      # 单块面积上限（白烟高光 296、皮肤高光 318 都被排除）
MIN_CONTACT = 0.7   # 贴透明比例下限（内容白 p50=0.00 vs 轮廓白线 p50=1.00）
MAX_NB_CHROMA = 60  # (保留常量，仅供调试；门禁主判据已改用 MAX_INNER_LUMA)
MAX_INNER_LUMA = 80   # 内侧邻色 luma 上限（🔴 2026-10-24 二次校准：140 太松，把皮肤/衬衫浅色也算进去
                     #   实测 th=140: 有马04(目视干净)407px · 堀井01 273px；th=80 降到 37px / 4px
                     #   真白边（麦卡托鲇）inner=11~18，th 从140降到80 仅 1959→1737，不受影响）

# ── 修A（2026-11-13 · 主人 m0closeout「以后也这么长时间怎么办」）──────────────
# 病症：每次 os.walk 全量重扫 293 张 RGBA + 逐张 numpy 连通域分析，零缓存
#   ⇒ 单器 72.6s（16 并发下被 CPU 争抢放大到 110.9s），是 closeout 关键路径。
#   实测：本轮仅 8/293 张改过 ⇒ 98% 算力浪费在重扫没变过的图。
# 修法：mtime_ns + size 缓存；阈值/黑名单变化 ⇒ 全量缓存失效（fingerprint 校验）。
# ⛔ 正确性安全：只跳过 mtime+size 未变的文件，改过的照扫；--since/--until 是
#   展示过滤、不影响 scan() 结论 ⇒ 缓存键不含它们。
CACHE_FILE = os.path.join(HERE, '_rim_white_cache.json')

def _thresholds_fingerprint():
    """阈值/黑名单任一变化 ⇒ 返回值变 ⇒ 旧缓存全量失效。"""
    import hashlib
    blob = repr((SKIP_DIR, SKIP_NAME, ALPHA_MIN, MN_MIN, CH_MAX,
                 WARMTH_MAX, MAX_AREA, MIN_CONTACT, MAX_INNER_LUMA))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]

def _load_cache():
    """返回 (fingerprint, entries_dict)。fingerprint 不匹配 ⇒ 视为空（全量重扫）。"""
    fp = _thresholds_fingerprint()
    try:
        import json
        with open(CACHE_FILE, encoding='utf-8') as f:
            data = json.load(f)
        if data.get('fp') != fp:
            return fp, {}
        return fp, data.get('entries', {})
    except Exception:
        return fp, {}

def _save_cache(fp, entries):
    """写缓存（gitignored；写失败静默跳过——缓存缺失只影响速度、不影响正确性）。"""
    try:
        import json
        text = json.dumps({'fp': fp, 'entries': entries}, ensure_ascii=False)
        wb_io.write_checked(CACHE_FILE, text, '\n', backup_tag='rimcache')
    except Exception:
        pass


def iter_png(root):
    for dp, dns, fns in os.walk(root):
        low = dp.replace('\\', '/').lower()
        if any(s.lower() in low for s in SKIP_DIR):
            continue
        for fn in sorted(fns):
            if not fn.lower().endswith('.png'):
                continue
            if any(s in fn for s in SKIP_NAME):
                continue
            yield os.path.join(dp, fn)


def scan(path):
    """返回 (残留px, 命中块数, 最大可疑块面积)；读取失败返回 (-1,0,0)。"""
    try:
        import numpy as np
        import cv2
    except ImportError:
        return -2, 0, 0
    try:
        arr = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    except Exception:
        return -1, 0, 0
    if arr is None or arr.ndim != 3 or arr.shape[2] != 4:
        return -1, 0, 0

    a = arr[:, :, 3]
    rgb = arr[:, :, :3].astype(np.int16)
    mn = rgb.min(axis=2)
    mx = rgb.max(axis=2)
    warmth = np.abs(rgb[:, :, 2] - rgb[:, :, 0])

    white = ((a >= ALPHA_MIN) & (mn >= MN_MIN) & ((mx - mn) <= CH_MAX)
             & (warmth <= WARMTH_MAX)).astype(np.uint8)
    if white.sum() == 0:
        return 0, 0, 0

    trans = (a <= 20).astype(np.uint8)
    nearT = cv2.dilate(trans, np.ones((5, 5), np.uint8)) > 0
    inner_ok = (~nearT) & (a >= ALPHA_MIN)  # 内侧参照区：不贴透明的实心像素
    L = (0.114 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.299 * rgb[:, :, 2])

    n, lab, st, _ = cv2.connectedComponentsWithStats(white, connectivity=8)
    res = 0
    hit = 0
    big = 0
    for i in range(1, n):
        ar = int(st[i, 4])
        if ar > MAX_AREA:
            big = max(big, ar)
            continue
        sel = (lab == i)
        contact = float((sel & nearT).sum()) / ar
        if contact < MIN_CONTACT:
            continue
        # 内侧邻色 luma（膨胀 3px 取非自身、且不贴透明的像素）
        dil = cv2.dilate(sel.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        inner = dil & (~sel) & inner_ok
        # 🔴 2026-10-24 修 bug：找不到内侧参照 ⇒ ⛔ 不判（旧版是「无条件放行」，
        #    辻村 04 有 91% 命中块 inner=-1 ⇒ 那 91% 全是假阳性）
        if inner.sum() < 3:
            continue
        if float(np.median(L[inner])) > MAX_INNER_LUMA:
            continue   # 内侧还亮 ⇒ 合法内容白（烟内缘/白衣蕾丝/高光）
        res += ar
        hit += 1
    return res, hit, big


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', default=ROOT, help='扫描根目录（默认立绘全库）')
    ap.add_argument('--bare', action='store_true', help='只打汇总，不逐张列')
    ap.add_argument('--limit', type=int, default=40, help='逐张明细最多列几条')
    ap.add_argument('--min-px', type=int, default=1, help='单张残留 px 门槛，低于则不列')
    ap.add_argument('--since', default='', help='只统计 mtime >= 该日期(YYYY-MM-DD)的文件')
    ap.add_argument('--until', default='', help='只统计 mtime <= 该日期(YYYY-MM-DD)的文件')
    o = ap.parse_args()

    if not os.path.isdir(o.dir):
        print('❌ 目录不存在：%s' % o.dir)
        return 2

    files = list(iter_png(o.dir))
    if not files:
        print('❌ 未找到 png：%s' % o.dir)
        return 2

    # ── 修A（2026-11-13）：mtime+size 增量缓存 ──────────────────────────────
    # 改过的图照扫，没变的复用上次结论。fingerprint 变了 ⇒ 全量缓存作废。
    cache_fp, cache_entries = _load_cache()
    cache_hits = 0
    cache_dirty = {}   # {relpath: (mtime_ns, size, res, hit, big)}
    cache_pending = False  # 是否有新写入（需 save）

    rows = []
    failed = 0
    skipped = []
    for k, p in enumerate(files, 1):
        _stat = os.stat(p)
        _mtime_ns = _stat.st_mtime_ns
        _size = _stat.st_size
        rel_path = os.path.relpath(p, o.dir).replace('\\', '/')

        # 缓存命中：mtime_ns + size 都没变 ⇒ 复用
        _ck = rel_path
        _ce = cache_entries.get(_ck)
        if _ce and _ce[0] == _mtime_ns and _ce[1] == _size:
            res, hit, big = _ce[2], _ce[3], _ce[4]
            cache_hits += 1
        else:
            res, hit, big = scan(p)
            cache_entries[_ck] = [_mtime_ns, _size, res, hit, big]
            cache_pending = True
            if res == -2:
                print('❌ 缺 numpy/cv2（本检查器需要 OpenCV）')
                return 3      # 判据 35st：环境缺失 ⇒ 3（runner 判 ENV，⛔ 不计 FAIL）
        if res == -1:
            # 非 RGBA（不通明的出图原件/预览图）⇒ 不属于本判据射程，如实归类
            skipped.append(rel_path)
            continue
        import datetime as _dt
        _mt = _dt.date.fromtimestamp(os.path.getmtime(p)).isoformat()
        if o.since and _mt < o.since:
            continue
        if o.until and _mt > o.until:
            continue
        rows.append((rel_path, res, hit, big, _mt))
        if k % 100 == 0:
            print('  ... %d/%d' % (k, len(files)), flush=True)

    if cache_pending:
        _save_cache(cache_fp, cache_entries)

    dirty = [r for r in rows if r[1] > 0]
    total_px = sum(r[1] for r in dirty)

    print('')
    print('立绘纯中性白残留检查：检查 %d 张 RGBA（射程外 %d 张非 RGBA）'
          % (len(rows), len(skipped)))
    if not o.bare:
        print('  ⚡ 缓存：%d/%d 命中（mtime+size 未变复用，阈值/黑名单变化则全量失效）'
              % (cache_hits, len(files)))
    if skipped and not o.bare:
        for s in skipped[:5]:
            print('   射程外：%s' % s)
        if len(skipped) > 5:
            print('   ... 其余 %d 张射程外' % (len(skipped) - 5))
    print('  判据：RGBmin>=%.0f 且 chroma<=%.0f 且 |R-B|<=%.0f 且 面积<=%d 且 contact>=%.1f'
          % (MN_MIN, CH_MAX, WARMTH_MAX, MAX_AREA, MIN_CONTACT))
    print('  干净 %d 张 ｜ 有残留 %d 张（合计 %d px）'
          % (len(rows) - len(dirty), len(dirty), total_px))

    if dirty and not o.bare:
        show = sorted([r for r in dirty if r[1] >= o.min_px], key=lambda x: -x[1])
        print('\n  残留明细（前 %d 条，按 px 降序）：' % min(len(show), o.limit))
        for rel, res, hit, big, mt in show[:o.limit]:
            print('   %6d px  %3d 块 (最大块 %4d)  %s  %s' % (res, hit, big, mt, rel))
        if len(show) > o.limit:
            print('   ... 其余 %d 张（--limit 调整）' % (len(show) - o.limit))

    if dirty:
        print('\n❌ 检出纯中性白残留 %d 张 / %d px' % (len(dirty), total_px))
        print('   修法：邻色 BFS 回填 RGB，⛔ 不要清 alpha（会掏洞，35rb）')
        return 1

    print('\n✅ 无纯中性白残留')
    return 0


if __name__ == '__main__':
    sys.exit(main())
