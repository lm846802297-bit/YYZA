#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_bg_visibility.py —— `tools/check_bg_visibility.py` 的**沙箱式阳性对照**

⭐ 判据 35dh④／35ek／35fq①：新检查器必须配阳性对照，证明它「不是沉默通过」。
⭐ 判据 35fq①：对照一律**沙箱式**，真实工程 ⛔ 一个字节不动（本器有 md5 快照校验）。

⭐ 为什么⛔ 不能套用 `ctrl_gate_common.run_control`（判据 35on 的变体）
   `run_control` 的输入模型是**一组文件**；本检查器要的是**整个 `YYZA/game` 目录形态**
   （rglob 扫全部 .rpy ＋ 遍历 `images/bg/` 数在位文件 ＋ 射程自检「盘上 BG >=100」）。
   只镜像 8 个 rpy ⇒ 沙箱里 `images/bg/` 不存在 ⇒ 射程自检先判 0 个 ⇒ 基线假红
   （实测：四条注入全部报「基线不干净 rc=1」）。
   ⇒ 本器自己搭沙箱：**镜像全部 .rpy（7.1 MB / 363 个）＋ BG 用 0 字节同名占位**
     （检查器只判 `os.path.exists`，不读像素 ⇒ 占位足够，省 69 MB IO；判据 35is 精神）。
     沙箱基目录仍走 `ctrl_gate_common.sandbox_base`（判据 35je：必须在 OS 临时目录）。

五条对照（前四条黑盒注入、一次跑器；第五条白盒）：

  ① GATED 判据有牙：`ESTATE_OFFCARD` 的 greenhouse gate `week2`→`always`
     ⇒ `bg_greenhouse` 退化为 LIVE ⇒ GATED 由 3 变 2。
  ② 别名反向解析：把 `bg_cafe` 的唯一 scene 挂点改名
     ⇒ `bg_cafe_day.jpg` 只剩本名（零字面挂点）⇒ 掉 STOCK（2→3）。
  ③ 动态挂点判据：`scene expression get_week2_bg_progressive("bg_rose_pergola")`
     字面化为 `scene bg_rose_pergola_withered_v1`
     ⇒ 另两张变体（drought/v2）不再被消费 ⇒ 掉 STOCK（2→5）。
  ④ 显式声明链：`image bg_ito_room` 回退指向旧图 `bg_room_ito.jpg`
     ⇒ `bg_room_ito_study.jpg` 失去唯一持有者 ⇒ 掉 STOCK（2→3）。
  ⑤ 声明自证循环（判据 35qu 补强 · 主人 2026-10-24 裁定）：往 `images_bg.rpy`
     注入一条**只有 `image` 声明、零消费路径**的探子 `bg_decl_probe`
     （指向已在位的 `bg_room_ito.jpg`）⇒ 该名**必须判 STOCK（未用）**，
     ⛔ 不得因「它被登记过」而判成 LIVE。这就是「有声明＝在用」循环论证的
     机械反例：任何把 `image` 声明当「在用」证据的回归会立刻在此暴露。
  ⑥ UNKNOWN 必须判红（白盒直测 rc）——理由：黑盒造 UNKNOWN 要同时破坏
     「week2 映射 + ESTATE_SCENE_BG + 门控证据」三处才落到该分支，注入面过宽
     反而降低可信度；白盒直接验证「UNKNOWN ⇒ rc=1」这条语义（判据 35pd）。

退出码：0＝六项全过；1＝任一项不符。
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
try:
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")   # 判据 35nn：stdout/stderr 双护栏
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import ROOT, PY, sandbox_base  # noqa: E402
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

