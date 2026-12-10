#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_verify_progress_doc.py —— 阳性对照：`tools/_verify_progress_doc.py`

门禁读什么：
  · `脚本/真相圣经/有翼之暗_真相圣经_开发版.md`（count_lines）
  · `YYZA/game/script/{manor,d8_l4_reveal,d1_arrival,epilogue}.rpy`（count_lines）
  · `YYZA/game/script/**.rpy` ＋ `YYZA/game/systems/**.rpy`（字面 add_clue 扫描 ＋ R 挂点 grep）
  · `YYZA/game/data/{clues,clue_combinations,investigation_sites}.rpy`（注册数／层门／组合／调查通道）
  · `YYZA/game/images|audio`（count_ext；目录缺失 ⇒「缺文件」不计漂移）
  （⚠️ 实读代码里 `DOC` 只被赋值、从未被读 —— 见返回报告的「门禁线索」。）
哪类违规打印哪行：R 系列挂点行号位移 ⇒ `  <tag> ⚠ 漂移 <file>:<基线> → <file>:<实测>`；
  文件缺失 ⇒ `  <tag> ⛔ 基线缺失…`；数字类漂移 ⇒ 表格行 `⚠ 漂移 a→b`；
  末尾 `❌ 核对未通过：N 处漂移`，**rc＝漂移处数**。

阳性对照：给 `YYZA/game/script/d4_sizuma.rpy` 头部插入 1 行
  ⇒ R01/R02（该文件仅此两个挂点）行号各 +1 ⇒ 期望门禁打印两条「⚠ 漂移」并 rc=2。

⚠️ 沙箱只镜像**文本输入**（script/systems 的 .rpy，约 3 MB）；⛔ 不镜像图像/音频
  （`images/spr` 下 267 张 PNG ≈ 305 MB）⇒ 用 `patch_gate` 把两处「只有在有图时才成立」
  的统计改成走门禁自带的「缺文件」分支（`sum([None,…])` 本会 TypeError、
  `os.listdir(images/ui)` 本会 FileNotFoundError，与 bg/cg/audio 的既有处理同待遇）。
  该改写只作用于沙箱副本，与本次注入（R 挂点行号）无关。

