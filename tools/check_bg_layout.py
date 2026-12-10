#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_bg_layout.py —— 门禁：**同族 BG 布局一致性**（判据 35pi 机器化）

🔴 为什么需要它（2026-10-21）：
   判据 35pi 立了「BG 同族布局必须一致」的口径，但落地方式是**一次性脚本**
   （`audit_bg_layout*/onscreen/resolved_20261021.py`，已随用随删）。于是：
   · 每加一张 bg 变体（`bg_x_dusk.jpg`／`bg_x_night_snow.jpg`…），**没人自动重算**相关；
   · 图是画出来的，布局漂了（屋脊位置／树线／地平线变了）在游戏里只是「换个时段」，
     ⛔ 极难靠肉眼在 118 张里发现——这正是 35jm「恒绿不可信」的形态。
   ⇒ 本器把 35pi 做成**每次回归自动跑**的门禁：新变体一上屏就进族内对，自动算相关。

射程与口径（＝判据 35pi 原文，⛔ 改动须先改判据）：
  ① **清单**：上屏 bg 名 ＝ 强引用（`scene`/`show` 后直接写 `bg_*`）**∪** 弱引用
     （数据表／函数实参里的 `"bg_*"` 字面量——二周目异变变体全走
     `scene expression get_week2_bg_progressive("bg_raven_tower")` 动态上屏，
     名字从不出现在 scene/show 后；2026-10-22 实测 7 张变体 refs=0 ⇒ 原本漏检）；
     名字解析＝
     别名声明 `image X = "images/bg/Y.jpg"`（`YYZA/game/**/*.rpy` 全扫）**∪**
     文件名 stem（`YYZA/game/images/bg/Y.jpg` ⇒ `Y`；`declare_image()` 族走这条）。
  ② **族归类**：拆 `bg_` 前缀后，遇 时段词／天气词／场景码（`[a-z]?\\d{1,3}[a-z]?`）即截断。
  ③ **相似度**：灰度 **128×72**（PIL draft 提速）＋ Sobel 梯度幅值图（中心差分）＋ **Pearson**。
     ⚠️ 用梯度而非亮度：同布局的 dawn/dusk 亮度差极大，亮度相关会假红。
  ④ **判读**：`<0.40` 不一致（FAIL）｜`0.40–0.60` 灰区（REVIEW，人工看一眼）｜
     `≥0.60` 一致（判据 35pi 另记「重制后 >0.8 已对齐」）。族内**引用最多**的图作基准
     （平票依次比弱引用数、名字短者、字典序，确定性）。
  ⑤ **族内连通（族内双基准 · 2026-10-22 主人裁定）**：族内**任意两成员**相关 ≥ `--link-min`
     （默认 0.60）即算一条边；某成员与基准相关低、但与**别的成员**相关高 ⇒ 它仍算「连在族上」
     （典型＝渐进态：v2 像 v1、v1 像基准，走 v2↔基准直线就只剩 0.4–0.5）。
     判定：与**族内任何成员**都 <`--link-min` ⇒ 灰区（REVIEW，人眼判「第三种机位」还是「过渡态」）；
     全都 <0.40 ⇒ FAIL。⚠️ 连通 ⛔ 不代表布局对——它只表示「族内没出现第二个独立机位」。
  ⑥ **同文件多名（2026-10-27 加 · 度量有效性）**：两个上屏名解析到**同一张图**
     （例 `image bg_hall_night = "images/bg/bg_hall_night.jpg"` 与
     `image bg_hall = "images/bg/bg_hall_night.jpg"`）时，Pearson 恒 **1.000** ——
     量的是「图和自己像不像」，**零信息量**。旧口径把它算进「一致」统计，
     实测 24 条「一致」里 **6 条**是这种自比（本仓 6 组同文件多名）⇒ 等于用自证给
     族内一致性凑数。现**单列一类**：状态 `same`，只发 `[WARN]`，⛔ 不计入 n_ok，
     ⛔ 不参与「非豁免最低」统计，⛔ 不影响退出码（它是口径噪声，不是布局缺陷）。
     ⚠️ 名字多值本身不一定错（别名／不同上屏语境的合理复用），所以只 WARN 不 FAIL。

豁免（`tools/bg_layout_allowlist.json`）＝判据 35mm 的**债务表**：
   合法差异（例：`nohu_palace_dusk` 是「屋内」vs 基准「门前神社」，35pi 已裁定合理）
   必须登记 family＋image＋reason＋evidence；条目读得出来、删得掉、过期会被点名。

