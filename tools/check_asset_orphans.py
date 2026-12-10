# -*- coding: utf-8 -*-
"""tools/check_asset_orphans.py —— 换稿清单：盘上有图、但没人认领（2026-10-29 新建）。

## 为什么需要它（真实事故）

给 `storage.amb_pool` 补血泊时，我把声明改成指向 `cg_unebi_storage_v2.jpg`：

```renpy
image cg_unebi_storage = "images/cg/cg_unebi_storage_v2.jpg"   # 原指 …/cg_unebi_storage.jpg
```

**旧图 `cg_unebi_storage.jpg` 就此失去任何声明认领**——盘上还在（还留着当回退点），
但没有任何 `image` 名指向它。`check_art_binding.py` 当场报
`RED：cg_unebi_storage 注册=缺失（盘上无声明）`。

🔴 **这个坑 C1 那次碰巧没暴露**：`cg_lake_boat_scene` 恰好在 `images.rpy` 的
`declare_image(...)` 容错名单里，有「没图就占位」的兜底，所以孤儿状态被掩盖了。
⇒ 换稿（改声明指向新文件）时必须**显式处理旧图归属**：补 `_legacy` 声明 / 进 `declare_image` 名单 /
或移出游戏目录。⛔ 别默认「旧图留着就行」。

## 本器做什么

扫 `YYZA/game/images/{cg,bg,spr,ui}` 下所有图，逐个判定「是否被认领」，
**认领三态**：
1. **path**：有 `image <名> = "<该路径>"` 声明（含 `Transform(...)` 包裹）；
2. **declare**：名字落在 `images.rpy` 的 `declare_image(...)` 名单里
   （⚠️ 这类是「同名自动接管」：图在则用图、无则占位 ⇒ 算认领）；
3. **basename**：裸文件名出现在 `.rpy` 字符串里（画廊/数据表就这么存图，显示时拼前缀）。

三种都无 ⇒ **孤儿**。

## ⚠️ 射程与豁免（⛔ 不许放宽成「全部图片都必须被认领」）

`images/` 下大量图片是**设计素材/差分/缩略图**（`thumbs/`、`_archive*`、`_tmp*`、
`expr/`、`cl/` 的差分等），它们本来就不经由 `image` 名调用。
⇒ 本器默认**只查「有同族命名规范的主资产」**：`cg_*` / `bg_*` / `spr_*` 且位于
`images/cg/`、`images/bg/`、`images/spr/` 顶层（⛔ 不含 `thumbs/`、`_archive*/`、`_tmp*`）。
其余目录一律 SKIP 并打印跳过计数。

## 用法

    python tools/check_asset_orphans.py            # 正常跑：rc=0 无孤儿 / rc=1 有孤儿 / rc=2 仅提示
    python tools/check_asset_orphans.py --list     # 列出所有孤儿
    python tools/check_asset_orphans.py --all      # 连 thumbs/_archive 也查（诊断用）
"""
from __future__ import annotations

import argparse
import io
import os
import re
import sys

# 🔴 35nn：UTF-8 护栏早于任何非 GBK 输出
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

_DEF_ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
ROOT = os.environ.get("YYZA_ROOT") or _DEF_ROOT
GAME = os.path.join(ROOT, "YYZA", "game")
IMG = os.path.join(GAME, "images")

TARGET_SUBDIRS = ("cg", "bg", "spr")
EXTS = (".jpg", ".jpeg", ".png", ".webp")
NAME_PREFIX = re.compile(r"^(cg|bg|spr)_[A-Za-z0-9_]+$")


