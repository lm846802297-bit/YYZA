#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_bg_namemap_reality.py —— 门禁：**BG 命名映射表 ↔ 仓库实物对账**（判据 35yr）

🔴 为什么需要它（2026-10-29 立 · 由一次误判触发）：
    我曾据「`bg_dungeon_night_15f` 在 `YYZA/game/images/bg/` 里找不到」就断言「该图从未出图、
    要补一张」。实际它**安静地躺在 `美术/有翼之暗_BG/库存未上屏_20261021/`**（同族 6 张全在）。
    ⇒ 取证范围只扫 `YYZA/game/` 不够：本项目的美术有三层落点
      （游戏目录 / 库存未上屏 / 映射表登记），任一层的「没有」都不能代表「不存在」。

    已有门禁的分工（⛔ 别重复造）：
      · `check_bg_stock_dangling.py`（35pj）＝引用/声明 ↔ 在位/库存 —— **不看映射表**。
      · `check_namemap_write.py`         ＝映射表写入格式 —— **不看实物**。
      ⇒ 「表上写了、盘上没有」「表上有、库存也没有」这一层，此前**无人守**。本器补这一格。

判据（四类，前两类计 FAIL）：
  ❌ R1 【表有 · 全仓无图】映射表登记的 ASCII 文件名，在
        `YYZA/game/images/**` 与 `美术/有翼之暗_BG/库存未上屏_*/` **两处都找不到文件**。
        （⚠️ 这是真缺口：表承诺了这张图，仓库拿不出来。）
  ❌ R2 【表有 · 仅库存有 · 但剧本在用】剧本 `scene/show` 引用了它，而游戏目录没有
        ⇒ 运行期会静默 Solid 或报错。**与 35pj 互补**：35pj 要求「先有声明」，
        本器要求「有需求就得有图」，两者都不成立才是真绿。
  ⚠️ R3 【表有 · 仅库存有 · 剧本零引用】＝**不算违规**（库存本就未上屏），
        但必须打印计数与样例：这是「表看着已完成、实际没上屏」的量，别让它静默。
  ⚠️ R4 【盘有 · 表无】游戏目录有 `bg_*` 实物而映射表未登记 —— 登记表失修信号，只计数。

退出码（判据 35pd：⛔ 别把「不知道」读成「没问题」）：
    0＝无 R1/R2 违规 ｜ 1＝有违规 ｜ 2＝射程自检失败（映射表缺失/为空、目录不存在、可解析 .rpy 过少）

用法：
    python tools/check_bg_namemap_reality.py
    python tools/check_bg_namemap_reality.py --quiet     # 只打结论
    python tools/check_bg_namemap_reality.py --selftest  # 自证有牙（造 R1 样本必须报红）
    python tools/check_bg_namemap_reality.py --root <dir>          # 换扫描根（对照件用）
    python tools/check_bg_namemap_reality.py --stock-globs "<g>"   # 覆盖库存款式（见下）

── `--stock-globs` 的用途与边界（2026-10-29 加 · 判据 35xo 配套）──
⭐ **它只为「让射程塌陷可注入」而生**，⛔ 不是给日常跑改扫描面的旋钮。

为什么需要它：对照件要验证「库存目录消失 ⇒ 本器返回 rc=2（射程自检失败）」，
但本机桌面端 audit hook **拦目录删除**——连 `shutil.rmtree(..., ignore_errors=True)`
都拦（拒绝在 ignore_errors 生效前抛出），`os.rename` 同样被拦。
⇒ 用「删目录」注入必然落空、F 段假失败（实测 7/8）。
✅ 改用一个**不存在的相对路径**表达同一语义：纯 Python 状态、零文件系统操作，
   注入必然生效。这就是本参数存在的唯一理由。

⛔ 三条**不许**：
  1. ⛔ 不许用它把库存**指到别处**来「消掉 R2/R3 报红」——那是改判据口径，不是测试。
  2. ⛔ 不许在生产/日常回归里传它（默认不传＝行为完全不变）。
  3. ⛔ 不许用它绕过「库存目录不存在」这条射程自检——它本身就是用来**触发**这条的。