退出码：0＝全过 ｜ 1＝有灰区候选（不阻断，须人工复核）｜ 2＝有 FAIL（不一致／射程自检失败／配置坏）
        ｜ 3＝**环境不满足**（缺 Pillow，算不出相关 ⇒ ⛔ 不判绿；见下）

🔴 为什么单列 3（2026-10-22 实证）：
   在没装 Pillow 的解释器下，本器曾把 131 张图**逐张**报成
   「图无法解码：… No module named 'PIL'」，再用 35ny 射程自检兜底 ⇒ 读者只看到
   「一片内容违规」，真因（解释器缺依赖）埋在最底一行，还连带把
   `check_gate_controls` ⑤（实跑对照）一起拖红。
   ⇒ 现在**先探一次依赖**，缺就只报一条环境结论并以 rc=3 退出：
     语义与 35pd「不知道也必须判红」一致（rc≠0 ⇒ 仍然 FAIL，不许静默放过），
     但人能一眼分清「环境不满足」和「布局漂了」——这才是那次误报的正解。

用法：
  python tools/check_bg_layout.py                 # 真实仓库，只算上屏图
  python tools/check_bg_layout.py --all           # 含未上屏的 bg 文件（新图体检）
  python tools/check_bg_layout.py --list          # 连每个族的成员一起列出
  python tools/check_bg_layout.py --link-min 0.7  # 族内连通阈值（默认 0.60）
  python tools/check_bg_layout.py --root DIR      # 沙箱根（阳性对照用）
  python tools/check_bg_layout.py --help

⚠️ 已知盲区（如实披露）：① 只认字面量（`renpy.show("bg_x")` 已由弱引用覆盖；但运行时拼接的
   名字如 `"bg_" + suffix`／字符串格式化仍抓不到）；
   ② 只认 `images/bg/` 下的别名目标（别名指向别处不解析）；
   ③ 相关性是**布局相似**的下界代理，⛔ 不判「画得好不好」（判据 35pi：美术质量另走人眼）。
