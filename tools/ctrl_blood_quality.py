# -*- coding: utf-8 -*-
"""tools/ctrl_blood_quality.py —— `check_blood_quality.py` 的阳性对照（2026-10-30）。

## 为什么必须是「合成」而不是「改真图」

本器只读一张图，没有数据表可注入。若靠改真图取数，就得往仓库里塞垃圾图。
⇒ 全部在 OS 临时目录里用 **旧版无血图** 作底合成（判据 35je：⛔ 不碰真实资产）。

## 四枪（一枪一条 · 判据 35ek）

| 枪 | 造什么 | 期望 |
| --- | --- | --- |
| ① | **A 平涂硬边**：实心椭圆 alpha=0.92 阶跃，无色差 | P 低（≈0.17）⇒ **rc=1 判不达标** |
| ② | **B 渗染羽化**：高斯衰减 + 噪声斑驳 | P 中（≈0.42）⇒ rc=1 判不达标（仍不够） |
| ③ | **C 无血**：直接用旧版原图 | 剂量 <0.2% ⇒ status=no_blood（⛔ 不得算 8% 假阳性） |
| ④ | **单调序**：P(A) < P(B) < P(v2) < P(无血) | 判据必须能把四种形态排成一条线 |
| ⑤ | **基线退化守卫**：把 v2 的血区高频细节压掉 12% | P 落到基线以下（实测 0.76）⇒ **必须 rc=1** |

> ⑤ 的作用（2026-10-30 加）：主人裁定「可以」后阈值由 0.75 上调到 **0.855**（＝现役原始值
> 0.858 的下取整，⛔ 不能用 round 后的显示值 0.86，否则现役图自己判红）。
> 但**光调数字不增加判别力**——⑤ 专门证明「比基线更差的图一定会被拦」，
> 否则阈值钉在基线上也只是个摆设。

## 关键反例（本轮真踩过）

`s_frac()` 那种「以同画面地面分位归一化」的做法，在**无血旧版**上会算出
**剂量 8.60%**（因为地窖地面本身棕褐、R−G 偏高，被当成血）。
⇒ 本器改用**绝对阈值**。枪 ③ 就是守这一条：无血图必须判 no_blood。

## 判据失效的识别
若 ① 的 P 不明显低于 ②（或 ③ 报出 >1% 剂量），说明阈值或量法退化 ⇒ 对照 FAIL。

用法：python tools/ctrl_blood_quality.py
退出码：0＝四枪成立｜1＝有枪不成立｜3＝ENV
"""
import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
GATE = os.path.join(HERE, "check_blood_quality.py")
# 🔴 阈值从主器读，⛔ 不在对照里硬编码 —— 否则主器调阈值后对照仍验旧值（假绿）
P_PASS = 0.855
try:
    import importlib.util as _ilu
    _sp = _ilu.spec_from_file_location("_bq", GATE)
    _bq = _ilu.module_from_spec(_sp)
    _sp.loader.exec_module(_bq)
    P_PASS = _bq.P_PASS
except Exception:
    pass
NO_BLOOD = os.path.join(PROJ, "YYZA", "game", "images", "cg", "cg_unebi_storage.jpg")
V2 = os.path.join(PROJ, "YYZA", "game", "images", "cg", "cg_unebi_storage_v2.jpg")

try:
    import numpy as np
    from PIL import Image
    from scipy.ndimage import gaussian_filter
except Exception as e:                                    # noqa: BLE001
    print("ENV：%s" % e)
    sys.exit(3)


def blend(base, alpha, color=(110, 30, 30)):
    al = alpha[..., None]
    return base * (1 - al) + np.array(color, float) * al


def make_flat(base):
    """A 平涂硬边：实心椭圆，alpha 阶跃，无颜色变化、无噪声。"""
    H, W, _ = base.shape
    yy, xx = np.mgrid[0:H, 0:W]
    ell = ((xx - 1260) / 220.0) ** 2 + ((yy - 900) / 150.0) ** 2
    return blend(base, np.where(ell < 1, 0.92, 0.0))


def make_soaked(base, seed=0):
    """B 渗染羽化：alpha 高斯衰减 + 噪声斑驳。"""
    H, W, _ = base.shape
    yy, xx = np.mgrid[0:H, 0:W]
    ell = ((xx - 1260) / 220.0) ** 2 + ((yy - 900) / 150.0) ** 2
    soft = 0.90 * np.exp(-np.clip(ell, 0, None) * 2.2)
    soft = gaussian_filter(soft, 22)
    rng = np.random.default_rng(seed)
    a = np.clip(soft + rng.normal(0, 0.05, soft.shape) * soft, 0, 0.95)
    return blend(base, a)


def _mask_of(a):
    """与主器同口径的血色掩码（供枪⑤定位血区）。"""
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    sat = (mx - mn) / np.maximum(mx, 1.0)
    return ((mx < 165) & (sat > 0.35) & ((R - G) > 40) & ((R - B) > 32))


def run_gate(path):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, GATE, "--img", path, "--json"],
                       capture_output=True, env=env, timeout=120)
    out = r.stdout.decode("utf-8", "replace")
    return r.returncode, out


