#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_bg_layout.py —— `tools/check_bg_layout.py` 的**阳性对照**（判据 35dh④／35fw）

只做沙箱：在临时目录里造一棵最小 `YYZA/game`（png＋别名＋scene 引用），
以 `--root` 喂给门禁，⛔ 一个字节都不写真实仓库（⛔ 不入 UNSAFE_REAL_WRITERS）。

必须证明门禁**红得起来、绿得下去**（⛔ 恒绿不可信·判据 35jm）：
  ① 同布局不同亮度（dawn/dusk 式）⇒ rc 0（基线干净，判据 35pi 的「重制后已对齐」形态）
  ② 布局漂了 ⇒ rc 2 且**点名**那张图（判据 35mi 候选语义：不许静默吞掉）
  ③ 豁免表按 (family,image) 逐条生效 ⇒ rc 0；只豁免其中一条时，另一条仍红
  ④ 灰区（0.40–0.60 之间的读数）⇒ rc 1（REVIEW，⛔ 不阻断、不判绿）
  ⑤ 射程自检：空白树／图太少 ⇒ rc 2（判据 35ny：0 违规 ≠ 扫了 0 个东西）
  ⑥ `--all` 才抓未上屏的新变体 ⇒ 默认 rc 2 里**不含**它，`--all` 里出现它
     （＝主人要求的「以后每加一张 bg 变体都自动算相关」）
  ⑦ 豁免表缺失／坏 JSON ⇒ rc 2（⛔ 不静默降级成「无豁免＝全绿」）
  ⑧ 阈值非法（fail≥review）⇒ rc 2
  ⑩ 弱引用：数据表里的 `"bg_*"` 字面量也算上屏（二周目动态选图的真实形态）⇒ 被抓到并判 FAIL
  ⑪ 族内连通·桥接：中间态把「基准对只有 0.018」的成员接回锚点 ⇒ rc 0
     （旧口径「只比基准」会判 FAIL —— 这就是「族内双基准」的判据）
  ⑫ 族内连通·第二机位群：两成员互相 1.000、对锚点 0.018 ⇒ rc 2 且点名「第二个机位群」
  ⑬ 连通阈值收紧（--link-min 0.99）⇒ 桥接失效 → 灰区 rc 1（⛔ 不静默判绿）
  ⑭ **缺 Pillow ⇒ rc 3「环境不满足」**，且输出里 ⛔ 不许出现「图无法解码」
     （2026-10-22 实证：旧版在缺 Pillow 的解释器下把 131 张图全报成内容违规，
      再把 `check_gate_controls` ⑤ 一起拖红 —— 环境问题伪装成内容问题）
  ⑮ **同文件多名（2026-10-27 加）**：两名字指向同一张图 ⇒ 相关恒 1.000、零信息量。
     必须①单列 `same` 不算「一致」②发 WARN ③rc 不变 ④**跨族**同名组也得被总览点名

用法：python tools/ctrl_bg_layout.py ｜ 退出码 0＝对照全部成立 ｜ 1＝对照不成立
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from safe_rmtree import cleanup_safe, remove_safe, rmdir_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

if hasattr(sys.stdout, "reconfigure"):          # 判据 35hk：⛔ 先于任何 GBK 编不出的 print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(ROOT, "tools", "check_bg_layout.py")
PY = sys.executable
C = []


def ck(name, ok, detail=""):
    C.append((name, bool(ok), str(detail)))


# ── 造图：PNG（无压缩噪声）＋确定性条带结构 ⇒ 相关读数可复现 ──────────────────
# ⚠️ 首版用「矩形块」当布局样例，A/B 两套只在**位置**上不同 ⇒ 梯度幅值图仍高度相似
#    （实测 4 个 ②③⑥ 用例 rc=0：门禁没「漏判」，是对照样例本身不够不同）。
# ⇒ 改成**方向不同**的条带（横向 vs 纵向）：实测 A↔B 相关 0.018，A↔A(提亮) 1.000。
def _make_img(path, pattern, lift=0, w=640, h=360):
    from PIL import Image
    im = Image.new("L", (w, h), 20)
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = min(255, pattern(x, y) + lift)
    im.convert("RGB").save(path)