"""
import io
import json
import math
import os
import re
import sys
import time

# 🔴 判据 35hk：本器会 print ⛔/⚠️ 等 GBK 编不出的字符 ⇒ 编码护栏必须**先于**任何此类 print，
#    且排在 `import sys` 之后（护栏早于 import sys ⇒ 一运行即 NameError）。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ── 判据 35pi 常量（⛔ 改口径先改判据）────────────────────────────────────
GW, GH = 128, 72                      # 梯度图尺寸（35pi 固定 128×72）
ENV_RC = 3                            # 环境不满足（缺 Pillow）——⛔ 不判绿，也⛔ 伪装成内容违规
FAIL_BELOW = 0.40                     # <0.40 ⇒ 不一致
REVIEW_BELOW = 0.60                   # 0.40–0.60 ⇒ 灰区
LINK_MIN = 0.60                       # 族内连通阈值（任两成员 ≥ 它即算一条边，--link-min 可覆盖）
CROSS_MAX = 8                         # ⑥d 跨族同名**上限**（判据 35vv）：超过 ⇒ FAIL（见 ⑥a-iii）
STOP_TIME = {
    "dawn", "dusk", "day", "night", "noon", "morning", "evening", "twilight",
    "sunset", "sunrise", "midnight", "afternoon", "predawn", "early", "late",
}
STOP_WEATHER = {
    "rain", "snow", "fog", "mist", "storm", "windy", "thunder", "drizzle",
    "blizzard", "overcast", "cloudy", "clear",
}
RE_SCENE_CODE = re.compile(r"[a-z]?\d{1,3}[a-z]?")
EXTS = (".jpg", ".jpeg", ".png", ".webp")

RE_ALIAS = re.compile(
    r'^\s*image\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*"([^"]*images/bg/[^"]+\.(?:jpe?g|png|webp))"',
    re.I)
RE_REF = re.compile(r"\b(?:scene|show)\s+(bg_[A-Za-z0-9_]+)")
# 弱引用：数据表／函数实参里的 "bg_xxx" 字符串字面量（如 BG_WEEK2_VARIANTS / _PROGRESSIVE）。
# 二周目异变 BG 全部经 `scene expression get_week2_bg_progressive("bg_raven_tower")` 动态上屏，
# 字面量的名字本身**不出现**在 scene/show 后面 ⇒ 只认 RE_REF 的话这批图永远不进射程
# （2026-10-22 实测：7 张二周目变体 refs=0，全部漏检）。
RE_BG_LIT = re.compile(r'"\s*(bg_[A-Za-z0-9_]+)\s*"')

# ── 射程自检下限（判据 35ny：0 违规 ≠ 扫了 0 个东西）─────────────────────
# 当前实测（2026-10-21）：bg 文件 118 ｜ rpy 352 ｜ 上屏名 110 ｜ 族 87 ｜ 族内对 23。
# 门槛留足余量（并行会话在批量迁出零引用图 ⇒ 只许留大余量，⛔ 别贴着实测写）。
FLOORS = {
    "bg_files": 50,
    "rpy_files": 150,
    "names": 60,
    "families": 40,
    "pairs": 10,
}


def family_of(name):
    """族归类（判据 35pi）：拆 bg_ 前缀，遇时段/天气/场景码即截断。"""
    body = name[3:] if name.startswith("bg_") else name
    parts = []
    for p in body.split("_"):
        if p in STOP_TIME or p in STOP_WEATHER or RE_SCENE_CODE.fullmatch(p):
            break
        parts.append(p)
    return "_".join(parts) or body


def _norm_bg_rel(rel):
    """别名目标（posix 风格）⇒ 相对 game/ 的本机路径片段 `images/bg/<file>`。"""
    rel = rel.replace("\\", "/")
    tail = rel.split("images/bg/", 1)[1]
    return os.path.join("images", "bg", tail)


def scan_rpy(game):
    """一遍扫全部 .rpy：别名表 ＋ 强引用（scene/show）＋ 弱引用（"bg_*" 字面量）。"""
    alias, refs, lits, n = {}, {}, {}, 0
    for dp, _dn, fns in os.walk(game):
        for fn in fns:
            if not fn.endswith(".rpy"):
                continue
            n += 1
            path = os.path.join(dp, fn)
            try:
                txt = io.open(path, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            in_doc = False
            for ln in txt.splitlines():
                s = ln.lstrip()
                if s.startswith("#"):
                    continue
                # 三引号块（docstring / 说明块）里的 `scene bg_xxx` 是**示例**，⛔ 不算上屏引用
                _q = s.count('"""') + s.count("'''")
                if in_doc:
                    if _q % 2:
                        in_doc = False
                    continue
                if _q % 2:
                    in_doc = True
                    continue
                m = RE_ALIAS.match(s)
                if m:
                    alias[m.group(1)] = os.path.join(game, _norm_bg_rel(m.group(2)))
                    continue
                if s.startswith("image "):
                    continue
                for mm in RE_REF.finditer(s):
                    refs[mm.group(1)] = refs.get(mm.group(1), 0) + 1
                for mm in RE_BG_LIT.finditer(s):
                    lits[mm.group(1)] = lits.get(mm.group(1), 0) + 1
    return alias, refs, lits, n


def grad_vec(path):
    """灰度 128×72 的 Sobel 梯度幅值向量（中心差分；边框为 0）。纯 python，⛔ 不依赖 numpy。"""
    from PIL import Image          # 延迟 import：--help／环境缺失时不必有 PIL
    im = Image.open(path)
    im.draft("L", (512, 512))      # JPEG 解码提速（35mk：全量必须 ~1s 级）
    im = im.convert("L").resize((GW, GH), Image.BILINEAR)
    px = im.tobytes()
    vec = [0.0] * (GW * GH)
    for y in range(1, GH - 1):
        row = y * GW
        for x in range(1, GW - 1):
            i = row + x
            gx = px[i + 1] - px[i - 1]
            gy = px[i + GW] - px[i - GW]
            vec[i] = math.hypot(gx, gy)
    return vec


def pearson(a, b):
    n = len(a)
    ma = sum(a) / n
    mb = sum(b) / n
    saa = sbb = sab = 0.0
    for i in range(n):
        da = a[i] - ma
        db = b[i] - mb
        saa += da * da
        sbb += db * db
        sab += da * db
    if saa <= 1e-12 or sbb <= 1e-12:
        return 0.0                     # 全平坦图（无梯度）⇒ 视为不一致（⛔ 不当作 1.0）
    return sab / math.sqrt(saa * sbb)


