# -*- coding: utf-8 -*-
import io, re, ast, sys, os
_real_stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
_CAPTURE = io.StringIO()

class _Tee:
    """⭐ 2026-10-17：边打印边留存一份到 _CAPTURE，供末尾按 ❌ 计数定退出码（原脚本恒 rc=0）。"""
    def write(self, s):
        _real_stdout.write(s)
        _CAPTURE.write(s)
    def flush(self):
        _real_stdout.flush()

sys.stdout = _Tee()

# ⭐ 2026-10-26（判据 29ey·补2）：扫描面从「只读一个数据文件」扩成「数据文件 ＋ 全库 `label`/`image`
#   声明 ＋ 矛盾表键集」。⇒ 仓库根**只写这一处**：沙箱式阳性对照（`ctrl_gate_common._patch_gate`）
#   靠替换这条字符串把扫描面指到沙箱；⛔ 别再写第二份绝对路径（第二份不会被替换＝对照静默扫真仓库）。
_DEF_ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
ROOT = os.environ.get("YYZA_ROOT") or _DEF_ROOT
GAME = os.path.join(ROOT, "YYZA", "game")
fp = os.environ.get("YYZA_INV_SITES") or os.path.join(GAME, "data", "investigation_sites.rpy")
txt = io.open(fp, encoding='utf-8').read()

m = re.search(r'define\s+INVESTIGATION_SITES\s*=\s*', txt)
expr = txt[m.end():]
# expr 到文件末尾应为一个完整 dict 字面量
SITES = ast.literal_eval(expr)

print("=== INVESTIGATION_SITES 顶层键 ===")
for k in SITES.keys():
    v = SITES[k]
    kind = type(v).__name__
    has_req = "required" in v if isinstance(v, dict) else False
    print("  %-16s -> %s  (keys: %s)" % (k, kind, ",".join(list(v.keys())[:6]) if isinstance(v,dict) else ""))

print("\n=== 检查 ambient_anomaly 错位 ===")
print("  'ambient_anomaly' 是否为顶层伪站点:", "ambient_anomaly" in SITES)
for sid in ("hellgate","ito_room","hisae_room"):
    site = SITES.get(sid, {})
    print("  站点内 %-12s 含 ambient_anomaly 字段: %s" % (sid, "ambient_anomaly" in site))

print("\n=== required ↔ type=H 热点 闭环 ===")
for sid, site in SITES.items():
    if not isinstance(site, dict):
        print("  [异常] %s 的值不是站点 dict: %r" % (sid, type(site))); continue
    hspots = [hs for hs in site.get("hotspots", []) if hs.get("type")=="H"]
    hids = {hs.get("clue_id") for hs in hspots}
    req = set(site.get("required", []))
    free = site.get("free_mode")
    missing_field = [hs.get("id") for hs in hspots if not all(k in hs for k in ("clue_id","title","text"))]
    line = "  %-15s free=%-5s required=%s H热点=%s" % (sid, str(bool(free)), sorted(req), sorted(hids))
    if req - hids:
        line += "  ❌ required 无对应H热点: %s" % sorted(req-hids)
    if hids - req and not free:
        line += "  ⚠️ H热点不在required(可漏): %s" % sorted(hids-req)
    if missing_field:
        line += "  ❌ H热点缺字段: %s" % missing_field
    print(line)

print("\n=== unlock_hotspots 引用完整性 ===")
for sid, site in SITES.items():
    if not isinstance(site, dict): continue
    allids = {hs.get("id") for hs in site.get("hotspots", [])}
    for hs in site.get("hotspots", []):
        for ae in hs.get("accepts_evidence", []):
            for tgt in ae.get("unlock_hotspots", []):
                if tgt not in allids:
                    print("  ❌ %s.%s 解锁不存在热点: %s" % (sid, hs.get("id"), tgt))
print("  (无输出=全部 unlock 目标存在)")

print("\n=== 所有热点 id 唯一性 ===")
for sid, site in SITES.items():
    if not isinstance(site, dict): continue
    ids = [hs.get("id") for hs in site.get("hotspots", [])]
    dup = {x for x in ids if ids.count(x)>1}
    if dup: print("  ❌ %s 热点id重复: %s" % (sid, dup))
