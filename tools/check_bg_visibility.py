#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_bg_visibility.py —— BG 资产「玩家可见性」分级核查（screen 类筛查器）

为什么要有它（判据 35qs ／ 35oy ／ 35pn）
----------------------------------------------------------------------------
「在不在盘」「有没有被引用」「玩家看不看得到」是**三个不同问题**，混起来就会出假缺口
或假绿灯。实测两次事故：
① 2026-10-24 假缺口：只查同名文件 ⇒ 把「显式 image 声明指向异名真图」判成缺图，
   5 处 BG 被错误外发（看板 §七百七十·七）。
② 同日门控盲区：`bg_rose_pergola`(54b 盛花期) 在盘、被 `get_week2_bg*()` 当基名引用，
   但承载它的 label 带 week2 门控 ⇒ 玩家**永远看不到**，既不是「缺」也不是「在用」。

三级口径（本器唯一判据，⛔ 不按文件名或目录猜）
----------------------------------------------------------------------------
· **LIVE 真在用**：存在「玩家可达的显示路径」——
    a) 字面 `scene`/`show <名>`（跳过注释行）；或
    b) `ESTATE_SCENE_BG` 的值，且该地点**无 week2 门控**；或
    c) `ESTATE_SCENE_BG` 的值 + 有 week2 门控，但二周目会换成**另一个仍在盘的文件**
       （＝玩家能看到的那个变体，本名只是「未异变底」）。
· **GATED 门控不可见**：是该地点的 week2 基名，但二周目必被替换、一周目门控进不去 ⇒
    没有任何路径显示到它本身。⛔ 别当「待接线」补挂点（会破 C1），⛔ 也别删文件（35pj）。
· **STOCK 库存在位未用**：文件在盘、无任何显示路径、且不在 week2 基名之列。

退出码（screen 类语义）：0＝全部可解释（含 GATED/STOCK，均有台账依据）；1＝有 UNKNOWN
（无法归类的资产 ⇒ 必须人工判读，判据 35pd：UNKNOWN 判红不判绿）；2＝解析异常。

🔴 扫描面判据（判据 29ey·补4 · 2026-10-26 加）：1＝**扫描面异常**，与 UNKNOWN 同级判红。
----------------------------------------------------------------------------
背景：本器判门控用的是 `gate = offcard.get(pid, "always")`——**默认值 always**。于是
「`ESTATE_OFFCARD` 少解析一条」（键名写坏、跨行正则漏抽、条目被注释掉）不会报错，只会让
那个地点**静默判 LIVE**：本该二周目限定的底图，一周目就显示出来，**无红、无异常、无提示**。
⇒ 三条扫描面判据（两路口径交叉验证，⛔ 不许一起错）：
  ① **条目数对账**：`ESTATE_OFFCARD` 块切分（花括号配平）条目数／键集 必须等于
     `collect_gates()` 那条宽松跨行正则的解析结果。
  ② **gate 值域**：gate ∈ {always, week2, day}；gate=day 必须带 1..7 的 day。
  ③ **pid 同源**：`ESTATE_SCENE_BG` 的每个地点 ∈ 卡片窗(`INVESTIGATION_MAP`) ∪ `ESTATE_OFFCARD`；
     反向 `ESTATE_OFFCARD` 的每个地点都必须在 `ESTATE_SCENE_BG` 里（否则白登记一张不存在的底图）。
三条全绿时打一行「扫描面自检」射程读数（判据 35ny：rc=0 ≠ 判据真的跑过了）。
`--json` 时 stdout 保持**纯列表**（ctrl 按 name 取值），扫描面异常写 stderr。

用法：
    python tools/check_bg_visibility.py            # 全量分级（默认·只读）
    python tools/check_bg_visibility.py --json     # 机器可读
    python tools/check_bg_visibility.py --help     # ⛔ 探测不得触发写盘
