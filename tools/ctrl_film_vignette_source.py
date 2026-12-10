# -*- coding: utf-8 -*-
"""阳性对照：`check_film_vignette_source.py` 是否真能抓到「两侧参数分叉」。

为什么必须有自己的对照
----------------------
本器做的是**源码文本比对**：最容易的失效方式是「解析不到 ⇒ 两边都取 None ⇒
自我相等 ⇒ 恒绿」。所以每条判据都要有一个**能让它变红**的构造样本，且样本必须是
「只改一侧」的最小改动（改两侧等于没改，对照会假绿）。

用例
----
  ① 真文件 ⇒ rc=0
  ② 只改缝侧的 `vignette` 默认值 ⇒ rc=1 且点名 F1
  ③ 只改缝侧的 `u_grain` 下发表达式 ⇒ rc=1 且点名 F2
  ④ 只改缝侧的早退条件（去掉 grain/vignette 那半句）⇒ rc=1 且点名 F3
  ⑤ 把 `u_edge_dx` 从缝 shader 挪进主 shader ⇒ rc=1 且点名 F4／F6
  ⑥ 只改缝 shader 的暗角公式 ⇒ rc=1 且点名 F5
  ⑦ 文件不存在 ⇒ rc=2（盲区，⛔ 不许静默通过）
  ⑧ 删掉 `def film_grain_edge` ⇒ rc=2（解析不出 ⇒ 盲区，⛔ 不许「没解析到就当通过」）

C 组（`stage.rpy` 的 `cg_frame()`，2026-10-29 加 · 主人 m01786 第 C 条）
  ⑨ 只改 `_flat` 那一行 ⇒ rc=1 且点名 C1（缝与内容不同源）
  ⑩ 缝的 `matrixcolor=_flat` 改成就地重算 ⇒ rc=1 且点名 C2（第二个参数源）
  ⑪ 删掉 `film_grain_edge(` ⇒ rc=1 且点名 C3（有一侧没过暗角管线）
  ⑫ `_FRAME_VARIANTS` 里加一个没素材的 variant ⇒ rc=1 且点名 C4（静默回退 crimson）

用法：python tools/ctrl_film_vignette_source.py
退出码：0=对照全过 ｜ 1=有对照失败
"""
import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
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
CHECKER = os.path.join(HERE, "check_film_vignette_source.py")
PY = sys.executable

sys.path.insert(0, HERE)
import check_film_vignette_source as ck      # noqa: E402


def load():
    with io.open(ck.DEFAULT_FILE, encoding="utf-8", newline="") as f:
        return f.read()


def replace_in_block(text, block, old, new, count=1):
    """在 block 的 [start,end) 区间里替换（⛔ 全局替换会同时改到另一侧 ⇒ 对照假绿）。"""
    start, end, body = block
    assert old in body, "夹具锚点不存在：%r" % old
    new_body = body.replace(old, new, count)
    return text[:start] + new_body + text[end:]


def run(text, tmp, name):
    p = os.path.join(tmp, name + ".rpy")
    with io.open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return run_path(p)


def run_stage(stage_text, tmp, name):
    """只换 `--stage`（C 组靶子），`--file` 仍用真文件。"""
    p = os.path.join(tmp, name + "_stage.rpy")
    with io.open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(stage_text)
    return run_path(ck.DEFAULT_FILE, stage=p)