print("  (无输出=id唯一；坐标另见下节判据 [①]，⛔ 那条已从提示行升为判红并进退出码)")

print("\n=== on_click / contradiction / closeup 引用 ===")
for sid, site in SITES.items():
    if not isinstance(site, dict): continue
    for hs in site.get("hotspots", []):
        if hs.get("on_click"):
            print("  on_click: %s.%s -> %s (type=%s, week_lock=%s, cid=%s)" %
                  (sid, hs.get("id"), hs["on_click"], hs.get("type"), hs.get("week_lock"), hs.get("contradiction_id")))
        if hs.get("closeup"):
            print("  closeup: %s.%s -> image=%s" % (sid, hs.get("id"), hs["closeup"].get("image")))


# ============================================================================
# ⭐ 2026-10-26（判据 29ey·补2）：把「字段在场」升级成「内容对不对」。
#   原器对 x/y 只打 ⚠️（不进退出码）、对 on_click/closeup.image/contradiction_id/week_lock
#   **只打印不判** ⇒ 热点飞出屏外、label 改名、特写图名写错、矛盾 id 漂移、week_lock 写 9
#   全部静默通过（玩家面症状：点不到／点了没反应／空图占位／永不出现）。
#   🔴 值域**实扫取证**（⛔ 不照普查文档括号抄——那是 2026-10-26 07:37 的读数，已漂移）：
#      x 73 值/44 不同/min 0.100/max 0.862；y 73 值/42 不同/min 0.157/max 0.830；
#      on_click 1 处（call 形态 1）；closeup.image 2 处；contradiction_id 1 处；week_lock 1 处（=2）；
#      label 集 599（391 个 .rpy）；image 声明集 1238；HIDDEN_CONTRADICTIONS 键 6。
#   🔴 零候选＝扫描面异常（普查 §三惯例）：dead 计入 FAIL ⇒ rc>0，⛔ 不许静默通过。
# ============================================================================

def _read(p):
    """按 UTF-8 读（errors=replace：⛔ 一个坏字节不该让整条判据静默消失）。"""
    return io.open(p, encoding='utf-8', errors='replace').read()


def _rpy_files():
    """全库 .rpy 清单（`YYZA/game` 下；⛔ 不含 .rpyc／*.bak_*）——判据 35id：扫描面必须可打印。"""
    out = []
    for dp, _dns, fns in os.walk(GAME):
        for fn in fns:
            if fn.endswith('.rpy'):
                out.append(os.path.join(dp, fn))
    return sorted(out)


_RE_LABEL = re.compile(r'^label\s+([^\s:()]+)\s*[(:]', re.M)
_RE_IMAGE = re.compile(r'^image\s+([^\n=]+?)\s*=', re.M)
_RE_HC_DEF = re.compile(r'^(?:define|default)\s+HIDDEN_CONTRADICTIONS\s*=\s*', re.M)


def _balanced(text, i):
    """从 text[i] 的开括号起，返回**配平片段**（跳过字符串与 `#` 注释）；失败给 None。

    ⛔ 为什么不直接 `ast.literal_eval(切片到文件尾)`：`hidden_contradictions.rpy` 的
    `define HIDDEN_CONTRADICTIONS = {…}` 之后还有两个 `define`（奖励表/视觉提示表）
    ⇒ 切到文件尾必然 `invalid syntax`（2026-10-26 实测，第一版就栽在这条上）。
    """
    pairs = {'{': '}', '[': ']', '(': ')'}
    opener = text[i]
    closer = pairs.get(opener)
    if closer is None:
        return None
    n = len(text)
    j = i + 1
    depth = 1
    while j < n:
        c = text[j]
        if c == '#':                       # 行注释：数据表里大量内联注释
            k = text.find('\n', j)
            if k < 0:
                return None
            j = k
            continue
        if c in '"\'':
            q = text[j:j + 3]
            if q not in ('"""', "'''"):
                q = c
            j += len(q)
            while j < n:
                if text[j] == '\\':
                    j += 2
                    continue
                if text.startswith(q, j):
                    j += len(q)
                    break
                j += 1
            continue
        if c == opener:
            depth += 1
        elif c == closer:
            depth -= 1
            if depth == 0:
                return text[i:j + 1]
        j += 1
    return None


