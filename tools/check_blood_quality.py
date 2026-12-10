# -*- coding: utf-8 -*-
"""tools/check_blood_quality.py —— 血泊质感量化判据（2026-10-30）。

## 为什么有这个器

`docs/06_美术需求/主篇_储藏室血泊重画规格单_unebi_storage_20261029.md` 里写着
「**血区纹理丰富度 77%**」「边缘梯度 8.28」「R-G 极差 60」，但这三个数字
**没有留下计算脚本**（2026-10-30 复算时四个口径分别得 158%/166%/131%/152%，
与 77% 差一倍且方向相反）。外发单里放一个不可复算的数字 ⇒ 外发方与验收方
各拿一把尺。本器就是那把**唯一**的尺。

## 六项指标（全部可复算，⛔ 不用任何分位归一化作基准）

| 符号 | 名称 | 定义 | 判「贴上去」的特征 |
| --- | --- | --- | --- |
| D | 剂量 | 血色像素占全图 % | — |
| P | **石纹穿透** | 血区高频细节 ÷ 环外正常地面高频细节 | **越低＝越像覆盖层**（核心判据） |
| M | 斑驳 | 血区灰阶 std | 极小 ⇒ 平涂 |
| L | 浓淡层次 | 血区 (R−G) 的 p90−p10 | 极小 ⇒ 无深浅 |
| S | 软边占比 | 掩码腐蚀 3 次后丢失的比例 | 极小 ⇒ 硬边蒙版 |

⚠️ **怎么发现 P 才是对的**（本轮实证，别重走弯路）：
最初量的是「血区梯度 ÷ 地面梯度」＝ 139%～166%（**>100%**）。
因为血块自身的明暗边界也是梯度 ⇒ 把「贴图颗粒感」算成了「纹理丰富」。
改用低频滤除后的高频细节比，并**反向解读**（血越像覆盖层，高频比越低，
因为血把石纹压平），才与视觉结论一致。

## 阳性对照（`tools/ctrl_blood_quality.py`）
合成两个极端：A＝平涂硬边（实心椭圆，alpha 0.92 阶跃）、
B＝渗染羽化（高斯衰减 + 噪声斑驳）。判据必须把 A/B/v2 排成
`A < B < v2 < 无血` 的 **P 单调序**，否则视为判据失效。

## 用法
    python tools/check_blood_quality.py                    # 查现役
    python tools/check_blood_quality.py --img <路径> [...]  # 查指定图
    python tools/check_blood_quality.py --json             # 机器可读
退出码：0＝达标（P≥0.75）｜1＝不达标（贴上去感明显）｜3＝ENV（缺依赖／图不存在）
"""
import argparse
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

_DEF_ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
ROOT = os.environ.get("YYZA_ROOT") or _DEF_ROOT
DEFAULT_IMG = os.path.join(ROOT, "YYZA", "game", "images", "cg",
                           "cg_unebi_storage_v2.jpg")

# 绝对阈值（与画面无关，⛔ 别改成分位归一化 —— 地面本就有血时基准会被污染，
# 实测旧版「无血」图曾因此算出 8.60% 假阳性）
RG_THR, MX_THR, SAT_THR, RB_THR = 40, 165, 0.35, 32
MIN_PX = 1200         # 血量低于此值视为「画面里没有血」，不量后续
#   ⚠️ 2026-10-30 实测校准：阈值原为 200，但**无血旧版**有 361px 零星暖褐噪点
#     （占全图 0.017%）⇒ 被判成「有血」走量测路径，报出无意义指标。
#     真血泊最低样本：合成 B 型 1.37%（约 28k px）；故取 1200px（≈0.06%）为下限，
#     既能排除零星噪点，又不会把小血泊判死。
P_PASS = 0.855        # 石纹穿透**报警线**（2026-10-30 主人裁定后由 0.75 上调）
#   🔴 为什么上调：主人实机目视后裁定「可以」⇒ 现役 v2 定为**验收基线**。
#     若仍留 0.75，将来换图时 P 从 0.858 掉到 0.80 也会报「达标」⇒ 悄悄退化没人发现。
#     ⇒ 报警线必须钉在「已接受的现状」上，⛔ 不能低于它。
#
#   ⚠️ 为什么是 0.855 而不是 0.86（本轮真踩坑）：
#     现役 v2 的**原始值 = 0.858295**，屏幕/文档上显示成 0.86（round 2 位）。
#     把阈值直接写成 0.86 ⇒ 0.858 < 0.86 ⇒ **现役图自己判红**（实测复现）。
#     ⇒ 阈值须取「原始值的下取整」0.855，既钉住基线又留 0.003 浮点/重编码容差。
#     ⛔ 别用 round 后的显示值当阈值 —— 显示值可能是**向上**舍入的。
#   参照序（对照件实测）：A 平涂 0.17 ＜ B 渗染 0.43 ＜ v2(基线) 0.858 ＜ 无血 1.28
P_BASELINE = 0.858    # 已接受的现状原始值（文档写 0.86 是它的显示值）