GATE = "check_bg_visibility.py"
GAME = os.path.join(ROOT, "YYZA", "game")
SB = os.path.join(sandbox_base(ROOT), "bg_visibility")


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def real_snapshot():
    """真实工程关键输入的 md5 快照（收尾校验「未触碰」用，⛔ 不只口头声明）。"""
    rels = ["YYZA/game/images_bg.rpy", "YYZA/game/systems/week.rpy",
            "YYZA/game/data/estate_map.rpy", "YYZA/game/data/estate_scene.rpy",
            "YYZA/game/systems/estate_explore.rpy", "YYZA/game/script/d1_arrival.rpy",
            "YYZA/game/screens/estate_map_screen.rpy",
            "YYZA/game/script/d8_l4_reveal_ex.rpy"]
    return {r: md5(os.path.join(ROOT, r)) for r in rels if os.path.exists(os.path.join(ROOT, r))}


def build_sandbox():
    """搭沙箱：全部 .rpy 实拷 ＋ BG 目录 0 字节占位 ＋ 检查器与公共模块。"""
    if os.path.isdir(SB):
        cleanup_safe(SB)
    os.makedirs(os.path.join(SB, "tools"))
    n_rpy = 0
    for root, _, files in os.walk(GAME):
        for fn in files:
            if not fn.endswith(".rpy"):
                continue
            src = os.path.join(root, fn)
            rel = os.path.relpath(src, ROOT)
            dst = os.path.join(SB, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            n_rpy += 1
    # BG 占位（检查器只判存在性）
    bgdst = os.path.join(SB, "YYZA", "game", "images", "bg")
    os.makedirs(bgdst, exist_ok=True)
    n_bg = 0
    for fn in os.listdir(os.path.join(GAME, "images", "bg")):
        if fn.lower().rsplit(".", 1)[-1] not in ("jpg", "jpeg", "png", "webp"):
            continue
        open(os.path.join(bgdst, fn), "wb").close()
        n_bg += 1
    shutil.copy2(os.path.join(ROOT, "tools", GATE), os.path.join(SB, "tools", GATE))
    return n_rpy, n_bg


def run_gate(args=None):
    r = subprocess.run([PY, os.path.join(SB, "tools", GATE)] + list(args or []), cwd=SB,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (r.stdout or "") + (r.stderr or ""), r.returncode


def levels_of():
    """沙箱当前分级的 name → level（按名字断言用，⛔ 不用计数——计数会被一升一降抵消）。

    🔴 2026-10-24 教训（case ④）：ito 换图回退时 `bg_room_ito_study` 掉入 STOCK(+1)
       而 `bg_room_ito` 从 STOCK 升为 LIVE(−1) ⇒ 净变化 0 ⇒ 计数断言必然假红。
       ⇒ 凡注入会**同时改变两个方向**的，一律按名字断言。
    """
    out, _rc = run_gate(["--json"])
    try:
        rows = json.loads(out)
    except Exception:
        return {}
    return {r["name"]: r["level"] for r in rows}


def patch(rel, old, new, count=1):
    p = os.path.join(SB, rel)
    t = io.open(p, encoding="utf-8", errors="replace").read()
    c = t.count(old)
    if c != count:
        raise RuntimeError("注入锚点命中 %d 次（期望 %d）：%s ｜ %s" % (c, count, rel, old[:50]))
    io.open(p, "w", encoding="utf-8", errors="replace").write(t.replace(old, new))


def create_0byte(rel):
    """沙箱内造一个 0 字节占位文件（判据 35qu ⑤ 探子：检查器只判存在性，不读像素）。"""
    p = os.path.join(SB, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p):
        open(p, "wb").close()


def counts(out):
    """从输出里抽 LIVE/GATED/STOCK/UNKNOWN 四行读数。"""
    import re
    got = {}
    for key, pat in (("LIVE", r"✅ LIVE 真在用\s+(\d+)"),
                     ("GATED", r"⛔ GATED 门控不可见\s+(\d+)"),
                     ("STOCK", r"🟡 STOCK 在盘未用\s+(\d+)"),
                     ("UNKNOWN", r"❌ UNKNOWN 需人工判读\s+(\d+)")):
        m = re.search(pat, out)
        if m:
            got[key] = int(m.group(1))
    return got


def check_unknown_is_red():
    """白盒：UNKNOWN 必须 rc=1（判据 35pd：留提示级＝假绿）。"""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import check_bg_visibility as V

    fake = [{"name": "bg_fake", "file": "images/bg/bg_fake.jpg", "level": "UNKNOWN",
             "why": "白盒构造", "owners": []}]
    keep = (V.classify, V.collect_files, V.collect_scan_problems)
    try:
        V.classify = lambda: fake
        V.collect_files = lambda: {"bg_%03d" % i: "x%d.jpg" % i for i in range(120)}
        # 隔离扫描面判据：本白盒只测「UNKNOWN 判红」，⛔ 不许 rc 来自真实仓库的扫描面异常
        # （判据 35ek：一枪只打一个靶）。
        V.collect_scan_problems = lambda: []
        argv = sys.argv
        sys.argv = [argv[0]]
        buf = io.StringIO()
        old = sys.stdout
        sys.stdout = buf
        try:
            rc = V.main()
        finally:
            sys.stdout = old
            sys.argv = argv
        out = buf.getvalue()
    finally:
        V.classify, V.collect_files, V.collect_scan_problems = keep
    ok = (rc == 1) and ("UNKNOWN" in out)
    print("  [白盒] UNKNOWN ⇒ rc=%s（期望 1）｜输出含 UNKNOWN=%s ⇒ %s"
          % (rc, "UNKNOWN" in out, "✅" if ok else "❌"))
    return ok


# 每条注入断言的是**相对增量**（delta），⛔ 不是绝对数量。
# 🔴 2026-10-24 教训：首版写死绝对值（STOCK 3/4/2），当天 bg_darkroom 迁库存使基线 2→1，
#   三条全部假红——基线一变、对照就散。改为「注入后 = 基线 + 期望增量」后与仓库状态**解耦**
#   （判据 35mi：对照须与基线脏度解耦；同族 35mh 元门禁恒红）。
CASES = [
    # ① 拆 greenhouse 的 week2 门控 ⇒ GATED 少 1（门控证据被认，反向证 GATED 判据有牙）
    ("① GATED 判据（拆 greenhouse 门控）",
     [("YYZA/game/data/estate_map.rpy",
       '"greenhouse":   {"gate": "week2"', '"greenhouse":   {"gate": "always"')],
     ("GATED", -1)),
    # ② 掐掉 bg_cafe 旧称的全部挂点 ⇒ bg_cafe_day 掉 STOCK，STOCK +1
    ("② 别名反向（掐 bg_cafe 挂点）",
     # ⚠️ 实测：`scene bg_cafe with dissolve` 在 epilogue.rpy 有 4 处 ⇒ count=4
     [("YYZA/game/script/epilogue.rpy", "scene bg_cafe with dissolve",
       "scene bg_cafe_disabled with dissolve", 4)],
     ("STOCK", +1)),
    # ③ 把 progressive 动态调用字面化 ⇒ 未被选中的 2 张变体掉 STOCK，STOCK +2
    ("③ 动态挂点（字面化 rose）",
     [("YYZA/game/script/d1_arrival.rpy",
       # ⚠️ 2026-12-10：剧本已拆成 `$ _visit_bg = get_week2_bg_progressive(...)`
       #    ＋ `scene expression _visit_bg` ⇒ 两行一起换成字面名；只改赋值行会让
       #    v1 也掉 STOCK（+3 而非 +2，实测）——上屏行必须同时字面化。
       '    $ _visit_bg = get_week2_bg_progressive("bg_rose_pergola")\n'
       '    scene expression _visit_bg with dissolve',
       '    $ _visit_bg = "bg_rose_pergola_withered_v1"\n'
       '    scene bg_rose_pergola_withered_v1 with dissolve')],
     ("STOCK", +2)),
    # ④ ito 换图回退到旧图 ⇒ 新图失去唯一持有者，⚠️ 按**名字**断言（见 levels_of docstring）
    ("④ 显式声明链（ito 回退旧图）",
     [("YYZA/game/images_bg.rpy",
       'image bg_ito_room = "images/bg/bg_room_ito_study.jpg"',
       'image bg_ito_room = "images/bg/bg_room_ito.jpg"')],
     ("NAME", "bg_room_ito_study", "STOCK")),
    # ⑤ 声明自证循环（判据 35qu）：注入「只有 image 声明、零消费路径」的**独立探子文件**
    #   bg_decl_probe.jpg ⇒ 该名必须判 STOCK（未用），⛔ 不得因「被登记过」而判 LIVE。
    #   ⚠️ 探子须是**自己的文件**（而非指向 bg_room_ito.jpg）：`levels_of()` 按文件主干
    #   取键，指向既有文件的探子名不会成为键 ⇒ 断言落空（判据 35qk 一族：先自试再上判据）。
    ("⑤ 声明自证循环（探子 bg_decl_probe）",
     [("CREATE", "YYZA/game/images/bg/bg_decl_probe.jpg"),
      ("YYZA/game/images_bg.rpy",
       'image bg_room_ito = "images/bg/bg_room_ito.jpg"',
       'image bg_room_ito = "images/bg/bg_room_ito.jpg"\n'
       '# 阳性对照探子：只有声明、零 scene/show/add/ESTATE_SCENE_BG/动态消费 ⇒ 必判 STOCK\n'
       'image bg_decl_probe = "images/bg/bg_decl_probe.jpg"')],
     ("NAME", "bg_decl_probe", "STOCK")),
    # ⑥ 判据 29ey·补4 ①：把 greenhouse 的 `"gate"` 键名写坏（week2→gated）
    #   ⇒ 宽松跨行正则少抽 1 条（6→5），块切分第二路仍是 6 ⇒ **条目数对账必须红**。
    #   ⚠️ 同时钉住「静默判 LIVE」的后果：greenhouse 掉出 offcard ⇒ `offcard.get(pid,"always")`
    #   取默认值 ⇒ bg_greenhouse 本名由 GATED 变 LIVE（GATED 3→2），但**无红无异常**——
    #   这正是加这条判据的理由（判据 35jg：注入必须打出它该打的后果）。
    ("⑥ 条目数对账（拆 greenhouse 的 gate 键名）",
     [("YYZA/game/data/estate_map.rpy",
       '"greenhouse":   {"gate": "week2"', '"greenhouse":   {"gated": "week2"')],
     ("SCAN", "ESTATE_OFFCARD 条目数对账", ("GATED", -1))),
    # ⑦ 判据 29ey·补4 ③：往 ESTATE_SCENE_BG 塞一个**卡片窗和 OFFCARD 都没有**的地点
    #   ⇒ 该地点底图无条件判 LIVE（孤儿）⇒ 同源判据必须红。
    ("⑦ pid 同源（scene_bg 塞孤儿 backstairs）",
     [("YYZA/game/data/estate_scene.rpy",
       '    "hall":         "bg_hall",',
       '    "hall":         "bg_hall",\n    "backstairs":   "bg_hall",')],
     ("SCAN", "既不在卡片窗也不在 ESTATE_OFFCARD")),
    # ⑧ 判据 29ey·补4 ②：gate 值域写坏（always→alway）
    #   ⚠️ 这条**不影响条目数**（正则照样抽到 6 条）⇒ 检验「值域」是否是独立的一条牙
    #   （判据：字符集／条目数／值域是三条互补判据，对照要各打一枪）。
    ("⑧ gate 值域（hall always→alway）",
     [("YYZA/game/data/estate_map.rpy",
       '"hall":         {"gate": "always"', '"hall":         {"gate": "alway"')],
     ("SCAN", "∉")),
]


def main():
    print("=" * 92)
    print("ctrl_bg_visibility —— 阳性对照（沙箱式 · 真实工程 md5 快照校验）")
    print("=" * 92)
    snap = real_snapshot()
    results = []
    try:
        n_rpy, n_bg = build_sandbox()
        print("沙箱就绪：%s（.rpy %d 个实拷 ＋ BG 占位 %d 个）" % (SB, n_rpy, n_bg))

        out, rc = run_gate()
        base = counts(out)
        base_ok = (rc == 0 and base.get("UNKNOWN") == 0
                   and base.get("LIVE", 0) > 100 and base.get("GATED") == 3)
        print("基线：rc=%d 读数=%s ⇒ %s" % (rc, base, "✅" if base_ok else "❌"))
        if not base_ok:
            for ln in out.splitlines():
                if ln.strip().startswith(("❌", "⛔", "🟡")):
                    print("   %s" % ln.strip()[:100])
            print()
            print("❌ 基线不干净 ⇒ 对照无法进行")
            return 1
        results.append(("基线可解释", True))

        print()
        for name, injections, spec in CASES:
            build_sandbox()                     # 每条注入前重建，⛔ 不叠加上一轮污染
            for inj in injections:
                if inj[0] == "CREATE":
                    create_0byte(inj[1])        # ⑤ 探子：先造独立 0 字节占位文件
                else:
                    patch(*inj)
            if isinstance(spec, tuple) and spec[0] == "NAME":
                # 按名字断言：该资产等级必须变成期望值
                _kind, target, want_lv = spec
                lv = levels_of()
                got_lv = lv.get(target, "(缺失)")
                ok = got_lv == want_lv
                print("  %s %-30s `%s`: %s（期望 %s）"
                      % ("✅" if ok else "❌", name, target, got_lv, want_lv))
            elif isinstance(spec, tuple) and spec[0] == "SCAN":
                # 扫描面异常断言（判据 29ey·补4）：rc≠0 ＋ 输出含指定判据文字。
                # ⚠️ 同时要求 UNKNOWN==0 —— 否则 rc≠0 可能来自无关的 UNKNOWN，
                #   本条对照就变成「借别人的红」= 假绿（判据 35ek：每枪只打自那条）。
                mark = spec[1]
                out, rc = run_gate()
                got = counts(out)
                ok = (rc != 0) and (mark in out) and got.get("UNKNOWN", 0) == 0
                extra = ""
                if len(spec) > 2:
                    key, delta = spec[2]
                    want = base.get(key, 0) + delta
                    ok = ok and got.get(key) == want
                    extra = "｜%s %d（期望 %d，静默判 LIVE 的后果）" % (key, got.get(key, -1), want)
                print("  %s %-30s rc=%d（期望 ≠0）｜命中「%s」=%s｜UNKNOWN=%d%s"
                      % ("✅" if ok else "❌", name, rc, mark, mark in out,
                         got.get("UNKNOWN", -1), extra))
            else:
                key, delta = spec
                out, rc = run_gate()
                got = counts(out)
                base_v = base.get(key, 0)
                want = base_v + delta           # 相对增量，⛔ 不用绝对值（35mi）
                ok = got.get(key) == want
                print("  %s %-30s %s: %d（基线 %d %+d = %d）｜rc=%d"
                      % ("✅" if ok else "❌", name, key, got.get(key, -1),
                         base_v, delta, want, rc))
            results.append((name, ok))
    finally:
        cleanup_safe(SB)
    print()
    print("-" * 92)
    print("白盒：UNKNOWN 必须判红（判据 35pd）")
    ok_u = check_unknown_is_red()
    results.append(("⑨ UNKNOWN 判红（白盒）", ok_u))

    # 真实工程零改动校验（⛔ 不只口头声明）
    after = real_snapshot()
    drift = [r for r in snap if snap[r] != after.get(r)]
    print()
    print("真实工程快照校验：%d 个输入 %s"
          % (len(snap), "✅ 零改动" if not drift else "❌ 有改动 %s" % drift))
    if drift:
        results.append(("真实工程零改动", False))

    print()
    print("=" * 92)
    for n, ok in results:
        print("  %s %s" % ("✅" if ok else "❌", n))
    bad = [n for n, ok in results if not ok]
    if bad:
        print()
        print("❌ %d 项未通过 ⇒ 对照失败" % len(bad))
        return 1
    print()
    print("✅ 全通过：基线可解释 ＋ %d 条注入各按期望转红（其中 ⑥⑦⑧ 打新增的扫描面判据）"
          " ＋ UNKNOWN 白盒判红 ＋ 零改动" % len(CASES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