⚠️ 实现细节：必须 `globals()["STOCK_GLOBS"]=`，因为它读的是**模块级常量**；
   在 `__main__` 里直接赋值只建局部变量，`run()` 看不到（静默失效，实测踩过）。
"""
import csv
import glob
import io
import os
import re
import sys
import tempfile

# 🔴 2026-10-31 收尾清理由 cleanup_safe 兜底（判据 35xo）：
#    `shutil.rmtree(p, ignore_errors=True)` 在本机 audit hook 拦截时**仍会抛**
#    （异常在 sys.audit 里，早于 ignore_errors 处理）⇒ 写在 finally 里会把
#    已算好的结果整个作废。⚠️ 空目录常侥幸通过，有内容才稳定复现。
try:
    from safe_rmtree import cleanup_safe  # noqa: E402
except Exception:                       # noqa: BLE001
    def cleanup_safe(p, on_fail="silent", tries=4):
        import shutil as _sh
        try:
            _sh.rmtree(p, ignore_errors=True)
        except Exception:
            pass
        return not os.path.exists(p)


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
# 🔴 35nn：stdout/stderr 双护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
# 🔴 35ow：本器在对照器里要被 spawn ⇒ 子进程也须走 UTF-8
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")

MAP_FILES = ["design/art-bible/bg_命名映射表_v4.csv",
             "design/art-bible/bg_命名映射表_354.csv"]
GAME_IMG = "YYZA/game/images"
STOCK_GLOBS = ["美术/有翼之暗_BG/库存未上屏_*"]
# 豁免债务表（判据 35mm 同口径）：只登记**已裁定**的 R1 缺口，每条必须有 reason/evidence。
# ⛔ 不许拿它掩盖「本该有图却漏了」——只有「这张图被判定不追」才允许登记。
ALLOWLIST = "tools/bg_namemap_allowlist.json"
MIN_RPY = 50
_EXT = (".jpg", ".jpeg", ".png", ".webp")


def _load_map(path):
    """返回 [(资产名, 编号, 描述)]；容忍 BOM 与列名差异。"""
    out = []
    try:
        raw = io.open(path, encoding="utf-8-sig", errors="replace").read()
    except OSError:
        return out
    for row in csv.DictReader(io.StringIO(raw)):
        name = (row.get("ASCII 文件名") or row.get("ASCII文件名") or "").strip()
        if not name or not name.startswith("bg_"):
            continue
        out.append((name, (row.get("编号") or "").strip(),
                    (row.get("内容描述") or "").strip()))
    return out


def _scan_inplace(root=None):
    """游戏目录：任一子目录中的同名文件（对齐 declare_image 的 _ASSET_DIRS）。"""
    got = set()
    base = os.path.join(root or ROOT, GAME_IMG)
    for dp, _dn, fn in os.walk(base):
        for f in fn:
            if f.lower().endswith(_EXT):
                got.add(os.path.splitext(f)[0])
    return got


def _scan_stock(root=None):
    got = set()
    for g in STOCK_GLOBS:
        for d in glob.glob(os.path.join(root or ROOT, g)):
            if not os.path.isdir(d):
                continue
            for f in os.listdir(d):
                if f.lower().endswith(_EXT):
                    got.add(os.path.splitext(f)[0])
    return got


def _scan_script_refs(root=None):
    """剧本侧引用名：scene/show 的第一个 bg_* ＋ 非声明 .rpy 里的 "bg_*" 字面量。"""
    refs = set()
    n = 0
    pat_scene = re.compile(r"^\s*(?:scene|show)\s+(?:expression\s+)?(bg_\w+)", re.M)
    pat_lit = re.compile(r'"\s*(bg_\w+)\s*"')
    for dp, _dn, fn in os.walk(os.path.join(root or ROOT, "YYZA", "game")):
        if any(x in dp for x in (".bak", "_archive", "__pycache__")):
            continue
        for f in fn:
            if not f.endswith(".rpy"):
                continue
            n += 1
            try:
                t = io.open(os.path.join(dp, f), encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            refs.update(pat_scene.findall(t))
            # 声明行不算「在剧本里用」
            for line in t.split("\n"):
                if line.lstrip().startswith("image "):
                    continue
                refs.update(pat_lit.findall(line))
    return refs, n


def _load_allowlist(path):
    """读豁免债务表；缺失/坏 JSON ⇒ (None, 错误串)。⛔ 不静默降级成「无豁免＝全绿」。"""
    import json
    full = path if os.path.isabs(path) else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), path)
    if not os.path.isfile(full):
        return None, "豁免表不存在：%s" % path
    try:
        with io.open(full, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        return None, "豁免表 JSON 解析失败：%r" % (e,)
    ents = data.get("entries")
    if not isinstance(ents, list):
        return None, "豁免表缺 entries 列表"
    return ents, None


def run(map_path=None, quiet=False, root=None):
    _R = root or ROOT
    maps = [map_path] if map_path else [os.path.join(_R, p) for p in MAP_FILES]
    maps = [m for m in maps if os.path.isfile(m)]
    if not maps:
        print("❌ 射程自检失败：找不到任何映射表（%s）" % MAP_FILES)
        return 2
    entries = []
    seen = set()
    for m in maps:
        for e in _load_map(m):
            if e[0] not in seen:
                seen.add(e[0])
                entries.append(e)
    if not entries:
        print("❌ 射程自检失败：映射表解析出 0 条 bg_* 资产")
        return 2
    if not os.path.isdir(os.path.join(_R, GAME_IMG)):
        print("❌ 射程自检失败：%s 不存在" % GAME_IMG)
        return 2
    stock_dirs = [d for g in STOCK_GLOBS for d in glob.glob(os.path.join(_R, g))]
    if not stock_dirs:
        print("❌ 射程自检失败：库存目录不存在（%s）—— 若库存已整体复用，"
              "请显式改本门禁的 STOCK_GLOBS，⛔ 不要靠目录缺失糊成绿灯" % STOCK_GLOBS)
        return 2

    inplace, stock = _scan_inplace(_R), _scan_stock(_R)
    refs, n_rpy = _scan_script_refs(_R)
    if n_rpy < MIN_RPY:
        print("❌ 射程自检失败：可解析 .rpy 仅 %d 个（<%d）" % (n_rpy, MIN_RPY))
        return 2

    r1, r2, r3 = [], [], []
    for name, no, desc in entries:
        if name in inplace:
            continue
        if name not in stock:
            r1.append((name, no, desc))
        elif name in refs:
            r2.append((name, no, desc))
        else:
            r3.append((name, no))

    # ── 豁免债务表（判据 35mm 同口径）：R1 里已裁定的缺口 ──
    allow, err = _load_allowlist(ALLOWLIST)
    if err:
        print("❌ 射程自检失败：%s（⛔ 不把『读不到豁免表』当成『无豁免＝全绿』）" % err)
        return 2
    allow_names = set()
    for e in allow:
        n = (e.get("image") or "").strip()
        if not n:
            continue
        if len((e.get("reason") or "").strip()) < 6 or not (e.get("evidence") or "").strip():
            print("❌ 射程自检失败：豁免条目 %r 缺 reason(≥6 字) 或 evidence" % n)
            return 2
        allow_names.add(n)
    r1_allow = [x for x in r1 if x[0] in allow_names]
    r1 = [x for x in r1 if x[0] not in allow_names]
    # 「豁免已不必要」：豁免名现在有图了 ⇒ 提示可删除（同 35mm）
    r1_unneeded = sorted(n for n in allow_names if n in inplace or n in stock)

    on_disk = sorted(x for x in inplace if x.startswith("bg_"))
    r4 = sorted(set(on_disk) - seen)

    if not quiet:
        print("=" * 92)
        print("门禁：BG 命名映射表 ↔ 仓库实物对账（判据 35yr）")
        print("=" * 92)
        print("射程：映射表 %d 张（%d 个文件）｜游戏目录 bg_* 实物 %d｜库存 %d｜.rpy %d"
              % (len(entries), len(maps), len(on_disk), len(stock), n_rpy))
        print("     剧本引用名 %d" % len(refs))

    bad = 0
    if r1:
        bad += len(r1)
        print("\n❌ R1【表有 · 全仓无图】%d 张 —— 映射表承诺了，仓库两处都拿不出来：" % len(r1))
        for name, no, desc in r1[:20]:
            print("   · %-38s 编号=%-4s %s" % (name, no, desc[:40]))
        if len(r1) > 20:
            print("   …另 %d 张" % (len(r1) - 20))
    if r2:
        bad += len(r2)
        print("\n❌ R2【表有 · 仅库存有 · 剧本在用】%d 张 —— 运行期会静默 Solid 或报错：" % len(r2))
        for name, no, desc in r2[:20]:
            print("   · %-38s 编号=%-4s %s" % (name, no, desc[:40]))

    if r3:
        print("\n⚠️ R3【表有 · 仅库存有 · 剧本零引用】%d 张（不计违规；"
              "「表看着完成、实际未上屏」的量，别让它静默）" % len(r3))
        print("   样例：%s" % "、".join(n for n, _ in r3[:6]))
    if r4:
        print("\n⚠️ R4【盘有 · 表无】%d 张（登记表失修信号，仅计数）" % len(r4))
        print("   样例：%s" % "、".join(r4[:6]))

    if r1_allow:
        print("\n⚠️ R1 豁免（已裁定不追，债务表登记）%d 张：" % len(r1_allow))
        for name, no, _d in r1_allow[:20]:
            reason = next((e.get("reason") for e in allow if e.get("image") == name), "")
            print("   · %-38s 编号=%-4s %s" % (name, no, reason[:40]))
    if r1_unneeded:
        print("\n⚠️ 豁免已不必要 %d 条（这些名字现在有图了 ⇒ 可从 %s 删除）：%s"
              % (len(r1_unneeded), ALLOWLIST, "、".join(r1_unneeded[:8])))

    print("\nSUMMARY: R1=%d ｜ R2=%d ｜ R3=%d ｜ R4=%d ｜ 豁免 %d ｜ 映射表 %d ｜ 在位 %d ｜ 库存 %d"
          % (len(r1), len(r2), len(r3), len(r4), len(r1_allow), len(entries), len(inplace), len(stock)))
    if bad:
        print("RESULT: FAIL（R1+R2 = %d）" % bad)
        return 1
    print("RESULT: PASS")
    return 0


# ─────────────────────────── 阳性对照 ───────────────────────────
def _selftest():
    """自证有牙：造一个「表里有、两处都没有」的假资产 ⇒ 必须报 R1；
    再造一个「只在库存、且剧本在用」的假资产 ⇒ 必须报 R2；最后恢复 ⇒ 必须 PASS。
    """
    tmp = tempfile.mkdtemp(prefix="_namemap_st_")
    fake_r1 = "bg_zzz_selftest_ghost_99x"
    fake_r2 = "bg_zzz_selftest_stock_99y"
    mp = os.path.join(tmp, "map.csv")
    # 先构造完整文本 → 写盘 → 读回 → **直接比较**（判据 35wl·补2 认的形态：
    #   读回变量须紧邻 ==/!=；⛔ `back.count(x)==0` 这种挂方法的写法不被识别）
    NEWLINE = chr(10)  # 换行符（⛔ 不写字面转义，避免工具链误处理）
    want = ("编号,ASCII 文件名,空间,时段,天气,分组/状态,内容描述,源文件,落盘" + NEWLINE +
            "99x,%s,测试,夜,,常态,假资产A（两处都无）,x.jpg,1 KB" + NEWLINE +
            "99y,%s,测试,夜,,常态,假资产B（仅库存）,y.jpg,1 KB" + NEWLINE) % (fake_r1, fake_r2)
    with io.open(mp, "w", encoding="utf-8", newline="") as f:
        f.write(want)
    back = io.open(mp, encoding="utf-8").read()
    if back == want:
        print("  ⓘ 夹具写后自检：读回与写入逐字一致（%d 字符）" % len(back))
    else:
        print("❌ 沙箱夹具写后自检失败（读回 != 写入）")
        return 1
    # 假资产 B 放进临时库存目录（不改真实仓库）
    sd = os.path.join(tmp, "stock", "库存未上屏_selftest")
    os.makedirs(sd, exist_ok=True)
    open(os.path.join(sd, fake_r2 + ".jpg"), "wb").write(b"\xff\xd8\xff")
    # 让扫描面看到它：临时覆盖 STOCK_GLOBS 指向 tmp
    global STOCK_GLOBS
    orig = STOCK_GLOBS
    STOCK_GLOBS = [os.path.relpath(sd, ROOT)]
    try:
        # 第一枪：只有 B 在库存、无引用 ⇒ 应 R1=1 / R2=0 / R3=1
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc1 = run(map_path=mp)
        out1 = buf.getvalue()
        ok1 = ("R1=1" in out1 and "R2=0" in out1 and "R3=1" in out1 and rc1 == 1)
        print("  ① R1 有牙（两处都无 ⇒ 报红）：%s ｜ %s"
              % ("✅" if ok1 else "🔴", [l for l in out1.split("\n") if l.startswith("SUMMARY")][:1]))

        # 第二枪：让 B 进入「剧本引用」⇒ 应 R2=1
        # 用一个临时 rpy 无法被扫描面接受（扫描面固定 YYZA/game）⇒ 改用 monkeypatch
        orig_ref = _scan_script_refs
        globals()["_scan_script_refs"] = lambda _root=None: ({fake_r2}, 999)
        try:
            buf2 = io.StringIO()
            with contextlib.redirect_stdout(buf2):
                rc2 = run(map_path=mp)
            out2 = buf2.getvalue()
            ok2 = ("R2=1" in out2 and rc2 == 1)
            print("  ② R2 有牙（仅库存＋剧本在用 ⇒ 报红）：%s ｜ %s"
                  % ("✅" if ok2 else "🔴", [l for l in out2.split("\n") if l.startswith("SUMMARY")][:1]))
        finally:
            globals()["_scan_script_refs"] = orig_ref
    finally:
        STOCK_GLOBS = orig
        try:
            import shutil
            cleanup_safe(tmp)
        except Exception:
            pass

    # 第三枪：真实仓库必须**射程成立**（rc∈{0,1}）。⛔ 不假设「真仓本来就 PASS」——
    #   本轮实测真仓有 10 条 R1，若断言 rc==0 会让自测因**产品本身有问题**而报 FAIL，
    #   那是把「器坏了」与「仓库有缺口」混为一谈（判据 35st 同族）。
    buf3 = io.StringIO()
    import contextlib
    with contextlib.redirect_stdout(buf3):
        rc3 = run()
    out3 = buf3.getvalue()
    ok3 = (rc3 in (0, 1))
    print("  ③ 真实仓库射程成立（rc∈{0,1}）：%s ｜ rc=%d ｜ %s"
          % ("✅" if ok3 else "🔴", rc3,
             [l for l in out3.split("\n") if l.startswith("SUMMARY")][:1]))
    allok = ok1 and ok2 and ok3
    print("\nSELFTEST %s（①R1 有牙 ②R2 有牙 ③真仓射程成立）" % ("PASS" if allok else "FAIL"))
    return 0 if allok else 1


if __name__ == "__main__":
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        sys.exit(0)
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    _root = None
    if "--root" in sys.argv:
        _root = os.path.abspath(sys.argv[sys.argv.index("--root") + 1])
    # 🔴 2026-10-29 加 `--stock-globs`（判据 35xo 的配套）：让**对照件**能构造
    #    「库存目录不存在」这一射程塌陷场景，而**不必真的删目录**。
    #    背景：桌面端 audit hook 会拦 `shutil.rmtree` / `os.rename`（连
    #    `ignore_errors=True` 也拦不住，异常在生效前就抛出，实测于 %TEMP%）⇒
    #    对照件用「删目录」注入射程塌陷时，注入落空、F 段必然假失败。
    #    ✅ 正解：把 STOCK_GLOBS 指到一条**不存在的相对路径**——纯 Python 状态，
    #       零文件系统操作，注入必然生效，且语义与「目录消失」等价。
    #    ⛔ 默认不传＝行为完全不变（STOCK_GLOBS 保持模块级常量）。
    if "--stock-globs" in sys.argv:
        _sg = sys.argv[sys.argv.index("--stock-globs") + 1]
        # ⚠️ 必须 `global`：STOCK_GLOBS 是模块级常量、run() 读的是模块全局；
        #    在 __main__ 里直接赋值只会建**局部**变量，run() 看不到（静默失效）。
        globals()["STOCK_GLOBS"] = [s for s in _sg.split(";") if s]
    sys.exit(run(quiet="--quiet" in sys.argv, root=_root))