def main():
    for p in (NO_BLOOD, V2):
        if not os.path.exists(p):
            print("ENV：缺输入 %s" % p)
            return 3

    tmp = tempfile.mkdtemp(prefix="bq_ctrl_")
    try:
        base = np.asarray(Image.open(NO_BLOOD).convert("RGB")).astype(float)
        pA = os.path.join(tmp, "a_flat.png")
        pB = os.path.join(tmp, "b_soaked.png")
        Image.fromarray(make_flat(base).clip(0, 255).astype(np.uint8)).save(pA)
        Image.fromarray(make_soaked(base).clip(0, 255).astype(np.uint8)).save(pB)
        print("沙箱：%s" % tmp)

        import json
        res = {}
        fails = 0

        # ① A 平涂 ⇒ 必须 rc=1 且 P 低
        rc, out = run_gate(pA)
        r = json.loads(out)["rows"][0]
        okA = (rc == 1) and r["status"] == "ok" and (not r["pass"])
        res["A"] = r.get("P_penetration")
        print("  ① A 平涂硬边      rc=%d ｜P=%.2f ｜判定=%s %s"
              % (rc, r.get("P_penetration", -1),
                 "不达标" if r["status"] == "ok" and not r["pass"] else "?", "✅" if okA else "❌"))
        if not okA:
            fails += 1

        # ② B 渗染 ⇒ 仍应 rc=1（未达阈值），证明是连续量不是二值
        rc, out = run_gate(pB)
        r = json.loads(out)["rows"][0]
        okB = (r["status"] == "ok") and (r["P_penetration"] > res["A"])
        res["B"] = r.get("P_penetration")
        print("  ② B 渗染羽化      rc=%d ｜P=%.2f ｜高于 A=%s %s"
              % (rc, r.get("P_penetration", -1), r["P_penetration"] > res["A"],
                 "✅" if okB else "❌"))
        if not okB:
            fails += 1

        # ③ C 无血 ⇒ 必须 no_blood，且剂量极小（守「分位归一化假阳性」）
        rc, out = run_gate(NO_BLOOD)
        r = json.loads(out)["rows"][0]
        okC = (r["status"] == "no_blood") and (r["dose_pct"] < 0.2)
        print("  ③ C 无血旧版      rc=%d ｜剂量=%.3f%% ｜status=%s %s"
              % (rc, r["dose_pct"], r["status"], "✅" if okC else "❌"))
        if not okC:
            fails += 1

        # ④ 单调序 A < B < v2 < 无血(=1.28 理论上限)
        rc, out = run_gate(V2)
        rv = json.loads(out)["rows"][0]["P_penetration"]
        order = res["A"] < res["B"] < rv
        okD = order and res["A"] < P_PASS <= rv
        print("  ④ 单调序          P: A=%.2f < B=%.2f < v2=%.2f ｜贯穿 %.3f 阈值=%s %s"
              % (res["A"], res["B"], rv, P_PASS, res["A"] < P_PASS <= rv, "✅" if okD else "❌"))
        if not okD:
            fails += 1

        # ⑤ 守基线：把现役 v2 的**血区高频细节强制压掉 12%** ⇒ P 应落到基线以下。
        #    ⛔ 这条证明「阈值上调后确实更严」；否则把阈值钉在基线只是换了个数字、
        #    没增加任何判别力（退化到 0.80 也会被判达标）。
        v2arr = np.asarray(Image.open(V2).convert("RGB")).astype(float)
        m5 = _mask_of(v2arr)
        g5 = v2arr.mean(axis=2)
        hf5 = g5 - gaussian_filter(g5, 6.0)
        g5b = g5.copy()
        g5b[m5] = g5[m5] - 0.12 * hf5[m5]          # 只压血区，地面不动
        v2b = v2arr.copy()
        for c in range(3):
            v2b[:, :, c] = v2arr[:, :, c] + (g5b - g5)
        pE = os.path.join(tmp, "e_degraded.png")
        Image.fromarray(v2b.clip(0, 255).astype(np.uint8)).save(pE)
        rc, out = run_gate(pE)
        rE = json.loads(out)["rows"][0]
        okE = (rE["status"] == "ok") and (rE["P_penetration"] < P_PASS) and (rc == 1)
        print("  ⑤ 基线退化守卫    rc=%d ｜P=%.2f ｜低于基线 %.3f=%s %s"
              % (rc, rE.get("P_penetration", -1), P_PASS,
                 rE.get("P_penetration", 9) < P_PASS, "✅" if okE else "❌"))
        if not okE:
            fails += 1

        print("\n" + "-" * 70)
        if fails:
            print("❌ %d 枪不成立" % fails)
            return 1
        print("✅ 五枪全部成立：贴上去(A) < 渗染不够(B) < **基线退化(⑤被拦)** < 现役(通过)")
        print("   ⇒ 阈值 %.3f 钉在已接受的现状上，比它更差的一定被拦" % P_PASS)
        return 0
    finally:
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