def _contradiction_keys():
    """矛盾表键集＝`HIDDEN_CONTRADICTIONS` 顶层键。

    口径＝运行期唯一查表处 `systems/hidden_contradictions.rpy:86`
    `if hc_id not in HIDDEN_CONTRADICTIONS: return False`（⇒ 键写错＝该矛盾**永远捕捉不到**，
    fail-closed 静默版）。⛔ 不并入 `CONTRADICTION_PAIRS`（那是另一套双证指认系统，键形态不同）。
    """
    p = os.path.join(GAME, "data", "hidden_contradictions.rpy")
    if not os.path.exists(p):
        return set()
    s = _read(p)
    mm = _RE_HC_DEF.search(s)
    if mm:
        i = s.find('{', mm.end())
        frag = _balanced(s, i) if i >= 0 else None
        if frag:
            try:
                d = ast.literal_eval(frag)
                if isinstance(d, dict):
                    return set(d.keys())
            except Exception:
                pass
    # 兜底：4 空格缩进的顶层键（⛔ 只在前一路失败时用；两路都空 ⇒ 上面按「候选 0」判红）
    return set(re.findall(r'^    "([A-Za-z0-9_]+)":\s*\{', s, re.M))


def _collect_sets():
    """一次遍历抽三类集合（label 名／image 名／矛盾表键）。"""
    labels, images = {}, {}
    files = _rpy_files()
    for p in files:
        s = _read(p)
        for mm in _RE_LABEL.finditer(s):
            labels.setdefault(mm.group(1), p)
        for mm in _RE_IMAGE.finditer(s):
            images.setdefault(' '.join(mm.group(1).split()), p)
    return {"files": files, "labels": labels, "images": images,
            "contradictions": _contradiction_keys()}


print("\n=== 内容对不对（判据 29ey·补2 · 六条进退出码） ===")
_SET = _collect_sets()
LABELS, IMAGES, CKEYS = _SET["labels"], _SET["images"], _SET["contradictions"]
_CRIT = []


def _report(tag, name, cand, bad, note=""):
    """打印一条判据的「扫描面 ＋ 违规」并登记结果（PASS 口径＝候选>0 且零违规）。"""
    _CRIT.append((tag, name, cand, list(bad)))
    print("  %s %-34s 候选=%-4d 违规=%d%s"
          % (tag, name, cand, len(bad), ("  " + note) if note else ""))
    if cand == 0:
        # 🔴 扫描面异常（普查 §三惯例）：零候选 ⇒ dead += 1 ⇒ 进退出码，⛔ 不许静默通过。
        print("     ❌ %s 扫描面异常：候选 0（该判据本可恒绿，属最危险形态——判据 29ey）"
              % tag)
    for b in list(bad)[:20]:
        print("     ❌ %s" % b)
    if len(bad) > 20:
        print("     …… 另有 %d 条同类违规未列出（⛔ 截断只影响打印，不影响 rc）"
              % (len(bad) - 20))


# ── [①] 坐标：存在 且 x,y ∈ [0,1]（原 ⚠️ → ❌）──────────────────────────────
#    实测值域：x∈[0.100, 0.862]（73 值/44 不同）｜y∈[0.157, 0.830]（73 值/42 不同），全为 float。
#    症状：越界 ⇒ 热点按钮飞到屏外 ⇒ 玩家长点不到，旧器只打 ⚠️ 门禁照绿。
_bad = []
_xs, _ys = [], []
_nhot = 0
for _sid, _site in SITES.items():
    if not isinstance(_site, dict):
        continue
    for _hs in _site.get("hotspots", []):
        _nhot += 1
        _x, _y = _hs.get("x"), _hs.get("y")
        _ok = True
        for _nm, _v in (("x", _x), ("y", _y)):
            # bool 是 int 的子类 ⇒ 必须显式排除（True/False 会被 UI 当 1.0/0.0，属静默错值）
            if isinstance(_v, bool) or not isinstance(_v, (int, float)):
                _ok = False
            elif not (0.0 <= float(_v) <= 1.0):
                _ok = False
        if _ok:
            _xs.append(float(_x)); _ys.append(float(_y))
        else:
            _bad.append("[①] 坐标越界/缺失：%s.%s x=%r y=%r（须数字且 ∈[0,1]）"
                        % (_sid, _hs.get("id"), _x, _y))
