#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_sprite_rim_white.py —— 立绘「纯中性白残留」修复器（2026-10-25 白残留批 · 判据 35rb/35rp）

与 tools/check_sprite_rim_white.py（并行会话 2026-10-24 建，⛔ 本器不改它）共用判据常量：
只回填**被检查器判为残留的像素**（内邻 BFS 回填 RGB），alpha 零改动（⛔ 会掏洞，35rb）。
修复后用检查器复扫应归零；翻转块幂等重跑（≤3 轮）。

用法：
  python tools/fix_sprite_rim_white.py --dir YYZA/game/images/spr                # 干跑（默认）
  python tools/fix_sprite_rim_white.py --dir YYZA/game/images/spr --apply        # 实写（自动 .bak_sprfix20261025）
  python tools/fix_sprite_rim_white.py --dir ... --sample 6 --crops-out DIR      # top N 出前后对照图（35rp 目视定案）
"""
import argparse
import os
import shutil
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_sprite_rim_white as C  # noqa: E402  判据常量与 iter_png 单一事实源（⛔ 不复制数字）

TAG = 'sprfix20261025'


def load(path):
    import numpy as np
    import cv2
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)


def save(path, arr):
    import cv2
    ok, buf = cv2.imencode('.png', arr)
    if not ok:
        raise RuntimeError('imencode 失败: %s' % path)
    buf.tofile(path)


def flag_mask(arr):
    """复刻检查器 scan() 的标记几何；返回 (todo_mask or None, (px, n_blk))。"""
    import numpy as np
    import cv2
    a = arr[:, :, 3]
    rgb = arr[:, :, :3].astype(np.int16)
    mn = rgb.min(axis=2)
    mx = rgb.max(axis=2)
    warmth = np.abs(rgb[:, :, 2] - rgb[:, :, 0])
    white = ((a >= C.ALPHA_MIN) & (mn >= C.MN_MIN) & ((mx - mn) <= C.CH_MAX)
             & (warmth <= C.WARMTH_MAX)).astype(np.uint8)
    if white.sum() == 0:
        return None, (0, 0)
    trans = (a <= 20).astype(np.uint8)
    near_t = cv2.dilate(trans, np.ones((5, 5), np.uint8)) > 0
    inner_ok = (~near_t) & (a >= C.ALPHA_MIN)
    luma = 0.114 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.299 * rgb[:, :, 2]
    n, lab, st, _ = cv2.connectedComponentsWithStats(white, connectivity=8)
    todo = np.zeros(rgb.shape[:2], bool)
    n_blk = 0
    for i in range(1, n):
        area = int(st[i, 4])
        if area > C.MAX_AREA:
            continue
        sel = (lab == i)
        if float((sel & near_t).sum()) / area < C.MIN_CONTACT:
            continue
        dil = cv2.dilate(sel.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        inner = dil & (~sel) & inner_ok
        if inner.sum() < 3:
            continue
        if float(np.median(luma[inner])) > C.MAX_INNER_LUMA:
            continue
        todo |= sel
        n_blk += 1
    if not todo.any():
        return None, (0, n_blk)
    return todo, (int(todo.sum()), n_blk)


def bfs_fill(arr, todo):
    """todo 像素从内邻多源 BFS 取最近内邻色（只动 RGB，alpha 原样）。"""
    import numpy as np
    import cv2
    rgb = arr[:, :, :3].astype(np.int16)
    a = arr[:, :, 3]
    # 填充源＝非 todo 且不透明的本体像素（⚠️ 不用检查器的 inner_ok：near_t 带会把贴边细白线的
    # 唯一合法邻居排除掉 ⇒ 无种子；垃圾像素本身永不作源，35rp 的「环带污染」不成立）
    body_ok = (a >= C.ALPHA_MIN) & (~todo)
    zone = cv2.dilate(todo.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    known = body_ok & zone
    out = rgb.copy()
    unknown = todo.copy()
    filled = np.zeros_like(unknown)
    h, w = todo.shape
    offs = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    for _ in range(64):
        if not unknown.any():
            break
        k3 = cv2.dilate(known.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        cand = unknown & (~filled) & k3
        if not cand.any():
            break
        ys, xs = np.nonzero(cand)
        ys_c = np.clip(ys, 1, h - 2)
        xs_c = np.clip(xs, 1, w - 2)
        remain = np.ones(ys.shape[0], bool)   # 1D：仅本轮候选像素
        for dy, dx in offs:
            if not remain.any():
                break
            src_known = known[ys_c + dy, xs_c + dx]
            take = remain & src_known
            if take.any():
                ty = ys_c[take] + dy
                tx = xs_c[take] + dx
                out[ys[take], xs[take]] = rgb[ty, tx]
                filled[ys[take], xs[take]] = True
                remain &= ~take
        known |= filled
        unknown &= ~filled
    return out, int(filled.sum())


def emit_sample(path, arr_before, arr_after, todo, outdir, base_dir):
    """每图取残留最大的 4 块，各取 64x64 窗 8x 放大，拼 (改前|改后)x块 对照条（深底目检）。"""
    import numpy as np
    import cv2
    n, lab, st, _ = cv2.connectedComponentsWithStats(todo.astype(np.uint8), connectivity=8)
    if n <= 1:
        return
    order = np.argsort(-st[1:, 4])[:4] + 1
    tiles_b, tiles_a = [], []
    for i in order:
        cx, cy = int(st[i, 0] + st[i, 2] / 2), int(st[i, 1] + st[i, 3] / 2)
        r = 32
        y0, y1 = max(cy - r, 0), min(cy + r, arr_before.shape[0])
        x0, x1 = max(cx - r, 0), min(cx + r, arr_before.shape[1])
        cb = arr_before[y0:y1, x0:x1]
        ca = arr_after[y0:y1, x0:x1]
        bg = np.full((cb.shape[0], cb.shape[1], 3), 40, np.uint8)
        al = cb[:, :, 3:4].astype(np.float32) / 255.0  # alpha 不改动 → 前后共用
        comp_b = (cb[:, :, :3].astype(np.float32) * al + bg.astype(np.float32) * (1.0 - al)).astype(np.uint8)
        comp_a = (ca[:, :, :3].astype(np.float32) * al + bg.astype(np.float32) * (1.0 - al)).astype(np.uint8)
        zoom = 8
        tiles_b.append(cv2.resize(comp_b, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_NEAREST))
        tiles_a.append(cv2.resize(comp_a, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_NEAREST))
    h = max(t.shape[0] for t in tiles_b)
    tiles_b = [np.pad(t, ((0, h - t.shape[0]), (0, 0), (0, 0)), constant_values=20) for t in tiles_b]
    tiles_a = [np.pad(t, ((0, h - t.shape[0]), (0, 0), (0, 0)), constant_values=20) for t in tiles_a]
    sep = np.full((h, 6, 3), 255, np.uint8)
    row_b = np.concatenate(tiles_b, axis=1)
    row_a = np.concatenate(tiles_a, axis=1)
    sep_v = np.full((6, row_b.shape[1], 3), 255, np.uint8)
    sheet = np.concatenate([row_b, sep_v, row_a], axis=0)
    rel = os.path.relpath(path, base_dir).replace('\\', '/').replace('/', '__')
    cv2.imencode('.png', sheet)[1].tofile(os.path.join(outdir, rel[:120] + '.png'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', required=True)
    ap.add_argument('--apply', action='store_true', help='实写（默认干跑）')
    ap.add_argument('--min-px', type=int, default=1)
    ap.add_argument('--sample', type=int, default=0, help='top N 残留生成前后对照图')
    ap.add_argument('--crops-out', default=os.path.join(os.environ.get('TEMP', '/tmp'), 'sprfix_crops'))
    o = ap.parse_args()

    if not os.path.isdir(o.dir):
        print('❌ 目录不存在：%s' % o.dir)
        return 2
    os.makedirs(o.crops_out, exist_ok=True)

    files = list(C.iter_png(o.dir))
    dirty = []
    for k, p in enumerate(files, 1):
        arr = load(p)
        if arr is None or arr.ndim != 3 or arr.shape[2] != 4:
            continue
        todo, (px, n_blk) = flag_mask(arr)
        if todo is None or px < o.min_px:
            continue
        rel = os.path.relpath(p, o.dir).replace('\\', '/')
        dirty.append((rel, p, px, n_blk))
        if k % 100 == 0:
            print('  ... %d/%d' % (k, len(files)), flush=True)

    dirty.sort(key=lambda x: -x[2])
    print('扫描 %d 张 → 残留 %d 张 / %d px' % (len(files), len(dirty), sum(d[2] for d in dirty)))
    for rel, _p, px, n_blk in dirty[:40]:
        print('   %6d px %3d 块  %s' % (px, n_blk, rel))
    if len(dirty) > 40:
        print('   ... 其余 %d 张' % (len(dirty) - 40))

    sampled = 0
    if o.sample:
        for _rel, p, _px, _nb in dirty[:o.sample]:
            arr = load(p)
            todo, _ = flag_mask(arr)
            if todo is None:
                continue
            out, _fixed = bfs_fill(arr, todo)
            emit_sample(p, arr, out, todo, o.crops_out, o.dir)
            sampled += 1
        print('对照图 %d 张 → %s' % (sampled, o.crops_out))

    if not o.apply:
        print('（干跑，未写盘；加 --apply 实写）')
        return 1 if dirty else 0

    fixed_n = 0
    for _rel, p, _px, _nb in dirty:
        shutil.copy2(p, p + '.bak_' + TAG)
        arr = load(p)
        todo, _ = flag_mask(arr)
        if todo is None:
            continue
        out, fixed = bfs_fill(arr, todo)
        if fixed == 0:
            continue
        arr2 = arr.copy()
        arr2[:, :, :3] = out.astype(arr.dtype)
        save(p, arr2)
        fixed_n += 1
    print('实写完成：%d/%d 张（备份 tag=%s）' % (fixed_n, len(dirty), TAG))
    return 0


if __name__ == '__main__':
    sys.exit(main())
