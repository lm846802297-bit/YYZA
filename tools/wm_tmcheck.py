# -*- coding: utf-8 -*-
"""wm_tmcheck.py — 水印模板匹配扫描器（含阳性对照硬门禁）。

背景（2026-10-20 实证教训）：启发式判据（右下角「亮且低饱和」占比 f_roi）
会把白裙／雪地／虚化等画面内容误判成水印 —— 实测 `YYZA/game/images/spr/`
的 9 张 spr_mitsue_01* 被判 f_roi 0.75–0.96，实际右下角只是白裙，**没有水印**；
同一批图用真水印模板做 TM_CCOEFF_NORMED 全图检索只有 0.43，而阳性对照 0.94。

⇒ 本器改用【真水印模板】做模板匹配，并把「阳性对照」设成**硬门禁**：
阳性对照 < POS_MIN 就拒绝出结果（避免再拿一个没校准过的启发式去指挥清图）。

用法（必须用 wm env 解释器，判据 35hx）：
  wm-env\\python.exe tools/wm_tmcheck.py --template <带水印图> --positive <另一张带水印图>
      --scan <目录> [--out 清单.md] [--thr-hit 0.90] [--thr-mid 0.70] [--tgt 512]
  wm-env\\python.exe tools/wm_tmcheck.py --template <带水印图> --positive <带水印图>
      --check <单张图>           # 只打分一张，打印阳性对照 + 该图得分

输出：阳性对照得分（必须 >=POS_MIN，否则 rc=2 且不产出任何清单）、
      每池 HIT(>=thr-hit)/待核(>=thr-mid)/干净 计数、HIT 与待核逐文件表。

判据锚：MEMORY.md 35xx「水印判据必须先过阳性对照」；skill `watermark-remover`。
"""
import argparse
import os
import sys

WR, HR = 0.0781, 0.0462          # 水印宽/高 = 短边比例（wm_remove_art 同源）
TGT_DEFAULT = 512                # 检索前把图缩到该短边（提速；模板同比缩放）
POS_MIN = 0.85                   # 阳性对照硬门禁：低于此拒绝出结果

IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")


def rd(path):
    """按内容解码（源侧 .jpg 常为 PNG 字节），⛔ 不看扩展名。"""
    import cv2
    import numpy as np
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)


def wm_box(w, h):
    s = min(w, h)
    return (int(w - 0.0269 * s - WR * s), int(h - 0.0306 * s - HR * s),
            int(w - 0.0269 * s), int(h - 0.0306 * s))


def extract_template(img):
    x0, y0, x1, y1 = wm_box(img.shape[1], img.shape[0])
    return img[y0:y1, x0:x1]


def load_gray(img):
    """RGBA 与中灰合成（透明区不干扰），转灰度。"""
    import cv2
    import numpy as np
    if img.shape[2] == 4:
        b = img[:, :, :3].astype(np.float32)
        a = img[:, :, 3:4].astype(np.float32) / 255.0
        img = (b * a + 128 * (1 - a)).astype(np.uint8)
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def score(img, tpl_gray, tgt):
    """对单张图做模板匹配，返回 (得分, 说明)；返回 None 表示尺寸无法匹配。"""
    import cv2
    import numpy as np
    g = load_gray(img)
    s = min(g.shape[:2])
    if s > tgt:
        sc = tgt / s
        g = cv2.resize(g, (max(1, int(g.shape[1] * sc)), max(1, int(g.shape[0] * sc))),
                       interpolation=cv2.INTER_AREA)
        s = min(g.shape[:2])
    ntw = max(8, int(round(WR * s)))
    nth = max(6, int(round(HR * s)))
    if ntw >= g.shape[1] or nth >= g.shape[0]:
        return None
    t = cv2.resize(tpl_gray, (ntw, nth), interpolation=cv2.INTER_AREA)
    if t.shape[0] >= g.shape[0] or t.shape[1] >= g.shape[1]:
        return None
    return float(cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED).max())


def walk_imgs(root):
    out = []
    for dp, _dn, fn in os.walk(root):
        for n in fn:
            if n.lower().endswith(IMG_EXT):
                out.append(os.path.join(dp, n))
    return out