def uf_find(parent, x):
    """并查集查根（族内连通用；路径压缩，迭代式避免深递归）。"""
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def load_allowlist(path):
    """返回 (entries{(family,image): dict}, errors[list])。坏配置 ⛔ 不静默放过（判据 35pd）。"""
    errs = []
    if not os.path.isfile(path):
        return {}, ["豁免表缺失：%s（⛔ 缺失＝豁免语义丢失，须建空表 `{\"entries\": []}`）"
                    % os.path.relpath(path, ROOT)]
    try:
        d = json.load(io.open(path, encoding="utf-8"))
    except Exception as e:                                    # noqa: BLE001
        return {}, ["豁免表 JSON 解析失败：%s（%s）" % (path, e)]
    if not isinstance(d, dict) or not isinstance(d.get("entries"), list):
        return {}, ["豁免表结构坏：须为 {\"entries\": [...]}，实得 %r" % type(d).__name__]
    out = {}
    for i, ent in enumerate(d["entries"]):
        if not isinstance(ent, dict) or not ent.get("family") or not ent.get("image"):
            errs.append("豁免表第 %d 条缺 family/image" % (i + 1))
            continue
        key = (str(ent["family"]), str(ent["image"]))
        if key in out:
            errs.append("豁免表重复条目：%s / %s" % key)
            continue
        if len(str(ent.get("reason", "")).strip()) < 6:
            errs.append("豁免条目 %s/%s 缺 reason（≥6 字，豁免＝债务须可读）" % key)
        out[key] = ent
    return out, errs


def parse_args(argv):
    o = {
        "root": ROOT, "all": False, "list": False,
        "fail_below": FAIL_BELOW, "review_below": REVIEW_BELOW,
        "link_min": LINK_MIN,
        "allowlist": None, "max_seconds": 60.0,
    }
    for k in FLOORS:
        o["min_" + k] = FLOORS[k]
    i = 0
    while i < len(argv):
        a = argv[i]
        nxt = argv[i + 1] if i + 1 < len(argv) else None
        if a in ("--help", "-h"):
            o["help"] = True
        elif a == "--all":
            o["all"] = True
        elif a == "--list":
            o["list"] = True
        elif a.startswith("--root=") or a == "--root":
            o["root"] = a.split("=", 1)[1] if "=" in a else nxt
            i += 0 if "=" in a else 1
        elif a == "--fail-below":
            o["fail_below"] = float(nxt); i += 1
        elif a == "--review-below":
            o["review_below"] = float(nxt); i += 1
        elif a == "--link-min":
            o["link_min"] = float(nxt); i += 1
        elif a == "--allowlist":
            o["allowlist"] = nxt; i += 1
        elif a == "--max-seconds":
            o["max_seconds"] = float(nxt); i += 1
        elif a.startswith("--min-"):
            key = "min_" + a[len("--min-"):].replace("-", "_")
            if key in o and nxt is not None:
                o[key] = int(nxt); i += 1
            else:
                raise SystemExit("未知参数：%s" % a)
        else:
            raise SystemExit("未知参数：%s（--help 看用法）" % a)
        i += 1
    o["root"] = os.path.abspath(o["root"])
    return o


def preflight():
    """环境前置检查：本器唯一硬依赖＝Pillow。返回 (ok, 版本或原因)。

    ⛔ 必须在**解码循环之前**做（2026-10-22 误报的根因就是没做）：
    `grad_vec()` 里是延迟 import，缺 Pillow 时每张图各抛一次 ImportError
    ⇒ 报出 N 条「图无法解码」，把环境问题伪装成 N 条内容违规。
    """
    try:
        import PIL
        from PIL import Image           # noqa: F401  （探子：确认真的能拿到解码器）
    except Exception as e:                                 # noqa: BLE001
        return False, "%s: %s" % (type(e).__name__, e)
    return True, getattr(PIL, "__version__", "?")