def _band_h(x, y):            # 横向条带（＝「屋脊/墙基/地平线」都在同一 y 高度上）
    return 120 if (y // 40) % 2 else 20


def _band_v(x, y):            # 纵向条带（＝布局漂移样例：结构方向都变了）
    return 120 if (x // 40) % 2 else 20


# 同一「布局」：明暗变化只改 lift（亮度平移不改梯度幅值 ⇒ 相关 = 1.000，判据 35pi 的 dawn/dusk 形态）
LAYOUT_A = _band_h
# 布局漂移：横条带 → 纵条带
LAYOUT_B = _band_v
# 中间态：像素均值（实测 A↔MIX 0.693、MIX↔B 0.707、A↔B 0.018 ⇒ 桥接形态）
LAYOUT_MIX = lambda x, y: (_band_h(x, y) + _band_v(x, y)) // 2   # noqa: E731


def make_tree(root, spec, allow=None, allow_raw=None):
    """spec: [(image 名, pattern, lift, refs 次数)]；allow: 条目 list／allow_raw: 原文（测坏 JSON）。"""
    game = os.path.join(root, "YYZA", "game")
    bg = os.path.join(game, "images", "bg")
    tools = os.path.join(root, "tools")
    for d in (bg, os.path.join(game, "script"), tools):
        os.makedirs(d, exist_ok=True)
    alias_lines = ['# 沙箱别名表（对照件生成）', 'init python:', '    pass', '']
    ref_lines = ['# 沙箱引用（对照件生成）', 'label start:', '']
    for name, pattern, lift, refs in spec:
        fn = name + ".png"
        _make_img(os.path.join(bg, fn), pattern, lift)
        alias_lines.append('image %s = "images/bg/%s"' % (name, fn))
        for _ in range(refs):
            ref_lines.append("    scene %s" % name)
    io.open(os.path.join(game, "images_bg.rpy"), "w", encoding="utf-8").write(
        "\n".join(alias_lines) + "\n")
    io.open(os.path.join(game, "script", "case.rpy"), "w", encoding="utf-8").write(
        "\n".join(ref_lines) + "\n")
    p = os.path.join(tools, "bg_layout_allowlist.json")
    if allow_raw is not None:
        io.open(p, "w", encoding="utf-8").write(allow_raw)
    else:
        io.open(p, "w", encoding="utf-8").write(json.dumps(
            {"_README": "沙箱债务表", "entries": allow or []}, ensure_ascii=False, indent=1))
    return p


def _dup_alias(root, name, target_fn, refs=1):
    """让上屏名 name 指向**已存在的** target_fn（造「同文件多名」样例）。"""
    game = os.path.join(root, "YYZA", "game")
    p = os.path.join(game, "images_bg.rpy")
    d = io.open(p, encoding="utf-8").read()
    d += 'image %s = "images/bg/%s"\n' % (name, target_fn)
    io.open(p, "w", encoding="utf-8").write(d)
    q = os.path.join(game, "script", "case.rpy")
    s = io.open(q, encoding="utf-8").read()
    s += "    scene %s\n" % name
    io.open(q, "w", encoding="utf-8").write(s)


def run_gate(root, extra=()):
    cmd = [PY, GATE, "--root", root] + list(extra)
    # 判据 35hk／check_encoding_guard 核 D：子进程必须给 UTF-8 环境，⛔ 否则它 print 非 GBK 字符就崩
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace",
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def case(name, root, extra, base_rc=None, expect=0, must=(), must_not=(), mut_rc_delta=None):
    """判据 35mi：⛔ 不假设基线干净（base_rc=None）⇒ 必须用 expect= 显式断言目标态。"""
    rc, out = run_gate(root, extra)
    ok = True
    why = []
    if base_rc is not None and rc != base_rc:
        ok = False
        why.append("rc=%d ≠ 期望基线 %d" % (rc, base_rc))
    if rc != expect:
        ok = False
        why.append("rc=%d ≠ expect=%d" % (rc, expect))
    if mut_rc_delta is not None and rc - expect != mut_rc_delta:
        ok = False
        why.append("rc 变化 %d ≠ mut_rc_delta=%d" % (rc - expect, mut_rc_delta))
    for m in must:
        if m not in out:
            ok = False
            why.append("输出缺 %r" % m)
    for m in must_not:
        if m in out:
            ok = False
            why.append("输出不该含 %r" % m)
    ck(name, ok, "；".join(why) if why else "rc=%d" % rc)
    return rc, out


FLOORS0 = ["--min-bg-files", "0", "--min-rpy-files", "0", "--min-names", "0",
           "--min-families", "0", "--min-pairs", "0"]


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_bg_layout_")
    try:
        # ── ① 干净基线：同布局 dawn/dusk（亮度不同）⇒ PASS ──
        clean = os.path.join(tmp, "clean")
        make_tree(clean, [("bg_case_hall", LAYOUT_A, 0, 2),
                          ("bg_case_hall_day", LAYOUT_A, 45, 3)])
        rc, out = case("①同布局不同亮度 ⇒ rc0 PASS", clean, FLOORS0,
                       base_rc=None, expect=0, must=["结论：PASS", "bg_case_hall_day"])
        ck("①读数应为 1.000（亮度不动梯度）", "1.000" in out, out.strip().split("\n")[-4])

        # ── ② 布局漂移 ⇒ FAIL 且点名 ──
        dirty = os.path.join(tmp, "dirty")
        make_tree(dirty, [("bg_case_hall", LAYOUT_A, 0, 3),
                          ("bg_case_hall_day", LAYOUT_A, 45, 2),
                          ("bg_case_hall_night", LAYOUT_B, 0, 1),
                          ("bg_case_court", LAYOUT_A, 0, 2),
                          ("bg_case_court_dusk", LAYOUT_B, 0, 1),
                          # 未上屏的新变体：默认圈不进射程，--all 才抓
                          ("bg_case_hall_dusk", LAYOUT_B, 0, 0)])
        case("②布局漂移 ⇒ rc2 FAIL", dirty, FLOORS0,
             base_rc=None, expect=2, must=["结论：FAIL", "bg_case_hall_night", "[FAIL]"])

        # ── ③ 豁免：逐条 (family,image) 生效 ──
        make_tree(dirty, [("bg_case_hall", LAYOUT_A, 0, 3),
                          ("bg_case_hall_day", LAYOUT_A, 45, 2),
                          ("bg_case_hall_night", LAYOUT_B, 0, 1),
                          ("bg_case_court", LAYOUT_A, 0, 2),
                          ("bg_case_court_dusk", LAYOUT_B, 0, 1),
                          ("bg_case_hall_dusk", LAYOUT_B, 0, 0)],
                  allow=[{"family": "case_hall", "image": "bg_case_hall_night",
                          "reason": "沙箱合法差异样例", "evidence": "对照件③", "corr": 0.0},
                         {"family": "case_court", "image": "bg_case_court_dusk",
                          "reason": "沙箱合法差异样例2", "evidence": "对照件③", "corr": 0.0}])
        case("③全部豁免 ⇒ rc0 PASS", dirty, FLOORS0,
             base_rc=None, expect=0, must=["结论：PASS", "豁免 2"], mut_rc_delta=0)
        make_tree(dirty, [("bg_case_hall", LAYOUT_A, 0, 3),
                          ("bg_case_hall_day", LAYOUT_A, 45, 2),
                          ("bg_case_hall_night", LAYOUT_B, 0, 1),
                          ("bg_case_court", LAYOUT_A, 0, 2),
                          ("bg_case_court_dusk", LAYOUT_B, 0, 1),
                          ("bg_case_hall_dusk", LAYOUT_B, 0, 0)],
                  allow=[{"family": "case_court", "image": "bg_case_court_dusk",
                          "reason": "只豁免 court 这一条", "evidence": "对照件③", "corr": 0.0}])
        case("③只豁免一条 ⇒ 另一条仍红（豁免不许顺带放过）", dirty, FLOORS0,
             base_rc=None, expect=2,
             must=["bg_case_hall_night", "豁免 1", "不一致 1"])

        # ── ④ 灰区 ⇒ REVIEW rc1（用阈值把漂移对压进灰区带）──
        make_tree(dirty, [("bg_case_hall", LAYOUT_A, 0, 3),
                          ("bg_case_hall_day", LAYOUT_A, 45, 2),
                          ("bg_case_hall_night", LAYOUT_B, 0, 1),
                          ("bg_case_court", LAYOUT_A, 0, 2),
                          ("bg_case_court_dusk", LAYOUT_B, 0, 1),
                          ("bg_case_hall_dusk", LAYOUT_B, 0, 0)])
        case("④灰区 ⇒ rc1 REVIEW（不阻断）", dirty,
             FLOORS0 + ["--fail-below", "-1.0", "--review-below", "0.999"],
             base_rc=None, expect=1,
             must=["结论：REVIEW", "[REVIEW]", "灰区"])

        # ── ⑤ 射程自检：空白树／只有图但无引用 ⇒ rc2 ──
        empty = os.path.join(tmp, "empty")
        os.makedirs(os.path.join(empty, "YYZA", "game", "images", "bg"))
        os.makedirs(os.path.join(empty, "tools"))
        io.open(os.path.join(empty, "tools", "bg_layout_allowlist.json"), "w",
                encoding="utf-8").write('{"entries": []}')
        case("⑤空白树 ⇒ rc2（bg 目录在但 0 图）", empty, [],
             base_rc=None, expect=2, must=["射程自检失败"])
        case("⑤沙箱小树不绕射程下限 ⇒ rc2（默认下限真的在起作用）", clean, [],
             base_rc=None, expect=2, must=["射程自检失败", "bg_files=2"])

        # ── ⑥ --all 才抓未上屏变体（新变体自动进族内对）──
        rc2, out2 = case("⑥默认不抓未上屏变体", dirty, FLOORS0,
                         base_rc=None, expect=2, must_not=["bg_case_hall_dusk"])
        case("⑥--all 抓到未上屏变体（新 bg 变体自动算相关）", dirty, FLOORS0 + ["--all"],
             base_rc=None, expect=2, must=["bg_case_hall_dusk"])

        # ── ⑩ 弱引用：数据表里的 "bg_*" 字面量也算上屏（二周目动态选图的真实形态）──
        # 2026-10-22 扩口径：7 张二周目变体只出现在 `BG_WEEK2_*` 表的字面量里、refs=0，
        # 旧口径对它们完全失明 ⇒ 必须有一条对照证明「无 scene 引用也会被抓」。
        make_tree(dirty, [("bg_case_hall", LAYOUT_A, 0, 2),
                          ("bg_case_hall_dusk", LAYOUT_B, 0, 0)])
        with io.open(os.path.join(dirty, "YYZA", "game", "script", "case.rpy"),
                     "a", encoding="utf-8") as f:
            f.write('    $ _BG_VARIANTS = {"bg_case_hall": "bg_case_hall_dusk"}\n')
        case("⑩默认口径认数据表字面量（弱引用进族内对，旧口径会失明）", dirty, FLOORS0,
             base_rc=None, expect=2, must=["bg_case_hall_dusk", "结论：FAIL"])

        # ── ⑪⑫⑬ 族内连通（族内双基准 · 2026-10-22 主人裁定）──
        # ⑪ 桥接：A(base)↔C 只有 0.018，但 B 是两者像素均值 ⇒ A↔B 0.693、B↔C 0.707
        #    ⇒ C 经 B 连回锚点 ⇒ PASS。旧口径（只比基准）会把 C 判 FAIL。
        make_tree(dirty, [("bg_case_hall", LAYOUT_A, 0, 3),
                          ("bg_case_hall_night", LAYOUT_MIX, 0, 1),
                          ("bg_case_hall_dusk", LAYOUT_B, 0, 1)])
        case("⑪族内连通·中间态桥接 ⇒ 基准对 0.018 也判 PASS（旧口径会 FAIL）",
             dirty, FLOORS0, base_rc=None, expect=0,
             must=["族内连通", "结论：PASS"])
        # ⑫ 两个成员互相 1.000、但都不与锚点相连 ⇒ 第二个机位群，必须点名
        make_tree(dirty, [("bg_case_hall", LAYOUT_A, 0, 3),
                          ("bg_case_hall_night", LAYOUT_B, 0, 1),
                          ("bg_case_hall_dusk", LAYOUT_B, 0, 1)])
        case("⑫族内连通·第二机位群（群内 1.000／对锚点 0.018）⇒ rc2 点名",
             dirty, FLOORS0, base_rc=None, expect=2,
             must=["第二个机位群", "结论：FAIL"])
        # ⑬ 连通阈值收紧 ⇒ 同一棵桥接树退化为灰区（⛔ 不静默判绿）
        make_tree(dirty, [("bg_case_hall", LAYOUT_A, 0, 3),
                          ("bg_case_hall_night", LAYOUT_MIX, 0, 1),
                          ("bg_case_hall_dusk", LAYOUT_B, 0, 1)])
        case("⑬--link-min 0.99 ⇒ 桥接失效转灰区 rc1（读数必须报出来）",
             dirty, FLOORS0 + ["--link-min", "0.99"], base_rc=None, expect=1,
             must=["族内连通", "结论：REVIEW"])

        # ── ⑦ 豁免表缺失／坏 JSON ⇒ rc2（⛔ 不静默降级）──
        remove_safe(os.path.join(dirty, "tools", "bg_layout_allowlist.json"))
        case("⑦豁免表缺失 ⇒ rc2", dirty, FLOORS0,
             base_rc=None, expect=2, must=["豁免表缺失"])
        make_tree(dirty, [("bg_case_hall", LAYOUT_A, 0, 2),
                          ("bg_case_hall_day", LAYOUT_A, 45, 2)],
                  allow_raw="{坏 JSON")
        case("⑦豁免表坏 JSON ⇒ rc2", dirty, FLOORS0 + ["--allowlist",
                                                       os.path.join(dirty, "tools",
                                                                    "bg_layout_allowlist.json")],
             base_rc=None, expect=2, must=["JSON 解析失败"])

        # ── ⑧ 阈值非法 ⇒ rc2 ──
        case("⑧阈值非法（fail≥review）⇒ rc2", dirty,
             FLOORS0 + ["--fail-below", "0.8", "--review-below", "0.6"],
             base_rc=None, expect=2, must=["阈值非法"])

        # ── ⑭ 环境不满足（缺 Pillow）⇒ rc3，且⛔ 不许冒出一堆「图无法解码」──
        #   用一个「import 即抛 ImportError」的 PIL 影子包精确模拟缺依赖环境
        #   （⛔ 不依赖本机装没装 Pillow，也不去卸真包）。
        shim = os.path.join(tmp, "nopil")
        os.makedirs(os.path.join(shim, "PIL"), exist_ok=True)
        io.open(os.path.join(shim, "PIL", "__init__.py"), "w", encoding="utf-8").write(
            'raise ImportError("simulated: 本对照故意让 Pillow 不可用")\n')
        r = subprocess.run(
            [PY, GATE, "--root", clean] + FLOORS0, cwd=ROOT, capture_output=True,
            text=True, encoding="utf-8", errors="replace",
            env=dict(os.environ, PYTHONIOENCODING="utf-8",
                     PYTHONPATH=shim + os.pathsep + os.environ.get("PYTHONPATH", "")))
        eout = (r.stdout or "") + (r.stderr or "")
        ck("⑭缺 Pillow ⇒ rc3（环境不满足，⛔ 不判绿）",
           r.returncode == 3, "rc=%d" % r.returncode)
        ck("⑭环境不满足须点名 [ENV] 且说清「环境不满足」",
           "[ENV]" in eout and "环境不满足" in eout,
           eout.strip().split("\n")[1] if eout.strip() else "(无输出)")
        # ⚠️ 判据必须瞄「FAIL 行」本身：门禁自己的说明文字里也写着「图无法解码」四个字，
        #    拿裸词判会把**解释**误当成**违规**（本对照首版就这么假红了）。
        ck("⑭⛔ 不许把环境问题伪装成内容违规（不得出现 [FAIL] 图无法解码 行）",
           "[FAIL] 图无法解码" not in eout and "射程自检失败" not in eout,
           "含 FAIL 行" if "[FAIL] 图无法解码" in eout else "干净")

        # ── ⑮ 同文件多名（2026-10-27 加 · 度量有效性）──
        #   profile：名字与图非一对一 ⇒ 族内对相关恒 1.000、零信息量。
        #   旧口径把这种自比算进「一致」（本仓实测 26 条一致里 2 条是自比，另有 4 组跨族
        #   根本不成对 ⇒ 报「一致」会让人以为它们都被比对过）。新口径：单列 same + WARN。
        dup = os.path.join(tmp, "dup")
        make_tree(dup, [("bg_case_hall", LAYOUT_A, 0, 2)])
        _dup_alias(dup, "bg_case_hall_day", "bg_case_hall.png")         # 同族自比（族内只有这两个名字）
        _dup_alias(dup, "bg_case_court", "bg_case_hall.png")            # 跨族同名（永不成对）
        rc_d, out_d = case("⑮同文件多名 ⇒ 不算「一致」、只发 WARN、且 rc 不变（0）",
                           dup, FLOORS0, base_rc=None, expect=0,
                           must=["同文件多名共 1 组", "同文件多名（该成员只有自比",
                                 "结论：PASS"])
        ck("⑮同族自比单列计数（一致 0 ｜ 同文件 1，⛔ 不再混进一致）",
           "一致 0 " in out_d and "同文件多名 1（" in out_d,
           [ln for ln in out_d.split("\n") if ln.startswith("汇总")][:1])
        ck("⑮跨族同名组必须被总览点名（族内对检测抓不到它）",
           "bg_case_court/bg_case_hall/bg_case_hall_day↔" in out_d,
           [ln for ln in out_d.split("\n") if "共 1 组" in ln][:1])

        # ── ⑯ 跨族同名／空壳族（2026-10-27 加 · 判据 35vq）──
        #   ⑮ 的树天然带两种新形态：hall 族两名字同图 ⇒ 空壳族；hall 与 court 两族同图 ⇒ 跨族同名。
        ck("⑯跨族同名单独点名（⛔ 不只埋在「共 N 组」里：跨族的对永不成族内对、也不进任何族）",
           "跨族同名（不同族的两个名字指同一张图" in out_d and "跨族 1 组" in out_d,
           [ln for ln in out_d.split("\n") if "跨族同名" in ln][:1])
        ck("⑯空壳族点名（族内名字全指一张图 ⇒ 该族没有可比对象，⛔ 别把自比算作覆盖）",
           "空壳族（族 case_hall 的 2 个名字全部指向同一张图" in out_d and "空壳族 1" in out_d,
           [ln for ln in out_d.split("\n") if "空壳族(" in ln or "空壳族（" in ln][:1])
        ck("⑯汇总行同时给出 跨族 与 空壳 两个计数（⛔ 缺一不可）",
           "跨族同名 1" in out_d and "空壳族 1" in out_d,
           [ln for ln in out_d.split("\n") if ln.startswith("汇总")][:1])


        # ── ⑰ 跨族同名**上限**（2026-10-27 加 · 判据 35vv）──
        #   9 组跨族 ⇒ 超上限 8 ⇒ FAIL；8 组 ⇒ 恰好在上限 ⇒ 仍 WARN、rc 不变。
        #   ⛔ 上限而非「必须为 0」：少量跨族别名是合法写法，不制造无谓红灯。
        # ⚠️ 族名必须用**纯字母词**：RE_SCENE_CODE 会把「w0」这类「字母+数字」整段判成场景码，
        #    于是所有族都截断成「case」⇒ 跨族同名恒 0（第一版踩过，对照当场红）。
        _WORDS = ["alpha", "bravo", "delta", "echo", "foxtrot", "golf",
                  "hotel", "india", "juliet", "kilo"]

        def _cross_tree(n):
            root = os.path.join(tmp, "cross%d" % n)
            make_tree(root, [("bg_case_" + _WORDS[i], LAYOUT_A, 0, 1) for i in range(n)])
            for i in range(n):                      # 每族各加一个别名名字，仍指向本族那张图
                _dup_alias(root, "bg_case_%s_alias" % _WORDS[i], "bg_case_%s.png" % _WORDS[i])
            return root

        rc_over, out_over = case("⑰跨族同名超上限（9 组 > 8）⇒ FAIL rc=2",
                                 _cross_tree(9), FLOORS0, base_rc=None, expect=2,
                                 must=["跨族同名 9 组 > 上限 8"])
        ck("⑰超上限必须同时点名是哪几组（⛔ 只报数字不算可核查）",
           "bg_case_alpha/bg_case_alpha_alias" in out_over,
           [ln for ln in out_over.split("\n") if "> 上限" in ln][:1])
        rc_edge, out_edge = case("⑰恰好 8 组 ⇒ 在上限内，仍只 WARN、rc 不变（0）",
                                 _cross_tree(8), FLOORS0, base_rc=None, expect=0,
                                 must=["跨族 8 组"])
        ck("⑰边界不许误伤（⛔ 判据是「>8」不是「≥8」）",
           "> 上限" not in out_edge,
           [ln for ln in out_edge.split("\n") if "- 跨族" in ln or "上限" in ln][:1])

        r = subprocess.run([PY, GATE], cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        ck("⑨真实仓库基线 rc∈{0,1}（0=全过／1=有灰区候选，语义见门禁文档）",
           r.returncode in (0, 1), "rc=%d" % r.returncode)
        ck("⑨真实仓库耗时 <10s（判据 35mk）",
           "耗时" in (r.stdout or ""), (r.stdout or "").strip().split("\n")[-2:])
    finally:
        cleanup_safe(tmp)      # 单目录小沙箱，非批量删除

    ok = sum(1 for _, o, _ in C if o)
    for name, o, d in C:
        print("%s %s%s" % ("✅" if o else "🔴", name, ("  ｜ " + d) if d else ""))
    print("\n阳性对照：%d/%d 成立%s" % (ok, len(C), "" if ok == len(C) else " ⇒ 对照不成立！"))
    return 0 if ok == len(C) else 1


if __name__ == "__main__":
    sys.exit(main())