def run_path(path, stage=None):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    cmd = [PY, CHECKER, "--file", path]
    if stage:
        cmd += ["--stage", stage]
    r = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    ok = 0
    fail = []
    tmp = tempfile.mkdtemp(prefix="ctrl_filmsrc_")
    try:
        base = load()

        # ① 真文件 ⇒ rc=0
        rc, out = run_path(ck.DEFAULT_FILE)
        if rc == 0 and "✅" in out:
            ok += 1
        else:
            fail.append("① 真文件未通过 rc=%s out=%r" % (rc, out[-300:]))

        fm = ck.fn_block(base, ck.FN_MAIN)
        fe = ck.fn_block(base, ck.FN_EDGE)
        sm = ck.shader_block(base, ck.SH_MAIN)
        se = ck.shader_block(base, ck.SH_EDGE)

        # ② 只改缝侧 vignette 默认值 ⇒ F1
        t = replace_in_block(base, fe, "vignette = _FILM_VIGNETTE", "vignette = 0.18")
        rc, out = run(t, tmp, "f1")
        if rc == 1 and "F1" in out:
            ok += 1
        else:
            fail.append("② 缝侧默认值分叉未抓到 rc=%s out=%r" % (rc, out[-300:]))

        # ③ 只改缝侧 u_grain 下发表达式 ⇒ F2
        t = replace_in_block(base, fe, "u_grain=float(grain)", "u_grain=0.05")
        rc, out = run(t, tmp, "f2")
        if rc == 1 and "F2" in out:
            ok += 1
        else:
            fail.append("③ 缝侧下发表达式分叉未抓到 rc=%s out=%r" % (rc, out[-300:]))

        # ④ 只改缝侧早退条件 ⇒ F3
        t = replace_in_block(
            base, fe,
            "if not _FILM_ENABLED or (grain <= 0.0 and vignette <= 0.0):",
            "if not _FILM_ENABLED and grain < 0.0:")
        rc, out = run(t, tmp, "f3")
        if rc == 1 and "F3" in out:
            ok += 1
        else:
            fail.append("④ 缝侧开关分叉未抓到 rc=%s out=%r" % (rc, out[-300:]))

        # ⑤ u_edge_dx 挪进主 shader ⇒ F4／F6
        t = replace_in_block(base, se, "        uniform float u_edge_dx;\n", "")
        t = replace_in_block(t, ck.shader_block(t, ck.SH_MAIN),
                            "uniform vec2 u_model_size;",
                            "uniform vec2 u_model_size;\n        uniform float u_edge_dx;")
        rc, out = run(t, tmp, "f4")
        if rc == 1 and ("F4" in out or "F6" in out):
            ok += 1
        else:
            fail.append("⑤ uniform 分叉未抓到 rc=%s out=%r" % (rc, out[-300:]))

        # ⑥ 只改缝 shader 的暗角公式 ⇒ F5
        t = replace_in_block(base, se, "* u_vignette;", "* 0.18;")
        rc, out = run(t, tmp, "f5")
        if rc == 1 and "F5" in out:
            ok += 1
        else:
            fail.append("⑥ 暗角公式分叉未抓到 rc=%s out=%r" % (rc, out[-300:]))

        # ⑦ 文件不存在 ⇒ rc=2
        rc, out = run_path(os.path.join(tmp, "nope.rpy"))
        if rc == 2:
            ok += 1
        else:
            fail.append("⑦ 缺文件未报盲区 rc=%s out=%r" % (rc, out[-300:]))

        # ⑧ 删掉缝函数 ⇒ rc=2（⛔ 不许「解析不到就当通过」）
        t = base[:fe[0]] + base[fe[1]:]
        rc, out = run(t, tmp, "nofn")
        if rc == 2:
            ok += 1
        else:
            fail.append("⑧ 函数缺失未报盲区 rc=%s out=%r" % (rc, out[-300:]))

        # ===== C 组：stage.rpy 的 cg_frame() =====
        with io.open(ck.DEFAULT_STAGE, encoding="utf-8", newline="") as f:
            stage = f.read()
        cg = ck.fn_block(stage, "cg_frame")
        assert cg, "夹具锚点：解析不出 cg_frame()"

        # ⑨ 只改 `_flat` ⇒ C1
        t = replace_in_block(
            stage, cg,
            "_flat = SaturationMatrix(sat) * BrightnessMatrix(bright)",
            "_flat = SaturationMatrix(sat) * BrightnessMatrix(bright * 0.9)")
        rc, out = run_stage(t, tmp, "c1")
        if rc == 1 and "C1" in out:
            ok += 1
        else:
            fail.append("⑨ 缝/内容不同源未抓到 rc=%s out=%r" % (rc, out[-300:]))

        # ⑩ 缝的 matrixcolor 就地重算 ⇒ C2
        t = replace_in_block(
            stage, cg,
            "xysize=(_bw, fg_h), matrixcolor=_flat)",
            "xysize=(_bw, fg_h), matrixcolor=SaturationMatrix(sat) * BrightnessMatrix(bright))")
        rc, out = run_stage(t, tmp, "c2")
        if rc == 1 and "C2" in out:
            ok += 1
        else:
            fail.append("⑩ 缝就地重算未抓到 rc=%s out=%r" % (rc, out[-300:]))

        # ⑪ 删掉 film_grain_edge( ⇒ C3
        t = replace_in_block(stage, cg, "film_grain_edge(", "_seam_frame(")
        rc, out = run_stage(t, tmp, "c3")
        if rc == 1 and "C3" in out:
            ok += 1
        else:
            fail.append("⑪ 缝没过暗角管线未抓到 rc=%s out=%r" % (rc, out[-300:]))

        # ⑫ 加一个没素材的 variant ⇒ C4
        t = stage.replace(
            '_FRAME_VARIANTS = ("crimson", "ash", "gold", "frost", "dusk", "moss", "ember", "ink", "neutral")',
            '_FRAME_VARIANTS = ("crimson", "ash", "gold", "frost", "dusk", "moss", "ember", "ink", "neutral", "novariant")',
            1)
        rc, out = run_stage(t, tmp, "c4")
        if rc == 1 and "C4" in out:
            ok += 1
        else:
            fail.append("⑫ 缺面板素材未抓到 rc=%s out=%r" % (rc, out[-300:]))
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    total = 12
    for f in fail:
        print("❌ " + f)
    print("=" * 60)
    if ok == total:
        print("✅ 阳性对照全部通过（%d/%d）" % (ok, total))
        return 0
    print("❌ 阳性对照未通过 %d/%d" % (ok, total))
    return 1


if __name__ == "__main__":
    sys.exit(main())