def _rpy_texts():
    """全库 .rpy 文本（一次性读，供三类认领判定）。"""
    out = []
    for dp, dns, fns in os.walk(GAME):
        dns[:] = [d for d in dns if d not in ("cache", "saves", "__pycache__")]
        for fn in fns:
            if fn.endswith(".rpy"):
                try:
                    out.append(io.open(os.path.join(dp, fn), encoding="utf-8",
                                       errors="replace").read())
                except OSError:
                    pass
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--all", action="store_true", help="连 thumbs/_archive 也查（诊断）")
    args = ap.parse_args()

    if not os.path.isdir(IMG):
        print("ENV：找不到 images 目录")
        return 3

    txt = _rpy_texts()
    # ① path 声明：image <名> = "path"  或 = Transform("path", ...)
    path_decls = set(re.findall(r'image\s+\S+\s*=\s*(?:Transform\()?["\']([^"\']+)["\']', txt))
    # ⚠️ 判据 35kn 的形态：路径归一化别用字符集剥离（`lstrip("/")` 虽只剥 "/"，
    #   但同一写法一旦扩成 `lstrip("./")` 就会吃掉 `.dsh`/`.workbuddy` 前导点）。
    #   ⇒ 用显式前缀判断（35kn 正解）。
    path_decls = {p.replace("\\", "/")[1:] if p.replace("\\", "/").startswith("/")
                  else p.replace("\\", "/") for p in path_decls}
    # ② declare_image 名单
    declared = set(re.findall(r'declare_image\(\s*["\']([A-Za-z0-9_]+)["\']', txt))
    # ②-b 🔴 2026-10-29 补：还有两种「非 image = 语句」的声明形态（实测误报源）：
    #   (i)  declare_cg_frame("cg_x", ...) —— CG 框别名族（images_cg.rpy:324 等）
    #   (ii) ("spr_x", "spr", (1047,1400)) —— 元组表批量声明（images_nohu_spr.rpy:114 等）
    #   ⛔ 只认 image X = ... 会把这两种形态全判成孤儿。
    declared |= set(re.findall(r"declare_(?:cg_frame|frame|image)\(\s*['\"]([A-Za-z0-9_]+)['\"]", txt))
    declared |= set(re.findall(r"\(\s*['\"]((?:cg|bg|spr)_[A-Za-z0-9_]+)['\"]\s*,\s*['\"](?:cg|bg|spr|expr|cl|outline)['\"]", txt))
    # 也收 for _name in ( "a","b" ) 之后被 declare_image(_name) 的写法
    for block in re.findall(r'for\s+_?\w+\s+in\s*\(([^)]+)\)', txt):
        for nm in re.findall(r'["\']([A-Za-z0-9_]+)["\']', block):
            declared.add(nm)
    # ③ 裸文件名
    basenames = set(re.findall(r'["\']([A-Za-z0-9_]+\.(?:jpg|jpeg|png|webp))["\']', txt,
                               re.I))
    basenames = {bn.lower() for bn in basenames}

    orphans, owned, skipped = [], 0, 0

    for sub in TARGET_SUBDIRS:
        d = os.path.join(IMG, sub)
        if not os.path.isdir(d):
            continue
        for dp, dns, fns in os.walk(d):
            rel_dir = os.path.relpath(dp, d).replace("\\", "/")
            if not args.all:
                # ⚠️ 首版只判 `rel_dir.startswith(...)` ⇒ 漏掉 `cg_replay_dwm_cleaned/thumbs/`
                #   这类**嵌套**子目录（thumbs 在二级），实测误报 441 个。
                #   改为「路径任一段命中即跳过」。
                segs = [s for s in rel_dir.split("/") if s not in (".", "")]
                if any(s.startswith(("thumbs", "_archive", "_tmp", "_bak"))
                       or s in ("expr", "cl") for s in segs):
                    skipped += len([f for f in fns if f.lower().endswith(EXTS)])
                    dns[:] = []
                    continue
            for fn in fns:
                if not fn.lower().endswith(EXTS):
                    continue
                stem = os.path.splitext(fn)[0]
                if not NAME_PREFIX.match(stem):
                    skipped += 1
                    continue
                rel = "images/%s/%s" % (sub, fn) if rel_dir == "." else \
                      "images/%s/%s/%s" % (sub, rel_dir, fn)
                ok = (rel in path_decls) or (stem in declared) or (fn.lower() in basenames)
                if ok:
                    owned += 1
                else:
                    orphans.append((rel, stem))

    print("=" * 74)
    print("换稿清单 · 孤儿资产扫描（盘上有图、无任何声明/引用认领）")
    print("=" * 74)
    print("目录：images/{%s} ｜ 已认领 %d ｜ SKIP %d ｜ 孤儿 %d"
          % ("/".join(TARGET_SUBDIRS), owned, skipped, len(orphans)))

    if orphans:
        print("\n⚠️ 孤儿（换稿后旧图最容易变成这类）：")
        for rel, stem in sorted(orphans):
            print("   - %-58s （图名 %s）" % (rel, stem))
        print("\n处置三选一（⛔ 别放着不管）：")
        print("  ① 补退役声明：image %s_legacy = \"%s\"" % (orphans[0][1], orphans[0][0]))
        print("  ② 加进 images.rpy 的 declare_image(...) 名单（同名自动接管）")
        print("  ③ 确是废弃图 ⇒ 移出游戏目录（归档，⛔ 不删）")
        return 1

    print("\n✅ 无孤儿：所有主资产均有声明或引用认领")
    return 0


if __name__ == "__main__":
    sys.exit(main())