_rng = ("值域 x∈[%.3f,%.3f] y∈[%.3f,%.3f]" % (min(_xs), max(_xs), min(_ys), max(_ys))) if _xs else "值域 -"
_report("[①]", "坐标 x/y 存在且 ∈[0,1]", _nhot, _bad, _rng)

# ── [②] on_click 的 `call <label>` 目标 label 存在（全库 `^label ` 集合）─────────
#    实测：全仓仅 1 处，形态全为 `call <label>`；label 集 599 个／391 个 .rpy。
#    症状：label 改名后热点点了"没反应"，而 Ren'Py lint 只查 `.rpy` 里的字面 call/jump，
#    ⛔ 查不到写在**数据表字符串**里的动态派发。
_bad = []
_cand = 0
for _sid, _site in SITES.items():
    if not isinstance(_site, dict):
        continue
    for _hs in _site.get("hotspots", []):
        _oc = _hs.get("on_click")
        if not _oc:
            continue
        _cand += 1
        _mm = re.match(r'\s*call\s+([^\s()]+)\s*$', _oc if isinstance(_oc, str) else "")
        if not _mm:
            _bad.append("[②] on_click 形态未识别（无法静态校验）：%s.%s -> %r"
                        % (_sid, _hs.get("id"), _oc))
        elif _mm.group(1) not in LABELS:
            _bad.append("[②] on_click 目标 label 不存在：%s.%s -> call %s"
                        % (_sid, _hs.get("id"), _mm.group(1)))
_report("[②]", "on_click 的 call <label> 存在", _cand, _bad, "label集=%d" % len(LABELS))

# ── [③] closeup.image 名 ∈ 全库 `image … =` 声明集 ────────────────────────────
#    实测：2 处（cg_ossuary_head_closeup／cg_ossuary_hands_closeup）；image 声明 1238 个。
#    症状：特写图名写错 ⇒ 放大镜层出**空图占位**（玩家面直接可见）。
_bad = []
_cand = 0
for _sid, _site in SITES.items():
    if not isinstance(_site, dict):
        continue
    for _hs in _site.get("hotspots", []):
        _cu = _hs.get("closeup")
        if not _cu:
            continue
        _cand += 1
        if not isinstance(_cu, dict):
            _bad.append("[③] closeup 不是 dict：%s.%s -> %r" % (_sid, _hs.get("id"), _cu))
            continue
        _im = _cu.get("image")
        if not _im:
            _bad.append("[③] closeup.image 缺失：%s.%s（closeup 无图名 ⇒ 空图占位）"
                        % (_sid, _hs.get("id")))
        elif ' '.join(str(_im).split()) not in IMAGES:
            _bad.append("[③] closeup.image 未在 image 声明集：%s.%s -> %s"
                        % (_sid, _hs.get("id"), _im))
_report("[③]", "closeup.image ∈ image 声明集", _cand, _bad, "image集=%d" % len(IMAGES))

# ── [④] contradiction_id ∈ 矛盾表键集（HIDDEN_CONTRADICTIONS）────────────────
#    实测：1 处（L4_bloodstain_pattern）；矛盾表键 6 个。
#    症状：id 漂移 ⇒ 热点点了进不去对应矛盾（`can_catch_hidden_contradiction` 直接 return False）。
_bad = []
_cand = 0
for _sid, _site in SITES.items():
    if not isinstance(_site, dict):
        continue
    for _hs in _site.get("hotspots", []):
        _cid = _hs.get("contradiction_id")
        if not _cid:
            continue
        _cand += 1
        if _cid not in CKEYS:
            _bad.append("[④] contradiction_id 不在 HIDDEN_CONTRADICTIONS：%s.%s -> %s"
                        % (_sid, _hs.get("id"), _cid))