⛔ 只改沙箱副本 `_st_ctrl/_verify_progress_doc/`，不触碰真实工程文件。
"""
import contextlib
import glob
import importlib.util
import io
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "_verify_progress_doc.py"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


def _glob(pattern):
    return sorted(_rel(p) for p in glob.glob(os.path.join(ROOT, pattern), recursive=True)
                  if os.path.isfile(p))


FILES = [
    "docs/00_看板与总览/开发进度.md",
    "脚本/真相圣经/有翼之暗_真相圣经_开发版.md",
] + _glob("YYZA/game/script/**/*.rpy") \
  + _glob("YYZA/game/systems/**/*.rpy") + [
    "YYZA/game/data/clues.rpy",
    "YYZA/game/data/clue_combinations.rpy",
    "YYZA/game/data/investigation_sites.rpy",
]

# 🔴 锚点必须与沙箱读法**同一 newline 口径**（2026-10-25 判据 35ua）：
#    `ctrl_gate_common._read` 用 `newline=""`（保留原 CRLF）；此处若省掉 newline=""
#    ⇒ 通用换行把 CRLF 归一成 LF ⇒ 锚点永久「未命中」，而门禁文件只是被别人换过行尾。
with open(os.path.join(ROOT, "tools", GATE), encoding="utf-8", newline="") as _f:
    _S = _f.read()


def _slice(marker_a, marker_b):
    """从真实门禁源码里切出要改的**精确**片段（避免手抄缩进出错）。"""
    i = _S.index(marker_a)
    j = _S.index(marker_b, i) + len(marker_b)
    return _S[i:j]


PATCH_GATE = [
    (_slice("    png = sum([count_ext(", "]) or 0"),
     "    png = None   # [ctrl 沙箱] 图像目录未镜像 ⇒ 走「缺文件」分支"),
    (_slice('sum(1 for n in os.listdir(os.path.join(GAME, "images", "ui"))',
            'if n.startswith("vfx_")), ""))'),
     'None, ""))   # [ctrl 沙箱] images/ui 未镜像'),
]

INJECTIONS = [{
    "rel": "YYZA/game/script/d4_sizuma.rpy",
    "prepend": "# [ctrl 阳性对照] 头部插入 1 行 ⇒ d4_sizuma 全部挂点行号 +1\n",
}]
# ⚠️ 2026-10-13：EXPECT 原写死旧基线行号（1441/1446）⇒ 基线一迁就永久失配。
#    ⇒ 改为「文件名 + 漂移标记」子串（⛔ 不再写死行号），判据 35es② 按标题文本匹配。
EXPECT = [
    "⚠ 漂移 d4_sizuma.rpy:",
    "⚠ 漂移 d4_sizuma.rpy:",
]

JSON_KEYS = ("id", "kind", "file", "doc_line", "real_line")


def _scenario_findings():
    """场景 A（判据 35ss·补4 ①）：把 d4_sizuma 的 mount 基线人为 +1 ⇒ 必须**必然**报漂移，
    且 `_FINDINGS` 条数 == `main()` 返回值（登记表与退出码同源），每条五键齐备。"""
    import importlib.util as _ilu
    spec = _ilu.spec_from_file_location("_vp_target", os.path.join(ROOT, "tools", GATE))
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)          # 入口是 __main__ 判定 ⇒ 只定义、不跑核对
    mod._FINDINGS.clear()
    mod.R_BASELINE = [
        (tag, fname,
         (base + 1) if (kind == "mount" and fname == "d4_sizuma.rpy" and isinstance(base, int)) else base,
         kind)
        for (tag, fname, base, kind) in mod.R_BASELINE
    ]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        n = mod.main()
    got = len(mod._FINDINGS)
    fails = []
    if n < 2:
        fails.append("A 基线 +1 只报 %d 处漂移（d4_sizuma 至少 R01/R02 两处）" % n)
    if got != n:
        fails.append("A 登记表 %d 条 ≠ 退出码 %d（必须同源）" % (got, n))
    hit = [f for f in mod._FINDINGS if f.get("file") == "d4_sizuma.rpy"]
    if not hit:
        fails.append("A 漂移登记里没有 file=d4_sizuma.rpy 的条目")
    bad = [f for f in mod._FINDINGS if not all(k in f for k in JSON_KEYS)]
    if bad:
        fails.append("A 有 %d 条 finding 缺五键之一：%r" % (len(bad), bad[0]))
    print("  A 基线 +1 → 漂移 %d 处｜登记 %d 条｜d4_sizuma 命中 %d｜kind=%s"
          % (n, got, len(hit), "/".join(sorted({f["kind"] for f in mod._FINDINGS})) or "-"))
    return fails


def _scenario_json_stdout():
    """场景 B（判据 35ss·补4 ②）：真仓 `--json` ⇒ stdout 是**单个**可解析 JSON，
    `drifts` == 进程退出码，`len(findings)` == `drifts`，五键齐备，stderr 空（⛔ 别脏管道）。"""
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", GATE), "--json"],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace",
                       # 判据 35hk：spawn python 子进程必须给 UTF-8 环境，否则子进程 stdout 落 GBK
                       env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"))
    out = (r.stdout or "").strip()
    fails = []
    if not out.startswith("{"):
        return ["B stdout 不是单个 JSON：%r" % out[:120]]
    try:
        payload = json.loads(out)
    except Exception as exc:  # noqa: BLE001 —— 对照要报错因，不吞
        return ["B stdout 不是合法 JSON：%s" % exc]
    drifts, findings = payload.get("drifts"), payload.get("findings")
    if drifts != r.returncode:
        fails.append("B drifts=%r ≠ 退出码 %r" % (drifts, r.returncode))
    if not isinstance(findings, list) or len(findings) != drifts:
        fails.append("B findings=%r 与 drifts=%r 不匹配" % (findings, drifts))
    else:
        bad = [f for f in findings if not all(k in f for k in JSON_KEYS)]
        if bad:
            fails.append("B 有 %d 条 finding 缺五键：%r" % (len(bad), bad[0]))
    if (r.stderr or "").strip():
        fails.append("B stderr 非空：%r" % r.stderr.strip()[:120])
    print("  B 真仓 --json → 可解析 ✅｜drifts=%s｜rc=%s｜findings=%s 条｜stderr=%d B"
          % (drifts, r.returncode, len(findings or []), len(r.stderr or "")))
    return fails


def _json_scenarios():
    print("-" * 74)
    print("追加场景（判据 35ss·补4）：`--json` 登记表与 stdout 契约")
    fails = _scenario_findings() + _scenario_json_stdout()
    if fails:
        for f in fails:
            print("❌ " + f)
        print("❌ 追加场景不成立：%d 条" % len(fails))
        return 1
    print("✅ 追加场景全部成立（A 篡改基线必报漂移且登记表同源；B 真仓 --json 单 JSON、drifts==rc）")
    return 0


def _scenario_inflight():
    """场景 C（判据 35wl·补3 · 主人 m03524 第②条）：在途窗口的**注入式双向**。

    要证明三件事：
      ① 判定吃注入 —— 假 `_gi` 说「12 分钟前刚写」⇒ 必须回 `inflight`（可降级）；
      ② 🔴 反向钉 —— 假 `_gi` 说「45 分钟」⇒ 必须回 `stale`（**过窗照旧硬判**，窗口不是豁免）；
      ③ 退化更严 —— 拿不到 helper（`_gi = None`）⇒ 回 `unknown`（硬判），⛔ 不许当干净放行；
      ④ 聚合项不降级 —— `CG 张数` 这类归不到单一文件的项，`_attr_target()` 必须给 None。
    """
    import importlib.util as _ilu
    spec = _ilu.spec_from_file_location("_vp_target_c", os.path.join(ROOT, "tools", GATE))
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)

    fails = []
    if getattr(mod, "INFLIGHT_EXIT", None) != 200:
        fails.append("C INFLIGHT_EXIT 应为 200，实际 %r" % getattr(mod, "INFLIGHT_EXIT", None))
    if not isinstance(getattr(mod, "_INFLIGHT_ROWS", None), list):
        fails.append("C _INFLIGHT_ROWS 不是 list")

    real_gi = getattr(mod, "_gi", None)
    if real_gi is not None:
        st, _age = mod._inflight_of("YYZA/game/script/manor.rpy")
        if st not in ("clean", "inflight", "stale", "unknown"):
            fails.append("C 真机 _inflight_of 返回非法 state=%r" % (st,))
    print("  C1 真机 helper：%s" % ("已接入" if real_gi is not None else "⛔ 未接入（退化硬判）"))

    class _FakeGI:
        def __init__(self, state, age):
            self._s, self._a = state, age

        def inflight_state(self, rel, root=None, minutes=None, now=None, dirty=None):
            return (self._s, self._a)

        def resolve_minutes(self, *a, **k):
            return 30.0

    try:
        mod._gi = _FakeGI("inflight", 12.0)
        st, age = mod._inflight_of("YYZA/game/script/anyone.rpy")
        if (st, age) != ("inflight", 12.0):
            fails.append("C2 注入 inflight/12 分钟 ⇒ 实际 %r（应对 (inflight, 12.0) 降级）" % ((st, age),))
        mod._gi = _FakeGI("stale", 45.0)
        st2, age2 = mod._inflight_of("YYZA/game/script/anyone.rpy")
        if st2 == "inflight":
            fails.append("C3 🔴 反向钉失败：45 分钟仍判 inflight（过窗必须硬判）")
        elif st2 != "stale":
            fails.append("C3 45 分钟应回 stale，实际 %r" % (st2,))
        mod._gi = None
        st3, age3 = mod._inflight_of("YYZA/game/script/anyone.rpy")
        if st3 != "unknown" or age3 is not None:
            fails.append("C4 拿不到 helper 时应回 (unknown, None)，实际 %r" % ((st3, age3),))
        if mod._attr_target("CG 张数") is not None:
            fails.append("C5 聚合项 `CG 张数` 不该有单一文件归属（必须 None ⇒ 硬判）")
    finally:
        mod._gi = real_gi

    if fails:
        for f in fails:
            print("❌ " + f)
        print("❌ 场景 C 不成立：%d 条" % len(fails))
        return 1
    print("  C2–C5 注入双向：12 分钟⇒inflight／45 分钟⇒stale（反向钉）／无 helper⇒unknown／"
          "聚合项⇒None")
    print("✅ 场景 C 成立（在途降级吃注入；过窗与无归属一律硬判）")
    return 0


def _scenario_form3():
    """场景 D（判据 35ve／35ys · 2026-11-01）：U 形态③名单 `FORM3_U_KNOWN` 的**降级牙**。

    背景：U120–U135 走 `add_clue(row["clue"], silent=True)` 变量实参，字面 grep 必漏，
    于是长期以 `⚠ 静态未现 16 条` 出现——**它从不计入 drift**，却每次都被误读成 FAIL。
    11-01 逐条判形态后（16/16 全是形态③）把名单写实并降级为 ℹ。
    🔴 降级必须自带牙，否则「名单」会变成把真漏挂一起静音的洗白后门：

      ① D1 默认名单 ⇒ 必须是 ℹ，且**不得**出现 ⚠（降级生效）；
      ② D2 名单清空 ⇒ 必须回到 ⚠ 并点名 U120（降级不是无条件静音）；
      ③ D3 只挖 U135 ⇒ 必须只点名 U135，**不得**点名 U120（逐条生效，非全有全无）；
      ④ D4 名单本身 ≡ U120–U135 共 16 条（常量和取证结论同源，⛔ 别悄悄加宽）。
    """
    import importlib.util as _ilu
    spec = _ilu.spec_from_file_location("_vp_target_d", os.path.join(ROOT, "tools", GATE))
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)

    fails = []
    known = getattr(mod, "FORM3_U_KNOWN", None)
    if known is None:
        return ["D 门禁没有 FORM3_U_KNOWN（形态③名单缺失 ⇒ 无法降级，也无法自证）"]
    if set(known) != {"U%d" % i for i in range(120, 136)}:
        fails.append("D4 名单应为 U120–U135 共 16 条，实际 %d 条：%s"
                     % (len(known), ",".join(sorted(known))[:120]))

    def _u_lines(m):
        m._FINDINGS.clear()
        m._INFLIGHT_ROWS.clear()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            m.main()
        return [l for l in buf.getvalue().split("\n") if "静态未现" in l and "U 未解之物" in l]

    try:
        d1 = _u_lines(mod)
        if not any("ℹ" in l for l in d1):
            fails.append("D1 默认名单下没有 ℹ 行：%r" % (d1[:1],))
        if any("⚠" in l for l in d1):
            fails.append("D1 默认名单下仍在报 ⚠（降级未生效）：%r" % (d1[:1],))

        mod.FORM3_U_KNOWN = frozenset()
        d2 = _u_lines(mod)
        if not any("⚠" in l for l in d2):
            fails.append("D2 🔴 名单清空后没有 ⚠（降级变成无条件静音＝洗白后门）")
        elif "U120" not in " ".join(d2):
            fails.append("D2 名单清空后 ⚠ 没有点名 U120：%r" % (d2[:1],))

        mod.FORM3_U_KNOWN = frozenset(x for x in known if x != "U135")
        d3 = _u_lines(mod)
        blob = " ".join(d3)
        if "⚠" not in blob or "U135" not in blob:
            fails.append("D3 只挖 U135 时应 ⚠ 并点名 U135：%r" % (d3[:1],))
        elif "U120" in blob:
            fails.append("D3 🔴 只挖 U135 却把 U120 也点名了（名单不分条＝全有全无）")
    finally:
        mod.FORM3_U_KNOWN = known

    print("  D1 默认⇒ℹ 不报⚠｜D2 清空⇒⚠ 点名 U120｜D3 单挖 U135⇒只点名 U135｜D4 名单＝16 条")
    if fails:
        for f in fails:
            print("❌ " + f)
        print("❌ 场景 D 不成立：%d 条" % len(fails))
        return 1
    print("✅ 场景 D 成立（形态③降级逐条生效、表外必报、名单不可悄悄加宽）")
    return 0


if __name__ == "__main__":
    # 🔴 2026-10-12 晚改**差分式**：本门禁的基线 rc ＝ **漂移处数**，而并行会话持续改
    #    `.rpy`（实测 16:00 时 R17／R19／R20／R28 四处已被他人推移）⇒ 若硬要 `base_rc=0`，
    #    本对照会**每天假红**（元门禁第 ⑤ 条随之红），而真实原因与我方无关。
    #    ⇒ `base_rc=None`（接受任意基线 rc）＋ `mut_rc_delta=2`：只问「本门禁对本次注入敏感吗」
    #      —— 注入 1 行 ⇒ 恰好 +2 处漂移 ⇒ Δ 必须 == +2。门禁整体失灵则 Δ=0，**依旧判红**。
    _rc = run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                      base_rc=None, mut_rc_delta=2, patch_gate=PATCH_GATE,
                      note="违规＝R01/R02 挂点行号整体下移 1 行（差分式：Δ 必须 = +2）")
    if _rc != 0:
        sys.exit(_rc)                      # 沙箱场景先判；不成立就别急着跑追加场景
    _rc_json = _json_scenarios()
    _rc_infl = _scenario_inflight()
    _rc_form3 = _scenario_form3()
    sys.exit(_rc_json or _rc_infl or _rc_form3)
