# -*- coding: utf-8 -*-
"""生成 `design/art-bible/背景库存索引_20261021.md` —— 背景库存（已迁出游戏目录的零引用 bg）目录。

用法：
    python tools/gen_bg_stock_index.py            # 原地重写产物（幂等）
    python tools/gen_bg_stock_index.py --check    # 只读自检：0=产物已最新／1=有漂移／2=产物不存在

🔴 `--check` 是 `tools/check_gen_drift.py` 的**只读入口**（登记在
   `tools/generators.json` 的 `check_flag`）。语义：0=一致／1=漂移／2=不可比
   （产物不存在）。⛔ 别把裸跑也改成只读——那会让漂移门禁恒绿（判据 35jm）。

口径（两条必做，来自 2026-10-07 裁定）：
  ① 先解析 `images_bg.rpy` 的别名链（`image 别名 = "images/bg/真实图.jpg"`）；
  ② 扫引用时跳过 `image … =` 声明行（否则声明行自带字面量＝自污染）。
判定：脚本 `scene`/`show` 名、非声明文件里的 `"bg_…"` 字面量、`images/bg/X.ext` 路径。
2026-10-21 起：零引用库存已物理迁出到 `美术/有翼之暗_BG/库存未上屏_20261021/`（主人 m02075），
本脚本同时扫描「在游戏目录」与「库存目录」两侧并做引用一致性自检。
本脚本不猜、不含时间戳 —— 同源必得同产物（登记在 tools/generators.json）。
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from argv_guard import guard   # noqa: E402  判据 36as：⛔ 别让未知参数静默落进「裸跑＝写盘」

# 🔴 2026-11-03：登记 `check_flag` 后本器会被 `check_gen_drift.py` 以子进程方式 spawn
#   并 `capture_output=True` 按 UTF-8 解码。Windows 控制台默认 GBK ⇒ 中文输出变乱码。
#   与 gen_memory_index.py 同款：import 之后、任何 print 之前 reconfigure。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "YYZA" / "game"
BGDIR = GAME / "images" / "bg"
STOCK = ROOT / "美术" / "有翼之暗_BG" / "库存未上屏_20261021"
OUT = ROOT / "design" / "art-bible" / "背景库存索引_20261021.md"
OLD_INDEX = ROOT / "design" / "art-bible" / "夜景库存索引_20261007.md"
EXTS = (".jpg", ".jpeg", ".png", ".webp")

TIME_WORDS = ("dawn", "dusk", "day", "night", "noon", "morning", "evening",
              "twilight", "afternoon", "midnight")
WEATHER_WORDS = ("rain", "snow", "fog", "mist", "storm")
CODE_RE = re.compile(r"_[a-z]?\d{1,3}[a-z]?$")


def mb(n):
    return "%.2f" % (n / 1e6)


def family(stem):
    s = stem[3:] if stem.startswith("bg_") else stem
    prev = None
    while prev != s:
        prev = s
        for w in TIME_WORDS:
            s = re.sub(r"_%s$" % w, "", s)
        for w in WEATHER_WORDS:
            s = re.sub(r"_%s$" % w, "", s)
        s = CODE_RE.sub("", s)
    return s


def scan_dir(d):
    out = {}
    if not d.exists():
        return out
    for p in sorted(d.iterdir()):
        if p.is_file() and p.suffix.lower() in EXTS:
            out[p.stem] = p.stat().st_size
    return out


def load():
    in_game = scan_dir(BGDIR)
    stock = scan_dir(STOCK)
    rpy = {}
    for p in GAME.rglob("*.rpy"):
        rpy[p] = p.read_text(encoding="utf-8", errors="replace")

    alias = {}
    for p, t in rpy.items():
        for m in re.finditer(r'^\s*image\s+([A-Za-z_][\w.]*)\s*=\s*"([^"]+)"', t, re.M):
            if "images/bg/" in m.group(2):
                alias.setdefault(m.group(1), set()).add(Path(m.group(2)).stem)

    skip_file = re.compile(r"^images.*\.rpy$|^declare", re.I)
    lines = []
    for p, t in rpy.items():
        if skip_file.search(p.name):
            continue
        for ln in t.splitlines():
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            if re.match(r"image\s", s) or "declare_image(" in s or "add_image(" in s:
                continue
            lines.append(s)
    body = "\n".join(lines)

    refs = set(re.findall(r'\b(?:scene|show)\s+(?:[A-Za-z_][\w.]*\s+)*\b(bg_[A-Za-z0-9_]+)', body))
    refs |= set(re.findall(r'"\s*(bg_[A-Za-z0-9_]+)\s*"', body))
    names = set(refs) | set(alias)
    return in_game, stock, alias, names, body


def old_index_families():
    if not OLD_INDEX.exists():
        return set()
    txt = OLD_INDEX.read_text(encoding="utf-8", errors="replace")
    return set(re.findall(r"\|\s*`([a-z0-9_]+)`\s*\|", txt))


def build():
    in_game, stock, alias, ref_names, body = load()
    old_fams = old_index_families()

    all_files = dict(in_game)
    all_files.update({k: v for k, v in stock.items() if k not in all_files})

    # 引用解析：名字 → 文件（在游戏目录内解析别名目标）
    used = set()
    for n in ref_names:
        if n in in_game:
            used.add(n)
        used |= {x for x in alias.get(n, ()) if x in in_game}
    for m in re.finditer(r'images/bg/([A-Za-z0-9_]+)\.(?:jpg|jpeg|png|webp)', body):
        if m.group(1) in in_game:
            used.add(m.group(1))

    unused = [f for f in sorted(all_files) if f not in used]
    unused_in_game = [f for f in unused if f in in_game]      # 应该为空
    unused_stock = [f for f in unused if f in stock]

    # 引用一致性自检：脚本点名但只在库存目录里的图
    dangling = sorted(n for n in ref_names
                      if n not in in_game and n not in {s for v in alias.values() for s in v}
                      and n in stock)

    total_sz = sum(all_files.values())
    used_sz = sum(in_game[f] for f in used if f in in_game)
    stock_sz = sum(stock.values())

    fam_used = {}
    for u in used:
        fam_used.setdefault(family(u), []).append(u)

    A, B = [], []
    for f in unused_stock:
        (A if fam_used.get(family(f)) else B).append(f)

    L = []
    A_ = L.append
    A_("# 背景库存索引（2026-10-21 建立 · 库存已迁出游戏目录）")
    A_("")
    A_("> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）")
    A_("> 🔗 **关联**：`design/art-bible/夜景库存索引_20261007.md`（186 张夜景的逐族复活路径核证，仍有效）"
       " ｜ `YYZA/game/images_bg.rpy` ｜ `docs/00_看板与总览/文件存放规范_20261015.md` §五 资产落点")
    A_("")
    A_("> 🔴 **本表由 `tools/gen_bg_stock_index.py` 生成，⛔ 勿手改**（改源即重跑；`--check` 只读）。")
    A_("> 库存位置：`美术/有翼之暗_BG/库存未上屏_20261021/`（与游戏背景分开存放，2026-10-21 主人 m02075）。")
    A_("> 用途：补挂新戏 / 加氛围卡 / 做二周目异变时**先查本表**——能复用就别重画。")
    A_("")
    A_("## 〇、总账（数字全由脚本实测，⛔ 不手抄）")
    A_("")
    A_("| 口径 | 张数 | 体积 | 说明 |")
    A_("| --- | ---: | ---: | --- |")
    A_("| 曾入库背景合计（在位＋库存） | %d | %s MB | 历史全量 |" % (len(all_files), mb(total_sz)))
    A_("| **在位**（`YYZA/game/images/bg/`） | **%d** | **%s MB** | 剧本真的切到，含经别名转接 |"
       % (len(used), mb(used_sz)))
    A_("| **库存**（`美术/有翼之暗_BG/库存未上屏_20261021/`） | **%d** | **%s MB** | 零 `scene`/`show` 引用 |"
       % (len(unused_stock), mb(stock_sz)))
    A_("")
    if unused_in_game:
        A_("- ⚠️ **待在位但零引用**：%d 张（应迁未迁，检查迁出脚本）—— %s"
           % (len(unused_in_game), "、".join("`%s`" % x for x in unused_in_game[:8])))
    else:
        A_("- ✅ 在位零引用：**0 张**（库存已全部迁出游戏目录）")
    A_("- 库存分两类：**A 同族在用、只是差分没被切到** %d 张（%d 族）；"
       "**B 整族未被任何剧本引用** %d 张（%d 族）。"
       % (len(A), len({family(f) for f in A}), len(B), len({family(f) for f in B})))
    A_("- 旧索引（186 张夜景）的 12 族「复活路径」核证**仍然有效**，本表在对应族标 `✅旧索引已核`。")
    A_("")
    A_("### 引用一致性自检")
    A_("")
    if dangling:
        A_("- ❌ **脚本点名但只在库存里的图：%d 个** —— %s ⇒ 必须搬回 + 补声明行，否则运行时报 image not found"
           % (len(dangling), "、".join("`%s`" % d for d in dangling)))
    else:
        A_("- ✅ 脚本点名的背景全部在位：**0 个悬挂引用**")
    A_("")
    A_("### 口径（两条必做，⛔ 少一条结论就错）")
    A_("")
    A_("1. **先解析别名链**：`images_bg.rpy` 里 `image 别名 = \"images/bg/真实图.jpg\"`——按图名直查引用，"
       "会把「只经别名被用」的活图判成死资产。")
    A_("2. **扫引用必须跳过 `image … =` 声明行**：声明行自带文件名＝自污染（会把零引用图全判成在用）。")
    A_("")
    A_("- 解析到的别名条目：**%d 条**（覆盖文件 %d 个）"
       % (sum(len(v) for v in alias.values()), len({x for v in alias.values() for x in v})))
    A_("")
    A_("---")
    A_("")
    A_("## 一、A 类：同族有在用图 ⇒ **备用差分**（%d 张 / %s MB）"
       % (len(A), mb(sum(stock[f] for f in A))))
    A_("")
    A_("这些族在剧本里有戏，只是**没切到这些时段/天气**。补氛围卡、加异变、换天气时**直接可用**，"
       "⛔ 不必重画（重画＝造出第二套布局，违反判据 35pi）。")
    A_("")
    A_("| 族 | 在用成员 | 库存张数 | 体积 | 库存清单 |")
    A_("| --- | --- | ---: | ---: | --- |")
    a_fams = {}
    for f in A:
        a_fams.setdefault(family(f), []).append(f)
    for fam in sorted(a_fams, key=lambda k: (-len(a_fams[k]), k)):
        items = sorted(a_fams[fam])
        mark = " ✅旧索引已核" if fam in old_fams else ""
        A_("| `%s`%s | %s | %d | %s MB | %s |"
           % (fam, mark, "、".join("`%s`" % x for x in sorted(fam_used.get(fam, []))),
              len(items), mb(sum(stock[f] for f in items)),
              "、".join("`%s`" % x for x in items)))
    A_("")
    A_("## 二、B 类：整族**没写进剧本**（%d 张 / %s MB · %d 族）"
       % (len(B), mb(sum(stock[f] for f in B)), len({family(f) for f in B})))
    A_("")
    A_("这些场景**从未被任何剧本引用**：早期按「宅邸功能间清单」铺量生成，后来剧情只写了其中一部分。"
       "⛔ 不要当主场景直接挂（会被玩家看出「没出现过的房间」）；可用作**二周目异变 / 演出层 / 设定集插图**。")
    A_("")
    A_("| 族 | 张数 | 体积 | 旧索引 | 清单 |")
    A_("| --- | ---: | ---: | --- | --- |")
    b_fams = {}
    for f in B:
        b_fams.setdefault(family(f), []).append(f)
    for fam in sorted(b_fams, key=lambda k: (-len(b_fams[k]), k)):
        items = sorted(b_fams[fam])
        A_("| `%s` | %d | %s MB | %s | %s |"
           % (fam, len(items), mb(sum(stock[f] for f in items)),
              "✅已核" if fam in old_fams else "—",
              "、".join("`%s`" % x for x in items)))
    A_("")
    A_("---")
    A_("")
    A_("## 三、复用与迁回（机械可判，⛔ 不含主观评级）")
    A_("")
    A_("1. **A 类**：搬回 `YYZA/game/images/bg/` ＋ 在 `images_bg.rpy` 补 `image bg_x = \"images/bg/bg_x.jpg\"` 一行，"
       "剧本即可 `scene bg_x` 与同族在用图互换时段/天气。⛔ 只搬文件不补声明＝运行时报 image not found。")
    A_("2. **B 类**：先 `grep -rn \"bg_族名\" YYZA/game/script/` 确认没有该场景的戏；"
       "要补戏按 35pi 以族内**主用图为唯一参考**做 i2i，⛔ 不要用同一提示词重画。")
    A_("3. **画质**：库存未做 i2i 提质（%s MB）；确定要复用某族后，再走「以自身为参考的 i2i 提质」管线"
       "（试点读数见 `.workbuddy/memory/2026-10-21.md` 批 BF）。" % mb(stock_sz))
    A_("4. **不再回迁**：本表若决定永久退役某族，走 `python tools/trash_retire.py` 口径（项内最新 mtime >14 天才可清），"
       "⛔ 不直接 `rm`。")
    A_("")
    L.extend(gated_section(in_game, alias))
    return "\n".join(L) + "\n"


def gated_section(in_game, alias):
    """§四 门控下不可见：**只由代码结构算出来**，⛔ 不手写结论（判据 35oy）。

    背景：换图/扩戏后，某些 bg 文件在盘、名字也被 `get_week2_bg*()` 引用，
    但**没有任何玩家可达路径**能显示到它 ⇒ 既不是「零引用」（§一/§二 判不进去），
    也不是「已在用」。2026-10-24 实例：`bg_rose_pergola`（＝54b 盛花期）作为
    `get_week2_bg_progressive()` 的**一周目回落基名**存在，而唯一使用它的 label
    `search_rose_pergola` 有两道门控（`search_hub` 选项 `if check_week2_unlocked()`、
    `ESTATE_OFFCARD` gate=week2）⇒ 一周目进不去、二周目又被替成 drought ⇒ 永不可见。

    机械口径（四条同时成立才登记为「门控下不可见」）：
      ① 该 bg 名被 `week.rpy` 的 `BG_WEEK2_VARIANTS`／`BG_WEEK2_PROGRESSIVE` 用作**基名**
        （＝它同时是「未异变底」）；
      ② 它**只在** week2 映射 + `ESTATE_SCENE_BG`／`INVESTIGATION_SITES` 数据表 + `images_bg.rpy`
        声明 + 承载 label 的注释里出现 ⇒ **没有任何字面 `scene`／`show` 直挂它**
        （⚠️ 2026-10-24 修正：原先「在 ESTATE_SCENE_BG 里就可达」是错的——场景屏
        `estate_scene_bg()` 必过 `get_week2_bg()`，二周目必被替换）；
      ③ 该地点在 `ESTATE_OFFCARD` 里 gate=week2（玩家面只对二周目开放）；
      ④ `search_hub` 的入口选项同一 gate（`if check_week2_unlocked()`）。
    ⚠️ 任一条件取不到证 ⇒ 该名**不**进本段（宁缺勿错，⛔ 不用印象补）。
    """
    L = []
    A_ = L.append
    wk = (GAME / "systems" / "week.rpy").read_text(encoding="utf-8", errors="replace")
    em = (GAME / "data" / "estate_map.rpy").read_text(encoding="utf-8", errors="replace")
    ee = (GAME / "systems" / "estate_explore.rpy").read_text(encoding="utf-8", errors="replace")
    d1 = (GAME / "script" / "d1_arrival.rpy").read_text(encoding="utf-8", errors="replace")

    # ① week2 映射里的基名
    base_names = set(re.findall(r'"(bg_[A-Za-z0-9_]+)"\s*:\s*"bg_', wk))
    if not base_names:
        return L
    # ③④ 门控证据
    offcard_week2 = set(re.findall(r'"([a-z0-9_]+)":\s*\{"gate":\s*"week2"', em))
    place_label = dict(re.findall(r'"([a-z0-9_]+)":\s*"(search_[a-z_]+)"', ee))
    # ② 字面 scene/show 直挂（跳过注释行）—— 全工程扫
    literal = {}
    for p in GAME.rglob("*.rpy"):
        t = p.read_text(encoding="utf-8", errors="replace")
        for ln in t.splitlines():
            s = ln.strip()
            if s.startswith("#"):
                continue
            m = re.match(r"^(?:scene|show)\s+(?:expression\s+)?([A-Za-z_][\w]*)", s)
            if m:
                literal.setdefault(m.group(1), set()).add(str(p.relative_to(ROOT)))

    rows = []
    for n in sorted(base_names):
        if n in literal:                      # 有字面挂点 ⇒ 可达，⛔ 不算
            continue
        loc = n[3:]
        hit = [pl for pl in offcard_week2
               if place_label.get(pl) and (pl in loc or loc in pl)]
        if not hit:
            continue
        pl = hit[0]
        lb = place_label[pl]
        # ④ 入口选项同一 gate（`"去蔷薇园走走。" if check_week2_unlocked():` 紧接 jump <label>）
        gated_entry = bool(re.search(
            r'if\s+check_week2_unlocked\(\):\s*\n(?:[^\n]*\n){0,2}[^\n]*jump\s+%s\b' % re.escape(lb),
            d1))
        if not gated_entry:
            continue
        rows.append((n, pl, lb, n in in_game or bool(
            alias.get(n) and any(x in in_game for x in alias[n]))))

    if not rows:
        return L
    A_("---")
    A_("")
    A_("## 四、⛔ 门控下不可见（不是缺图、也不是待接线 —— **玩家没有路径看到它**）（%d 张）"
       % len(rows))
    A_("")
    A_("> 🔴 本段结论**由代码结构算出**（判据 35oy：声明式承诺必须有机械断言），⛔ 非人工印象。")
    A_("> 判定四条同时成立：① 该名是 `systems/week.rpy` 的 week2 映射**基名**（＝“未异变底”）；"
       "② 全工程**无字面 `scene`／`show` 直挂**它；③ 对应地点 `ESTATE_OFFCARD` gate=week2；"
       "④ `search_hub` 入口选项同为 `if check_week2_unlocked()`。")
    A_("> ⚠️ 勘误（2026-10-24）：先前以为「进了 `ESTATE_SCENE_BG` 就算可达」是**错的**——"
       "场景屏 `estate_scene_bg()` 必过 `get_week2_bg()`，二周目必被替换成衰败变体。")
    A_("")
    A_("| bg 名 | 门控地点 | 承载 label | 文件在位 | 为什么不显示 |")
    A_("| --- | --- | --- | :--: | --- |")
    for n, pl, lb, on_disk in rows:
        A_("| `%s` | `%s` | `%s` | %s | 一周目门控进不去；二周目被 `get_week2_bg*()` 换成衰败变体 |"
           % (n, pl, lb, "✅" if on_disk else "⛔"))
    A_("")
    A_("**处置**：⛔ 别当「待接线」补挂点（会破 C1：一周目进二周目限定场景即出戏）；"
       "⛔ 也别删文件（死资产留着，判据 35pj／28）。可选出路＝① 留作二周目**未异变对照**的另一处"
       "演出位；② 改作设定集／预告素材。")
    A_("")
    return L


def main():
    # 🔴 判据 36as：实测 `--help` 曾把这个脚本当成「没传参数」⇒ 直接写盘。
    #    守卫必须放在**任何写盘动作之前**，否则参数校验就失去了意义。
    guard(("--check",))
    check = "--check" in sys.argv
    text = build()
    if check:
        if not OUT.exists():
            print("CHECK-RC2: 产物不存在 %s ⇒ 不可比（先跑一次生成器）" % OUT.relative_to(ROOT))
            return 2
        cur = OUT.read_text(encoding="utf-8")
        if cur == text:
            print("CHECK-OK: 背景库存索引 与生成器一致")
            return 0
        print("CHECK-DRIFT: 背景库存索引 与生成器不一致（需重跑 tools/gen_bg_stock_index.py）")
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print("已写入 %s（%d 行 / %d 个 bg 名 / %d 字符）"
          % (OUT.relative_to(ROOT), text.count("\n"), len(re.findall(r"`bg_", text)), len(text)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