_report("[④]", "contradiction_id ∈ 矛盾表键集", _cand, _bad, "矛盾表键=%d" % len(CKEYS))

# ── [⑤] week_lock ∈ 1..7（与 current_day 同域）──────────────────────────────
#    实测：1 处（=2）。症状：写 9 ⇒ 该热点**永不出现**（fail-closed 静默版，同 29ey 在
#    `OFFCARD.gate=day` 上抓到的那类）。
_bad = []
_cand = 0
_vals = set()
for _sid, _site in SITES.items():
    if not isinstance(_site, dict):
        continue
    for _hs in _site.get("hotspots", []):
        if "week_lock" not in _hs:
            continue
        _cand += 1
        _wl = _hs.get("week_lock")
        if isinstance(_wl, int) and not isinstance(_wl, bool):
            _vals.add(_wl)
        if isinstance(_wl, bool) or not isinstance(_wl, int) or not (1 <= _wl <= 7):
            _bad.append("[⑤] week_lock 越界：%s.%s -> %r（须整数且 ∈1..7）"
                        % (_sid, _hs.get("id"), _wl))
_report("[⑤]", "week_lock ∈ 1..7", _cand, _bad,
        "实测=%s" % (sorted(_vals) if _vals else "-"))

# ── [⑥] 同一现场内，热点 120×120 命中区不得重叠（2026-10-29 新增 · 主人 m03198 授权）──
#    口径来源＝`screens.rpy:2977 def hotspot_pos(hs)`：返回
#        `(round(hs['x']*screen_width) - 60, round(hs['y']*screen_height) - 60)`
#    ⇒ 每个热点占一块 **120×120 像素**的点击区、以热点为中心。
#    两命中区相交 ⟺ |Δx·1920| < 120 **且** |Δy·1080| < 120（**相切＝不重叠，不报**）。
#    症状：上层按钮吃掉下层的点击 ⇒ 玩家点 A 却弹 B 的文案/线索，**全链路无任何报错**
#          （Ren'Py lint 不管数据表里的坐标，与 29ey 一族同型：fail-silent）。
#    ⛔ 别把阈值改成「看起来够远」的经验值——必须对齐 `hotspot_pos` 的 120 常量；
#       该常量若改，本器与 `tools/ctrl_investigation_sites.py` 第⑥枪要同改（判据 35lu 同族）。
#    📌 入器当日实测：14 现场 73 热点里 **9 对重叠**，已逐点重标到 Δ≥120（现 0 对）。
_BOX = 120.0
_SCR_W, _SCR_H = 1920.0, 1080.0
_bad = []
_cand = 0
_tight = []          # (间距 px, 现场, 热点 a, 热点 b)：只做余量提示，⛔ 不进退出码
for _sid, _site in SITES.items():
    if not isinstance(_site, dict):
        continue
    _hs = [h for h in _site.get("hotspots", []) if isinstance(h, dict)]
    for _i in range(len(_hs)):
        for _j in range(_i + 1, len(_hs)):
            _a, _b = _hs[_i], _hs[_j]
            _ax, _ay = _a.get("x"), _a.get("y")
            _bx, _by = _b.get("x"), _b.get("y")
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                       for v in (_ax, _ay, _bx, _by)):
                continue      # 坐标缺失/非数字 ⇒ 归 [①] 判红，⛔ 别在这里重复报同一条
            _cand += 1
            _dx = abs(_ax - _bx) * _SCR_W
            _dy = abs(_ay - _by) * _SCR_H
            if _dx < _BOX and _dy < _BOX:
                _bad.append("[⑥] 热点命中区重叠：%s.%s ↔ %s.%s（Δx=%.1f Δy=%.1f px，"
                            "须 Δx≥120 或 Δy≥120）"
                            % (_sid, _a.get("id"), _sid, _b.get("id"), _dx, _dy))
            else:
                # 「到会重叠还差多少」的正确口径＝**max**(gx, gy)，不是 min：
                #   重叠 ⟺ |Δx|<120 且 |Δy|<120 ⇒ 两轴**都**要进 120 才算重叠，
                #   所以绑定的是**隔得更远**的那条轴（更远的那条不进去，另一条进去了也不算重叠）。
                #   · 某轴已重叠（g<0）⇒ max 自然取另一条轴的正值 ⇒ = 那一条的边到边间距 ✓
                #   · 两轴都隔开 ⇒ = 较大的间距 ✓（⛔ 不是较小那条：小那条贴住了也不会重叠）
                _sep = max(_dx, _dy) - _BOX
                _tight.append((_sep, _sid, _a.get("id"), _b.get("id")))