"""
import io
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
BGDIR = os.path.join(GAME, "images", "bg")
EXTS = (".jpg", ".jpeg", ".png", ".webp")


def read(p):
    with io.open(p, "rb") as f:
        return f.read().decode("utf-8", errors="replace")


def collect_files():
    """盘上 BG 文件（stem → 相对路径）。"""
    out = {}
    if not os.path.isdir(BGDIR):
        return out
    for fn in sorted(os.listdir(BGDIR)):
        stem, ext = os.path.splitext(fn)
        if ext.lower() in EXTS:
            out[stem] = "images/bg/" + fn
    return out


def collect_declared():
    """显式 `image <名> = "路径"` 声明（后声明者胜，镜像 Ren'Py init offset 覆盖）。

    返回 (all_names, declared_paths)。⛔ 与 gen_art_ledger.on_disk() 同口径：
    只查同名文件是假缺口事故的根因（35qs ①）。
    """
    all_names, paths, order = set(), {}, {}
    rpys = []
    for root, _, files in os.walk(GAME):
        for fn in files:
            if fn.endswith(".rpy"):
                rpys.append(os.path.join(root, fn))
    for fidx, fp in enumerate(sorted(rpys)):
        t = read(fp)
        for m in re.finditer(r'^\s*image\s+([A-Za-z_][A-Za-z0-9_ ]*?)\s*=\s*(.+?)\s*$', t, re.M):
            nm, rhs = m.group(1).strip(), m.group(2)
            all_names.add(nm)
            q = re.match(r'^\s*["\']([^"\']+)["\']', rhs)
            if q:
                key = (fidx, m.start())
                if nm not in order or key > order[nm]:
                    order[nm] = key
                    paths[nm] = q.group(1)
        for m in re.finditer(r'declare_image\(\s*["\']([^"\']+)["\']', t):
            all_names.add(m.group(1))
        for m in re.finditer(r'renpy\.image\(\s*["\']([^"\']+)["\']', t):
            all_names.add(m.group(1))
    return all_names, paths


def collect_literal_refs():
    """字面显示挂点：`scene`/`show` ＋ screen 里的 `add "bg_…"`。

    ⚠️ 2026-10-24 修（STOCK 假阳 18 张的根因之一）：
      ① screen 里的背景是 `add "bg_estate_plan"`（`estate_map_screen.rpy:254`），
         不是 `scene`/`show` ⇒ 旧口径把探路屏底图判成「无显示路径」。
      ② ⛔ 不认 `play_bg("bg_darkroom")`：`play_bg()`（`data/audio_map.rpy:498`）是
         **音频**入口（BGM/SFX/环境音），同名只是 key 巧合，与背景图无关
         （实测 `bg_darkroom` 只在 MUSIC 表里当键，图本身另有 scene）。

    返回 {bg 名: {来源文件...}}。
    """
    out = {}
    for root, _, files in os.walk(GAME):
        for fn in files:
            if not fn.endswith(".rpy"):
                continue
            fp = os.path.join(root, fn)
            rel = os.path.relpath(fp, ROOT)
            for ln in read(fp).splitlines():
                s = ln.strip()
                if s.startswith("#"):
                    continue
                m = re.match(r'^(?:scene|show)\s+(?:expression\s+)?([A-Za-z_]\w*)', s)
                if m:
                    out.setdefault(m.group(1), set()).add(rel)
                    continue
                m = re.match(r'^add\s+["\'](bg_[A-Za-z0-9_]+)["\']', s)
                if m:
                    out.setdefault(m.group(1), set()).add(rel)
    return out


def collect_aliases():
    """`image <别名> = "images/bg/<文件主干>.ext"` ⇒ 别名 → {被指向的主干…}。

    ⚠️ 2026-10-24 修（STOCK 假阳的第二根因）：旧口径只做**正向**解析
    （名 → 文件），没做**反向**——`bg_agency` 本体零 scene，但 `bg_office`（剧本旧称）
    指向它并有 scene ⇒ 旧口径把 `bg_agency` 判「在盘无路径」。
    实测这类误判占 18 张 STOCK 的一半（agency/cafe_day/guestroom_night/salon_meeting
    各自的旧称 bg_office/bg_cafe/bg_room/bg_salon 都在用）。
    """
    t = read(os.path.join(GAME, "images_bg.rpy"))
    out = {}
    for m in re.finditer(
            r'^image\s+([A-Za-z_]\w*)\s*=\s*"images/bg/([A-Za-z0-9_]+)\.(?:jpg|jpeg|png|webp)"',
            t, re.M):
        out.setdefault(m.group(1), set()).add(m.group(2))
    return out


def collect_week2():
    """week2 异变映射：(基名集合, {基名→[变体...]}, 全部变体集合)。

    ⚠️ 2026-10-24 修（STOCK 假阳第三根因）：变体名（`bg_greenhouse_81b` 等）**没有任何
       字面 scene/show**——它们由 `scene expression get_week2_bg_progressive("bg_greenhouse")`
       在**运行期**返回（`d1_arrival.rpy:1137/1164/1191`）。旧口径只认字面名 ⇒ 全部误判 STOCK。
       ⇒ 变体必须视为「被 dynamic 挂点消费」= 真在用。
    """
    wk = read(os.path.join(GAME, "systems", "week.rpy"))
    one = dict(re.findall(r'"(bg_[A-Za-z0-9_]+)"\s*:\s*"(bg_[A-Za-z0-9_]+)"', wk))
    prog = {}
    m = re.search(r"define BG_WEEK2_PROGRESSIVE = \{(.*?)\n\}", wk, re.S)
    if m:
        for k, body in re.findall(r'"(bg_[A-Za-z0-9_]+)"\s*:\s*\[(.*?)\]', m.group(1), re.S):
            prog[k] = re.findall(r'"(bg_[A-Za-z0-9_]+)"', body)
    variants = set(one.values())
    for vs in prog.values():
        variants.update(vs)
    return set(one) | set(prog), {"one": one, "prog": prog}, variants


def collect_dynamic_refs():
    """动态取值挂点消费的变体集合。

    支持两种形态（2026-12-10 新增第二种）：
      ① 单行：`scene expression get_week2_bg*( "base" )`
      ② 拆行：`$ _visit_bg = get_week2_bg*( "base" )` … `scene expression _visit_bg`
    为什么必须支持 ②：剧本已把「取值」与「上屏」拆开（d1_arrival.rpy:1253-1254），
    只认 ① 会把实际在用的 rose 变体误判 STOCK（本器读数偏保守 ⇒ 排序失真，
    且对照 ③ 的注入不再改变 STOCK，等于判据无牙）。

    返回 (被动态消费的 bg 名集合, 调用点文件集合)。⛔ 只认「变量确实进 scene」的形态：
    若某处只 call 函数不 scene，则该函数的变体不可见（本器不假设）。
    """
    consumed, sites = set(), set()
    inline_re = re.compile(
        r'^\s*scene\s+expression\s+get_week2_bg(?:_progressive)?\(\s*"([^"]+)"')
    assign_re = re.compile(
        r'^\s*\$\s*([A-Za-z_]\w*)\s*=\s*get_week2_bg(?:_progressive)?\(\s*"([^"]+)"')
    scene_var_re = re.compile(r'^\s*scene\s+expression\s+([A-Za-z_]\w*)\s*(?:with\b|$)')
    bases, w2, variants = collect_week2()
    for root, _, fs in os.walk(GAME):
        for fn in fs:
            if not fn.endswith(".rpy"):
                continue
            fp = os.path.join(root, fn)
            assigns = {}
            for no, ln in enumerate(read(fp).splitlines(), 1):
                m = inline_re.match(ln)
                if m:
                    base = m.group(1)
                    sites.add(os.path.relpath(fp, ROOT))
                    consumed.update(w2["prog"].get(base, []))
                    if base in w2["one"]:
                        consumed.add(w2["one"][base])
                    continue
                m = assign_re.match(ln)
                if m:
                    assigns[m.group(1)] = (no, m.group(2))
                    continue
                m = scene_var_re.match(ln)
                if not m:
                    continue
                hit = assigns.get(m.group(1))
                if not hit or hit[0] >= no:
                    continue          # 只认「先赋值、后上屏」，且同一文件内
                base = hit[1]
                sites.add(os.path.relpath(fp, ROOT))
                consumed.update(w2["prog"].get(base, []))
                if base in w2["one"]:
                    consumed.add(w2["one"][base])
    return consumed, sites


def _block_text(text, header_re):
    """切出 `define X = { … }` 的**块体**（花括号配平，⛔ 不用 `.*?\\n}` 偷懒）。

    ⚠️ 为什么必须配平：`.*?\\n\\}` 在「块内某行以 `}` 开头」或「块后紧跟别的字典」时
       会提前截断 ⇒ 第二路与第一路一起漏（判据 29ey：交叉验证的两路⛔不许一起错）。
    """
    m = re.search(header_re, text, re.M)
    if not m:
        return None
    i = text.find("{", m.end() - 1)
    if i < 0:
        return None
    depth, j = 0, i
    while j < len(text):
        c = text[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
        j += 1
    return None


def _split_entries(block):
    """把块体切成 `[(键, 条目体), …]`（只扫**顶层** `"key": {` 条目）。"""
    out, i, n = [], 0, len(block)
    entry_re = re.compile(r'"([a-z0-9_]+)"\s*:\s*\{')
    while i < n:
        m = entry_re.search(block, i)
        if not m:
            break
        j, depth = m.end() - 1, 0
        while j < n:
            c = block[j]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        out.append((m.group(1), block[m.end():j]))
        i = j + 1
    return out


def collect_card_ids():
    """卡片窗地点 id 集合（单一事实源＝`data/investigation_map.rpy` 的 `INVESTIGATION_MAP`）。

    ⭐ 为什么要它：`ESTATE_SCENE_BG` 里的地点**要么在卡片窗、要么在 `ESTATE_OFFCARD`**；
    两者都不在 ⇒ `offcard.get(pid, "always")` 取默认值 ⇒ 该地点的底图被**无条件判 LIVE**，
    若它本该二周目限定，玩家一周目就会看到（无红、无异常、无提示）。
    """
    body = _block_text(read(os.path.join(GAME, "data", "investigation_map.rpy")),
                       r"^define INVESTIGATION_MAP = \{")
    if body is None:
        return set()
    return set(re.findall(r'"id"\s*:\s*"([a-z0-9_]+)"', body))


GATE_VALUES = ("always", "week2", "day")


def collect_scan_problems():
    """扫描面异常（判据 29ey：dead+=1 ⇒ rc>0，⛔ 不许静默通过）。

    三条，全部是「**解析漏一条＝静默判 LIVE**」这一族：

    ① **条目数对账**：`ESTATE_OFFCARD` 块内顶层条目数（第二路·块切分）必须等于
       `collect_gates()` 那条宽松跨行正则抽到的条数。少一条 ⇒ 该地点在 `judge_name()`
       里走 `offcard.get(pid, "always")` 的**默认值**，gate=week2 的地点被当 always。
    ② **gate 值域**：每条 gate ∈ {always, week2, day}，且 gate=day 必须带 1..7 的 day
       （不认识的值会被当成「非 week2」⇒ 同样静默 LIVE）。
    ③ **pid 同源**：`ESTATE_SCENE_BG` 的每个地点 ∈ 卡片窗 ∪ `ESTATE_OFFCARD`；
       反向：`ESTATE_OFFCARD` 的每个地点都必须在 `ESTATE_SCENE_BG` 里（否则那条门控
       登记的是张不存在的底图，白登记）。
    """
    probs = []
    offcard, _pl, scene_bg, _d1 = collect_gates()
    em = read(os.path.join(GAME, "data", "estate_map.rpy"))
    block = _block_text(em, r"^define ESTATE_OFFCARD = \{")
    if block is None:
        return ["ESTATE_OFFCARD 块切分失败（`define ESTATE_OFFCARD = {` 找不到）"]

    entries = _split_entries(block)
    if len(entries) != len(offcard):
        probs.append("ESTATE_OFFCARD 条目数对账：块内 %d 条 ≠ gate 正则解析 %d 条"
                     "（差额条目会走 `offcard.get(pid,\"always\")` 默认值 ⇒ 静默判 LIVE）"
                     % (len(entries), len(offcard)))
    if set(k for k, _ in entries) != set(offcard):
        probs.append("ESTATE_OFFCARD 键集不一致：块内 %s ｜ 正则 %s"
                     % (sorted(k for k, _ in entries), sorted(offcard)))

    for key, body in entries:
        gm = re.search(r'"gate"\s*:\s*"([A-Za-z0-9_]+)"', body)
        if not gm:
            probs.append("ESTATE_OFFCARD[%s] 缺 `gate` 键（⇒ 默认 always）" % key)
            continue
        gate = gm.group(1)
        if gate not in GATE_VALUES:
            probs.append("ESTATE_OFFCARD[%s] gate=%r ∉ %s（不认识的 gate 一律按非 week2 处理）"
                         % (key, gate, list(GATE_VALUES)))
        if gate == "day":
            dm = re.search(r'"day"\s*:\s*(\d+)', body)
            if not dm or not (1 <= int(dm.group(1)) <= 7):
                probs.append("ESTATE_OFFCARD[%s] gate=day 但 day=%s ∉ 1..7"
                             % (key, dm.group(1) if dm else "(缺失)"))

    card_ids = collect_card_ids()
    if not card_ids:
        probs.append("卡片窗解析为空（`INVESTIGATION_MAP` 的 `\"id\"` 一个都没抽到 ⇒ 同源判据无意义）")
    else:
        orphan = sorted(p for p in scene_bg if p not in card_ids and p not in offcard)
        if orphan:
            probs.append("ESTATE_SCENE_BG 里 %d 个地点既不在卡片窗也不在 ESTATE_OFFCARD：%s"
                         "（`offcard.get(pid,\"always\")` 取默认值 ⇒ 底图无条件判 LIVE）"
                         % (len(orphan), "、".join(orphan)))
        nobg = sorted(p for p in offcard if p not in scene_bg)
        if nobg:
            probs.append("ESTATE_OFFCARD 里 %d 个地点在 ESTATE_SCENE_BG 里没有底图：%s"
                         "（门控登记了一张不存在的底图）" % (len(nobg), "、".join(nobg)))
    return probs


def scan_surface_stats():
    """扫描面判据的**射程读数**（判据 35ny：rc=0 ≠ 判据真的跑过了）。

    ⚠️ 为什么单独给读数：三条判据在「零问题」时是**静默的**——如果哪天块切分/卡片窗解析
    整体失效（比如 define 改名），`collect_scan_problems()` 可能一条都产不出，而 rc 照样 0
    ⇒ 看上去全绿、其实判据空转。所以把「实际查了几条、对账是否一致」打到屏幕上。
    """
    offcard, _pl, scene_bg, _d1 = collect_gates()
    block = _block_text(read(os.path.join(GAME, "data", "estate_map.rpy")),
                        r"^define ESTATE_OFFCARD = \{")
    entries = _split_entries(block) if block is not None else []
    card_ids = collect_card_ids()
    return {"entries": len(entries), "regex": len(offcard),
            "scene_bg": len(scene_bg), "cards": len(card_ids)}


def collect_gates():
    """玩家面门控证据：ESTATE_OFFCARD gate=week2 的地点 与 场景 label 映射。"""
    em = read(os.path.join(GAME, "data", "estate_map.rpy"))
    offcard = dict(re.findall(
        r'"([a-z0-9_]+)":\s*\{"gate":\s*"([a-z0-9]+)"', em))
    ee = read(os.path.join(GAME, "systems", "estate_explore.rpy"))
    place_label = dict(re.findall(r'"([a-z0-9_]+)":\s*"(search_[a-z_]+)"', ee))
    es = read(os.path.join(GAME, "data", "estate_scene.rpy"))
    m = re.search(r"define ESTATE_SCENE_BG = \{(.*?)\n\}", es, re.S)
    scene_bg = dict(re.findall(r'"([^"]+)":\s*"([^"]+)"', m.group(1))) if m else {}
    d1 = read(os.path.join(GAME, "script", "d1_arrival.rpy"))
    return offcard, place_label, scene_bg, d1


def resolve(name, declared_paths):
    """名 → 盘上相对路径（显式声明优先，回落 declare_image 同名扫描）。"""
    if name in declared_paths:
        rel = declared_paths[name]
        p = os.path.join(GAME, rel.replace("/", os.sep))
        return rel if os.path.exists(p) else None
    for d in ("", "bg/"):
        for e in EXTS:
            rel = "images/%s%s%s" % (d, name, e)
            if os.path.exists(os.path.join(GAME, rel)):
                return rel
    return None


def classify():
    """两阶段分级：**先名字后文件**（2026-10-24 修，STOCK 假阳的最后根因）。

    🔴 为什么必须分两阶段：一个文件可被**多个名字**指向（别名 `/` 异名显式声明），
       例如 `bg_room_ito_study.jpg` 被 `bg_ito_room` 指向、`bg_rose_pergola_54b.jpg`
       被 `bg_rose_pergola` 指向。若按「文件名」判，这些文件永远零字面挂点 ⇒ 假 STOCK。
       ⇒ 正解：先给**每个 image 名**判级，再让文件取「指向它的名字里最强的一级」
       （LIVE > GATED > STOCK）。这样 GATED 也能正确传播
       （54b 被门控名指向 ⇒ 54b 本身玩家同样看不到）。
    """
    files = collect_files()
    declared, dpaths = collect_declared()
    literal = collect_literal_refs()
    alias = collect_aliases()
    bases, w2, w2_variants = collect_week2()
    dynamic, dyn_sites = collect_dynamic_refs()
    offcard, place_label, scene_bg, d1 = collect_gates()

    # ---------- 阶段一：名字级判级 ----------
    bg2place = {}
    for pid, nm in scene_bg.items():
        bg2place.setdefault(nm, pid)

    def judge_name(name):
        """返回 (level, why)。⛔ 只看这个**名字**自身的可达性。"""
        if name in literal:
            return "LIVE", "字面挂点：%s" % ", ".join(sorted(literal[name])[:2])

        # (a2) 动态取值：变体由 `scene expression get_week2_bg*(base)` 在运行期返回
        if name in dynamic:
            return "LIVE", ("经 scene expression 动态挂点消费（%s）"
                            % ", ".join(sorted(dyn_sites)[:2]))

        pid = bg2place.get(name)
        if pid:
            gate = offcard.get(pid, "always")
            if gate != "week2":
                return "LIVE", "ESTATE_SCENE_BG[%s]（gate=%s）" % (pid, gate)
            variants = (w2["prog"].get(name)
                        or ([w2["one"][name]] if name in w2["one"] else []))
            live_var = next((v for v in variants if resolve(v, dpaths)), None)
            if live_var and live_var != name:
                return "GATED", ("ESTATE_SCENE_BG[%s] gate=week2 ⇒ 玩家面显示 %s，本名是未异变底"
                                 % (pid, live_var))
            return "GATED", "ESTATE_SCENE_BG[%s] gate=week2 且无可用变体" % pid

        if name in bases:
            loc = name[3:]
            hit = [pl for pl, g in offcard.items()
                   if g == "week2" and (pl in loc or loc in pl)
                   and re.search(r'if\s+check_week2_unlocked\(\):\s*\n(?:[^\n]*\n){0,2}[^\n]*jump\s+%s\b'
                                 % re.escape(place_label.get(pl, "\x00")), d1)]
            if hit:
                return "GATED", "week2 基名 + 入口门控（%s）" % hit[0]
            return "UNKNOWN", "week2 基名但取不到门控证据（⛔ 需人工判读）"

        if name in files or resolve(name, dpaths):
            return "STOCK", "该名无任何显示路径"
        return "UNKNOWN", "声明指向的文件在位，但既无挂点也非库存（⛔ 需人工判读）"

    # 射程限定：只判 bg_ 前缀（35la：⛔ 不把 spr/cg/ui 混进来，实测会产 955 条假 UNKNOWN）
    names = sorted(n for n in (set(files) | set(declared)) if n.startswith("bg_"))
    name_level, name_why = {}, {}
    for nm in names:
        if not resolve(nm, dpaths):
            continue                      # 解析不出 ⇒ 不在本器射程（check_image_defined 管）
        lv, why = judge_name(nm)
        name_level[nm], name_why[nm] = lv, why

    # ---------- 阶段二：文件级（取指向它的名字里最强的一级）----------
    RANK = {"LIVE": 3, "GATED": 2, "STOCK": 1, "UNKNOWN": 0}
    file_owners = {}                      # 文件主干 → [名字...]
    for nm in name_level:
        rel = resolve(nm, dpaths)
        if not rel:
            continue
        stem = os.path.splitext(os.path.basename(rel))[0]
        file_owners.setdefault(stem, []).append(nm)
    # 别名指向也算（旧称 → 主干），但别名本身必须在名字集合里才有意义
    for al, targets in alias.items():
        for stem in targets:
            if al in name_level:
                file_owners.setdefault(stem, [])
                if al not in file_owners[stem]:
                    file_owners[stem].append(al)

    rows = []
    for stem in sorted(file_owners):
        owners = file_owners[stem]
        best = max(owners, key=lambda n: RANK[name_level[n]])
        lv = name_level[best]
        parts = []
        for n in sorted(owners, key=lambda x: -RANK[name_level[x]]):
            tag = "本名" if n == stem else "指向名"
            parts.append("%s `%s`[%s]：%s" % (tag, n, name_level[n], name_why[n]))
        rows.append({
            "name": stem,
            "file": resolve(best, dpaths),
            "level": lv,
            "via": best,
            "owners": [{"name": n, "level": name_level[n], "why": name_why[n]}
                       for n in sorted(owners, key=lambda x: -RANK[name_level[x]])],
            "why": "；".join(parts),
        })
    return rows


def main():
    if "--help" in sys.argv or "-h" in sys.argv:   # 判据 35nq：探测不得写盘
        print(__doc__)
        return 0
    as_json = "--json" in sys.argv
    try:
        rows = classify()
        scan_problems = collect_scan_problems()     # 判据 29ey·补4：扫描面异常 ⇒ 必红
    except Exception as exc:                        # noqa: BLE001
        print("❌ 解析异常：%s" % exc)
        return 2

    if as_json:
        # ⚠️ stdout 必须保持**纯列表**（ctrl 的 levels_of() 按 name 取值，改形态即断）
        # ⇒ 扫描面异常走 stderr，rc 仍然反映它。
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        for p in scan_problems:
            sys.stderr.write("❌ 扫描面异常：%s\n" % p)
        bad = bool(scan_problems) or any(r["level"] == "UNKNOWN" for r in rows)
        return 1 if bad else 0

    buckets = {"LIVE": [], "GATED": [], "STOCK": [], "UNKNOWN": []}
    for r in rows:
        buckets[r["level"]].append(r)

    print("=" * 96)
    print("BG 资产可见性分级（判据 35qs/35oy：在位 ≠ 被引用 ≠ 玩家可见）")
    print("=" * 96)
    print("射程：解析到 %d 个 BG 名（盘上文件 %d 个 ｜ 已声明 %d 个）"
          % (len(rows), len(collect_files()), len(collect_declared()[0])))
    print()
    label = {"LIVE": "✅ LIVE 真在用", "GATED": "⛔ GATED 门控不可见",
             "STOCK": "🟡 STOCK 在盘未用", "UNKNOWN": "❌ UNKNOWN 需人工判读"}
    for k in ("LIVE", "GATED", "STOCK", "UNKNOWN"):
        print("%-24s %d" % (label[k], len(buckets[k])))
    print()
    for k in ("GATED", "UNKNOWN"):
        if not buckets[k]:
            continue
        print("--- %s ---" % label[k])
        for r in buckets[k]:
            print("  `%s`  →  %s" % (r["name"], r["why"]))
        print()

    # 射程自检（判据 35ny：rc=0 ≠ 射程里还有东西）
    n_files = len(collect_files())
    if n_files < 100:
        print("❌ 射程自检失败：盘上 BG 仅 %d 个（预期 >=100）⇒ 目录或解析可能坏了" % n_files)
        return 1
    print("射程自检：盘上 BG %d 个（>=100 ✅）｜分级合计 %d = LIVE %d + GATED %d + STOCK %d + UNKNOWN %d"
          % (n_files, len(rows), len(buckets["LIVE"]), len(buckets["GATED"]),
             len(buckets["STOCK"]), len(buckets["UNKNOWN"])))

    if scan_problems:
        print()
        print("❌ 扫描面异常 %d 条（判据 29ey·补4：解析漏一条 ⇒ `offcard.get(pid,\"always\")` "
              "取默认值 ⇒ 该地点底图静默判 LIVE）:" % len(scan_problems))
        for p in scan_problems:
            print("  · %s" % p)
        return 1

    st = scan_surface_stats()
    print()
    print("扫描面自检（判据 29ey·补4，三条全绿才静默）："
          "ESTATE_OFFCARD 块切分 %d 条 = gate 正则 %d 条 %s｜scene_bg %d 地点 ⊆ 卡片窗 %d ∪ OFFCARD %d %s"
          % (st["entries"], st["regex"], "✅" if st["entries"] == st["regex"] else "❌",
             st["scene_bg"], st["cards"], st["regex"],
             "✅" if (st["cards"] and st["scene_bg"]) else "❌"))

    if buckets["UNKNOWN"]:
        print()
        print("❌ 有 %d 个 UNKNOWN（判据 35pd：UNKNOWN 判红不判绿）⇒ 必须人工判读后收口"
              % len(buckets["UNKNOWN"]))
        return 1
    print()
    print("✅ 全部可解释：LIVE/GATED/STOCK 三级均有台账依据，无 UNKNOWN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