try:
    import numpy as np
except Exception as e:                                    # noqa: BLE001
    print("ENV：缺 numpy（%s）" % e)
    sys.exit(3)
try:
    from PIL import Image
except Exception as e:                                    # noqa: BLE001
    print("ENV：缺 Pillow（%s）" % e)
    sys.exit(3)
try:
    from scipy.ndimage import (gaussian_filter, distance_transform_edt,
                               binary_erosion)
except Exception as e:                                    # noqa: BLE001
    print("ENV：缺 scipy（%s）" % e)
    sys.exit(3)


def blood_mask(a):
    """血色掩码（绝对阈值）。a 为 float HxWx3。"""
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    sat = (mx - mn) / np.maximum(mx, 1.0)
    return ((mx < MX_THR) & (sat > SAT_THR)
            & ((R - G) > RG_THR) & ((R - B) > RB_THR))


def measure(path):
    """对一张图算六项指标。返回 dict；血量不足时 status='no_blood'。"""
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(float)
    m = blood_mask(a)
    n = int(m.sum())
    out = {"img": os.path.basename(path), "size": "%dx%d" % im.size,
           "blood_px": n, "dose_pct": round(n / m.size * 100, 3)}
    if n < MIN_PX:
        out["status"] = "no_blood"
        return out

    gray = a.mean(axis=2)
    # 高频细节层（sigma=6 的低频被滤掉 ⇒ 只剩石纹级纹理）
    rip = np.abs(gray - gaussian_filter(gray, 6.0))

    # P 石纹穿透：血区细节 ÷ 环外 5–25px 正常地面细节
    d_out = distance_transform_edt(~m)
    ring = (~m) & (d_out < 25) & (d_out > 5)
    if ring.sum() < 50:
        out["status"] = "no_bench"      # 找不到正常地面作基准
        return out
    pen = float(rip[m].mean() / rip[ring].mean())

    rg = (a[:, :, 0] - a[:, :, 1])[m]
    core = binary_erosion(m, iterations=3)
    out.update({
        "status": "ok",
        "P_penetration": round(pen, 2),
        "M_mottle": round(float(gray[m].std()), 2),
        "L_layer": round(float(np.percentile(rg, 90) - np.percentile(rg, 10)), 1),
        "S_softedge": round(float((~core & m).sum() / n), 2),
        "pass": pen >= P_PASS,
    })
    return out


def main():
    ap = argparse.ArgumentParser(description="血泊质感量化判据（六项指标）")
    ap.add_argument("--img", nargs="*", default=None, help="待检图；缺省查现役 v2")
    ap.add_argument("--json", action="store_true", help="JSON 输出")
    args = ap.parse_args()

    imgs = args.img or [DEFAULT_IMG]
    missing = [p for p in imgs if not os.path.exists(p)]
    if missing:
        print("ENV：图不存在 %s" % missing)
        return 3

    rows = [measure(p) for p in imgs]

    if args.json:
        # ⚠️ --json 必须**只**输出 JSON：后面若再打「✅ 全部达标」，
        #   调用方 json.loads 会报 Extra data（本轮对照件即被此坑炸掉）。
        #    机器可读模式下把判定放进 JSON 字段（bad 计数 + all_pass）。
        bad_n = len([r for r in rows if r["status"] == "ok" and not r["pass"]])
        print(json.dumps({"rows": rows, "bad": bad_n,
                          "all_pass": bad_n == 0}, ensure_ascii=False, indent=2))
        return 0 if bad_n == 0 else 1
    else:
        print("=" * 78)
        print("血泊质感量化判据（D 剂量 ／ P 石纹穿透↑ ／ M 斑驳 ／ L 浓淡 ／ S 软边）")
        print("=" * 78)
        print("%-26s %7s %7s %7s %7s %7s %s"
              % ("图", "D%", "P", "M", "L", "S", "判定"))
        for r in rows:
            if r["status"] != "ok":
                print("%-26s %7.3f %7s %7s %7s %7s %s"
                      % (r["img"][:26], r["dose_pct"], "-", "-", "-", "-",
                         "无血/无基准"))
                continue
            print("%-26s %7.3f %7.2f %7.2f %7.1f %7.2f %s"
                  % (r["img"][:26], r["dose_pct"], r["P_penetration"],
                     r["M_mottle"], r["L_layer"], r["S_softedge"],
                     "✅ 达标" if r["pass"] else "❌ 贴上去感"))
        print("P >= %.3f 达标（基线原始值 %.4f，文档显示 0.86）" % (P_PASS, P_BASELINE))
        print("参照序（对照件实测）：A 平涂 0.17 < B 渗染 0.43 < v2(基线) 0.858 < 无血 1.28")

    bad = [r for r in rows if r["status"] == "ok" and not r["pass"]]
    if bad:
        print("\n❌ %d/%d 张未达标" % (len(bad), len(rows)))
        return 1
    print("\n✅ 全部达标")
    return 0


if __name__ == "__main__":
    sys.exit(main())