_report("[⑥]", "热点 120px 命中区不重叠", _cand, _bad, "现场=%d" % len(SITES))

# ⚠️ 余量提示（2026-10-29 加 · 只提示、⛔ 不进退出码、⛔ 不计候选）
#    为什么需要：⑥ 只拦「已经重叠」，而「刚好不压」的余量可能只剩几像素——
#    实测最紧的一对是 `hisae_room.hs_h12 ↔ amb_lowtable` 仅 **4px**（线索点 vs 旁白点，
#    最怕压错的那种组合），≤10px 的另有 5 对 ⇒ 下次谁按「看起来还行」再挪 4px 就会撞上。
#    🔴 余量口径＝**max(|Δx|, |Δy|) − 120**，⛔ 不是 min 也不是「取较近那条轴」：
#       重叠 ⟺ 两轴**都**进 120 ⇒ 绑定的是**隔得更远**的那条轴。
#       本器 2026-10-29 首版写成 min，把 `ossuary.obs_hands ↔ obs_candle`
#       误报成「3px 最紧」（真值 max(123,525)−120 = **405px**，两框压根不在一个区域）；
#       是「把框画到 BG 上看」这一步才发现的（判据 35ug 同族：数字要能被图推翻）。
#    阈值 12px 是经验值（⛔ 不是判据线，所以不写进 rc）：只用来在读数里留个醒。
_TIGHT_PX = 12.0
if _tight:
    _tight.sort()
    _n_close = sum(1 for t in _tight if t[0] < _TIGHT_PX)
    _s3 = "；".join("%s.%s↔%s %.0fpx" % (t[1], t[2], t[3], t[0]) for t in _tight[:3])
    print("  ⚠️ 余量提示：%d 对间距 < %.0fpx（最紧 3 对：%s）"
          % (_n_close, _TIGHT_PX, _s3))

# ── 汇总：正/负两侧同证的抓手（判据 35jg）────────────────────────────────────
#   PASS=n 的语义＝「候选>0 且零违规」的**条数**。定点注入一条 ⇒ 期望恰 `PASS=5 FAIL=1`
#   （＝被注入那条红、其余五条**没红**），⛔ 若一条注入同时打红两条，期望就消失（判据 35ek）。
_p = sum(1 for _t, _n, _c, _b in _CRIT if _c > 0 and not _b)
_f = len(_CRIT) - _p
print("\n内容判据汇总: PASS=%d FAIL=%d ｜ 违规合计=%d ｜ 扫描面 rpy=%d label=%d image=%d 矛盾键=%d"
      % (_p, _f, sum(len(_b) for _t, _n, _c, _b in _CRIT),
         len(_SET["files"]), len(LABELS), len(IMAGES), len(CKEYS)))
print("  （PASS ＝ 候选>0 且零违规的条数；候选 0 计入 FAIL —— 扫描面异常不许静默通过）")

# ⭐ 2026-10-17 补退出码（原恒 rc=0）：本器用 ❌ 标注硬错误（required 无对应H热点／H热点缺字段／
#    解锁不存在的热点／热点 id 重复），⚠️ 为提示不计 ⇒ rc=1 有 ❌ → review_rc=[1] 判 REVIEW；无 → PASS。
# ⭐ 2026-10-26（判据 29ey·补2）：上面六条内容判据同样打 ❌ ⇒ 自动进同一个退出码（无需另加分支）。
sys.exit(1 if "❌" in _CAPTURE.getvalue() else 0)