def main():
    ap = argparse.ArgumentParser(description="水印模板匹配扫描器（阳性对照硬门禁）")
    ap.add_argument("--template", required=True, help="一张已知带水印的图（从中裁模板）")
    ap.add_argument("--positive", required=True, help="另一张已知带水印的图（阳性对照）")
    ap.add_argument("--negative", help="一张已知干净图（阴性对照，可选）")
    ap.add_argument("--scan", help="目录，递归扫描")
    ap.add_argument("--check", help="单张图打分")
    ap.add_argument("--out", help="清单输出路径（.md）")
    ap.add_argument("--thr-hit", type=float, default=0.90)
    ap.add_argument("--thr-mid", type=float, default=0.70)
    ap.add_argument("--tgt", type=int, default=TGT_DEFAULT)
    args = ap.parse_args()

    import cv2
    import numpy as np
    from wb_io import write_checked  # 写清单走 wb_io（判据 35hz/35ia：写完必校验）

    tpl = extract_template(rd(args.template))
    tpl_gray = cv2.cvtColor(tpl, cv2.COLOR_BGR2GRAY)
    print("[模板] %r -> %dx%d（裁自右下角）" % (os.path.basename(args.template),
                                             tpl.shape[1], tpl.shape[0]))

    pos = score(rd(args.positive), tpl_gray, args.tgt)
    print("[阳性对照] %r 得分=%.3f" % (os.path.basename(args.positive), pos))
    if args.negative:
        neg = score(rd(args.negative), tpl_gray, args.tgt)
        print("[阴性对照] %r 得分=%.3f" % (os.path.basename(args.negative), neg))
    if pos is None or pos < POS_MIN:
        print("\n⛔ 阳性对照 %.3f < %.2f —— 本器拒绝出结果（判据：水印结论必须先过阳性对照）。"
              % (pos, POS_MIN))
        print("   请换一张确实带水印的模板/阳性图，或下调要求。")
        return 2

    if args.check:
        v = score(rd(args.check), tpl_gray, args.tgt)
        print("[目标图] %r 得分=%.3f" % (os.path.basename(args.check), v))
        print("  结论：%s" % ("带水印" if v >= args.thr_hit else
                            ("待核" if v >= args.thr_mid else "干净")))
        return 0

    if not args.scan:
        print("⛔ 未指定 --scan 或 --check。")
        return 2

    lines = ["# 水印模板匹配清单\n",
             "方法：鸦DLC 真水印模板，短边缩到 %d 后全图 TM_CCOEFF_NORMED。\n"
             % args.tgt,
             "阈值：HIT>=%.2f ｜ 待核>=%.2f ｜ 干净<%.2f。\n" % (args.thr_hit, args.thr_mid,
                                                            args.thr_mid),
             "阳性对照=%.3f（门禁 %.2f）｜ 阴性参照=%r\n\n"
             % (pos, POS_MIN, os.path.basename(args.negative or "-"))]
    for root in [args.scan]:
        files = walk_imgs(root)
        hi, mid = [], []
        for p in files:
            v = score(rd(p), tpl_gray, args.tgt)
            if v is None:
                continue
            if v >= args.thr_hit:
                hi.append((os.path.relpath(p, root), v))
            elif v >= args.thr_mid:
                mid.append((os.path.relpath(p, root), v))
        label = root
        lines.append("## %s  共 %d 张\n" % (label, len(files)))
        lines.append("- **带水印(HIT>=%.2f)：%d** ｜ 待核(%.2f–%.2f)：%d ｜ 干净：%d\n\n"
                     % (args.thr_hit, len(hi), args.thr_mid, args.thr_hit,
                        len(mid), len(files) - len(hi) - len(mid)))
        for title, arr in (("带水印", hi), ("待核", mid)):
            if not arr:
                lines.append("### %s\n\n（无）\n" % title)
                continue
            lines.append("### %s（%d）\n\n| 文件 | 得分 |\n|---|---|\n" % (title, len(arr)))
            for n, v in sorted(arr, key=lambda x: -x[1]):
                lines.append("| `%s` | %.3f |\n" % (n, v))
            lines.append("\n")
    text = "".join(lines)
    if args.out:
        write_checked(args.out, text, "\n", must_contain=(), must_not_contain=())
        print("[已写清单] %s" % args.out)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())