def main(argv):
    o = parse_args(argv)
    if o.get("help"):
        print(__doc__)
        return 0
    t0 = time.time()
    game = os.path.join(o["root"], "YYZA", "game")
    bgdir = os.path.join(game, "images", "bg")
    allow_path = o["allowlist"] or os.path.join(o["root"], "tools", "bg_layout_allowlist.json")

    fails, warns = [], []
    # ① 环境
    if not os.path.isdir(bgdir):
        print("[FAIL] bg 目录不存在：%s" % bgdir)
        ret = 2
        return ret
    env_ok, env_info = preflight()
    if not env_ok:
        print("BG 布局一致性（判据 35pi）｜root=%s" % o["root"])
        print("[ENV] 环境不满足：缺 Pillow（PIL）⇒ 算不出梯度相关，⛔ 不判绿（判据 35pd）")
        print("      解释器：%s" % sys.executable)
        print("      原因：%s" % env_info)
        print("      自检：同解释器跑  python -c \"import PIL; print(PIL.__version__)\"")
        print("      处置：换一个装了 Pillow 的解释器重跑本器（venv／系统 python 皆可）")
        print("      说明：⛔ 这不是布局违规 —— 旧版会把它报成 N 条「图无法解码」，"
              "再用射程自检兜底，等于把环境问题伪装成内容问题（2026-10-22 实证）")
        print("结论：环境不满足（ENV rc=%d，⛔ 不判绿）" % ENV_RC)
        return ENV_RC
    if o["fail_below"] >= o["review_below"]:
        print("[FAIL] 阈值非法：--fail-below %s ≥ --review-below %s"
              % (o["fail_below"], o["review_below"]))
        return 2

    # ② 清单：别名 ∪ 文件名 stem
    stems = {}
    n_bg = 0
    for fn in sorted(os.listdir(bgdir)):
        base, ext = os.path.splitext(fn)
        if ext.lower() in EXTS:
            n_bg += 1
            stems.setdefault(base, os.path.join(bgdir, fn))
    alias, refs, lits, n_rpy = scan_rpy(game)

    def resolve(name):
        for p in (alias.get(name), stems.get(name)):
            if p and os.path.isfile(p):
                return p
        return None

    if o["all"]:
        cand = sorted(set(refs) | set(lits) | set(alias) | set(stems))
    else:
        cand = sorted(set(refs) | set(lits))
    resolved, unresolved = {}, []
    for name in cand:
        p = resolve(name)
        if p:
            resolved[name] = p
        else:
            unresolved.append(name)
    if o["all"]:
        for name in unresolved:
            if refs.get(name):                    # 上屏名但无图 ⇒ 真缺口（占位 Solid 之类）
                warns.append("上屏名无图可算（跳过）：%s（refs=%d）" % (name, refs[name]))
    elif unresolved:
        warns.append("上屏名未解析（跳过 %d 个）：%s"
                     % (len(unresolved), "、".join(unresolved[:8])))
    # ③ 族与族内对
    fams = {}
    for name in resolved:
        fams.setdefault(family_of(name), []).append(name)
    pairs = []
    for fam, members in sorted(fams.items()):
        if len(members) < 2:
            continue
        base = max(members, key=lambda x: (refs.get(x, 0), lits.get(x, 0),
                                          -len(x), x))
        pairs.append((fam, base, sorted(m for m in members if m != base)))

    # ④ 解码 + 相关（按文件去重，缓存）
    cache, bad = {}, []
    for name, path in sorted(resolved.items()):
        if path in cache:
            continue
        try:
            cache[path] = grad_vec(path)
        except Exception as e:                                # noqa: BLE001
            bad.append((name, os.path.relpath(path, game), str(e)[:80]))
    if bad:
        for name, rel, err in bad:
            fails.append("图无法解码：%s（%s）：%s" % (name, rel, err))

    vec = {name: cache[p] for name, p in resolved.items() if p in cache}

    # ⑥a 全仓口径：**同文件多名**总览（2026-10-27 加 · 度量有效性）
    #     ⚠️ 只按族内对检测会漏掉跨族的同名组（`bg_chapel_day`／`bg_scene` 分属 chapel／scene 两族，
    #        永远不成对 ⇒ 既不会算进「一致」，也不会被 ⑥b 发现）。这里按**解析后的文件**归组，
    #        把所有「两个名字指的是同一张图」一次点出来：它本身不一定错（不同上屏语境的合理别名），
    #        但**名字与图不是一对一**时，读者看报告容易以为「这两个变体各有一张图、都已比对过」。
    _by_path = {}
    for _name, _p in resolved.items():
        _by_path.setdefault(_p, []).append(_name)
    # ⑥a-ii（2026-10-27 判据 35vq）：把「跨族同名」与「同族同名」分开计数——两者性质不同：
    #    · 同族同名 ＝ 同一个变体族里两个名字指一张图 ⇒ 族内对恒 1.000（零信息量）；
    #    · 跨族同名 ＝ 两个**不同族**的名字指一张图 ⇒ 既不成族内对、也不会进任何族，
    #      读者看「32 对一致」会以为这两个变体各自都验过 ⇒ 必须点名（防将来新别名绕过）。
    #    ⚠️ 族归属必须按**全部已解析的上屏名**算（`family_of`），⛔ 不能只按 pairs 反推——
    #       单成员族不产生族内对 ⇒ 从 pairs 反推会把它当成「没有族」，跨族同名就此漏点
    #       （实测踩过：court 族只有一个名字，跨族同名被判成 0 组）。
    _fam_of = {}
    for _name in resolved:
        _fam_of[_name] = family_of(_name)
    _dup_groups = sorted((sorted(_ns), _p) for _p, _ns in _by_path.items() if len(_ns) > 1)
    n_cross = 0
    _cross_txt = []
    for _ns, _p in _dup_groups:
        _fs = sorted({_fam_of[n] for n in _ns if n in _fam_of})
        if len(_fs) > 1:
            n_cross += 1
            _cross_txt.append("%s（%s）" % ("/".join(_ns), "×".join(_fs)))
    if _dup_groups:
        _txt = "、".join("%s↔%s" % ("/".join(_ns), os.path.basename(_p))
                         for _ns, _p in _dup_groups[:8])
        warns.append("同文件多名共 %d 组（跨族 %d 组／同族 %d 组；名字与图非一对一，"
                     "族内对相关恒 1.000、零信息量）：%s%s"
                     % (len(_dup_groups), n_cross, len(_dup_groups) - n_cross, _txt,
                        "…" if len(_dup_groups) > 8 else ""))
    if _cross_txt:
        warns.append("跨族同名（不同族的两个名字指同一张图 ⇒ 该对既不成族内对、也不会进任何族"
                     "的比对，⛔ 别把它的「一致」算进覆盖）：%s" % "、".join(_cross_txt[:6]))

    # ⑥d 跨族同名**上限**（判据 35vv）：只发 WARN 的话，别名一多就会让「族比对」名存实亡——
    #     名字随便加、图不增加，报告仍是「全族一致」。⇒ 超过 CROSS_MAX 组直接 FAIL（rc=2）。
    #     ⚠️ 上限而非「必须为 0」：少量跨族别名是合法写法（同一张图在不同语境重命名），
    #        ⛔ 不制造无谓红灯（与 35vn 的「下限判据」同族：上下限都要有人看见）。
    if n_cross > CROSS_MAX:
        fails.append("跨族同名 %d 组 > 上限 %d（同一张图被越来越多上屏名共享 ⇒ 名字与图已非一对一，"
                     "「族内对一致」不再等价于「变体都被比对过」）：%s"
                     % (n_cross, CROSS_MAX, "、".join(_cross_txt[:8])))

    # ⑥c 空壳族（2026-10-27 判据 35vq）：族内成员**全部指向同一张图** ⇒ 该族的族内对全是自比
    #     1.000，报告里却会算成「已比对且一致」⇒ 虚假覆盖。⛔ 不判 FAIL（名字拆分本身可能合法），
    #     只点名并把它从「可比族」里踢出去（计入 empty_fams，汇总里单列）。
    n_hollow = 0
    for _fam, _b, _os_ in pairs:
        _mem = [_b] + list(_os_)
        _fs = {resolved.get(m) for m in _mem if m in resolved}
        if len(_mem) >= 2 and len(_fs) == 1 and None not in _fs:
            n_hollow += 1
            warns.append("空壳族（族 %s 的 %d 个名字全部指向同一张图 %s）⇒ 该族没有可比对象，"
                         "⛔ 其族内对不算覆盖"
                         % (_fam, len(_mem), os.path.basename(next(iter(_fs)))))

    rows, n_ok, n_gray, n_fail, n_ex, n_same = [], 0, 0, 0, 0, 0
    same_lines = []
    allow, allow_errs = load_allowlist(allow_path)
    fails.extend(allow_errs)
    used_keys = set()
    conn_lines, n_conn_gray, n_conn_bad, n_conn_fams = [], 0, 0, 0
    for fam, base, others in pairs:
        if base not in vec:
            continue
        usable = [base] + [m for m in others if m in vec]
        mat, links = {}, {}
        for i, a in enumerate(usable):
            for b in usable[i + 1:]:
                # ⑥b 同文件多名：两个名字指向同一张图 ⇒ 相关恒 1.000，**自比不进判定**
                #     （否则它既能把 c_best 抬到 1.000 冒充「一致」，也能在 ④b 里伪造一条
                #      「已连通」的边 ⇒ 用一个别名骗过整族连通判定）。
                if resolved.get(a) == resolved.get(b):
                    continue
                c = pearson(vec[a], vec[b])
                mat[(a, b)] = mat[(b, a)] = c
                links.setdefault(a, []).append((c, b))
                links.setdefault(b, []).append((c, a))
        # ④b 族内连通（判据 35pi 补：任两成员 ≥ link_min 即一条边，基准所在分量＝锚）
        #     ⚠️ 判的是「族内最佳近邻」，不是「基准对」——渐进态里 v2↔基准可能只有 0.45，
        #        但 v2↔v1 0.7、v1↔基准 0.8，这时 v2 并不算离群（2026-10-22 主人裁定）。
        if len(usable) >= 3:
            n_conn_fams += 1
            parent = {m: m for m in usable}
            for i, a in enumerate(usable):
                for b in usable[i + 1:]:
                    if mat.get((a, b), -1.0) >= o["link_min"]:
                        ra, rb = uf_find(parent, a), uf_find(parent, b)
                        if ra != rb:
                            parent[ra] = rb
            root = uf_find(parent, base)
            # 已裁定豁免的成员⛔ 不进「离群」判定（它是人眼判过的合法差异，不是漏检）
            # ⚠️ 只有自比链接的成员（links 为空）同样跳过：它没有可比对象，谈不上离群，
            #    会在下面的 ⑥ 里单列为 same（2026-10-27）。
            iso = [m for m in usable if m != base and (fam, m) not in allow
                   and links.get(m) and uf_find(parent, m) != root]
            if iso:
                groups = {}
                for m in iso:
                    groups.setdefault(uf_find(parent, m), []).append(m)
                for grp in groups.values():
                    detail = "、".join("%s(最高 %.3f 对 %s)"
                                       % (m, max(links[m])[0], max(links[m])[1])
                                       for m in grp)
                    if len(grp) >= 2:          # 自成一群 ⇒ 第二个机位，⛔ 不是过渡态
                        n_conn_bad += 1
                        fails.append("族 %s 出现与锚点不连通的第二个机位群 [%s]（群内 ≥%.2f，对锚群全 <%.2f）"
                                     % (fam, detail, o["link_min"], o["link_min"]))
                    else:                       # 单个孤立 ⇒ 灰区，人眼看
                        n_conn_gray += 1
                        conn_lines.append("族 %s 有成员与族内任何成员都 <%.2f：[%s]"
                                          " ⇒ 人眼判「第三种机位」还是「渐进过渡态」"
                                          % (fam, o["link_min"], detail))
        for img in others:
            if img not in vec:
                continue
            c_base = mat.get((base, img))
            key = (fam, img)
            used_keys.add(key)
            # ⑥ 同文件多名（2026-10-27）：该成员**只**能被同名别名比到（自比恒 1.000）
            #    ⇒ 判定无信息量。单列 same、只发 WARN，⛔ 不算「一致」。
            if not links.get(img) or resolved.get(img) == resolved.get(base):
                n_same += 1
                rows.append((1.0, fam, img, base, "same", None, c_base or 1.0, base))
                same_lines.append("同文件多名（该成员只有自比 1.000，判定无信息量）：族 %s 的 %s"
                                  "（与 %s 同指 %s）"
                                  % (fam, img,
                                     "／".join(n for n, p in resolved.items()
                                              if p == resolved.get(img) and n != img) or "?",
                                     os.path.relpath(resolved[img], game)))
                continue
            c_best, partner = max(links[img])
            if key in allow:
                n_ex += 1
                rows.append((c_best, fam, img, base, "exempt", allow[key], c_base, partner))
            elif c_best < o["fail_below"]:
                n_fail += 1
                rows.append((c_best, fam, img, base, "fail", None, c_base, partner))
                extra = "" if partner == base else "；族内最佳 %.3f 对 %s" % (c_best, partner)
                fails.append("族 %s 布局不一致：%s（基准 %s，相关 %.3f < %.2f%s）"
                             % (fam, img, base, c_base, o["fail_below"], extra))
            elif c_best < o["review_below"]:
                n_gray += 1
                rows.append((c_best, fam, img, base, "gray", None, c_base, partner))
            else:
                n_ok += 1
                rows.append((c_best, fam, img, base, "ok", None, c_base, partner))

    # ⑤ 豁免表新鲜度（判据 35mm：豁免＝债务，过期须点名）
    for key, ent in sorted(allow.items()):
        fam, img = key
        if key not in used_keys:
            if img not in resolved:
                fails.append("豁免条目指向不存在/未解析的图：%s / %s" % (fam, img))
            elif not any(img == m for _f, _b, ms in pairs for m in ms) and img not in fams.get(fam, []):
                fails.append("豁免条目的族不符：%s 不属于族 %s" % (img, fam))
            else:
                warns.append("豁免条目当前未生效（图未上屏或族内只有它）：%s / %s" % (fam, img))
        elif ent.get("corr") is not None:
            actual = [r[6] for r in rows if (r[1], r[2]) == key][0]
            if actual >= o["review_below"]:
                warns.append("豁免已不必要（实测 %.3f ≥ %.2f，建议删除）：%s / %s"
                             % (actual, o["review_below"], fam, img))

    # ⑥ 射程自检（判据 35ny）
    got = {"bg_files": n_bg, "rpy_files": n_rpy, "names": len(resolved),
           "families": len(fams), "pairs": len(rows)}
    range_bad = []
    for k, v in got.items():
        floor = o["min_" + k]
        if v < floor:
            range_bad.append("%s=%d < 下限 %d" % (k, v, floor))
    if range_bad:
        fails.append("射程自检失败（判据 35ny：0 违规 ≠ 扫了 0 个东西）：" + "；".join(range_bad))

    # ⑦ 输出
    print("BG 布局一致性（判据 35pi）｜root=%s%s"
          % (o["root"], "｜--all（含未上屏）" if o["all"] else ""))
    print("清单：bg 文件 %d ｜ rpy %d ｜ 候选名 %d（可解析 %d／未解析 %d）｜ 族 %d ｜ 族内对 %d"
          % (n_bg, n_rpy, len(cand), len(resolved), len(unresolved), len(fams), len(rows)))
    print("口径：灰度 %d×%d Sobel 梯度幅值 Pearson ｜ 判读用**族内最佳近邻**（族内双基准）"
          " ｜ <%.2f 不一致 ｜ %.2f–%.2f 灰区 ｜ ≥%.2f 一致"
          % (GW, GH, o["fail_below"], o["fail_below"], o["review_below"], o["review_below"]))
    icon = {"fail": "⛔", "gray": "⚠️", "ok": "✅", "exempt": "➖", "same": "🔁"}
    for c, fam, img, base, kind, ent, c_base, partner in sorted(rows, key=lambda r: r[0]):
        tag = "[豁免] " + str(ent.get("reason", ""))[:40] if ent else ""
        if partner != base and c_base is not None:
            tag = ("（基准对 %.3f，最佳对 %s）" % (c_base, partner)) + tag
        print("  %s %.3f  %-24s %-38s ← 基准 %-32s %s"
              % (icon[kind], c, fam, img, base, tag))
        if o["list"]:
            print("        族成员：%s" % "、".join(sorted(fams.get(fam, []))))
    lows = [r for r in rows if r[4] not in ("exempt", "same")]
    low_txt = ("%.3f（%s）" % min((r[0], r[2]) for r in lows)) if lows else "无"
    print("汇总：一致 %d ｜ 灰区 %d ｜ 不一致 %d ｜ 豁免 %d ｜ 同文件多名 %d（自比恒 1.000·不计入）"
          " ｜ 跨族同名 %d ｜ 空壳族 %d ｜ 非豁免最低 %s"
          % (n_ok, n_gray, n_fail, n_ex, n_same, n_cross, n_hollow, low_txt))
    print("族内连通（≥%.2f 算连）：≥3 成员的族 %d 个 ｜ 断开 %d（灰区 %d／硬断 %d）"
          % (o["link_min"], n_conn_fams, n_conn_bad + n_conn_gray, n_conn_gray, n_conn_bad))
    for ln in conn_lines:
        print("  [REVIEW] " + ln)
    for w in warns:
        print("  [WARN] %s" % w)
    for ln in same_lines:
        print("  [WARN] %s" % ln)
    for f in fails:
        print("  [FAIL] %s" % f)
    for c, fam, img, base, kind, _ent, _cb, _pt in rows:
        if kind == "gray":
            print("  [REVIEW] 灰区 %.3f：族 %s 的 %s（基准 %s）——人眼看一眼布局是否漂" % (c, fam, img, base))
    dt = time.time() - t0
    print("耗时 %.2fs%s" % (dt, "（判据 35mk：超 %.0fs 判 FAIL）" % o["max_seconds"]
                            if dt > o["max_seconds"] else ""))
    if dt > o["max_seconds"]:
        fails.append("耗时 %.2fs > 上限 %.0fs（判据 35mk）" % (dt, o["max_seconds"]))

    if fails:
        print("结论：FAIL（%d 项）" % len(fails))
        return 2
    if n_gray:
        print("结论：REVIEW（%d 对灰区，⛔ 不阻断，须人工复核）" % n_gray)
        return 1
    if n_conn_gray:
        print("结论：REVIEW（%d 族族内连通断开，⛔ 不阻断，须人工复核）" % n_conn_gray)
        return 1
    print("结论：PASS（全族布局一致）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
