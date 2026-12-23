# -*- coding: utf-8 -*-
"""
tools/_verify_progress_doc.py —— 开发进度看板数字核对（2026-09-15）
============================================================================
docs/00_看板与总览/开发进度.md 是长期看板，人工段数字会随后续改动漂移。
本脚本把看板里的可数主张逐条实测，输出「一致 / 漂移」清单，不自动改文档。

用法： python tools/_verify_progress_doc.py
    ⚠ 2026-09-28 起本脚本**有非零退出码**：零漂移 → 0；有漂移 → 退出码＝漂移处数（1–255）。
      判据：`sys.exit(main())`，main() 返回漂移计数。CI/验收请用 `exit != 0` 判定，
      别写 `== 1`；同时看 stdout 里的「⚠ 漂移 / ⛔ 基线缺失 / 意外挂载」字样。

    ------------------------------------------------------------------
    2026-09-28 增补段：「线索 注册数 vs 挂载数」（U103 立号前的基线）
    ------------------------------------------------------------------
    ⛔ 老话「线索覆盖率」把两件事混成一个数，U 系列立号到 U102 时已经咬过人一次。
       本段把它们拆成两栏分别实测：
         · **注册数** —— `data/clues.rpy` 里 `define CLUES_*` 的顶层键数。**静态可判**。
         · **挂载数** —— 实际有发放路径的条数。**⛔ 静态未必可判**（见下）。
       挂载数按口径分三档输出：
         · `static`（静态字面 `add_clue("Xxx")` 命中数，脚本实扫，可漂移告警）
         · `base`（R 系列可静态判，由 `R_BASELINE` 的 kind 派生：mount 22 / anchor 2 / unused 4）
         · `runtime`（⛔ 静态不可判，只能由 Runtime 探针给出；本脚本**不自己编数**）

    ⚠ 判断据（静态 grep 判「挂载」只有三形态，别再拿它当覆盖率）：
       ① 字面 `add_clue("H16")`；② 包装函数＋字面实参；③ **包装函数＋变量实参**（数据驱动，
       grep 必漏）。本库已知形态③实例：`collect_investigation_clue()`（`systems/flags.rpy:442`
       内部是变量形式 `add_clue(clue_id)`，:449）→ H 系列 8 条（H04/H12/H16/H18/H19/H36/
       H48/H49）只能靠探针核实，**H 的挂载数已由 `_h_coverage_probe.rpy` 实测为 52/52 PASS**。

    📌 立 U103 时的操作顺序（照抄省事）：
       1. 先跑本脚本，记下本段「U 未解」的注册数（当前 48）与静态字面挂载数；
       2. 立号后重跑，注册数应 48→49，⛔ 若挂载数没跟着涨＝新条目没挂上，别急着改基线；
       3. 若新条目走形态③（调查热点/包装函数变量实参），**本段只能标 `runtime`，不许写静态数**；
       4. 改 R 系列挂载点 → 同步 `R_BASELINE` 行号 ＋ 看板「当前态」段（否则本脚本报漂移）。
"""
import io
import json
import os
import re
import subprocess
import sys

# 🔴 2026-10-09 修复：原脚本在 Windows PowerShell（GBK 控制台）下**崩在最后一行打印**——
#   `print("...⚠...")` 抛 UnicodeEncodeError ⇒ 核对已完成但结果打印失败。
#   ✅ 统一重配置 stdout 为 UTF-8（与 check_rpy.py 同规，见 MEMORY_DETAIL §41.20）。
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---- 漂移归属（2026-10-29 加 · 主人 m02559 第②条）----
# 原状况：只报「⚠ 漂移 3512→3542」，不说**这 30 行是谁加的** ⇒ 每次都要人肉
# `git log`／翻日志归因（本项目长期多会话并行，漂移多半不是本轮改的）。
# 这里只加**打印**：⛔ 不参与判定、⛔ 不改退出码（退出码仍是「漂移处数」）。
_GIT_ATTR_CACHE = {}


def git_attribution(rel_path):
    """最近一次改动该文件的提交：`<短hash> <日期> <标题>`；取不到返回空串。⛔ 只读。"""
    if rel_path in _GIT_ATTR_CACHE:
        return _GIT_ATTR_CACHE[rel_path]
    info = ""
    try:
        p = subprocess.run(
            ["git", "-C", ROOT, "log", "-1", "--format=%h %ad %s", "--date=short",
             "--", rel_path],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        lines = [l for l in (p.stdout or "").splitlines() if l.strip()]
        info = lines[0] if lines else ""
    except Exception as exc:          # 没装 git／不在仓库里 ⛔ 不能因此让核对失败
        info = "（取不到 git 归属：%s）" % exc
    _GIT_ATTR_CACHE[rel_path] = info
    return info


def _attr_target(label):
    """从检查项标签猜「该看哪个文件的 git 归属」；猜不到返回 None。

    目前只覆盖本器会漂移的 .rpy 行数项（`script/manor.rpy 行数` 一类）；
    真相圣经／音频／BG 张数等 ⇒ None，⛔ 不硬猜（猜错比不猜更坏）。
    """
    parts = str(label or "").split()
    if len(parts) >= 2 and parts[-1] == "行数" and "/" in parts[0]:
        return "YYZA/game/" + parts[0].replace("\\", "/")
    return None


def _print_attr(label):
    rel = _attr_target(label)
    if not rel:
        return
    info = git_attribution(rel)
    print("      ↳ 归属 %s：%s" % (rel, info or "（git 无记录）"))


# ---- 在途窗口（2026-10-29 加 · 主人 m03524 第②条；判据 35wl·补3 的第三处接线）----
# 病：别会话正在改的剧本/资产 ⇒ 行数、挂载行号必然漂 ⇒ 每轮 closeout 都被打红，
#     而红在「门禁」上看着像门禁坏了（与 .gitignore 型探针同根）。
# 口径（与 `tools/gate_inflight.py` 完全一致，⛔ 不另立一套）：
#   · 只降级「探针名」或「git 脏 且 mtime ≤ 窗口」的**单文件**项；
#   · 聚合项（CG 张数／BG 张数／音频三项…）⛔ 不降级 —— 归不到单一文件，降级就等于放水；
#   · 过窗仍存在 ⇒ 照旧硬判（窗口只是延迟不是豁免）。
#   · 退出码：真漂移 ⇒ 漂移处数；零真漂移但确有降级 ⇒ INFLIGHT_EXIT(200)（登记表 review_rc）。
INFLIGHT_EXIT = 200
# ⚠️ 降级行**不进 `_FINDINGS`**：`ctrl_verify_progress_doc.py` 场景 A/B 断言
#    「登记表条数 == 退出码 == drifts」，三者必须同源；在途降级不是漂移 ⇒ 只进本表。
_INFLIGHT_ROWS = []

try:
    import gate_inflight as _gi          # 同目录 helper
except Exception:                        # noqa: BLE001 —— 取不到就退化为全部硬判（更严方向）
    _gi = None


def _gi_minutes():
    """当前生效的窗口分钟数（仅用于打印；取不到就报基线 30）。"""
    if _gi is None:
        return 30.0
    try:
        return float(_gi.resolve_minutes())
    except Exception:                    # noqa: BLE001
        return 30.0


def _inflight_of(rel):
    """返回 (state, age)：state ∈ {clean, inflight, stale, unknown}。"""
    if _gi is None or not rel:
        return ("unknown", None)
    try:
        return _gi.inflight_state(rel, root=ROOT)
    except Exception:                    # noqa: BLE001
        return ("unknown", None)


# 聚合项 → 资产目录（⛔ 只登记「本器真的在数、且能定位到唯一目录」的项；其余一律硬判）
_ASSET_DIRS = {
    "CG 张数": ("images", "cg"),
    "BG 张数": ("images", "bg"),
    "真透明底 PNG": ("images", "spr"),
    "立绘 JPG(spr 根)": ("images", "spr"),
    "vfx 粒子素材": ("images", "ui"),
    "音频总数": ("audio",),
    "  其中 BGM": ("audio", "bgm"),
    "  其中 SFX": ("audio", "sfx"),
}


def _inflight_asset(label):
    """聚合项按目录判在途 ⇒ (state, 最新分钟, 目录内未提交文件数)。

    · 目录里存在「未提交 且 mtime ≤ 窗口」的文件 ⇒ inflight（别会话正在落盘，计数漂属预期）
    · 有未提交但都过窗 ⇒ stale（⛔ 仍硬判）
    · 目录里没有未提交文件 ⇒ clean（照旧硬判）
    · 拿不到 helper / 该 label 不登记 ⇒ unknown（硬判）
    """
    parts = _ASSET_DIRS.get(str(label or "").strip())
    if _gi is None or not parts:
        return ("unknown", None, 0)
    try:
        dirty = _gi.git_dirty() or {}
    except Exception:                    # noqa: BLE001
        return ("unknown", None, 0)
    prefix = "YYZA/game/" + "/".join(parts) + "/"
    ages = []
    for rel in dirty:
        if rel.replace("\\", "/").startswith(prefix):
            try:
                age = _gi.age_minutes(rel)
            except Exception:            # noqa: BLE001
                age = None
            if age is not None:
                ages.append(age)
    if not ages:
        return ("clean", None, 0)
    minutes = _gi_minutes()
    fresh = [a for a in ages if a <= minutes]
    if fresh:
        return ("inflight", min(fresh), len(ages))
    return ("stale", min(ages), len(ages))

def _audio_counts():
    """只读取各族磁盘音频数：调 `tools/gen_audio_levels.py --counts`（JSON）。

    返回 {"total", "bgm", "ambience", "sfx", "sfx_raw"}；
    `sfx_raw` ＝ sfx ＋ ambience（本器「其中 SFX」数的是 audio/sfx/ 整目录，含 ambience_*），
    这样「本器与 --counts 的口径差」就**落在代码里**，⛔ 不再靠人脑记住「差 9」。
    失败返回 None（调用方回落硬编码）。
    """
    gen = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_audio_levels.py")
    if not os.path.exists(gen):
        return None
    # 🔴 子进程必须显式给 UTF-8 环境（判据：`check_encoding_guard.py` 核 D）。
    #    理由：本仓路径含中文，Windows 下子进程默认 cp936 ⇒ 生成器 stdout 的中文/表格
    #    到父进程会乱码或抛 UnicodeDecodeError，进而被 `except` 吞成「取数失败」静默回落。
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env.setdefault("PYTHONUTF8", "1")
    try:
        r = subprocess.run([sys.executable, gen, "--counts"],
                           capture_output=True, text=True, encoding="utf-8", timeout=180,
                           env=env)
        if r.returncode != 0 or not r.stdout.strip():
            return None
        d = json.loads(r.stdout.strip())
        disk = d.get("disk") or {}
        sfx = int(disk.get("sfx", 0))
        amb = int(disk.get("ambience", 0))
        return {"total": int(d.get("total_disk", 0)), "bgm": int(disk.get("bgm", 0)),
                "ambience": amb, "sfx": sfx, "sfx_raw": sfx + amb}
    except Exception as e:  # noqa: BLE001 —— 取数失败不该让整器炸
        print("⚠️ _audio_counts() 失败：%r" % (e,))
        return None

GAME = os.path.join(ROOT, "YYZA", "game")
DOC = os.path.join(ROOT, "docs", "00_看板与总览", "开发进度.md")

# ── 2026-11-01：**已逐条判定的形态③名单**（U120–U135）──
#   只有进了这张表的 ID，「静态未现」才允许降级成 ℹ；表外的静态未现仍打 ⚠ 并点名，
#   防止真漏挂被这份名单顺手吞掉（判据 35ve／35ys：宽容态必须自带牙）。
#   判定取证（16/16 零漏项，两条通道，均在 `systems/flags.rpy`）：
#     · U120–U131（12 条）← `EVIDENCE_PRESENT_REACTIONS[场景][人物]["clue"]`
#        → `use_evidence_on_person()` 内 `add_clue(row["clue"], silent=True)`（受 present_gate／requires）
#     · U132–U135（4 条）← `TRIGGER_LINES[场景]["clue"]`
#        → `use_trigger_on_line()` 内同名调用（4 条均非 fake）
#   ⛔ 加名单前必须真跑取证：字面 grep 抓不到 ≠ 没挂。
#   ⛔ 模块级＝对照件可替换；别挪回 `main()` 里当局部变量（那样外部注入不进、牙测不出来）。
FORM3_U_KNOWN = frozenset("U%d" % _i for _i in range(120, 136))

# ── 2026-10-25（判据 35ss·补4）：`--json` 用的机读登记表 ──
#   ⛔ 只登记、不判定：退出码仍然是「漂移处数」（`sys.exit(main())`），本条不改变任何判据；
#   `--json` 只是把同一批事实再吐一遍成 `{"drifts": N, "findings": [{id,file,doc_line,real_line,…}]}`。
#   动机：`--summary-json` 的 `tail` 只截得到结论行，看不见是哪几处漂 → 分诊要人肉翻屏。
_FINDINGS = []


OWNER_PREFIX = "📌 归属："


def _owner_rel(entry):
    """把一条 finding 还原成「该归谁的相对路径」；认不出／聚合项 ⇒ 空串。

    ⛔ 聚合项（CG 张数等）没有单一文件归属，一律不声明归属（宁缺毋滥）。
    """
    rel = entry.get("file") or ""
    rel = str(rel).strip()
    if not rel or "＋" in rel or "/" in rel and rel.startswith("data/"):
        pass
    if not rel:
        rel = _attr_target(entry.get("id")) or ""
    if not rel:
        return ""
    if rel.startswith("YYZA/"):
        want = rel
    elif rel.startswith("script/") or ("/" not in rel and rel.endswith(".rpy")):
        want = "YYZA/game/" + (rel if rel.startswith("script/") else "script/" + rel)
    else:
        want = rel
    return want if os.path.isfile(os.path.join(ROOT, want.replace("/", os.sep))) else ""


def _print_owners(findings):
    """声明「脏且过窗」的红灯归属（判据 35lt·补3）；窗口内的已降级，不必重复声明。"""
    if _gi is None:
        return
    try:
        dirty = _gi.git_dirty()
    except Exception:                     # noqa: BLE001
        return
    if not dirty:
        return
    seen = []
    for f in findings or []:
        rel = _owner_rel(f)
        if not rel or rel in seen:
            continue
        st, age = _inflight_of(rel)
        if st != "stale":
            continue
        seen.append(rel)
        print("%s%s（未提交且已过 %.0f 分钟窗口 ⇒ 归该文件的改动者）"
              % (OWNER_PREFIX, rel, _gi_minutes()))
    if seen:
        print("      ⇒ 由改动者提交后重跑：python tools/_verify_progress_doc.py"
              "（⛔ 门禁不改判据、⛔ 也不代改别人的剧本）")


def _add(kind, ident, claimed=None, real=None, file=None, note=""):
    """登记一条漂移/缺失。`doc_line`＝看板/基线里写的值，`real_line`＝实测值。"""
    _FINDINGS.append({"kind": kind, "id": str(ident), "file": file,
                      "doc_line": claimed, "real_line": real,
                      "note": (note or "")[:200]})



def count_lines(path):
    if not os.path.exists(path):
        return None
    with io.open(path, encoding="utf-8") as f:
        return sum(1 for _ in f)


def count_ext(dirpath, exts, recursive=False):
    """统计目录下符合扩展名的文件数；recursive=True 时递归子目录（音频在 audio/bgm、audio/sfx）。"""
    n = 0
    if not os.path.isdir(dirpath):
        return None
    if recursive:
        for base, _dirs, files in os.walk(dirpath):
            n += sum(1 for f in files if f.lower().endswith(tuple(exts)))
    else:
        for name in os.listdir(dirpath):
            if name.lower().endswith(tuple(exts)):
                n += 1
    return n


def grep_line(dirpath, pattern, ext=".rpy"):
    """返回 [(文件名, 行号)]，用于核对 R11–R16 挂载点。"""
    hits = []
    if not os.path.isdir(dirpath):
        return hits
    rx = re.compile(pattern)
    for name in sorted(os.listdir(dirpath)):
        if not name.endswith(ext):
            continue
        with io.open(os.path.join(dirpath, name), encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                # 🔴 2026-10-31 修：⛔ 不把注释行当挂点。
                #   实证：d7_church.rpy:1961 的注释里写着「原为**无条件** add_clue("R08")」
                #   （这是 2026-10-10 把 R08 改成 menu 内获取时留下的说明），
                #   按原始匹配会被当成 R08 的挂点 ⇒ 真挂点 :1973 反被判漂移。
                #   ⚠️ 只排除「行首（可含空白）即 #」的整行注释；行尾注释不动——
                #      挂点语句后面跟注释（`$ add_clue("X")  # 说明`）仍是有效挂点。
                if rx.search(line) and not line.lstrip().startswith("#"):
                    hits.append((name, i, line.strip()[:60]))
    return hits


def parse_define(src_lines, name):
    """解析 `define NAME = { ... }` 块内的顶层 ID，返回 list[str]；找不到返回 None。

    只抓 `^define NAME = {` 之后、`^}` 之前的顶层键，⛔ 不递归进嵌套 dict。
    （2026-09-28 为「注册数 vs 挂载数」拆栏而加；实测口径 H52 / R24 / U 全量 81。）
    """
    head = re.compile(r"^define %s\s*=\s*\{" % name)
    key = re.compile(r'^\s*["\']([A-Z]{1,2}\d{2,3})["\']\s*:')
    start = None
    for i, ln in enumerate(src_lines):
        if head.match(ln):
            start = i
            break
    if start is None:
        return None
    ids = []
    for ln in src_lines[start + 1:]:
        if ln.startswith("}"):
            break
        m = key.match(ln)
        if m:
            ids.append(m.group(1))
    return ids


ADDCLUE_RX = re.compile(r'add_clue\(\s*["\']([HRU]\d{2,3})["\']')


def scan_add_clue_literal(recursive=True):
    """静态扫「字面 add_clue(\"Xxx\")」，返回 {cid: ['file:line', ...]}。

    ⚠ 2026-09-28：本函数**递归**扫 `game/script` ＋ `game/systems`
      （探针 `_h_coverage_probe.rpy` 只扫顶层，此处更严；两者若有差异以本函数为准）。
    ⛔ 只覆盖形态①②；形态③（变量实参）必然漏，别拿这个数当覆盖率。
    """
    out = {}
    for base in (os.path.join(GAME, "script"), os.path.join(GAME, "systems")):
        if not os.path.isdir(base):
            continue
        for dirpath, _dirs, files in os.walk(base):
            for fn in sorted(files):
                if not fn.endswith(".rpy") or fn.startswith("_"):
                    continue                      # 跳过探针文件，别把自己的提取结果当游戏代码
                fp = os.path.join(dirpath, fn)
                rel = os.path.relpath(fp, GAME).replace("\\", "/")
                with io.open(fp, encoding="utf-8", errors="ignore") as f:
                    for i, line in enumerate(f, 1):
                        for m in ADDCLUE_RX.finditer(line):
                            out.setdefault(m.group(1), []).append("%s:%d" % (rel, i))
    return out


def layer_r_keys():
    """解析 `data/clue_combinations.rpy` 的 `LAYER_CONFIRMATION_GROUPS`，返回其中的 R 钥匙集合。

    2026-09-28 续：这是 R 系列**形态③变量通道**（`reveal_layer_r_keys(layer)` →
    变量形式 `add_clue(r_cid)`，flags.rpy:281）的数据源。`R_BASELINE` 只监控字面挂点行号，
    ⛔ 不含此数据——若有人「删了某 R 的字面 add_clue、只留层门 revealed」，该 R 仍可达但
    R_BASELINE 不会报警。本函数把层门数据拉进来比对，堵住这个盲区。
    """
    fp = os.path.join(GAME, "data", "clue_combinations.rpy")
    if not os.path.exists(fp):
        return set()
    t = io.open(fp, encoding="utf-8").read().split("\n")
    started = None
    for i, ln in enumerate(t):
        if "LAYER_CONFIRMATION_GROUPS" in ln and "=" in ln and ("{" in ln or ln.strip().endswith("{")):
            started = i
            break
    if started is None:
        return set()
    ids = set()
    for ln in t[started + 1:]:
        if ln.startswith("}"):
            break
        for m in re.findall(r'["\'](R\d{2})["\']', ln):
            ids.add(m)
    return ids


def combo_r_keys():
    """解析 `data/clue_combinations.rpy` 的 `CLUE_COMBINATIONS` 顶层键，返回其中的 R 钥匙集合。

    2026-09-28：这些钥匙由 `attempt_combination` 组合产出（非字面 add_clue）。
    供「组合钥匙可达性自检」使用 —— 凡在组合表里的 R，必须有揭示路径。
    """
    fp = os.path.join(GAME, "data", "clue_combinations.rpy")
    if not os.path.exists(fp):
        return set()
    t = io.open(fp, encoding="utf-8").read().split("\n")
    started = None
    for i, ln in enumerate(t):
        if ln.startswith("define CLUE_COMBINATIONS"):
            started = i
            break
    if started is None:
        return set()
    ids = set()
    for ln in t[started + 1:]:
        if ln.startswith("}"):
            break
        m = re.match(r'\s*["\'](R\d{2})["\']\s*:', ln)
        if m:
            ids.add(m.group(1))
    return ids


def extract_func_body(src, defname):
    """粗略提取 `def <defname>(...)` 的函数体文本（到下一个同级 def / 块结束）。

    用于「某函数体内是否含某调用」的静态判定（如 attempt_combination 是否有 add_clue）。
    缩进判据：函数体各行缩进 > def 行缩进；遇缩进 <= def 行的非空行即结束。
    """
    lines = src.split("\n")
    start = None
    for i, ln in enumerate(lines):
        if re.match(r'\s*def\s+%s\s*\(' % re.escape(defname), ln):
            start = i
            break
    if start is None:
        return ""
    indent = len(lines[start]) - len(lines[start].lstrip())
    body = []
    for ln in lines[start + 1:]:
        if ln.strip() and (len(ln) - len(ln.lstrip())) <= indent:
            break
        body.append(ln)
    return "\n".join(body)


def p_variant_conditions():
    """解析 `script/epilogue.rpy` 的 P 系列演出块，返回 {p_key: [cid, ...]}。

    形如：
        if current_layer() >= 5 and has("R16") and has("R14") and not _pv.get("p1"):
            call p1_anti_ending
    → {"p1": ["R16", "R14"], ...}（P7 为 has_all_unresolved()，返回 []）

    2026-09-28：供「P 系列条件可达性自检」使用——凡 P 变体所用条件 Flag，
    必须能在正常流程中获得，否则该变体不可达（P1 曾因 R16 不可获得而断裂）。
    """
    fp = os.path.join(GAME, "script", "epilogue.rpy")
    if not os.path.exists(fp):
        return {}
    lines = io.open(fp, encoding="utf-8").read().split("\n")
    out = {}
    pending = None
    for ln in lines:
        s = ln.strip()
        m = re.match(r'if\s+(.*):\s*$', s)
        if m:
            pending = m.group(1)
            continue
        m2 = re.match(r'call\s+(p\d+)_anti_ending\s*$', s)
        if m2 and pending is not None:
            out[m2.group(1)] = re.findall(r'has\("([A-Za-z_0-9]+)"\)', pending)
            pending = None
            continue
        if s and not s.startswith("#"):
            pending = None      # 非注释非空行打断 if→call 的邻接关系
    return out


def p_variant_conditions_profile():
    """解析 `systems/ending_profile.rpy` 的 `ending_variant()`，返回 {p_key: [cid, ...]}。

    形如：
        if has("H10") and has("R19"):
            return "p4"
    → {"p4": ["H10", "R19"], ...}

    2026-09-28：与 `p_variant_conditions()`（epilogue 演出块）互为**双源**——
    二者应一致；不一致意味着「演出能播但手帐追记不显示」或反之，须报警。
    """
    fp = os.path.join(GAME, "systems", "ending_profile.rpy")
    if not os.path.exists(fp):
        return {}
    lines = io.open(fp, encoding="utf-8").read().split("\n")
    out = {}
    pending = None
    for ln in lines:
        s = ln.strip()
        m = re.match(r'if\s+(.*):\s*$', s)
        if m:
            pending = m.group(1)
            continue
        m2 = re.match(r'return\s+"(p\d+)"\s*$', s)
        if m2 and pending is not None:
            out[m2.group(1)] = re.findall(r'has\("([^"]+)"\)', pending)
            pending = None
            continue
        if s and not s.startswith("#"):
            pending = None
    return out


def investigation_site_clue_ids():
    """解析 `data/investigation_sites.rpy`，返回调查通道可发放的 clue_id 集合。

    2026-09-28：形态③（包装函数＋变量实参）的静态可见部分——热点自带 `clue_id`
    与现场 `required` 列表。⛔ 这不是全覆盖（热点定义若走更外层数据仍会漏），
    只作「该 cid 至少有调查通道入口」的佐证。
    """
    fp = os.path.join(GAME, "data", "investigation_sites.rpy")
    if not os.path.exists(fp):
        return set()
    t = io.open(fp, encoding="utf-8").read()
    ids = set(re.findall(r'"clue_id"\s*:\s*"([A-Za-z_0-9]+)"', t))
    for m in re.findall(r'"required"\s*:\s*\[([^\]]*)\]', t):
        ids |= set(re.findall(r'"([A-Za-z_0-9]{2,})"', m))
    ids |= set(re.findall(r'"evidence_id"\s*:\s*"([A-Za-z_0-9]+)"', t))
    return ids


# 🔄 2026-12-10 基线回填（判据 35lu · 本会话）：7980ef69「片尾 STAFF／内容警示／成就 17 条」批并入的在途改动使 5 个 .rpy 行数与 19 个 R 锚点顺移，
#   逐项按 `_verify_progress_doc.py --json` 的 real_line 同步期望值；⛔ 未动任何剧本。
# R 系列挂载基线（2026-09-28 实测 · 全量 R01–R28）
#   kind="mount" ：应存在 `add_clue("Rxx")`，行号以 (file, line) 精确比对；
#   kind="combo" ：由**组合系统**产出（列于 CLUE_COMBINATIONS），**期望零字面 add_clue**；
#                 揭示路径＝ `attempt_combination`（systems/flags.rpy：非层门钥匙立即 add_clue）。
#                 🔴 2026-09-28 由 anchor 改此档 —— 此前标 anchor（期望零挂载）使本脚本
#                 **永不报警**，R15/R16 因此长期不可达却无人发现（缺陷被验证体系合理化）。
#   kind="anchor"：圣经记已立号但无 add_clue、亦不在组合表（当前 0 条）；
#   kind="unused"：圣经列明未用，期望零挂载（当前 0 条）。
# ⛔ 改 R 系列挂载点后：改这里 ＋ 同步看板「当前态」行号，否则本脚本会报漂移。
R_BASELINE = [
    # 🔄 2026-10-15 对账：天气粒子接线 bug 修复轮（看板 §五百三十八）——
    #   · d7_church.rpy 在 R 锚点之上净 +1 行（d7_date 雾 on 搬移：原两行 on/off→一行撤除注释
    #     ＋ 实画面前插入 1 行 on，986→987 区间）⇒ R06 1977→1978／R07 1982→1983／
    #     R08 1924→1925／R25 2065→2066。⛔ R05/R26/R27（674/676/678）在插入点之上不动。
    #   · d5_makkato.rpy 在 R17 之上插 `$ vfx_fog_on` 2 行（512 lake mirror 定格段
    #     ＋514 回 bg 段清层后补挂）⇒ R17 683→685。
    #   两处挂点内容语义未变（纯行号滞后）；本批经 lint 0 error ＋ check_rpy FATAL=0
    #   ＋ `tools/_check_vfx_order.py` REAL bugs=0 验证，非脏改动。
    # 🔄 2026-10-15 对账（EVA · CG 图鉴解锁埋点补齐）：29 处 `scene cg_*` 后补
    #   `$ unlock_cg(...)`（A1 类 28 张「有 scene 无 unlock」＋ manor:1471 atmo_03）
    #   ⇒ d1_arrival+1／d2_encounter+1／d4_sizuma+2（锚点之下零影响）／d5_makkato+2／
    #   d7_church+2／d8_l4_reveal+2／epilogue+12／manor+1。受影响锚点：R03 896→897／
    #   R06 1978→1980／R07 1983→1985／R08 1925→1927／R11 1005→1015／R12 849→859／
    #   R13 1161→1171／R14 938→948／R17 685→687／R18 483→492／R21 1135→1137／
    #   R23 1138→1148／R25 2066→2068。⛔ 挂点内容未变（纯行号平移）；本批经
    #   renpy lint rc=0 ＋ 对账脚本复验（A1 28/28 有 unlock、B 类清零）验证，非脏改动。
    # 🔄 2026-10-09 同步：P2 通道 D 投放（U-1…U-7 共 7 单元）＋ P3 四项实装
    #   使 d3_amine／d4_sizuma／d7_church 等文件行号后移。本次更新 9 处：
    #   R01/R02（d4_sizuma）、R06/R07/R08/R25（d7_church）、R19/R20/R28（d3_amine）。
    #   ⛔ 改挂载点必须同步本表＋看板「当前态」段。
    # 🔄 2026-10-10 对账：通道 D 补投引起行号偏移——
    #   · d4_sizuma.rpy +33 行（U-3 档补投 8 张独白）⇒ R01 1373→1406／R02 1378→1411
    #   · d3_amine.rpy +14 行（U-2 补投 3 张）⇒ R19 1277→1291／R20 964→978／R28 1101→1115
    # 🔄 2026-10-10 二次对账：U-4/U-5/U-7 补投——
    #   · d4_sizuma.rpy +10 行（U-4 补投 W1/W2）⇒ R01 1406→1416／R02 1411→1421
    #   · d7_church.rpy +28 行（U-5 补投 3 张 ＋ U-7 补投 3 张）⇒ R06 1826→1854／R07 1831→1859／R08 1790→1818／R25 1908→1936
#   · 🔄 2026-10-10：C1-② 给 R08 加四条解锁路径（d7_church.rpy 加 menu ＋ 注释 7 行）
#     ⇒ R06 1854→1862／R07 1859→1867／R08 1818→1819／R25 1936→1944
    # 🔄 2026-10-10 三次对账：U-2 二次补投（U2-F8／M3）⇒ d3_amine.rpy +7 行
    #   ⇒ R19 1291→1298／R20 978→985／R28 1115→1122
    # 🔄 2026-10-11 四次对账：坏结局治理（主人裁定 A+B+C1）⇒ d1b_ch3.rpy +8 行
    #   · 丝线机关说 menu 抽为独立 label `d1s03_gate_rechoose`（＋头注释 3 行）
    #     ⇒ R04 821→824
    #   · 🔴 补显式 `jump d1s03_gate_rechoose`（＋5 行注释）：原依赖**跨 label
    #     fall-through**，能跑通但让可达性图在此断链
    #     （`check_doc_vs_impl.py` ④：从 start 可达 label 由 356 骤降到 26）
    #     ⇒ R04 824→829。⚠️ 本条是**我自己的回归**（抽 label 时漏补 jump），
    #     非并行会话所致；判据：跨 label 只能 `jump`/`call`，⛔ 不得 fall-through。
    # 🔄 2026-10-14 对账（EVA · BGM 音乐画廊覆盖修复）：11 处播放点 unlock_music 埋点
    #   （8 首 A 类补进 MUSIC_CATALOG ＋ 3 首 B 类补解锁）⇒ 5 个剧本各 +1 行
    #   （d4_sizuma:880／d2_encounter:35／d7_church:977／d3_amine:41／manor:171），
    #   另 manor +2（:941/:1411）＋ epilogue +1（bgm_ed，:2455，在全部锚点之下）。
    #   受影响锚点全部 +1：R01 1447→1448／R02 1452→1453／R03 895→896／R06 1976→1977／
    #   R07 1981→1982／R08 1923→1924／R19 1441→1442／R20 1115→1116／R24 191→192／
    #   R25 2064→2065／R28 1265→1266。⛔ 挂点内容未变；本批经 lint rc=0 ＋ 真机解锁
    #   探针 OVERALL_OK=True（11/11 in_cat＋unlocked＋playable）验证，非脏改动。
    # 🔄 2026-10-24 加奈绘表情接线（批 AM）：d4_sizuma 在 R01/R02 之上 +4 行（su/cl 各 2 行）
#   ＋并行会话回退注释 +4 行 ⇒ R01 1471→1479／R02 1476→1484
    # 🔄 2026-10-24 批 AN：d4_sizuma 再 +4 行（kanae _ns/_co 接线各 2 行，均在 R01/R02 之上）
#   ⇒ R01 1479→1483／R02 1484→1488
    # 🔄 2026-10-26 对账（判据 29ey·补6）：本会话「C_ 死 id 收敛」在 `d4_sizuma.rpy` 的 unlock_clue 处
    #   净 +3 行（+5/−2，插入点在 R01/R02 之上）⇒ R01 1489→1492／R02 1494→1497；逐行实测两行仍是
    #   `$ add_clue("R01"…)`／`("R02"…)` 本体。
    # 🔄 2026-10-25 对账：并行会话在 R01/R02 之上各插入 3 行 ⇒ R01 1486→1489／R02 1491→1494；
    #   逐行实测 `:1489` 与 `:1494` 分别是 `$ add_clue("R01", title="藏尸于尸"…)`／`("R02", title="斩首的目的"…)` 本体，
    #   挂点内容未变（两文件 mtime 10:08:31 已静置）。
    # 🔄 2026-11-09 基线回填（判据 35lu · e27a34ae／5694e6a3／cfc3d8ee 批）：14 个 R 锚点
    #   与 BG／真透明底 PNG／CG 三项计数按实测同步；逐个 R 以 `add_clue("Rxx"` 唯一命中实测取值
    #   （R08 的 :2022 是注释、真挂载 :2034）。
# 🔄 2026-11-19 基线回填（判据 35lu · ≤80 拆句批）：23 个 script 文件共 233 条台词一拆二（+233 行），
#   行数基线与 R01/R02/R03/R04/R09~R14/R18~R23/R28 等锚点按逐行实测同步（⛔ 只同步期望值，未改剧本文本——
#   台词逐字保留，已被 tools/_zz_verify80.py 以「可见字符总数相等」核实）。
#   ⚠️ d7_church.rpy 的 R06/R07/R08 漂移属该文件改动者的未提交改动，本批⛔ 不动其基线。
# 🔄 2026-11-19 机械同步（判据 35lu · 非本轮改动）：d7_church.rpy 由并行会话未提交改动整体下移 3 行，
#   R06/R07/R08/R25 四锚点按实测同步（⛔ 未改该文件一个字节，⛔ 不据此代提交）。
    # 🔄 2026-12-11 基线回填：1497/1502→1495/1500（删 d4_sizuma 三处死分支 renpy.notify，净 −2 行；插入点在 R01/R02 之上）
    # 🔄 2026-12-15 基线回填（并行 3bc52ccb 已提交未同步）：d4_sizuma 在 R01/R02 之上 +9 行
    #   ⇒ R01 1507→1516／R02 1512→1521；逐行实测仍为 `$ add_clue("R01"/"R02"` 本体。
    # 🔄 2026-12-22 基线回填（QA203 对账）：实测 R01/R02 已在 1514/1519（逐行仍为 add_clue 本体）；
    #   此前基线 1516/1521 滞后，本轮按实测同步，未改 d4_sizuma.rpy 剧情或挂点。
    ("R01", "d4_sizuma.rpy", 1514,  "mount"), ("R02", "d4_sizuma.rpy", 1519,  "mount"),
    # ⇒ R04 829→832：A-3 收口（m03196）把 H04 橘核投放归位 d1b_ch3 d1s03_gate（+3 行）
    # 🔄 2026-10-13 A08-B（看板 §四百九十二）：d1b_ch3.rpy 橘核 CG 展示点插入「3D 旋转观察」
    #    menu（+6 行）⇒ R04 832→838；同批 d7_church.rpy 砍刀 CG 展示点插 menu（+6 行）
    #    ⇒ R25 2053→2059。两处均只增表现（玩家主动观察）、未改事实/未动现象层。
    # 🔄 2026-10-13 七次对账（**外部并行改动**·非本轮引入）：commit `8aaab96e`
    #    「feat: 删除证据钉选导航 + 重写3个死亡回溯场景数据并接线」（09:16:16）
    #    在 R 挂点之上插入行——`d2_encounter.rpy` +5 行／`d7_church.rpy` +11 行
    #    ⇒ R03 890→895／R06 1971→1976／R07 1976→1981／R08 1918→1923／R25 2059→2064
    #    （五处**均 +5**；d7_church 另 +6 行落在 R25 之下，故 R05/R26/R27 不动）。
    #    逐条实测：每个 R 仍唯一指向一行 `add_clue("Rxx")`（R08 的 1923 是门槛注释、
    #    真挂载 1935），⛔ 非代码坏、纯行号滞后。归因＝`git diff --numstat 8aaab96e`
    #    ＝5/0 与 11/0 insertions；本仓库既有纪律见看板 §二百九十五／L3888。
    #   🔄 2026-10-20 对账（服装接屏批 clwire20261020，判据 35oo）：d2/d3/d8 各 +4 行（cl_cloak/cl_princess/cl_dungeon 接线）⇒ R03 897→901／R19 1442→1446（两处挂载行逐行实测复核）。
# 🔄 2026-10-23 对账（C 档剪影 R01/R16 接线批 · 主人 m04202）：
#   · CG 张数 552→554（cg_silhouette_harbin_night_r01 / cg_silhouette_pond_shore_night_r16 由库存迁回；
#     前者接 d2_encounter.rpy 哈尔滨 1918 追述镜后，后者接 d3_amine.rpy 宅后池塘追述镜后）；
#   · R03 921→926（d2_encounter.rpy 上方插 5 行）、R19 1456→1461（d3_amine.rpy 上方插 5 行）；
#   · R17 697→698：本批未动 d5_makkato.rpy，该处为**并行会话在途插入**，本轮先行对齐。
    #   🔄 2026-10-20 对账（晴天中庭换图批 gardenwire20261020，主人「直接接线」）：d2_encounter.rpy 在 R03 之上插入 10 行（素材注释改写 1 行→8 行 +5／L437 scene 前 4 行注释 +4／L459 旧注释改写 +1）⇒ **R03 901→911**（实测 d2_encounter.rpy:911 `$ add_clue("R03", …)`）。
    #   🔄 2026-10-22/23 删 d2_dinner 重复旁白（主人指令链「删重复句」）：`d2_encounter.rpy` 在 R03 之上
    #   删 1 行（原 L850 的「晚餐在沉默中结束。」与 L854 的「（晚餐在沉默中结束。）」实质重复，按 2026-12-19 设计文档
    #   的「先旁白→木更津口播→晚餐结束」顺序保留后者）⇒ **R03 917→916**（实测 d2_encounter.rpy:916）。
    # 🔄 2026-10-24 加奈绘表情接线（批 AM）：d2_encounter 在 R03 之上 +6 行（sm/an/sh 各 2 行）
#   ＋并行会话 kisarazu_01_de 接线 +5 行 ⇒ R03 954→965
    # 🔄 2026-10-25 对账：并行会话在 R03 之上插入 9 行 ⇒ 989→998；实测 `:998` 仍是
    #   `$ add_clue("R03", title="冒名的委托信"…)` 本体（d2_encounter.rpy mtime 10:15:15 已静置）。
    # 🔄 2026-12-15 基线回填（并行 4ec20e27 已提交未同步）：1052→1061（+9，插入点在锚点之上；逐行实测仍为 add_clue 本体）
    ("R03", "d2_encounter.rpy", 1061,  "mount"),  # 🔄 2026-11-01 同步（判据 35lu，本会话）：#3 规则代价降级版实装（d2_encounter.rpy 239 临别段 +4 行，插入点在 R03 之上）⇒ 1003→1007（实测 :1007 `$ add_clue("R03", …)` 唯一命中）。2026-10-23 表情差分 +12／补接 +12（979）；🔄 2026-10-24 服装差分批：d2_portraits 插 5 行（spr_tashima_cl_military 闪现）⇒ 979→984（HEAD c4d809b8 已提交，本轮仅同步基线，⛔ 未改任何 .rpy）
    # 🔄 2026-10-24 并行会话 +4 行（d1b_ch3 非本轮改动，机械同步）⇒ R04 838→842
    # 🔄 2026-10-31 机械同步（并行会话 6e396800「推理手记 tip2/3/4 由死内容改为按进度解锁」在 R04 之上 +4 行
    #   ⇒ R04 886→890）：⚠️ 按判据 35yv 逐条 grep 取真值 —— `add_clue("R04", …)` 全文件唯一命中，
    #   实测 HEAD 版亦为 :890（886@4f9be7b1 与 890@HEAD 的该行**逐字相同**，即同一挂点整体下移 4 行）。
    #   ⛔ 本次仅同步基线期望值，未改任何 .rpy。
    # 🔄 2026-10-31 内容密度批 +15 行（展开原作 :3829-3855 的四人不在场说法，
    #   插在 :624 之后 ⇒ 落在 R04 之上）⇒ R04 890→905。⚠️ 判据 35yv：
    #   实测 `add_clue("R04", …)` 唯一命中 :905（890+15 亦吻合，但取值依据是实测）。
    ("R04", "d1b_ch3.rpy", 918,  "mount"),  # 🔄 2026-10-31 笔录纸浮层批 +3 行（show/hide screen ×2 ＋ 1 行注释，均在 R04 之上）⇒ 905→908；⚠️ 判据 35yv 实测唯一命中 :908
    # 🔄 2026-10-24 并行会话 +4 行（d7_church 非本轮改动，机械同步）⇒ R06 2002→2006
    # 🔄 2026-11-06 粉笔浮现式改稿（判据 35lu，主人 m04890 裁定撤「十块砖」面板）：d7_church.rpy
    #    ch3_wall_materials 段重写（旧 21 行 → 新 37 行，+17 行，改点在 R 锚点之上）⇒
    #    R06 2034→2051／R07 2039→2056／R08 1993→2010／R25 2122→2139（逐行实测＝add_clue 本体；R05/R26/R27 不动）
    # 🔄 2026-11-08 画廊解锁补写（本会话·主人点名「修 4 条」）：d7_church.rpy:849 的
    #   `scene cg_kozuki_05_reading` 后补 1 行 `$ unlock_cg(...)`（该 CG 上屏却无解锁 ⇒ 图鉴永远灰）
    #   ⇒ 插入点在 d7 全部 R 锚点之上，机械 +1：R06 2047→2048／R07 2052→2053／R08 2006→2007／R25 2142→2143
    #   （⚠️ 判据 35yv：逐行实测确认 4 个锚点仍是 add_clue 本体，非按位移推算）
    # 🔄 2026-11-19 本会话：d7 两处 CG 各加 pause 1.2（+2 行，均在 R06 之上）
    #   ⇒ R06 2079→2081／R07 2084→2086／R08 2037→2039／R25 2174→2176（纯行号平移，挂点内容未变）
    # 🔄 2026-12-15 并行提交 014d266d（Day7 lineage 改为报告后解锁）净 +1；逐行复核仍为 add_clue 本体。
    ("R05", "d7_church.rpy", 701,  "mount"), ("R06", "d7_church.rpy", 2105,  "mount"),
    # 🔄 2026-10-24 并行会话 +4 行（同 d7_church，机械同步）⇒ R07 2007→2011／R08 1949→1953
    ("R07", "d7_church.rpy", 2110,  "mount"), ("R08", "d7_church.rpy", 2063,  "mount"),
    # 🔄 2026-10-24 批 AO：d8_l4_reveal 再 +4 行（椎月推理配图 2 处各 2 行，均在 R09/R21 之上）
#   ⇒ R09 559→563／R21 1137→1141／行数 1830→1834
    # 🔄 2026-10-24 批 AP（竖幅 CG 两侧装饰·主人点名）：批 AO 的 spr 版撤下改接 CG（cg_shiizuki_09/02
    #   直接 scene，行数不变 1834）；竖幅 1057×1400 直显两侧露棋盘格 ⇒ 再改走方案 B 侧边框
    #   frame_cg_shiizuki_09_at_ash／frame_cg_shiizuki_02_at_ash（art-bible §1.3；
    #   images_cg_spr.rpy 主注册表循环已覆盖，零新增声明），两处各 +1 注释行
    #   ⇒ R09 563→566／R21 1141→1144／行数 1834→1837
    # 🔴 2026-10-24 批 AT（椎月 04 接线·主人引用回建议链）：L4 揭示段 :470「你们原本就是母女」前插
    #   frame_cg_shiizuki_04_at_ash＋:475 后插回对峙 CG（各带注释，净 +6 行，均在 R09/R21 之上）
    #   ⇒ R09 566→572／R21 1144→1150／行数 1837→1843
    # 🔴 2026-10-24 批 AU（09/04 改 crimson·主人引用回建议链）：09 注释扩为 2 行（+1，在 R09/R21 之上）
    #   ⇒ R09 572→573／R21 1150→1151／行数 1843→1844
    ("R09", "d8_l4_reveal.rpy", 247,  "mount"), ("R10", "d8_l4_reveal.rpy", 222,  "mount"),
    # 🔄 2026-11-07 对账（收束段压底栏）：`first_week_l4_outro` 入口 +6 行（注释 4 ＋ `$ _qm_prev = quick_menu` ＋
    #   `$ quick_menu = False`）、`call_screen` 之后 +2 行（还原 ＋ 注释 1）。插入点 :557 **高于全部 epilogue 挂点**
    #   ⇒ R11/R12/R13/R14/R23 同步 +8（逐行实测仍为 `$ add_clue(...)` 本体，⛔ 非漏挂）。
    ("R11", "epilogue.rpy", 1097,  "mount"), ("R12", "epilogue.rpy", 933,  "mount"),  # 🔄 2026-12-21 QA168 对账：QA167 在 screen vote_choice 增 5 行（位于全部 epilogue 挂点之上）⇒ R11 1092→1097／R12 928→933／R13 1266→1271／R14 1017→1022／R18 525→530／R23 1243→1248，行数 2669→2674；逐行实测仍为 add_clue 本体。
    # 🔄 2026-10-29 对账（L5 剧场补图批）：epilogue.rpy 在 L655/L698/L733/L748 四处
    #   各插入 4 行 `scene`＋注释（合计 +16 行，⛔ 未删任何行）⇒ R11/R12/R13/R14
    #   四挂点统一 +16（1020→1036／864→880／1176→1192／953→969）。
    #   逐条实测确认挂点本体未变：1036 仍 `add_clue("R11"`、880 仍 `add_clue("R12"`、
    #   1192 仍 `add_clue("R13" title="闭幕"`、969 仍 `add_clue("R14"`。
    # 🔄 2026-10-11：修 bug②（「我的走法」手帐追记静默失效）——epilogue.rpy 在
    #   ch3_final_scene 内把 dict 版 append_annotation 换成正确三参签名（净 +2 行）
    #   ⇒ R13 1159→1161／R23 1136→1138，行数 2405→2407；⛔ 挂点内容未变
    #   （抽验 epilogue.rpy:1161 仍是 `$ add_clue("R13", title="闭幕"`）。
    ("R13", "epilogue.rpy", 1271,  "mount"), ("R14", "epilogue.rpy", 1022,  "mount"),
    ("R15", None, None, "combo"), ("R16", None, None, "combo"),
    # 🔄 2026-10-25 对账（立绘挂点批 sprprobe20261025）：d5_makkato.rpy 的 +6 为**并行会话在途插入**
    #   （hunk `:166 +6`，本会话未碰该文件）⇒ R17 707→713；逐行实测 `:713` 仍是
    #   `$ add_clue("R17", title="过当的哭"…)` 本体，挂点内容未变。
    # 🔄 2026-10-25 二次对账（17:54）：并行会话把上午那批 +7 行**撤回了**（d5_makkato.rpy mtime 17:48:29），
    #   `:713` 重新是 `$ add_clue("R17", title="过当的哭"…)` 本体 ⇒ 720→713 回填（本行今日 707→713→720→713 四次漂移）。
    # 🔄 2026-12-15 基线回填（并行 f1e74c8a 已提交未同步）：d5 在 R17 之上 +5 行 ⇒ 769→774；逐行实测仍为 add_clue 本体。
    ("R17", "d5_makkato.rpy", 774,  "mount"),  # 🔄 2026-10-27 再 +2（并行会话在 R17 之上插 2 行 ⇒ 717→719，逐行实测 :719 仍为 `$ add_clue("R17"` 本体；仅同步期望值、未动剧本·判据 35lu）  # 2026-10-25：707→713→720→716→**716**（判据 35qt：并行会话 +3 行 portrait 注释；本会话清 PC 注入泄漏② 删「（那是上午的事。）」1 行 ⇒ 实测 :716 仍为 `$ add_clue("R17"` 本体）；🔄 2026-10-27 +1 行（并行会话在 R17 之上插 1 行 ⇒ 716→717，逐行实测仍为 `$ add_clue("R17"` 本体；仅同步期望值、未动剧本）  # 2026-10-25：707→713→720→716（判据 35qt：本会话 d5 段末麦卡托 frame-ok 注释 +3 行；逐行实测 :716 仍为 `$ add_clue("R17"` 本体）
    ("R18", "epilogue.rpy", 530,  "mount"),  # 2026-10-23 表情差分接线 +2 行  # 2026-10-23：清掉 ctrl 注入泄漏行后回到 697  # 2026-10-25：曾被 R17 行尾注释整条吞进注释（本会话实测修复），拆回独立一行
    # 🔄 2026-10-11 四次对账：**汇回逻辑审计（P7／P8）**改动 d3_amine.rpy——
    #   · P7：`call d3_branch_point` 从 L76 移到 L85 之后（+13 行）
    #   · P8①：`d3_deadlock_path` 回响块从 `label d3_interview`（L793）移到
    #     `call d3_deadlock_point` 之后（净 +4 行）
    #   · P8②：`d3_mitsue_path` 回响块从 `label d3_family_history`（L1224）移到
    #     `call d3_mitsue_point` 之后（净 +4 行）
    #   ⇒ 实测 R19 1437／R20 1111／R28 1261（⛔ 回响与分支点，R 挂点内容未变）
    #   🔄 2026-10-12 五次对账：并行会话改 d3_amine.rpy（+2 行）＋ d5_makkato.rpy（+1 行）
    #     ⇒ R17 682→683／R19 1437→1439／R20 1111→1113／R28 1261→1263（⛔ R 挂点内容未变）
    #   🔄 2026-10-12 六次对账：并行会话再改 `d3_amine.rpy`（`:1778` 一句旁白改写，+2 行）
    #     ⇒ R19 1439→1441／R20 1113→1115／R28 1263→1265（⛔ R 挂点内容未变）
    #   ⚠️ 归因订正（EVA 2026-10-12）：d3 的 +4 实为 commit 563a4f56 在 L1088 一次性
    #     插入 4 行 [PC] 回归注释所致（父子提交 grep：R19 1437→1441／R20 1111→1115／
    #     R28 1261→1265；父提交后仅此一个 d3 提交）⇒ 五六次「+2／+2」是其拆细，非两次并行编辑；
    #     ⛔ 更非「:1778 旁白改写」（该处为同行替换、零行数变化）。行号值 1441/1115/1265 正确，仅订正归因。
    #   🔄 2026-10-20 对账（晴天中庭换图批 gardenwire20261020）：d3_amine.rpy 在 R19/R20/R28 之上
    #      插入 7 行（素材注释改写 1→1 行／L212 scene 前 5 行注释 +7、scene 行本身等量替换）
    #      ⇒ **R19 1446→1453／R20 1116→1123／R28 1266→1273**（三处均逐行实测复核）。
    # 🔄 2026-10-24 对账（剧本打磨批 d3fix20261024）：d3_amine.rpy :1108「[PC] call 已挪走」注释行
    #   替换为回迁注释 2 行 + `call d3_deadlock_point`（净 +2，在 R19/R20/R28 之上）；
    #   同时删文件末尾 `label _pc_dummy_d3:` + call 注入残块（−3 行，行数 1879→1876）
    #   ⇒ R19 1469→1471／R20 1131→1133／R28 1281→1283（三处均实测复核，⛔ 挂点内容未变）。
    # 🔄 2026-10-25 对账（立绘挂点批 sprprobe20261025）：d3_amine.rpy 在 R19/R20/R28 之上再 +12 行——
    #   ① 本会话 `d3_amine.rpy:244→281` 外庭段立绘挂点 5 处（`21_ne` 段首／`21_sm` 躲开／`21_cl` 疯了／
    #     `21_ne` 寓言 CG 清层后重挂／段末 `hide spr_yugao`）净 +9；② 并行会话在途 hunk `:339 +1`／`:1152 +2`。
    #   ⇒ **R19 1503→1515／R20 1165→1177／R28 1315→1327**；三处逐行实测新行仍为 `$ add_clue("R19"/"R20"/"R28"` 本体。
    # 🔄 2026-10-25 对账（续 · 表情差分 su/cl 挂点）：d3_amine.rpy 在 `:216`／`:219` 各插 3／2 行
    #   （注释＋`show expression spr_fit_alpha("spr_yugao_21_su"/"_cl")`）⇒ 三锚点再 +5：
    #   **R19 1515→1520／R20 1177→1182／R28 1327→1332**（逐行实测仍为 `$ add_clue("R19"/"R20"/"R28"` 本体）。
    # 🔄 2026-12-15：删 d3_amine.rpy 的 bg 误解锁行（−1）＋补 2 行取代注释（净 +1）⇒ R19 1599→1600；
    #   R20/R28 挂点在插入点之下不受影响。逐行实测 1600 仍为 `$ add_clue("R19"` 本体。
    # 🔄 2026-12-15 基线回填（并行 0ca46df8／ba4f1f15 已提交未同步）：d3_amine 在 R19/R20/R28 之上连续插入
    #   ⇒ R19 1604→1612／R20 1248→1255／R28 1407→1415；逐行实测仍为 `$ add_clue("R19"/"R20"/"R28"` 本体。
    ("R19", "d3_amine.rpy", 1612,  "mount"), ("R20", "d3_amine.rpy", 1255,  "mount"),  # 🔄 2026-11-01 +25 行（本会话逆向实装 #4 时限窗口插在 :1148 之上，逐行实测仍为 add_clue 本体）  # 🔄 2026-10-29 +7 行（本会话批水泥地／十字架 CG 接线插在其上，逐行实测仍为 add_clue 本体）  # 2026-10-25 批 sprprobe／批 nakamori +9 行；2026-10-26 +6 行（主人 m01946 授权回填）⇒ R19/R20/R28 顺移 +12 行后又 +6（判据 35qt：d3:496 移站位注释块 7 行插在 R19/R20/R28 之上、同批删陈旧 1 行 ⇒ 净 +6；逐行实测仍为 `$ add_clue("R19"/"R20"` 本体）；🔄 2026-10-27 +2 行（并行会话服装差分补接屏批 c4d809b8 ⇒ 三处挂点顺移；仅同步期望值、未动剧本）
    #     🔄 2026-10-14 P2-c 扩条（第 3 条翻面）：d8_l4_reveal.rpy 在 :565「这个错误正是你的目的之所在吧。」
    #     之后插 `FLIP_L1_HIASA_SAFE` 挂点 15 行（注释 11 + `if` 1 + `$` 1 + `call` 1 + 空行 1）⇒ R21 1120→1135。
        # 2026-12-14：B02 在 n4_correct 分支插 2 行（n4_identified 标记）⇒ 两锚点同步 +2，逐行实测仍为 add_clue 本体。
        ("R21", "d8_l4_reveal.rpy", 1248,  "mount"), ("R22", "d8_l4_reveal.rpy", 495,  "mount"),  # b69545ea：N4 缺证提示净 +7，两个挂载语句未改。
    ("R23", "epilogue.rpy", 1248,  "mount"), ("R24", "manor.rpy", 195, "mount"),
    ("R25", "d7_church.rpy", 2200,  "mount"), ("R26", "d7_church.rpy", 703,  "mount"),
    ("R27", "d7_church.rpy", 705,  "mount"),     ("R28", "d3_amine.rpy", 1415,  "mount"),  # 🔄 2026-11-01 +25 行（本会话逆向实装 #4 时限窗口插在 :1148 之上，逐行实测仍为 add_clue 本体）  # 2026-10-25 批 sprprobe +12 行（原 1315）后又 +6（判据 35qt，同 R19/R20 位移）；🔄 2026-10-27 +2 行（并行 c4d809b8，同 R19/R20）
]


def main():
    script_dir = os.path.join(GAME, "script")
    drift = 0
    print("=" * 74)
    print("开发进度看板 · 数字实测核对")
    print("=" * 74)

    checks = []

    # 基线值＝看板「当前态」段（§一/§二）应写的实测值；历史叙述段的旧数字不在此核对。
    # 2026-09-15 深夜漂移修正后更新；再次漂移时改这里＋同步看板。
    # 🔄 2026-10-09 对账（15 处漂移逐条取证后同步基线，EXIT 15 → 0）：
    #   · 圣经 12,581 → 12,906：10-09 多轮追加落地；实测 U+FFFD=0、纯 LF、与 HEAD 一致（非脏改动）
    #   · manor 2,000 → 2,461、epilogue 2,088 → 2,220：两文件均已提交，工作区无改动（非半成品）
    #   · R11/R12/R13/R14/R18/R23（epilogue）与 R24（manor）行号随行数漂移，挂点内容未变
    #     （抽验 manor.rpy:191 仍是 `$ add_clue("R24", title="执笔者被剥夺执笔权"`）
#   🔄 2026-10-10：R24 挂点 187 → **191**——修四不违规（text 原含开发者术语
#     「B.0.1 叙述者豁免自此失效」）时在其上方加 4 行说明注释 ⇒ 行号下移 4；
#     ⛔ 挂点内容未变，非漏挂。
#   🔄 同日：`manor.rpy` 行数基线 2465 → **2469**（同一改动的 +4 行注释）。
    #   · CG 535 → 525：−11＝移出 images/cg/ 至 美术/CG草稿_AI生成未采用/（实存 11 张）＋1 新增
    #   · 音频 678 → 680、SFX 59 → 61：本日新增 clock_tower.wav / dialogue_door.wav（§六/§七）
    #   · H 注册 53 → 60、R 注册 28 → 32：10-09 补 H57–H60、R29–R32（§二十九 P1）
    # ---- 真相圣经行数 ----
    bible = count_lines(os.path.join(ROOT, "脚本", "真相圣经",
                                     "有翼之暗_真相圣经_开发版.md"))
    checks.append(("真相圣经行数", 12982, bible, "🔄 **2026-10-10 对账（第 8 次）**：§4.1 §7.7.6「叠加解补注」两处修正——① 🔴 **修编辑事故**：P10 段此前**残缺**（开场说明与代码块起始行丢失，只剩尾部两行＋一个孤立 ``` ，导致 P10 与 P9 **共用同一未闭合代码块**）⇒ 按 P9／Q11 同款格式补回完整结构（插入位置／前置 Flag／补注内容三栏）＋ 4 条状态注记；② P9 段补「✅ 已实装」状态注记（`data/ending_variants.rpy:164` 文案／`systems/ending_profile.rpy:124,136,141,169` 触发／`solution_cards.rpy` `P-P9` 卡面）。⛔ 同时作废 `P8-P12_并列解答详述_20260925.md` 附录 C 的「P10＝P0 必做」「P9＝待实现」两行（与该详述自身正文及圣经 §7.4 L7659 自相矛盾）。 ⇒ **12,952→12,980（+28 行，含变更表 1 行）**。🔄 **2026-10-10 对账**：导航层七处对齐——跑《改版自检清单》后修正 3 处（`branch_graph.json`→**`state_machine.json`**；删断链 `有翼之暗_文档交叉索引.md`；自检清单 A4 期望值 36→41）＋ **在变更表登记 1 条** ⇒ **12,917→12,918（+1 行）**。历史：🔄 **2026-10-09 对账**：§27.6 待办结案（主人裁定「丰富度优先」）——原「P 系列 37 条补入圣经伪解答库」标记**已由 §7.5 承接并关闭**，并写入四端权威归属表（总集 §16 资产／圣经 §7.5 登记／`_伪解答库_AP-P系列.md` 卡片／游戏 proof 呈现）→ **12,906→12,917（+11 行）**。【2026-10-03 网络轮】真相圣经新增 🔗 导航块 4 行（12,576→12,580）。§一/§五 均已写 10707→…→12,404→12,482（09-29 §6.8 文件 25《嫁祸对矩阵》正文锚点 +74 行）→ 🔄 **10-03 对账：10-01 并行会话标称的 12,653 属“打算写”的超前值，实际未落地；以实测 **12,573**（比 09-29 备份 12,482 净增 81 行）为准；历史：09-28 新增 7.7.0b《P 系列呈现双轨》＋变更表条目）；🔄 **10-07 对账：主人裁定「载体红线」——禁由常驻全屏色罩／画面畸变承担「谁在想」的区分；该条款落地 +1 行（12,580→12,581），本基线同步更新，出处＝`docs/03_质检与审计/终局验收_qa007批次_20261007.md` §三 载体红线项。** ⛔ 若再漂移，先 `tools/_lead_bible_diff_20261007.py` 行级对账确认是合法落地还是脏改动，不许盲改数字。🔄 **2026-10-10 对账（第 2 次）**：全库约束审计后添「原作正文性质澄清」变更表条目 ⇒ **12,918→12,919（+1 行）**。🔄 **2026-10-10 对账（第 3 次）**：导航层补一条路由（解答系统的玩法机制）＋变更表登记 ⇒ **12,919→12,921（+2 行）**。🔄 **2026-10-10 对账（第 4 次）**：「真相圣经 × 实装一致性审计」第一批 8 处修正（含删 1 行重复行）＋变更表登记 ⇒ **12,921→12,920→12,921（净 0 行）**。🔄 **2026-10-10 对账（第 5 次）**：审计第二批 5 处修正＋变更表登记 ⇒ **12,921→12922→12929**。🔄 **2026-10-10 对账（第 6 次）**：审计第三批（B3/B9/B12/B14残留/卷3#9）修正 ⇒ **12,922→12,929（+7 行）**。🔄 **2026-10-10 对账（第 7 次）**：审计第三批续修（B16 计量器停挂／L5280 Q9 触发对齐／**新增 §28.1b H 编号命名空间警告**） ⇒ **12,929→12,952（+23 行）**。"))

    # ---- 剧本切片行数（09-17 配音接入后校正：manor +326 voice 语句 = 1610）----
    for name, claimed, note in [("manor.rpy", 3885, "2026-12-21 QA175/QA174 基线回填：3857→3885（+28 行，QA174 mephisto_crossed_line 重做容器与三档字号几何，+36/−8 行；零台词改动）。原：2026-12-19 QA115 基线回填：3855→3857（+2 行，mephisto_map_viewer 补 ESC 关闭注释+key，零台词改动）。原：🔄 **2026-11-16 基线回填（判据 35lu/35hg）：3836→3842（+6 行净·本轮 §二十六②③ 密室庄客厅 3D 纵深接线）：**manor.rpy 客厅段(:1222 附近)接线 vfx_depth_stage() -> 立绘改 sprite_left_deep -> vfx_camera_drift(dx=50)，纯新增 $ 调用 3 行 + 注释；本文件 net +7/−1（其中 +1 行被既有注释行改写抵消）⇒ 净 +6。⛔ 纯演出接线、零台词/零分支改动；C1 不剧透／C7 现象层不变；check_vfx_wiring REAL=0、renpy lint 硬错 0、纯 LF。可回退：改回 sprite_left + 删 3 行 $ 调用。**🔄 **2026-11-13 基线回填（判据 35lu）：3823→3836（+13 行·F 批 choice1/choice2 加沉默第三档·主人 opt_A）：**choice1 沉默→一句极简旁白→不设 _manor_path（沿用 default agree）→ jump queen；choice2 沉默→一句极简旁白→_manor_seal_choice=struggle（复用挣扎终局文案）→ jump end_struggle。两档⛔ 零记账键（不进手帐、不调风格标记）⇒ check_plan_deployed 地板与对照期望不动；C16 密室庄独立不回流主线；C17 不点破真相；C3 零分母（沉默不提示「还差什么」）。文本门禁 my_text_style PASS=18/FAIL=0、ai_slop 零命中、zero_denominator rc=0；renpy lint rc=0 有 report 行。纯 LF。**。🔄 **2026-11-12 基线回填（判据 35lu）：3783→3823（+40 行·E 批麦卡托密室庄独白补配音）：**40 句原无配音台词散布 19 段（最大段 1692-1699 风格分支）；4 句复用已有 out_name（:1273→223／:1380→196／:2215→301／:3131→498）、36 句分配全新编号 576-611（追加不复用，避免覆盖已配音句）；每句台词行前插一行 voice play（形如 renpy.music.play 到 audio/voice/makkato/makkato_NNN.ogg、channel=voice、loop=False），缩进对齐 ⇒ 无配音句清零。CSV 追加 36 条（makkato_all_lines.csv 行 577-612，CRLF）；TTS 合成 36/36 成功（分片断点续跑）→ ffmpeg wav→ogg（libvorbis -q:a 5）36/36。⛔ 顺序红线 §16·6：先文本过器（my_text_style PASS=18/FAIL=0、ai_slop 零命中）→ 同步 CSV → 删 wav → 合成 → 转码。纯新增 voice play 行、零台词改动；『』日式引号 TTS 不发声（引号本就不发声，内容词全在），无需改文本。C17/C3/C4/C7/C16 边界不变。纯 LF（crlf=0）。**。🔄 **2026-11-12 头注取代（判据 35lu）：3781→3783（+2 行·本会话收尾复核）：**v5.5 勘查回响头注（:3704-3705）仍写「末章不再据其数量生成玩家可见文案」，已被 v5.8 D 块取代（据具体 key 逐条生成），补 2 行取代标注防误导后续会话（同 2026-10-29 manor:90-91 头注取代事故同族）；纯注释零代码零台词；C17/C3/C4/C7/C16 边界不变；check_my_text_style PASS=18/FAIL=0。**。🔄 **2026-11-12 基线回填（判据 35lu）：3760→3781（+21 行·本轮 D 勘查回响兑现）：ch3_no_answer 在中性回响行（:3706）之后、`$ _manor_reconsidered = False`（:3728）之前，插 `_manor_inspected` 留痕兑现块（注释 8 行 :3707-3714 + `python:` 块 :3715-3727）——`_manor_echoes` 6 条（watch／needle／crack／window_snow／receipt_face|receipt_avoid／desk）按「具体 key 在不在留痕账本里」触发对应单条现象回想，`del _manor_echoes` 收尾。按 key 兑现而非按数量分档（v5.7 已删 `_manor_seen` 三档阈值）。⛔ 纯 `renpy.say` 回响、零 delete；C17 不点破真相（只复述现象不说所以）/ C3 不暴露计数与缺口（逐条独立、缺失不提示、不显示看过几处）/ C4 无出戏词（纯第一人称现象层）/ C7 不动 record_ending(6,3) 值 / C16 只活在密室庄 E6 风格不回流主线；本块只读 `_manor_inspected` 不往里 append（保留痕账本语义纯净）。check_my_text_style PASS=18/FAIL=0、check_ai_slop_style 24247 条零命中、纯 LF（crlf=0）。**。🔄 **2026-11-12 基线回填（判据 35lu）：3747→3760（+13 行·本轮二周目回响 A）：ch3_no_answer 在 record_ending(6,3) 之后、black 之前插二周目专属独白（week_ever_reached >= 2 门控）：「又坐回这张桌前了」香月重复感三句 + scene bg_manor_tatami + pause；C17 不点破真相 / C4 无出戏词 / C3 零分母（只说「又」不说「第二次」）/ C7 不动 record_ending 值；check_my_text_style 18/0、check_ai_slop_style 24247 条零命中。**。🔄 **2026-11-08 基线回填（判据 35lu）：3737→3747（+10 行·本轮 B2 美术接线收尾）：麦卡托「绘本讲述」段（校园案）图文并陈升级——逐节拍插 9 处 scene（校门 :2202／准备室昼 :2209／地震走廊 :2216／一楼事务室 :2221／准备室夜 :2228／四层走廊 :2238／教室 :2252／楼梯间 :2346／楼顶 :2351）＋ 1 处 $ nohu() 无脸门禁（:2229 唯一人物例·俯卧死者）；全部纯 scene/门禁、零台词改动；renpy lint 硬错 0 警告 0。出处＝docs/06_美术需求/主包_外发投喂单_20261020.md 甲组 mephisto 9 BG。**。🔄 **2026-11-05 基线回填（判据 35lu）：3658→3737（+79 行·本轮逆向实装五项——规则惩罚 :871-897+1156-1161 / 日常之谜 :676-707 / 调查代价 :1541-1554 / 红蓝字接线 theater.rpy；全部零 delete、纯 LF、lint 无硬错）**。🔄 **2026-11-01 基线回填（判据 35lu）：3616→3658（+42 行·本轮逆向实装 #2 找不同·走廊第二巡门牌文字变化——manor.rpy :3616-3658 第二巡多异常改 +42（replace american→Y 的悲剧 + 找不同 menu 三选项 + 感知台词改中性）；lint 无硬错、真机探针 28/28 PASS）**。🔄 **2026-11-01 基线回填（判据 35lu）：3580→3616（+36 行·本轮逆向实装 #2 找不同——密室庄客厅独立两帧对比：manor.rpy :476-511 找不同段 +36（pick+call screen+menu）；lint 无硬错、真机探针 7/0 PASS）**。🔄 **2026-11-01 基线回填（判据 35lu）：3542→3580（+38 行·本轮逆向实装 #5 密室庄体裁切换——616 两种读法 menu +34／667 统一收束 +5，净 +38；Q-I 修正 667 收束句为等量替换净 0；lint 无硬错、check_my_text_style PASS=18/FAIL=0）**。🔄 **2026-10-29 基线回填（判据 35lu）：3512→3542（+30 行·并行会话「恐怖系逆向落地四件／P.T. 微差三巡」批对 manor 的扩写，mtime 10-29 02:37；仅同步期望值、未动剧本；同批本会话把 :314 零分母改写为**等行数**替换，净 0 行）**。🔄 **2026-10-29 头注订正（判据 35lu）：3509→3512（+3 行·仅注释、零代码/零台词）**——`manor.rpy:90–91` 的 v5.5 沿革 ④「按 `_manor_inspected` 数量三档差异化旁白（≥18/≥8/其余）」早已被 v5.7 删除（C3 零分母），头注却仍以现行口吻陈述，会误导后续会话 ⇒ 补 3 行**取代标注**指向现行代码（:3469–3471）。🔄 **2026-10-27 基线回填②（判据 35lu）：3506→3509（+3 行·并行会话密室庄旁白三句「（那扇被撬开的门，替死者作了一半的证。）」等，mtime 10-27 08:46；仅同步期望值、未动剧本）**。🔄 **2026-10-27 基线回填（判据 35lu）：3466→3506（+40 行·并行会话密室庄扩写，mtime 10-27 01:04；仅同步期望值、未动剧本）**。🔄 **2026-10-23 对账（密室庄包 10 张接线 · 看板 §七百五十九）**：B1/B2 各 3 处（三结局共用）＋ B3/B4/B5/B6/B7/C1/C2/C3 各 1 处，共 14 处 scene（CG 7 张带 unlock）⇒ **3423→3465（+42 行）**；⛔ R24:192 在插入点（:456 起）之上、零漂移。🔄 **2026-10-22 救回原作四层平面图（主人 m03647）**：`ch3_secret_manor_debate` 在「学校的四层，长这样。」后插 4 行注释＋`show cg_mephisto_map_4f at manor_map_illust`＋旁白＋pause＋hide（此前该 PNG 只有 images_cg/stage 登记、零 scene/show ⇒ 玩家看不到），并新增 `transform manor_map_illust`（zoom 0.80）⇒ **3402→3416（+14 行）**；⛔ 零台词/零 act_record/零 style_note ⇒ 地板与对照期望不动。🔄 **2026-10-21 段界旁白回指批·第二轮（本会话）**：段 3「排除链」（:2183-2299）内部补两处**消化节拍**（第一轮补的是段界，本轮补连续划名墙内部）——① 麦卡托台词「剩下的嫌疑人，四个：凰、佐仓、信浓、土岐。」（:2215）之后回指方法：「（每划掉一个名字，他都要先给那个名字一个位置。）」（:2216）；② 凰被划掉、宣布归零之前回指节奏：「（名单越划越薄，他念得越来越慢。）」（:2238，呼应 :2098 既有旁白「讲到时间，他反而慢了下来」）。既有演出位不动（:2213 show screen mephisto_crossed_line／:2236 play_sfx paper／:2263 「已经不存在了」）。⛔ 零 makkato 台词改动（语音冻结）／零 act_record／零 style_note ⇒ 地板与对照期望不动。落盘脚本 `tools/_polish_manor_r2.py`（锚唯一性断言＋wb_io.write_checked）。⇒ **3400→3402（+2 行）**。🔄 **2026-10-21 段界旁白回指批（本会话）**：主人「回到剧本打磨主线（美感／两原作衔接／文笔／故事吸引力）」——queen 段（校园案绘本讲述 × 密室庄）7 个段界各插 1–3 行**旁白回指**，每处用一个密室庄已有的具体意象（地窖／多出来的一具／腕上那只有灰还在走的表／没有名字／空手帐／半空打转的稿纸／空白页）去碰麦卡托正讲的那一步推理，让读者听见「他讲的是那个案子，也是这栋房子」；末处转第三后期前补 show expression spr_fit_alpha(spr_makkato_01_de) as spr_m at sprite_left ＋ pause 1.0（傲慢 mk→坚定 de，守住 anim 链）。⇒ **3382→3400（+18 行）**。⛔ 零 makkato 台词改动（语音冻结 m05862）／零 act_record／零 style_note ⇒ 地板与对照期望不动。落盘脚本 tools/_polish_manor.py（干跑锚点唯一性断言＋wb_io.write_checked ＋ must_contain／must_not_contain 守卫）。🔄 **2026-10-18 挂接包A🔄 **2026-10-18 挂接包A：麦卡托情绪立绘 8 点（本会话）**：主人 m06163「继续下一步」——零新绘全库存挂接（`show expression spr_fit_alpha(...) as spr_m at sprite_left` 体例）：A1 开场 ne（:435）／A2 辩论 de（:998，**挪到 scene 后挂防清层**）／A3 锋利收束 an（:1372「拙劣的线索」）／A4 点破 co（:1836）／A5 讲故事 sm（:1902）／A6 归零 mk（:2230）／A7 水泥 ti（:2768）／A8「那也是一种乐趣」capeless（:2949 seal＋:3165 truth 两处；struggle 无此句不挂——「连卸装都没有」更狠）。⚠️ scene 清层结构核验：仅 A2 需挪位（debate 的 scene 在 label 后第 7 行），其余挂点均在各自段内无冲突；investigate 分支出走后的回归由 A4 重挂承接。⇒ **3373→3382（+9 行）**。⛔ 零 act_record ⇒ 地板 142 与对照期望 133 不动。真机 warp ×9 全 rc=0 无 traceback；`sprite_left` 定义实证（stage.rpy:25）；`_SPR_SIZE` 键名逐个 grep 实证（含 `spr_makkato_cl_capeless`）。备份 `manor.rpy.bak_sprA(.2)`。 🔄 **2026-10-18 三结局手稿差异化＋E6→密室庄过渡（本会话）**🔄 **2026-10-18 三结局手稿差异化＋E6→密室庄过渡（本会话）**：主人 m06058 点名两项——① 三结局共用 8 句判定＝设计意图（35lv「条条路通向同一无解答」）不动；手稿伏笔补不对称：struggle＋「（我不记得，自己是什么时候把它收起来的。）（它上面的每一个字，今晚一个都没变。）」（呼应其「我什么都记得」）／truth＋「（我把这栋房子翻了一遍。它不在我翻过的地方。）」（呼应其翻遍全屋）；② E6 收据→密室庄过渡：jump 前补桥句 2 行「（纸合上了。可纸上的字，把我带到的，不是纸的背面——）（是一扇门。）」＋外景停留 pause 1.8＋地下室停留 pause 1.2（原三连快切 0 停留＝两张 3D 资产玩家看不清）。⇒ **3366→3373（+7 行）**。⛔ 零 act_record ⇒ 地板 142 与对照期望 133 不动。⚠️ 一处 Q-I 禁词违规被 `check_my_text_style` 拦下（「我记得」）改写为「它上面的每一个字，今晚一个都没变」——判据生效实证。真机 warp ×5（424/427/431/3069/3169）全 rc=0 无 traceback。备份 `manor.rpy.bak_transit/.bak_tail3/.bak_qifix`。 🔄 **2026-10-18 choice2 封尸抉择段演出（本会话）**🔄 **2026-10-18 choice2 封尸抉择段演出（本会话）**：主人 m06052「转回剧情侧」——体检发现该段 228 行**零演出调用**，「水泥揭示」最重节拍是干的。四节拍补齐（全部现有资产·零台词改动）：① 「我昨天，订了一车水泥」后 thud 0.30＋vfx_shake_scene(6.0,0.5)——比绘本地震更沉的重量感；② 「你说不封，我也封」宣判后 paper 落笔；③ 「你这一句，是替谁说的」后 sound_absence 完全静默＋glass_shatter 0.25＋restore——第四面墙问题落地、世界先安静再碎、碎完不在乎；④ 「这一次，我没有退路」后 sound_dissonance(heartbeat, 0.10, fade=3.0) 渗入，三选 menu 前 stop——终局抉择由心跳称重。⇒ **3358→3366（+8 行）**。⛔ 零 act_record ⇒ 地板 142 与对照期望 133 不动。真机 warp ×5（2666/2762/2786/2792/2794）全 rc=0 无 traceback。备份 `manor.rpy.bak_c2fx`。 🔄 **2026-10-18 段5「操控假设」四条件演出（本会话）**🔄 **2026-10-18 段5「操控假设」四条件演出（本会话）**：主人 m06049 点名——手帐页第三页「——操控——」：段头 reset＋show；「必须知道四件事」浮 **4 道**（四条件全部摆上桌，⛔ 语义核：一二条件是「人人都行＝筛不掉」不排除 ⇒ 四道全浮到收束）；「于是只剩一种可能」收成 **1 道**（四道指向死者一道）；「——做不到。」1 道灭＋纸声；「所以结论是：没有凶手。」hide 收束；「早十分钟/晚十分钟」对偶处 `play_sfx(clock_tick)` 时间窗被偶然拨弄；「还剩最后一个假设」后补听众锚点「（名单上没有的名字，他不肯放过。连『不存在的人』，也要过一遍他的手。）」。⇒ **3348→3358（+10 行）**。⛔ 零 act_record ⇒ 地板 142 与对照期望 133 不动。真机 warp ×4（2357/2361/2370/2383）全 rc=0 无 traceback。备份 `manor.rpy.bak_ctrlfx`。 🔄 **2026-10-18 伪证重算段划线复用（本会话）**🔄 **2026-10-18 伪证重算段划线复用（本会话）**：主人 m06037 点名——① `screen mephisto_crossed_line` 标题可变化（`mephisto_strike_title`，排查/重算随段切换）；② 段4「伪证假设」整段划痕浮灭走「重算」语义：段头 reset＋show（标题「——重算——」）、「三个人」浮 3 道（伪证把玄海/鸟海/出羽拉回名单）、「伪证重算仍然归零」三道灭＋纸声、「土岐是左撇子」浮 2 道（情侣假设）、「左手做不到」两道灭＋纸声、「连共犯也不存在」hide 收束；③ :2282 后补听众锚点旁白「（他说『退一万步』的样子，像把划掉的名字，一个个捡回桌上。）」（对照原作 L342「我不禁叫出声来」被删的听众反应）。⇒ **3335→3348（+13 行）**。⛔ 零 act_record／零台词改动 ⇒ 地板 142 与对照期望 133 不动。真机 warp ×6（2166/2281/2287/2296/2307/3162）全 rc=0 无 traceback。备份 `manor.rpy.bak_refake(.2)`。 🔄 **2026-10-18 排除链手帐划线＋时间窗错位层（本会话）**🔄 **2026-10-18 排除链手帐划线＋时间窗错位层（本会话）**：主人 m06013 点名两项——① `screen mephisto_crossed_line`（screens 层·非 modal·zorder 30）：排除链段头 reset＋show，六句「划掉」台词后各 `mephisto_strikes += 1`，归零 centered 行后 `hide screen … with dissolve` 收束；划痕＝斜墨线逐道下移（`rotate_angle(-8)`），⛔ 零分母合规＝不显示 N/20 数字，「计数」即划痕本身；② 时间窗段听众锚点（:2109）起 `sound_dissonance(clock, 0.10, fade=4.0)` 渗入——「时间在背后走」，排除链段头（:2163）`stop_dissonance(fade=2.5)` 收束（先例＝d2_encounter:876 伊都房间停摆钟）。⇒ **3303→3335（+32 行）**。⛔ 零 act_record／零台词改动 ⇒ 地板 142 与对照期望 133 不动。真机 warp ×6（2109/2163/2166/2177/2216/2223）全 rc=0 无 traceback。备份 `manor.rpy.bak_linefx(.2)`。 🔄 **2026-10-17 绘本讲述段演出六节拍（本会话）**🔄 **2026-10-17 绘本讲述段演出六节拍（本会话）**：主人 m05900「没有故事感的演出，需要把演出加进来」——全部用现有资产（零新美术/零新音频/零语音）：① `:1908` 动漫开播＝stop_ambience 壁炉退后＋旁白「穿进那个下午」；② `:1911` 地震＝thud 弱音 0.35＋vfx_shake_scene(10.0,0.6)（:181 世界崩坏同款弱化）；③ `:1917` 广播找人＝clock_tower.wav 绝对路径 0.30（校园广播钟声替身）；④ `:1923` 发现尸体＝sound_absence(keep=clock_tick) 声音缺席（P0-1 手法）＋旁白「压得只剩钟摆」；⑤ 排除链六次「划掉」＝play_sfx(paper) 纸笔声 ×6（变体池自动轮换）；⑥ `:2205` 归零＝sound_absence(keep=None) 完全静默＋pause 1.5＋centered「把那间教室的空气，也排空了」＋restore_sound。⇒ **3286→3304（+18 行）**。⛔ 零 act_record／零台词改动 ⇒ 地板 142 与对照期望 133 不动。真机 warp ×5（1892/1912/1919/2210/2213）全 rc=0 无 traceback。备份 `manor.rpy.bak_talefx`。 🔄 **2026-10-17 剧本美感打磨（本会话）**：缝合衔接与讲述段听众锚点——① `:653` 唱机重复旁白「有些唱片，不需要知道它是第几遍。」（与 :628 相距 25 行逐字重复）改「（不看它，它就只是一张还会转的唱片。）」；② 讲述段入口 `:1893` 后补翻页桥 2 行；③ 时间窗段 `:2098` 后补听众锚点（「（讲到时间，他反而慢了下来。时间，是他请来的证人。）」）；④ 排除链 `:2168` 后补两案结构差锚点（「（他把二十个名字，一个个划掉。而这栋房子里，连要划的名字都没有。）」）⇒ **3282→3286（+4 行）**。⛔ 零 act_record／style_note ⇒ 地板 142 与对照期望 133 不动。备份 `manor.rpy.bak_polish_beauty`。 🔄 **2026-10-17 剧本审计 A 档修复（本会话）**：按主人「先做 A 档」修 4 项零成本缺陷——① `:701-707` 陈旧头注（自称『原作情节全接入』实则已三轮删减）改如实记录；② 伪推理面板串入绘本案物证 6 行（`:1629`/`:1724`/`:1725`/`:1737`/`:1738`/`:1739`）换回密室庄自身物证；③ 终局勘查回响删隐藏计数阈值（`_manor_seen >= 18` / `>= 8`）与「我错过了很多可以细看的东西」零分母 else，改无条件中性回响；④ `:2002` 绘本案封锁链混入密室庄道具「门链」→ 删。⇒ **3287→3282（−5 行）**；⛔ 零 act_record／style_note 改动 ⇒ 地板 142 与对照期望 133 **不动**；`_manor_seen` 改后全项目 0 引用（`action_system.rpy:435` 注释同步）。备份 `manor.rpy.bak_afix`。 🔄 **2026-10-17 密室庄打磨 ④ 修正（本会话）**：修 ④ 批引入的伪推理失败累积分支缺陷——① 重复注释行 ×1；② `elif count == 2` 分支丢失（其文本「（我换了一条路。路的尽头，还是那堵墙。）」被吞进 `== 1`，致第二次失败无反馈、第一次失败就说「我换了一条路」）⇒ 恢复三分支（1／2／3 各一句）、删重复注释 ⇒ **3288→3287（−1 行）**。⚠️ 缺陷成因：④ 批插入脚本把 `== 2:` 改写成 `== 1:` 而非新增分支。⛔ 零 act_record／style_note 改动 ⇒ 地板 142 与对照期望 133 **不动**。备份 `manor.rpy.bak_branchfix`；纯 LF（crlf=0）保持。 🔄 **2026-10-17 密室庄打磨 ④（本会话）**：防御回合两互动点＋伪推理失败反馈节奏补全——A：`ch3_secret_manor_debate` 加 2 个观察型互动（`manor_L960_0/1` 接「证明」二字、`manor_L985_0/1` 破门逃出念头）；B：`ch3_secret_manor_investigate` 伪推理失败累积补 `count==1` 起手旁白（纯旁白·零数字·零机制词，守零分母＋系统不得代劳推理）⇒ **3251→3288（+37 行）**。同批连带（判据 35lu）：地板 `check_plan_deployed.py` 138→142、对照 `ctrl_plan_deployed.py` 期望 129→133。新增 act_record 4 条（观察型接入 138→142）；`_manor_inspected` 新增 `proof_weigh`／`escape_impulse`。纯 LF（crlf=0）保持；`renpy.exe YYZA lint` 无错（dialogue blocks 15,268、menus 270）；`check_observation_actions.py` PASS 5/5（插入总数 142、唯一 id 142）；`check_action_system.py` PASS=55／FAIL=0；`check_style_axes.py` PASS=55／FAIL=0；`check_ai_slop_style.py` 零命中；`check_my_text_style.py` PASS=16／FAIL=0。🔄 **2026-10-17 密室庄打磨 ③-b（本会话）**：cellar 加 2 个观察点（铁链 `manor_L730_0/1`、油灯 `manor_L915_0/1`）——共通段 `ch3_secret_manor_cellar`，双路线可达 ⇒ **3205→3251（+46 行）**。同批连带（判据 35lu）：地板 `check_plan_deployed.py` 134→138、对照 `ctrl_plan_deployed.py` 期望 125→129。新增 act_record 4 条（观察型接入 134→138）；`_manor_inspected` 新增 `chains_cellar`／`lamp_cellar`（E 档可达上限 25→27、认同路线 21→23，阈值 18 余量更足）。纯 LF（crlf=0）保持；`renpy.exe YYZA lint` 无错（dialogue blocks 15,259）；`check_observation_actions.py` PASS 5/5（插入总数 138、唯一 id 138）；`check_action_system.py` PASS=55／FAIL=0；`check_style_axes.py` PASS=55／FAIL=0；`check_ai_slop_style.py` 零命中（受检文案 21,634→21,648）；`check_my_text_style.py` PASS=16／FAIL=0；`check_zero_denominator.py` 默认＋`--wide` 0 候选。🔄 **2026-10-17 密室庄打磨 ③-a（本会话）**：三结局余量（纯旁白层 · 零语音 · 零记账键）——`end_seal` +3 句（灰还沾在手上／我没有去擦／这一道印子，就当是我在这里，留下的东西）、`end_struggle` +2 句（我什么也没做／也正因为什么也没做，我什么都记得）、`end_truth` +3 句（那些门开着，是我开过的样子／我什么也没有找到／可它们开着，就说明我来过）⇒ **3197→3205（+8 行）**。⛔ 零 `act_record`／`style_note` ⇒ 地板（134）与对照期望（125）**不动**。纯 LF（crlf=0）保持；`renpy.exe YYZA lint` 无错（dialogue blocks 15,241 不变）；`check_ai_slop_style.py` 零命中（受检文案 21,626→21,634）；`check_my_text_style.py` PASS=16／FAIL=0；`check_zero_denominator.py` 默认＋`--wide` 0 候选。🔄 **2026-10-17 密室庄打磨 E2（本会话）**：绘本讲述段演出强化（规格 `design/art-bible/v3.5_phase4_密室庄美术规格.md` §200 遗留「客厅 bg 暗化」的**代码级处理**，原标 P2 可选）——新增 `transform manor_tale_memory`（alpha 0.35，:1714）＋ 讲述段起处 `show black at manor_tale_memory with dissolve`（:1813）＋ 离段前 `hide black with dissolve`（:2466）。⚠️ overlay 落 **master 层** ⇒ 段内不得出现 `scene`（会清层）；已核段内（:1805–:2465）无 scene/hide。⛔ 零语音／零文案／零记账键改动 ⇒ `check_plan_deployed.py` 地板（134）与对照期望（125）**不动**。⇒ **3189→3197（+8 行）**。纯 LF（crlf=0）保持；`renpy.exe YYZA lint` 无错（dialogue blocks 15,241 不变）。🔄 **2026-10-17 密室庄打磨 D（本会话）**：终局 menu（`ch3_no_answer`）新增「（在心里，把那晚的推演再过一遍）」**回看入口**——act_record `manor_L2388_2` ＋ `style_note` ＋ 旁白 2 句（广播/地震/屏保锁死时间窗 → 照绘本路子推名单、推到末了纸上那行推断自己塌了）⇒ **3179→3189（+10 行）**。⛔ **做法约束**：回看不得复用带记账键的交互段（会二次 `act_record`／`style_note` ⇒ 计数漂移），只做**纯叙述回顾**。同批连带（判据 35lu）：地板 `check_plan_deployed.py` 133→134、对照 `ctrl_plan_deployed.py` 期望 124→125。lint 无错（dialogue blocks 15,239→15,241）；`check_ai_slop_style.py` 零命中、`check_my_text_style.py` PASS=16。纯 LF 保持。🔄 **2026-10-17 密室庄打磨 B（本会话）**：三结局差异化（纯旁白层、零语音成本）——`end_truth` 加旁白 4 句（抬桶后手上沾了灰／楼上那几间房的门都还开着 → 封完后我拉开过的柜门也还开着、没有人会去关）；`end_struggle` 加旁白 3 句（抬桶时桶比看上去沉、我的手在抖、他没有回头 → 封完后石墙上那道裂缝还在漏光、漏得和刚才一样）⇒ **3172→3179（+7 行）**。⛔ `end_seal` 不动（本已最丰，不为改而改）；⛔ 三结局共用尾段（凶宅＋手稿＋L6 反思）系设计意图（条条路通向同一个无解答），不去重。零记账键改动 ⇒ `check_plan_deployed.py` 地板（133）不动。纯 LF（CRLF=0）保持；`renpy.exe YYZA lint` 无错（dialogue blocks 15,232→15,239）；`check_ai_slop_style.py` 零命中；`check_my_text_style.py` PASS=16／FAIL=0。🔄 **2026-10-17 密室庄打磨 A（本会话）**：`ch3_secret_manor_investigate` 伪推理扩面——新增 opt8／opt9 两条**旁白反馈**选项（各 4／5 句）＋失败累积旁白 2 句（count==2／==3）＋达上限收束旁白 1 句 ⇒ **3138→3172（+34 行）**；R24:192 在插入点（:1643 起）**之上、零漂移**。纯 LF（CRLF=0）保持；`renpy.exe YYZA lint` **无错**（dialogue blocks 15,220→15,232）。同批修正：注释误写 `⏔`(U+23D4)→`⛔`(U+26D4) ×3 ＋原有叠字「他的的」→「他的」×1（净 −3 B）。同批另修：:1644 旁白出戏词「电脑」→「屏幕还亮着」（`check_my_text_style.py` MODERN 表；旁白须书面雅，麦卡托台词不受限）。🔄 **2026-10-14 BGM 画廊覆盖修复（EVA）**：MUSIC_CATALOG 补 8 首 A 类曲目（piano_horror/gentle_morning/dark_shadows/mystery_escape/sad_waltz/valse_gymnopedie/warm_waltz/dark_waltz）＋ 11 处播放点 unlock_music 埋点；本文件 3 处插入（:171 ch3_world_break／:941 ch3_secret_manor_debate／:1411 ch3_secret_manor_investigate）⇒ **3134→3137（+3）**；R24:191→192（仅 :171 在锚点之上）。⛔ 同文件并行会话 3 处台词等量替换（净 0 行、均在锚点之下）不计入本批。lint rc=0 ＋ 解锁探针 PASS。🔄 **2026-10-09 对账**：修 `$ show cg_e6_accusation_ten` 语法错误（`show` 是语句、⛔ 不能加 `$`）＋并行会话 E6 死者控诉 CG 接线 → **2,461→2,465（+4 行）**。§三括注（09-29 实测 1,705；联动级别3 E6 偏执计量行 +6；R24 世界崩坏挂点插入 +6；历史 09-27 实测 1,693；🔄 10-03 台词订正：删 1 句台词＋其 pause 1.8 → **1,779→1,777**，行号零漂移；🔄 **2026-10-08 同步并行会话基线 → 1,811**；🔄 **2026-10-08 并行会话 +5 行 → 1,816**；🔄 2026-10-08 v4.9.3~v4.9.7 五轮主人拍板台词修订（R24 上方 +18 行版本沿革注释、零代码行；正文台词替换净 −2）→ **1,832**；🔄 **2026-10-08 20:26 v5.0 玩法加选项（queen 3 处反驳互动／choice2 真分支化封·挣扎·找真相三路线／终局分支文案）→ 实测 2,000**，该波改动已跑 renpy lint（有 lint report、零 error）**）"),
                                ("d8_l4_reveal.rpy", 1979, "2026-12-23 QA237 基线回填：1978→1979（净 +1 行＝e4_outro 删 1 行重复 play_bg(\"n4_stuck\")、改写 2 行 QA237 注释；R09/R21/R22 挂点行号不变）；2026-12-15：b69545ea 调整 N4 缺证提示，净 +7（1971→1978；R21 1241→1248，R22 488→495）；0098f09a 净 0。🔄 **2026-12-15 基线回填（判据 35lu · 本会话）：1947→1971（+24 行）＝**并行提交 `7b171d1f` fix(story): restore local ending notes when retrying N4 对 d8 净 +24/−0 行（`git show --numstat 7b171d1f -- …d8_l4_reveal.rpy` 实证 24/0；1947+24=1971 精确吻合）；插入点位于 R09/R21 两挂点之下 ⇒ 两锚点零漂移；⛔ 本轮未动该剧本、仅同步期望值。原记录：2026-12-15 金十字架接线 +3（show/unlock/hide；插入点 :1507 在 R09/R21 之下 ⇒ 两挂点零漂移）。2026-12-14 B02 指认后置标记：`n4_correct` 分支插入 2 行（注释＋`$ store.n4_identified = True`），实测 1944 行；原 1942 行记录＝分开悬案、灭口和未说出口的结案词，统一登记。🔄 **2026-11-16 基线回填（判据 35lu）：1864→1876（+12 行·并行会话 d8 真容对质接 BGM 闪避/归还，插入点 :1003/:1081 均在 R09 与 R21 之间，R21 1166→1178）。🔄 **2026-11-07 基线回填＋本轮 Q-I 收口（本会话）**：1844→**1863**。① 并行会话今日 07:24 落库 1859 行（仅同步期望值）；② 本会话两项收口净 +5 行＝:1675「（是因为我知道得太清楚了。）」前插 `# [META_DBL_BEG]` 段级豁免 5 行注释（BEG+3 说明+END）（机制 check_my_text_style.scan_exempt_ranges，与前句「不是因为不知道」构成否定式铺垫＋肯定式收束的修辞对偶，「知道」对象是玩家自己已知的推断、非新推理 ⇒ 不违系统代劳推理，判据 35QI·补；阳性对照 tools/_ctrl_qiexempt_20261107.py 4/4）；③ 同批 :567 旁白改写（等行数替换、净 0）：「（现在我知道答案了。能。……）」→「（那一笔嘀咕，现在可以落定了：能。……）」，去掉「我知道」系统代劳感、对齐 :571「直到现在，我才敢在心里把它补上」句式，呼应 :565 手帐嘀咕。两处均保持纯 CRLF、行尾零漂移。⇒ 1859+5=**1864**。（⚠️ 首写误记 +4/1863，实测差 1 行后当场订正。）🔄 **2026-10-14 P2-c 扩条（第 3 条翻面）**：`kazuki \"「当然，这个错误正是你的目的之所在吧。」\"`（:565）后插 `FLIP_L1_HIASA_SAFE` 挂点 15 行（注释 11 + `if sf_available(...) and not sf_hiasa_done:` 1 + `$ sf_hiasa_done = True` 1 + `call statement_flip_scene(...)` 1 + 空行 1）⇒ **1804→1819**（R21 1120→1135；R09/R10/R22 均在插入点之上、零漂移）。🔄 **2026-10-13 剧本杀借鉴 P2-c 复盘仪式**：`jump ch10_l4_anastasia` 前插入 `FLIP_L3_KAMINOITE` 挂点 9 行 ⇒ **1795→1804**（R21 1111→1120）。§三括注（09-28 实测 1,429；R21/R22 激活挂点插入 +13；历史 09-28 U94/U95 后 1,416；10-01 P0-7 L4 入口钩子 +2；P2-4 L4 E4 后交叉点火段 +17 → 1,448；🔄 10-03 对账同步基线 → **1,712**；🔄 **2026-10-08 同步并行会话基线 → 1,742**）🔄 **2026-10-14 CG 图鉴覆盖盘点（EVA）**：`cg_u_art_manor_sealed`（:1741）＋`cg_k_art_chapel_cross`（:1798）补 `unlock_cg()` 埋点，使 2 张「有 scene 演出但未进 CG_CATALOG」的 CG 真正解锁（判据 35c：`unlock_cg` 实现 `if cg_id in CG_CATALOG`）。净 +2 行 ⇒ **1819→1821**（R 挂点 565/1120/1135 均在插入点 :1741 之上、零漂移）。🔄 **2026-10-20 对账（服装接屏批 clwire20261020）**：:1187 后插 cl_dungeon 接线 4 行 ⇒ 1823→1827。🔄 **2026-10-23 对账（闪现补停留批）**：`ch10_l4_motive` 段 :1188-1194 素衣闪现 show→hide 间补 `pause 0.5` ＋ 注释 2 行（2026-10-20 接线注释的续注）⇒ **1827→1830**。🔄 **2026-10-24 批 AO（椎月推理配图）**：L4 揭示段 :444/:453 前各插 2 行（[推理配图] 注释 + show spr_shiizuki_01/_02，立绘 463 scene CG 自动清场）⇒ **1830→1834**（R09 559→563／R21 1137→1141 均在插入点 :444 之下）。🔄 **2026-10-24 批 AP（竖幅 CG 两侧装饰·主人点名）**：批 AO spr 版撤下改接 CG（cg_shiizuki_09/02 直接 scene，行数不变 1834）；竖幅 1057×1400 直显两侧露棋盘格 ⇒ 再改走方案 B 侧边框 `frame_cg_shiizuki_09_at_ash`／`frame_cg_shiizuki_02_at_ash`（art-bible §1.3；主注册表循环已覆盖、零新增声明），两处各 +1 注释行 ⇒ **1834→1837**（R09 563→566／R21 1141→1144 均在插入点之下）。🔄 **2026-10-24 批 AT（椎月 04 接线·主人引用回建议链）**：L4 揭示段 :470「你们原本就是母女，想必容貌酷似。」前插 `scene frame_cg_shiizuki_04_at_ash with dissolve`（怀抱婴儿↔母女逐词对应；ash 同 09/02 变体；⛔ 10 雪地无 honest 挂点未接），:475「事实上，你已经有九十岁了。」后插 `scene cg_shizuki_kinu_15_confrontation with dissolve` 切回对峙 CG（砍头段沿用）⇒ 注释 4＋scene 2＝净 **+6 行 ⇒ 1837→1843**（R09 566→572／R21 1144→1150 均在插入点 :470 之下）。🔄 **2026-10-24 批 AU（09/04 改 crimson·主人引用回建议链）**：`frame_cg_shiizuki_09_at_ash`→`frame_cg_shiizuki_09`、`frame_cg_shiizuki_04_at_ash`→`frame_cg_shiizuki_04`（crimson 主档；02 地牢留 ash〔ash＝地下明例〕）；09 注释扩为 2 行 ⇒ 净 **+1 行 ⇒ 1843→1844**（R09 572→573／R21 1150→1151）"),
                                ("d1_arrival.rpy", 1267, "🔄 **2026-12-15 基线回填（判据 35lu · 抵达曲批）：1264→1267（+3）＝**第一日穿过铁门后接《苍鸦城》专属曲：play_bg(ch1_arrive_mansion) 1 行 ＋ if renpy.loadable(...) 1 行 ＋ unlock_music(...) 1 行（插入点在 R 系列全部挂点之上、零 R 位移；⛔ 零线索投放／零既有台词改动／零记账键改动）。🔄 **2026-11-13 基线回填（判据 35lu · go_on 前进档批）：1230→1242（+12）＝**本批 d1_arrival 回响链补 go_on 状态读取 +2（3 insert/1 delete，净 +2）；另 +10 属 HEAD 已提交但基线未同步的历史欠账（并行会话），一并归并至实测值**。⛔ 零线索投放／零既有台词改动／零记账键改动；纯新增回响行（判据 35do）。🔄 **2026-10-30 问询日纱接线（本会话）**：`search_hub` menu 加「（去问日纱几句话。）」条目（注释 3 ＋ 条件 1 ＋ call 1 ＋ jump 1 ＋ 空行 2）⇒ 1213→1221（+8）；⛔ 零线索投放／零既有台词改动／零记账键改动。🔄 **2026-10-29 三尖塔远景补图（本会话）**：L110 前插 6 行（注释 2＋scene＋unlock＋pause 1＋换行 1）修正「三座尖塔」与原正门图不匹配 ⇒ 1207→1213。🔄 **2026-10-23 探索试点（B 方案第一批）**：`search_hub` menu 加地图入口 5 行（注释 2 ＋ 条件 1 ＋ jump 1 ＋ 空行 1 计入）＋ 三处园囿 label 收尾分流各 4 行（注释 1 ＋ if 1 ＋ 清标记 1 ＋ jump 1）⇒ **1,178→1,194（+16）**；⛔ 零线索投放／零记账键改动／⛔ 既有台词与演出位未动。§三括注（09-29 实测 896；**`search_hub` 跨日枢纽说明 +8**；历史 09-28＝888＝U101 挂点 +2；🔄 10-03 对账同步基线 → **1,004**；🔄 **2026-10-08 同步并行会话基线 → 1,082**；🔄 **2026-10-23 A 阶段同源铺开 +5**：入口 menu 换 A 阶段写法（放开周2门·注释改写·净 +1）＋ `search_gate` 回汇分流 4 行 ⇒ **1,194→1,199**）"),
                                ("epilogue.rpy", 2674, "🔄 **2026-12-21 QA168 对账（补 QA167 欠账）**：epilogue.rpy 2669→2674（+5 行，QA167 在 screen vote_choice 增 `$ _vc_fs_item`/`$ _vc_fs_aux` 2 行与 `text_size` 3 行，位于全部 R 挂点之上；逐行实测 R11:1097／R12:933／R13:1271／R14:1022／R18:530／R23:1248 仍为 `$ add_clue(...)` 本体，挂点内容未变）。2026-12-14 结局索引、追记与主线推理计数调整后复测，剧情挂点另逐行校验。🔄 **2026-11-08 基线回填（判据 35lu）：2616→2617（+1 行·音效接线第二批）**：epilogue.rpy:646 在「黑暗中，只有我的呼吸，和另一道气息。」之后插一行空气底噪（play_sfx 打 breath_thin）；插入点高于 R11/R12/R13/R14/R23 五挂点 ⇒ 同步 +1（1064／900／1225／989／1202，逐行实测仍为 add_clue 本体）。🔄 **2026-11-07 基线回填（判据 35lu）：2608→2616（+8 行·本会话）**：`first_week_l4_outro` 收束段压掉底栏——入口 +6 行（注释 4 ＋ `$ _qm_prev = quick_menu` ＋ `$ quick_menu = False`）、`call_screen` 之后 +2 行（`$ quick_menu = _qm_prev` ＋ 注释 1）；门控变量见 `screens.rpy:810`。真机复跑 `script/epilogue.rpy:557`（--afm 0）：三句黑场 t=1.2/4.7/10.4 与闭幕菜单**均无底栏**；lint 15,646 对话块零错零警告。提交 `48c3743d`。插入点 :557 高于 R11/R12/R13/R14/R23 五挂点 ⇒ 同步 +8（逐行实测仍为 `$ add_clue(...)` 本体，⛔ 非漏挂）。🔄 **2026-11-06 基线回填（判据 35lu）：2601→2608（+7 行·本会话真机复核修）**：`first_week_l4_outro` 结算菜单前补 `window hide`＋注释 3 行——`renpy.call_screen` 是 Python 调用、不触发 `config.window_auto_hide` 的语句回调 ⇒ 菜单背后残留上一句空对话框（真机 fw_014 复核已消）；retry 分支补 `window auto`＋注释 2 行——`window hide` 会置 `_window_auto=False`，回本段重演前必须恢复。插入点 :574 **高于 R12:891 ⇒ R11/R12/R13/R14/R23 五挂点同步 +7**（逐行实测仍为 `$ add_clue(...)` 本体，⛔ 非漏挂）。🔄 **2026-10-30 三句铁证接入（本会话）**：L1236 插玩家自主验证屏（含「已通过不再弹」门控），净 +13 ⇒ 2588→2601；R 五项均在 900 以下、**零位移**。🔄 **2026-10-29 静默段降噪已撤回（本会话自证伪）**：实测「修正底图＋原噪点 0.28」暗部 12.3% 已优于「旧底图＋降噪 0.06」10.4% ⇒ 噪点分段 6 行全撤，回到 2588；R 五项复原。🔄 **2026-10-29 L5 幕一墙角补图（本会话）**：L786「角落里的人，终于开口了」插 4 行 + 全挂点 +4 ⇒ 2584→2588。🔄 **2026-10-29 L5 幕二/幕三第二批（本会话）**：L1004/L1013/L1054 三处各插 scene+注释（合计 +13 行，零删除）⇒ 2571→2584。🔄 **2026-10-29 L5 剧场补图批（本会话）**：L655/L698/L733/L748 四处各插 4 行 scene+注释，合计 +16 行（零删除）；R11/R12/R13/R14 四挂点同步 +16 ⇒ 2569→2571（基线 2555 + 本批 16 = 2571）。🔄 **2026-10-22 剪影接入 A 档 5 张（主人 m03420）**：`d2_encounter.rpy` 的 label d2_mitsue 开场 +6 行（R09 中庭石亭读书女子远景 + 复位）；`d4_sizuma.rpy` +10 行（R10 二楼走廊斗篷提灯背影 4 行 + 复位／R06 石阶提灯者 5 行 + 复位／注释 1 行）；本文件 +5 行（R15 湖心记忆门内把 bg 换成剪影、R17 元层插入 scene+pause+复位 4 行）⇒ **2,499→2,513（+14 行：5 张剪影 +8／R13 元层二周目 +7／R15 保留 p19 闪回 bg 修正 −1）**；⛔ R11/R12/R13/R14/R18/R23 六锚点均在插入点之上、零漂移；同批 R01/R02 锚点 d4_sizuma.rpy 1457→1467、1462→1472，R03 d2_encounter.rpy 911→917。🔄 **2026-10-22 救回灰格 CG（主人 m03221 选 B）**：`label e5_outro` 收尾、「（但我知道，下面还有。）」`pause 1.5` 与 `scene black with fade` 之间插 4 行（注释＋`scene cg_p2_memory_11_night_manor with fade`＋`$ unlock_cg(\"cg_p2_memory_11_night_manor\")`＋`pause 2.5`）——此前该 CG 有声明/表项/画廊条目但零 scene 零 unlock ⇒ 永久灰格；⛔ R11/R12/R13 三锚点（1020/864/1176）均在插入点之上、零漂移 ⇒ **2,495→2,499（+4 行）**。🔄 **2026-10-15 末 L5/P13 角色互换残留不对称彻底修复**：L1257 记账行加 `_l5_e5_excluded`（读 `persistent.ending_variant_seen[5]` 含 l5_narrator/l5_kiyohara ⇒ 不再记 E5，+6 行含注释）；p13_reader_ending 的 `l5_p13` 键改 `l5_narrator`（与 L5_COLLECTION_KEYS 对齐，+4 行含注释）；L1273 注释行号 1252→1258（+1 行）⇒ **2481→2490（+9）**。⛔ R11/R12/R13/R14/R18/R23 六个锚点（1015/859/1171/948/492/1148）均在插入点 :1247 之上、零漂移。备份 `epilogue.rpy.bak_20261015_l5swap2`；check_rpy FATAL=0、lint rc=0。🔄 **2026-10-15 L5/P13 角色互换（E5 一周目锁难 · 方案 B）**：`record_ending(5)` 由无条件改为 `if week_count>=2 or l5_hardcore_endings_ready():`（+6 行含注释）；L1263 menu 第①项「接手者」改周目门控＋文案（+4 行含注释）⇒ **2471→2481（+10）**。⛔ R11/R12/R13/R14/R18/R23 六个锚点（1015/859/1171/948/492/1148）均在插入点 :1247 之上、零漂移。依据 `docs/02_系统设计/L5结局门控_P13_E5角色互换_设计方案_20261015.md` §四改动①③；备份 `epilogue.rpy.bak_20261015_l5swap`；check_rpy FATAL=0。🔄 **2026-10-14 BGM 画廊覆盖修复（EVA）**：`bgm_ed` 播放点（epilogue.rpy:2455 `play_cue(\"ed\", loop=False)` 下一行）补 `$ unlock_music(\"bgm_ed\")` ⇒ **2458→2459（+1）**；⛔ R11–R14／R18／R23 六个锚点均在插入点之上、零漂移。lint rc=0 ＋ 解锁探针 PASS。🔄 **2026-10-14 CG1 碎镜挂入 P16（EVA）**：`cg_shattered_mirror`（523KB）此前**仅 images_cg.rpy:277 有定义、全库零 scene/show 调用＝死资产**（文档 §十 原写「已入库并挂接」与实测不符，已订正）。挂在 P16 `bg_infinite_mirror`→heartbeat→`pause 2.5` 之后、头句台词「你把香月读成了主谋。」之前——视觉逻辑＝递归镜像→**碎裂镜面（每块碎片一个读法）**→「你读出了另一个人」。⛔ **零时长成本**（不加 pause）；⛔ 只加画面不改事实、⛔ 非自拟文本（35gp 射程是台词/旁白/环境描写）。碎裂声复用 `sfx_glass_shatter.ogg`（P15 S2 在用，语义不同）。同时入画廊（CG_CATALOG「碎镜回廊」＋ unlock 埋点）。净 +5 行 ⇒ **2453→2458**（R 挂点零漂移：R11:1005/R12:849/R13:1161/R14:938/R18:483/R23:1138 均在插入点 :1990 之上）。⭐ 首次用 `tools/wb_io.py` 的 write_checked 落盘（expect_delta 强校验＋自动 .bak＋写完 git diff 自检）——判据 35ic。lint rc=0。🔄 **2026-10-14 觉醒资产入画廊（EVA）**：两首觉醒 BGM（`bgm_meta_space`／`bgm_awakening`）＋ CG2（`cg_mastermind_vision`）补入 `gallery.rpy` 的 MUSIC_CATALOG／CG_CATALOG —— 此前 31 首 BGM／87 张 CG 里**没有它们** ⇒ 玩家通关觉醒结局后，在画廊听不到自己听过的曲目、看不到 P17 演出过的 CG；而 `unlock_cg()` 实现是 `if cg_id in CG_CATALOG` ⇒ **不先进表，加了 unlock 也静默无效**。解锁埋点按「**实际听到才解**」布 4 处（P15 双首／P16 只 awakening／P17 双首／P17 CG），⛔ 不放终局统一解——那会让只通普通结局的玩家在画廊见到从没听过的曲目，本身即剧透。标题过**玩家面四不**：⛔「觉醒」＝机制词、⛔「主谋视角」＝剧透 ⇒ 分别取乐理与画面特征「空五度」「白虚空」「苍鸦城夜景」。净 +9 行 ⇒ **2444→2453**（R 挂点零漂移：R11:1005／R12:849／R13:1161／R14:938／R18:483／R23:1138 均在插入点 :1895 之上）。备份 `epilogue.rpy.bak_20261014_awaken_unlock_v2`；lint rc=0 零 error。🔄 **2026-10-14 A 级音效补齐（EVA）**：觉醒链音效层补三处——P15 **L1923** `sfx_distortion.ogg`（配 V1 画面扭曲，与后面 S2 薄冰碎裂形成「扭曲→碎裂」递进）；P16 **L1976** `sfx_church_bell.mp3` fadein 0.2 / fadeout 1.2（教堂蜡烛 CG 配钟声，献祭主题；⚠️ 原本考虑 `sfx_candle.wav` 实测仅 2.20s 覆盖不了 2.5s 停留且放完即断 ⇒ 改用钟声）；P17 **L2075** `sfx_distortion.ogg`（与 P15 对称，认知断裂配声音扭曲）。净 +8 行 => **2436->2444**（纯 CRLF 保持）。两件死资产转在用：`sfx_distortion.ogg`(18KB) / `sfx_church_bell.mp3`(72KB)。文件头校验 OGG=OggS / MP3=\\xff\\xfb 帧同步 OK；lint PASS + .rpyc 编译通过。备份 `epilogue.rpy.bak_20261014_pre_sfxA`。🔄 **2026-10-13 P17 双切曲 + P16 雪夜可辨化（EVA）**：P17（reflect>=14 最严格结局，~37s）原零音乐零音效；仿 P15 模式加两段——**L2044** `bgm_meta_space`（fadein 3.0，元层进入，驻留~22s）+ **L2070** `bgm_awakening`（fadein 2.0，V1 认知断裂后觉醒点题，驻留~16.5s）；P16 `bg_exterior_aerial_night_snow` 后加 `pause 2.5` 让雪夜苍鸦城可辨（原仅可见 0-3s）。净 +11 行 => **2425->2436**（纯 CRLF 保持）。lint PASS + .rpyc 编译通过 + 三锚点全库唯一。备份 `epilogue.rpy.bak_20261013_pre_p17cut`。🔄 **2026-10-13 P15 四场景音乐切曲（EVA）**：P15 全段原仅 1 处音乐事件（L1889 M1 `bgm_awakening`），34.0s 重演出节奏空；按时间轴重排为 静→空→觉醒→寂——L1889 的 M1 移到 **L1931 白虚空**（fadein 2.0）、**L1895 元空间**改挂 **M2 `bgm_meta_space`**（fadein 3.0，原死资产转在用），净 +9 行（2 处注释块 + 2 处 play 位置变更）⇒ **2416→2425**（R 挂点行号零漂移：R11:1005/R12:849/R13:1161/R14:938/R18:483/R23:1138 均在插入点 :1889 之上）。真机音频探针 PASS（`tools/_p15music_probe_result.txt`：两目标 get_playing==目标 / get_duration=128.0 / get_pos 1.749→2.944 严格递增 / 播前基线 duration=0.0 排除恒真）＋ lint 0 error。备份 `epilogue.rpy.bak_20261013_pre_p15_cut`。🔄 **2026-10-13 A09 接入 B6 镜像房间（3D 版）**：P15 在 B3 元空间独白后、B5 单镜前插入注释＋`scene bg_mirror_room_3d with Dissolve(2.0)`＋`pause 1.5`（+3 行）⇒ **2413→2416**（R 挂点行号零漂移：R11/R12/R13/R14/R18/R23 均在插入点 :1913 之上）。🔄 **2026-10-13 剧本杀借鉴 P2-b／P3-2**：p2 门控再加 `or act_done('d3_press_yamabe')`／`or act_done('d3_ask_about_fable')`（各 +2 行注释 +1 行条件）⇒ **2407→2413**。§三括注（🔄 **2026-10-12 剧本杀借鉴「说与不说」P1-b**：终局归因 menu 的 p2 门控加 `or act_done('d4_ask_about_book')`（+2 行注释 +1 行条件）⇒ **2404→2407**；⛔ 不新增结局分支、⛔ 未改任何已登记 R 挂点行号（p2 分支行号 1291→1294，由 `tools/check_action_system.py`「回归保护 p2 原条件保留」断言守）。🔄 **2026-10-11 豆包腔治理（主人 m04765）**：删 3 行（P15 觉醒独白「你终于意识到，」＋`pause 1.0`／「直到这一刻我才明白。」）＋ 2 行改写（「我突然意识到：」→删前缀／「我忽然明白，他为什么没有回头。」→「他没有回头。」）⇒ **2407→2404**，⛔ R 挂点行号零漂移（被删行均在 R23:1138 之后）。🔄 2026-10-11 修 bug②「我的走法」手帐追记静默失效：`append_annotation` 由 dict 形态改回 (cid, layer, line) 三参签名（净 +2 行）⇒ 2405→2407。🔄 2026-10-10 p18 CG 到稿：专属演出接线＋4 张画廊解锁 ⇒ 2347→2354。🔄 2026-10-10 p18/p19 演出 label：新结局补画面演出＋p19 闪回拼贴（5 点 BG）⇒ 2282→2347。🔄 2026-10-10 行动系统 P4＋剧透审计修正 A：回顾屏按周目过滤／act_count_this_week（净 +1）⇒ 2257→2258。🔄 2026-10-10 行动系统 P3：8 行动点接线（+11）＋11 结局行动映射（+7）⇒ 2239→2257。🔄 2026-10-10 行动系统 P2：终局回顾屏接入（+3）＋p1/p2 行动映射门控（+8）⇒ 2228→2239🔄 10-03 对账同步基线 → **1,936**；10-01 实测 1,882；09-29 实测 1,873；**P15 觉醒结局 +71 + P16/P17 觉醒结局 +131**；假设联动级别1 尾声反馈 +9；P12 回退 −25；历史 09-28 R23 激活挂点 +6 → 1,670；PATTERN 觉醒成就通知 screen +5 = 1,861；Phase 5 三结局接入 PATTERN 演出 +12 = 1,873；10-01 MR_L1_001 巡检挂点等 +9；🔄 **10-07：真实收尾改走 label `show_ending_after_epilogue`（消掉与其重复的内联副本 9 行、净 −2）→ 2068→2066；🔄 **并行会话 n1_accept 补香月第一人称收束台词 +7 → 2066→2071，R 挂点行号 +5**；🔄 **2026-10-08 同步并行会话基线 → 2,088**）🔄 **2026-10-24 批 AR（河原町 CG 挂点·主人「好的」）**：`p9_anti_ending` 段 :2377「真正的信，寄给了河原町祗圆。」前插 `scene frame_cg_kawaramachi_01_at_ash with dissolve`（ash 冷调·方案 B 侧边框；零台词角色走 CG 镜头语言，选片书房写信↔「火漆完好」；⛔ 不加 unlock_cg——PORTRAIT_ROLE 恒解锁），:2383「凶手没有杀死伊都…」前插 `scene black with fade` 切回 ⇒ 注释 6＋scene 2＋注释 1＝净 **+9 行 ⇒ 2538→2547**（R11/R12/R13/R14/R18/R23 六锚点 1020/864/1176/953/497/1153 均在插入点 :2377 之上、零漂移）")]:
        got = count_lines(os.path.join(script_dir, name))
        checks.append(("script/%s 行数" % name, claimed, got, note))


    # ---- systems/ 剧本类切片行数 ----
    # 📌 2026-10-14 新增（主人拍板）：pattern_theatre.rpy 首度纳入基线。
    #    该文件在 systems/ 而非 script/，故单独一段；后续 systems/ 其他文件可续挂于此。
    systems_dir = os.path.join(GAME, "systems")
    for name, claimed, note in [("pattern_theatre.rpy", 916, '2026-12-19 QA113 基线回填：914→916（+2 行，完成态 ESC 出口 key+注释，零剧情改动）。原：2026-12-14 按十张卡的实际排布调整重读、结束及连环演出后复测。🔄 **2026-12-11 基线回填**：968→947（−21 行·零分母收尾）——移除 11 点进度条、「第 N 张」文案、「十二张被划掉」总数与 ○/✓ 未读占位；纯显示层，零剧情/零分支。🔄 **2026-12-11 早前回填**：957→968（+11 行·玩家面清洗）——pattern_id 从 Act3/Act4 移除、pattern_line 去前缀并走 hs_player_text；纯显示层，零剧情/零分支。🔄 **2026-10-16 C3 零分母修复（本会话）**：副标题（:532）原文「六字母编号 · **十二张假设** · **一张未被编号**」——「十二张假设」＝**暴露总数**（与宪法 C3 明禁的「共 N 层」同型；同屏说明文字 :566 已于 2026-10-10 因**同样理由**去掉「共 10 卡」）＋「一张未被编号」＝**暴露缺口量** ⇒ 改为「六字母编号 · 并非每一张」，去掉计数与缺口量、保留「并非每一张都进了编号体系」的说法；下方 Act4「剩下这个，不是编号。」（:737）⛔ 不依赖具体数字 ⇒ 语义不减。净 +5 行（1 行文案替换 ＋ 5 行注释）⇒ **913→918**（纯 CRLF；bare_LF=0 已复核）。备份 `pattern_theatre.rpy.bak_c3_532`；renpy lint 零 error。依据＝宪法 C3 ＋ 判据 35jg（假阳性必须收窄而非豁免）。🔄 **2026-10-14 echo 版 Act1 补壁炉环境音（EVA）**：echo 版（回响页「⟳ 重演这段演出」入口，`screens/hypothesis_ui.rpy:666` 条件 `len(store.hs_reflect_fired) >= 10` ⇒ `Function(_pattern_echo_trigger)` ⇒ `pattern_theatre.rpy:417` `renpy.jump("pattern_theatre_echo")`）Act1 与觉醒版 Act1 **等长 15.0s** 却只有瞬时点烛音 ⇒ 按同法补 `ambience_fireplace`（loop/vol 0.12/fadein 3.0），`pause 15.0` 拆为 **12.0 + stop fadeout 3.0 + 3.0**（时长守恒 15.0，与觉醒版 Act1 完全一致）。⛔ 不动 Act2（echo 10s vs 觉醒 25s，已减半的精简版）／Act3。🔴 **订正上轮误判**：上轮我曾据「全库零 `pattern_theatre_echo` 字面量」判它是死代码——错在①只扫 label 字面量、漏了**函数间接跳转**（入口用函数名、jump 在被我 grep -v 滤掉的文件里）②首次还把 `hypothesis_ui.rpy` 路径猜成 systems/（实际 screens/）、报了 No such file 却没深究。判据 35hl 第三次现场。净 +6 行 ⇒ **907→913**（纯 CRLF）。⭐ 第二次用 `tools/wb_io.py` 落盘。备份 `pattern_theatre.rpy.bak_20261014_echo_act1`；lint rc=0 零 error。🔄 **2026-10-14 通道改写 audio⇒sound（EVA）**：真机四组对照探针（`tests/results/act14amb_probe_result_20261014.txt`）实测——三个环境音文件**都能解码**（sound 裸播 14.11s／30.0s／2.46s），但 **audio 通道在本环境不发音**（`channel_defined`=True，而 `renpy.music.play(channel="audio")` 与 `renpy.play()` 之后 get_playing／is_playing／duration／pos **四项全空**，连已证明能响的文件走 audio 也全空）⇒ 3 处 `play audio` 改 `play sound` ＋ 3 处 `stop audio` 改 `stop sound`，并各加 1 行注释防被改回。并发安全：被打断的三处都是瞬时音效（蜡烛／翻页／合书）。净 +3 行 ⇒ **904→907**（纯 CRLF）。备份 `pattern_theatre.rpy.bak_20261014_audio2sound`；lint rc=0 零 error。🔄 **2026-10-14 Act1/Act4 静默段补环境音（EVA）**：Act1（15s 剧情）垫 `ambience_fireplace.mp3`（loop/vol 0.12/fadein 3.0，壁炉＝书房场景基调）⇒ `pause 12.0` 拆为 播 12s→stop fadeout 3.0→pause 3.0（时长守恒 15.0）；Act4（10s）垫 `sfx_clock_tick.mp3`（loop/vol 0.10/fadein 2.0，钟摆＝终局倒数感）⇒ `pause 7.0` + stop fadeout 3.0 + pause 3.0（守恒 10.0）。净 +18 ⇒ **886→904**（纯 CRLF）。三 Act 时长由脚本 `assert` 强校验。备份 `pattern_theatre.rpy.bak_20261014_pre_act14amb`。🔄 **2026-10-14 B4 折中（EVA）**：主人否决「PATTERN 加 BGM」（共用段落会削平三结局弧线差异），改走**环境音**折中——Act2（25s）垫 `ambience_wind.wav`（loop/vol 0.12/fadein 3.0，死资产 2.5MB 转在用），`pause 22.0` 后 stop fadeout 3.0 + pause 3.0（守恒 25.0）。净 +11 ⇒ **875→886**。⚠️ echo 版（`pattern_theatre_echo`）天然豁免：其 Act2 本就无长静默段。§Q-04② 裁定（新段显式继承父段音乐＝听觉连贯的刻意设计）未触碰。📌 **2026-10-14 本文件首度纳入本基线**：此前不在基线内 ⇒ 改动免同步；现 904 行且仍在被改，纳入以防漂移。⛔ 若再漂移，先 `git diff` 确认是合法落地还是脏改动，不许盲改数字。')]:
        got = count_lines(os.path.join(systems_dir, name))
        checks.append(("systems/%s 行数" % name, claimed, got, note))

    # ---- 资产数量 ----
    checks.append(("BG 张数", 156, count_ext(os.path.join(GAME, "images", "bg"),
                                            (".jpg", ".png", ".jpeg")), "🔄 **2026-11-01 基线回填（判据 35lu · 本会话）：143→144（+1 张 `bg_manor_living_compare_b.jpg` 15:16 落盘，属并行会话「manor 客厅对比图」批；本批⛔ 未涉及该资产，仅同步期望值、未动资产；零代码/零文案改动）**。🔄 **2026-10-14 对账（第 2 次）**：①批纯落位执行 —— `bg_B` 9／`bg_C` 18／村民剪影 3 ＝ **+30**（另 12 张地图图标落 `images/ui/`，⛔ 不计入本项）⇒ **472→502**；同批 `images.rpy` 追加 30 个 `declare_image()` 登记（本项目图名走**显式登记**，⛔ 不依赖目录自动图——自动图名是 `bg bg_nohu_x`，而剧本写的是 `scene bg_nohu_x`，未登记会 image not found）。🔄 **2026-10-14 对账**：《鸦》DLC「nohu」外景批量入库 +13（`bg_nohu_attic/backyard/heron_pond/old_well/palace/river/…`，13 张**全部被 .rpy 引用**且 HEAD 已引用）⇒ **459→472**。⛔ 这些是真实运行资产（非草稿）：逐张 0 个 <100B、最新写入 366 分钟前。§一/§二（09-27 对账 440）。🔄 **2026-10-21 对账（本会话）**：`bg_hisae_room` 真底图落盘（AI 图生图 2240×1248 → 裁缩 1920×1080 ⇒ `images/bg/bg_hisae_room.jpg`），原 `bg_servant_room_dawn_45d` 别名兜底已删（文件名自动接管）⇒ **502→503**。🔄 **2026-10-21 对账（AI 图生图候选池上位 · 《鸦》DLC 千本家雨夜段）**：`bg_nohu_senbon_gate_rain`／`_courtyard_rain`／`_veranda_rain`／`_lantern_rain` 4 张 1920×1080 真底图落盘（元宝图生图 2240×1248 居中裁 16:9 后 LANCZOS 缩）＋`images.rpy` 显式登记（本项目图名⛔ 不依赖目录自动图）＋`nohu_ch09.rpy` 雨段 5 处背景切换（纯切景、⛔ 未改台词）⇒ **503→507**。🔄 **2026-10-21 厚涂重制（主人 m01349「确保与游戏本身的其他图片风格一致」）**：首版 4 张写实渲染风与千本家既有厚涂概念画不符 ⇒ 改 i2i 以 `bg_nohu_senbon_rain`／`bg_nohu_senbon_veranda` 为参考图重绘 3 张厚涂版（同名覆盖 3 个 jpg），石灯笼特写两次重绘仍偏写实 ⇒ 弃用删档 ⇒ **507→506**。🔄 **2026-10-21 库存迁出（主人 m02075「不要和游戏里的 bg 混了」）**：388 张「零 scene/show 引用」背景（130.77 MB）迁出游戏目录 → `美术/有翼之暗_BG/库存未上屏_20261021/`，`YYZA/game/images_bg.rpy` 同步删除 388 行 1:1 声明（保留 95 行指向**在用图**的别名）；分族登记见 `design/art-bible/背景库存索引_20261021.md`（`tools/gen_bg_stock_index.py` 生成）。⇒ **506→118**（＝真的被剧本切到的张数；本项从此只数**在位**资产，⛔ 不再含库存）。🔄 **2026-10-22 对账（P0 生图批一 · 看板 §七百四十七）**：`bg_nohu_heron_pond_dawn`（W-D16 鹭之池清晨变体）回图落位 ⇒ **125→126**（⏸ 未接线；`背景库存索引_20261021.md` 已记「在位零引用」⚠️ 行）。🔄 **2026-10-23 对账（探索地图剖面底图 · 看板 §七百六十九）**：`bg_estate_plan.png`（1920×1080，`tools/gen_estate_plan.py` 确定性生成，14 房间框与 `ESTATE_PLACES` 坐标逐像素对位）落盘并被 `screens/estate_map_screen.rpy` 的 `add bg_estate_plan` 引用 ⇒ **130→131**（本批只加 1 张）。🔄 **同日并行追加**：另一个会话同批接《鸦》10 张新 BG ⇒ **131→141**，本基线随后被并行会话改为 141（含 `bg_estate_plan.png`），现值一致。🔄 **2026-10-24 对账（伊都房间换图 · 看板 §七百七十·七·补）**：`bg_room_ito_study.jpg`（1920×1080 q92，换图单 ito_room）落盘并被 `images_bg.rpy` 的 `bg_ito_room` 指向；旧 `bg_room_ito.jpg` **保留不删**（死资产留着，35pj）⇒ 在位文件 **141→142**。🔄 **2026-10-24 对账（bg_darkroom 迁库存 · 看板 §七百七十·七·补／裁定单 §一.①）**：STOCK 处置裁 C——`bg_darkroom.jpg` 移入 `美术/有翼之暗_BG/库存未上屏_20261021/`（md5 `e7487461…` 双向核对一致，⛔ 未删），`images_bg.rpy:332` 声明行注释留档并写明复活三条件；本族 66b/66c 早已在库存，只有 66 本体漏在游戏目录（当年按「有 image 声明＝在用」判 ⇒ 自证循环）。⇒ 在位文件 **142→141**；`check_bg_visibility` 复查 STOCK 仅余 bg_room_ito（裁定留档）。🔄 **2026-10-24 对账（§八百零四 · CG-96／BG⑭ 出图回图）**：BG⑭ 主图＋dusk 差分落盘 （`bg_nohu_south_ruin_mansion.jpg`／`_dusk.jpg`，1920×1080 q90，均已 `images_bg.rpy` 声明并接线 ch16）⇒ **141→143**。⛔ 同时 `bg_nohu_ruin_dusk` 与 `bg_nohu_gate_wrongroom` 变为零挂点（被 BG⑭ 取代），但**文件不删**（35pj 死资产留档；立项表 W-D69／W-D70 登记待重出/待复用）⇒ 本项只数在位文件，故仍计入。"))
    checks.append(("立绘 JPG(spr 根)", 376,
                   count_ext(os.path.join(GAME, "images", "spr"), (".jpg", ".jpeg")), "§二"))
    png = sum([count_ext(os.path.join(GAME, "images", "spr"), (".png",)),
               count_ext(os.path.join(GAME, "images", "spr", "expr"), (".png",)),
               count_ext(os.path.join(GAME, "images", "spr", "cl"), (".png",))]) or 0
    checks.append(("真透明底 PNG", 361, png, "🔄 **2026-11-19 基线回填（判据 35lu · 本会话）：371→361（−10，归档 10 张零引用表情差分至 tools/_archive_products_20261119/_yyza_untracked/，移动非删除；纯资产计数对账，零代码/零文案改动）**。🔄 **2026-11-16 基线同步（判据 35lu）：372→371（实测 spr 138＋expr 216＋cl 17＝371；并行立绘批有改动/回收，仅同步期望值，未动资产）。🔄 **2026-11-13 基线回填（判据 35lu · go_on 批）：369→372（+3）＝实测三目录 spr 137 ＋ expr 213 ＋ cl 17 ＝ 372；来源＝并行会话立绘批落盘，本批⛔ 未动任何立绘资产，仅同步期望值、零代码/零文案改动**。🔄 **2026-11-01 基线回填（判据 35lu · 本会话）：357→367（+10）＝实测三目录 `spr` 137 ＋ `spr/expr` 213 ＋ `spr/cl` 17 ＝ 367**。归因取证：`git ls-tree HEAD` 同口径为 340（127/196/17），工作区差的 27 张**全部是未跟踪立绘且全部 10-29 落盘**（`spr` 根 10：seraki_01/02/03、kuyuki/sakura/tadara/yui、ge/servant/torizo；`spr/expr` 17），10-30 起零新增 ⇒ 批已停、不是在途漂移。+10 的来历＝**10-29 回填③声称的「+7 基础立绘」其实没落进数字**：那次 340+17（expr 十七张）＝357，基础立绘那笔空记；本次按实测一次补齐 10 张（⛔ 不是再 +7）。⛔ 纯资产计数对账，零代码/零文案/零资产改动。" + "🔄 **2026-10-29 基线回填③（判据 35lu · 本会话）：333→357（+24）＝本会话两批立绘入库实测：基础立绘 +7（seraki_01/02/03、kuyuki/sakura/tadara/yui、ge、servant/torizo 共 10 张中已计入前值 3 张，本轮净 +7 归本批）＋表情差分 +17（seraki_3／jitokuin_4／sakura_3／haha_1／tadara_1／yui_1／minookiya_2／ge_1／ebisu_1）**；⛔ 纯资产计数对账，零代码/零文案改动。" + "🔄 **2026-10-29 基线回填②（判据 35lu）：332→333（+1 张 `spr_nohu_seraki_03.png` 02:20:58 落盘，同属并行会话「鸦」立绘批；本批未涉及，仅同步期望值、未动资产）**。🔄 **2026-10-29 基线回填（判据 35lu）：330→332（+2 张 `spr_nohu_seraki_01.png` 01:40:12／`spr_nohu_seraki_02.png` 02:05:35 落盘，属并行会话「鸦」立绘批；本批未涉及这两张，仅同步期望值、未动资产）**。🔄 **2026-10-25 对账（摘帽态立绘全线退役 · 主人裁定）**：`spr_makkato_cl_barehead` ＋ `_su` 2 张移入 `.trash/2026-10-25_capeless_nohat/`（md5 校验一致），脚本 3 处 show、`image` 声明、四张表项（`_SPR_SIZE`／`_SPR_FIG`／`_SPR_BBOX`／`_SPR_SERIES_DISP_H`）全部回滚 ⇒ **331→329**（三目录实测 spr 124 ＋ expr 188 ＋ cl 17 ＝ 329）。注销依据＝主人目视「摘掉不好看」＋保真度优先；口径登记见《角色设定集》§19.3 ③「立绘口径」行。⛔ 纯资产退役计数，零代码/零文案改动。🔄 **2026-10-25 对账（摘帽态立绘批 · 本会话收尾记账）**：`YYZA/game/images/spr/cl/spr_makkato_cl_barehead.png` ＋ `YYZA/game/images/spr/expr/spr_makkato_cl_barehead_su.png` 2 张 09:42 落盘（并行会话「摘帽态」批，`_SPR_FIG` 877x1288／`_SPR_SERIES_DISP_H` 956）⇒ **329→331**（三目录实测 spr 124 ＋ expr 189 ＋ cl 18 ＝ 331）。🔄 **2026-10-25 对账（专家团退役批 · 本会话）**：`spr_yugao_21` 家族 9 张（1 基础图 ＋ 8 差分）入回收站 ⇒ **338→329**；注销依据＝该 8 对差分与 `spr_yugao_01_*` **md5 逐对完全相同**（纯冗余副本）、12 处脚本引用已统一替换为 01 家族、image 声明与三表项（`_SPR_FIG`／`_SPR_BBOX`／`_SPR_SERIES_DISP_H`／`_SPR_SIZE`）同步注释退役、`renpy lint` 零 error 且图片数 1,343→1,334（−9，与退役声明数精确相等）；⛔ 纯资产退役计数，零代码/零文案改动。🔄 **2026-10-23 对账（批 CN2 远臣立绘 · 看板 §七百五十九）**：新增 spr_nohu_endo_01 ＋ _an 共 2 张 ⇒ **326→328**；🔄 **2026-10-23 对账（批 CN 补惊讶档）**：🔄 **2026-10-23 对账（批 CN 补惊讶档 · 看板 §七百五十三）**：新增 `spr_nohu_asahagi_01_su`（朝萩 · 惊讶）＋`spr_nohu_kikka_01_su`（橘花 · 惊讶）2 张（ImageGen i2i 出图 ⇒ `_regen_knock.py` 抠底对齐 ⇒ 落 `spr/expr/`）⇒ **324→326**；🔄 **2026-10-22 对账（立绘差分批 · 看板 §七百四十八～§七百四十九）**：DLC 立绘 +28 张（`spr/` +13：少年组 4／冬日 1／配角 6／松虫终局态 1／松虫和服版 1；`spr/expr/` +15 表情差分）⇒ **296→324**。⏸ 差分已接线（98 处 show）、常服本体接线同批；🔄 **2026-10-14 对账（第 2 次）**：DLC 立绘补件 **+2**——`spr_nohu_matsumushi_live.png`（松虫**生者态 B**·白衣站姿，主人 m37916 裁定落位）＋`spr_nohu_semiko_01_ne.png`（新抱兔差分，主人 m38074 派单）⇒ **294→296**。🔄 **2026-10-14 对账**：《鸦》DLC「nohu」立绘入库 +27（spr 根 +12／spr/expr +15，全部被 .rpy 引用）⇒ **267→294**。§二（09-19 对账：264＋nakamori +1＝265；🔄 10-07 新增 spr_makkato_01_fe+ti → 265→267）——🔄 **2026-10-24 对账（本会话·基线维护）**：实测 **329** 张（原基线 328）⇒ **328→329**；来源＝并行会话批 CN2 远臣立绘落盘（spr_nohu_endo_01／_an）；⛔ 纯资产计数对账，🔄 **2026-10-26 对账（本会话·基线维护）**：实测 **330** 张（原基线 329）⇒ **329→330**；来源＝并行会话立绘批新增 1 张真透明底 PNG 落 `images/spr/`；⛔ 纯资产计数对账，零代码/零文案改动。"))
    # 2026-10-23 对账：cg_makkato_dead 改名 cg_makkato_chapel（净 0）＋新增会客厅版 cg_makkato_hall（+1）⇒ 564→565
    # 2026-10-23 批 CG39：鸦 DLC 待出 39 张全部落库 ⇒ 565→604
    # 2026-10-23 密室庄包 B 组 7 张落库 ⇒ 604→611
    # 2026-10-24 批 AY/AZ：kozuki_05／03 场景化立绘预烘焙为横屏 CG ⇒ 611→612→613
    # 2026-10-25 批 yugao02：夕颜 02（外庭倚栏望蝶）预烘焙落库 ⇒ 616→617；03（大厅冷眼）烘焙落库挂起（死资产保留·未声明未接）⇒ 617→618
    # 2026-11-06 基线回填（判据 35lu）：655→656（+1 张，并行会话 11:16 落图；本批未动资产，仅同步期望值）
    # ⚠️ 2026-11-06 重画批（本会话）：**未改基线数字，如实登记差异**。
    #   实测 661 = 基线 656 + 本会话 4 张 `cg_*_regen.jpg`（重画源图，含底部水印白条，    #   已补 `image cg_*_regen = ...` 退役声明 ⇒ 不是孤儿）+ 1 张并行会话 `_tmp_regen/` 残留。
    #   ⛔ 为何不把这 4 张移出 `images/cg/`：被运行时保护（CHAT_REFERENCE_PROTECTED）拒绝删除/移动，
    #   已在 `design/art_backup/blackchip_20261106/regen_src/` 另存一份。
    #   ⇒ 该 5 张差值属**受保护的在途产物**，不是资产走失；待会话清理后可回落 656。
    checks.append(("CG 张数", 681, count_ext(os.path.join(GAME, "images", "cg"),
                                            (".jpg", ".png", ".jpeg")), "🔄 **2026-11-23 撤回双头稿（判据 35lu）**：682→681（−1；`cg_ossuary_body.jpg` 因脚端第二颗头、可见面部已按主人指令送回收站，原 L1095 覆盖定义撤回；现行 `cg_ossuary_body` 走 v7 `cg_tashima_20_coffin_rest.jpg`）。"
                                            "🔄 **2026-11-09 基线回填（判据 35lu）**：681→**682**（+1 张，并行会话已提交 `images_cg.rpy` 后实测落图；本会话仅同步期望值、未动任何资产）。🔄 **2026-11-07 基线回填（本会话）**：656→**662**（+6 张，并行会话今日落图；本会话未新增任何 CG 资产，仅同步期望值；实测 `images/cg/` 下 .jpg/.png/.jpeg 共 662 张）。🔄 **2026-11-06 基线回填（判据 35lu）**：655→656（+1 张，并行会话 11:16 落图；本批未动资产，仅同步期望值）。🔄 **2026-10-29 C1 出图（看板 §一千零二十九）：650→653（+3）**——本轮落 `cg_lake_boat_scene_v2.jpg`（1 张），另 2 张为并行会话同批落盘；仅同步期望值、未动既有资产。 🔄 **2026-10-29 基线回填（判据 35lu）：618→619（+1 张，并行会话出图批继续落盘；本批未涉及，仅同步期望值、未动资产）**。🔄 **2026-10-14 对账**：《鸦》DLC「nohu」CG 批量入库 +51（`cg_nohu_*` 51 张，**逐张均被全库文本引用**，非草稿）⇒ **530→581**。🔄 **2026-10-10 p18「看客」结局 CG 入库**：定稿 `cg_p18_spectator`（cand4）＋3 张旁支候选 `_alt1/2/3`（主人裁定「其余也加入游戏」）⇒ **526→530（+4）**。历史：🔄 **2026-10-09 二次对账**：删 `cg_e6_group.jpg` 备用图（commit `4640bb6`「仅保留主卡」）→ **527→526（−1）**，属**有意删除非丢图**。并行会话 E6 死者控诉 CG 入库（`cg_e6_accusation_ten` 等）→ **525→527（+2）**。§二（09-30 对账 510＝+P1-3 D2 图解批 5 张；🔄 10-03 对账同步基线 → **511**，实测比看板 +1）🔄 **2026-10-22 对账（主人 m03221 选 B）**：CG 可达性审计后「收」29 张迁往 `美术/有翼之暗_CG/库存未上屏_20261022/`（cjk 早期原图 20 ＋ 旧平面图 6 ＋ 已登记孤儿 3；文件保留不删，`images_cg.rpy` 对应声明改注释、`systems/stage.rpy` 删 2 行表项）⇒ **589→560**。🔄 **2026-10-22 对账（P0 生图批一 · 看板 §七百四十七）**：CG-51/61/63/65 四张专用图＋W-D42 `cg_nohu_handprint_naganase_wall` 回图落位 ⇒ **559→564**（5 张均⏸未接线；W-D42 在 CG-01~95 无独立卡 ⇒ 挂 CG-04 备注列登记）。🔄 **2026-10-24 批 AY**：`spr_kozuki_05`（坐石凳读书·1258×1400 场景化插图）按主人选定**载体 A**离线预烘焙为 `cg_kozuki_05_reading.jpg`（1920×1080，方案 A 模糊放大填充等价实现；烘焙脚本 `tools/_bake_cg_kozuki_05.py`）⇒ **611→612**。接线：`d7_church.rpy:822`「坐在走廊的长凳上等待，我**取出**文库本」后 `scene cg_kozuki_05_reading`（动作锚点·铁律 11①，紧接既有 `cg_ev_queen_book` 书封特写＝中景→特写）。⚠️ 不走运行时 `cg_fit`：源 44% 全透明 ⇒ 模糊底板仍透明 ⇒ 露棋盘格（真机两次实测）；且源不在 `images/cg/` ⇒ `_cg_src_size` 回退假尺寸 1057×1400。🔄 **2026-10-24 对账（§八百零四）**：CG-96 补卡落盘 `cg_nohu_lakeside_rope_site.jpg`（1920×1080 q90，已声明 `images_cg.rpy`、已接线 `nohu_ch10.rpy:541` 插入型）⇒ **613→614**。"))
    # 🔴 2026-10-25 晚（主人「按你建议」）：音频三项基线**不再手写**——运行时问
    #    `gen_audio_levels.py --counts`（族口径唯一出处），见 _audio_counts()。
    _AC = _audio_counts()
    if _AC is None:
        print("⚠️ 取不到 --counts（gen_audio_levels.py 调用失败）⇒ 音频三项回落到 2026-10-25 实测值")
        _AC = {"total": 724, "bgm": 74, "sfx_raw": 73}
    A = os.path.join(GAME, "audio")
    exts = (".ogg", ".wav", ".mp3", ".flac")
    # 🔴 2026-10-25 晚（主人「按你建议」）——**音频三项改为「机器口径（实时）」**：
    #   ① 期望值不再手写常量，而是运行时调 `gen_audio_levels.py --counts`（见 _audio_counts()），
    #      族口径唯一出处＝`gen_audio_levels.family()`（voice/bgm/ambience/sfx 四族）。
    #      ⇒ 加资产**不再**让本器变成「3 处漂移」假红（此前 680/42/61 每次加批都要重手数）。
    #   ② 本行 `其中 SFX` 是**真交叉校验**：`_AC["sfx_raw"]` ＝ sfx ＋ ambience（ambience_* 文件
    #      物理躺在 audio/sfx/ 里），与目录实测相比 ⇒ 能抓「family() 与目录结构不一致」。
    #      其余两行（总数／BGM）与实测同源，主要起**读数留痕**作用。
    #   ③ 🔴 **资产漂移的真守卫不在这里**，在下面两个器（⛔ 别把本组当唯一防线）：
    #      · `check_audio_levels.py`  —— 表 ↔ 磁盘 一一对应（新资产漏入系数表立刻 FAIL）
    #      · `check_audio_spread.py`  —— 各族响度极差基线（新资产把极差撑大立刻点名）
    checks.append(("音频总数", _AC["total"], count_ext(A, exts, recursive=True),
                   "§一/§二（09-17 配音接入；10-03 对账 606；**2026-10-25 对账 724**——口径＝audio/ 递归全扩展名，抄自 `gen_audio_levels.py --counts`）"))
    checks.append(("  其中 BGM", _AC["bgm"], count_ext(os.path.join(A, "bgm"), exts, recursive=True),
                   "（2026-10-25：42→74，nohu 批新增 bgm_nohu_* 等）"))
    checks.append(("  其中 SFX", _AC["sfx_raw"], count_ext(os.path.join(A, "sfx"), exts, recursive=True),
                   "§一（09-29 PATTERN 演出音效 +5；10-03 实测 56；**2026-10-25 实测 73**——本行含 ambience_* 文件，与 --counts 的 sfx 64 差 9，见上方②）"))
    checks.append(("vfx 粒子素材", 11,
                   sum(1 for n in os.listdir(os.path.join(GAME, "images", "ui"))
                       if n.startswith("vfx_")), ""))

    print("%-26s %8s %8s  %s" % ("项目", "看板值", "实测值", "判定"))
    for label, claimed, got, note in checks:
        if got is None:
            verdict = "缺文件"
        elif got == claimed:
            verdict = "一致"
        else:
            _st, _age = _inflight_of(_attr_target(label))
            _n_dir = 0
            if _st != "inflight" and _attr_target(label) is None:
                _st, _age, _n_dir = _inflight_asset(label)
            if _st == "inflight":
                if _n_dir:
                    verdict = "⏳ 在途（目录内 %d 个未提交文件，最新 %.0f 分钟，降级）" % (_n_dir, _age or 0.0)
                else:
                    verdict = "⏳ 在途（%.0f 分钟，降级）" % (_age or 0.0)
                _INFLIGHT_ROWS.append((label, _age))
            else:
                verdict = "⚠ 漂移 %s→%s" % (claimed, got)
                drift += 1
                _add("看板数字漂移", label, claimed, got, note=note)
        print("%-26s %8s %8s  %s  %s" % (label, claimed, got, verdict, note))
        if got is not None and got != claimed:
            _print_attr(label)          # 只打印归属，⛔ 不改判定

    print("\n--- R 系列挂载行号实测（R01–R28 全量；基线＝2026-09-28 实测，看板「当前态」以本段为准） ---")
    _combo_keys = combo_r_keys()
    for tag, fname, baseline, kind in R_BASELINE:
        hits = grep_line(script_dir, r'add_clue\(\s*"%s"' % tag)
        if kind == "mount":
            if not hits:
                print("  %-4s ⛔ 基线缺失：%s 无 add_clue（看板记 %s:%s）" % (tag, fname, fname, baseline))
                drift += 1
                _add("R基线缺失", tag, baseline, None, file=fname)
            elif (hits[0][0], hits[0][1]) == (fname, baseline):
                print("  %-4s %-22s :%4d  一致  %s" % (tag, hits[0][0], hits[0][1], hits[0][2]))
            else:
                _st, _age = _inflight_of("YYZA/game/script/" + hits[0][0])
                if _st == "inflight":
                    print("  %-4s ⏳ 在途（%.0f 分钟，降级）%s:%s → %s:%s"
                          % (tag, _age or 0.0, fname, baseline, hits[0][0], hits[0][1]))
                    _INFLIGHT_ROWS.append((tag, _age))
                else:
                    print("  %-4s ⚠ 漂移 %s:%s → %s:%s" % (tag, fname, baseline, hits[0][0], hits[0][1]))
                    drift += 1
                    _add("R挂载漂移", tag, baseline, hits[0][1], file=hits[0][0])
                _info = git_attribution("YYZA/game/script/" + hits[0][0])
                print("      ↳ 归属 %s：%s" % (hits[0][0], _info or "（git 无记录）"))
        elif kind == "combo":
            if hits:
                print("  %-4s ⚠ 意外挂载 %s:%s（combo 期望零字面 add_clue，应由组合揭示）"
                      % (tag, hits[0][0], hits[0][1]))
                drift += 1
                _add("意外挂载(combo)", tag, None, hits[0][1], file=hits[0][0])
            elif tag in _combo_keys:
                print("  %-4s ⏸ 零字面挂载（combo，由 attempt_combination 组合揭示）" % tag)
            else:
                print("  %-4s ⛔ combo 钥匙不在 CLUE_COMBINATIONS → 无揭示路径" % tag)
                drift += 1
                _add("combo无揭示路径", tag, None, None, file="data/clues.rpy")
        else:
            if hits:
                print("  %-4s ⚠ 意外挂载 %s:%s（%s 期望零 add_clue）" % (tag, hits[0][0], hits[0][1], kind))
                drift += 1
                _add("意外挂载(%s)" % kind, tag, None, hits[0][1], file=hits[0][0])
            else:
                print("  %-4s ⏸ 零 add_clue（%s，符合预期）" % (tag, kind))

    # ---- 注册数 vs 挂载数（2026-09-28 建立；U103 立号基线）----
    #   ⛔ 两个数是两件事：**注册**＝注册表里有这个 ID；**挂载**＝实际有发放路径。
    #      历史上把二者混成「覆盖率」咬过人（09-28 H 系列差点判成 8 条漏挂）。
    print("\n--- 线索 注册数 vs 挂载数（2026-09-28 建立 · U103 立号基线；挂载分 static/base/runtime 三档） ---")
    src_lines = io.open(os.path.join(GAME, "data", "clues.rpy"), encoding="utf-8").read().split("\n")
    reg_h = parse_define(src_lines, "CLUES_H") or []
    reg_r = parse_define(src_lines, "CLUES_R") or []
    reg_u_all = parse_define(src_lines, "CLUES_U") or []
    # P2-3 彩蛋共享 U 编号空间，但不属于正式「未解之物」全集。
    _egg_ids = set()
    for _ln in src_lines:
        _m_egg = re.search(r'"(U\d+)"\s*:\s*dict\([^\n]*easter_egg\s*=\s*True', _ln)
        if _m_egg:
            _egg_ids.add(_m_egg.group(1))
    # 「未解之物」派生口径：排除 AI 对话、P5 元叙述和彩蛋位。
    reg_u = [c for c in reg_u_all
             if c.startswith("U") and c not in ("U51", "U52") and c not in _egg_ids and not (20 <= int(c[1:]) <= 50)]
    # 🔴 2026-11-01：**已逐条判定的形态③名单**（U120–U135，模块级 `FORM3_U_KNOWN`）。
    #   进了这张表才允许把「静态未现」降级成 ℹ；表外的仍打 ⚠ 并点名，防止真漏挂被名单吞掉。

    lit = scan_add_clue_literal()
    lit_h = set(c for c in lit if c.startswith("H"))
    # 只统计「未解之物」口径内的字面挂载；U20–U50/U51/U52 属于其他口径，不计入 static。
    lit_u = set(c for c in lit if c in reg_u)
    n_mount_r = sum(1 for t in R_BASELINE if t[3] == "mount")
    n_combo_r = sum(1 for t in R_BASELINE if t[3] == "combo")
    n_anchor_r = sum(1 for t in R_BASELINE if t[3] == "anchor")
    n_unused_r = sum(1 for t in R_BASELINE if t[3] == "unused")

    rows = [
        ("H  系列",
         # 🔄 10-03 对账：H 注册 52 → **53**（并行会话新增 H53；已实测 CLUES_H 字典键 H01–H53 共 53 条）。
         #    ⚠️ 下表 runtime 的 52/52 是 09-28 探针结果，**早于 H53** —— H53 的挂载尚未经探针核实，
         #    下次跑 `_h_coverage_probe.rpy` 时须把 H53 纳入，别把 52/52 当成本轮全量结论。
         len(reg_h), 60,
         "static %d" % len(lit_h),
         "runtime 52/52 PASS（09-28 探针·⛔ 早于 H53，未覆盖新增项）",
         "形态③ 8 条走调查通道 → 静态必漏，⛔ 覆盖率只能引探针"),
        ("R  系列",
         len(reg_r), 32,
         "base %d" % (n_mount_r + n_combo_r),
         "（kind: mount %d / combo %d / anchor %d / unused %d）"
         % (n_mount_r, n_combo_r, n_anchor_r, n_unused_r),
         "⛔ 改挂载点须同步 R_BASELINE 行号 ＋ 看板「当前态」"),
        ("U  未解之物",
         len(reg_u), 66,
         "static %d" % len(lit_u),
         "注册全量 %d（含 AI 对话/U51-52 等口径外）" % len(reg_u_all),
         "🔄 10-06 对账：注册 **66**（U103 立号 ＋ U120–U135 续立）／静态可判 **50**／静态未现 **16** 条＝U120–U135；"
         "🔴 **11-01 逐条判形态（16/16 零漏项）**：**全部形态③**（包装函数＋变量实参，字面 grep 必漏），无一条形态②——"
         "U120–U131（12 条）走 `EVIDENCE_PRESENT_REACTIONS[*][*][\"clue\"]` → `use_evidence_on_person()` 里 "
         "`add_clue(row[\"clue\"], silent=True)`；U132–U135（4 条）走 `TRIGGER_LINES[*][\"clue\"]` → `use_trigger_on_line()`；"
         "4 条均真命中行（非 fake），12 条 `requires` 引用的 12 个 flag 全部已注册、无悬空前置；"
         "⛔ 旧备注写 `add_clue(row[\"clue\"])` 漏了 `silent=True` 且未分通道，已订正；"
         "⛔ **静态 50 ≠ 漏挂**，别改基线"),
    ]
    for label, got, claimed, mount_s, runtime_s, note in rows:
        if got == claimed:
            tag = "一致"
        else:
            tag = "⚠ 注册漂移 %s→%s" % (claimed, got)
            drift += 1
            _add("注册数漂移", label, claimed, got, file="data/clues.rpy")
        print("  %-11s 注册 %-3d（基线 %d）%s  挂载：%s ｜ %s ｜ %s"
              % (label, got, claimed, tag, mount_s, runtime_s, note))
    print("  注：U 未解之外另有注册 %d 条（AI 对话 scripted U20–U50／P5 U51–U52），⛔ 不计入 66。"
          % (len(reg_u_all) - len(reg_u)))
    # 静态未现清单：⛔ 不等于「漏挂」——只表示静态 grep 抓不到，须人工判是形态②（包装函数＋字面实参）
    # 还是形态③（包装函数＋变量实参）。U103 立号后如果缺口里多出新 ID，先查这个再决定要不要上探针。
    # 🔴 2026-11-01：已判定的 16 条（FORM3_U_KNOWN）降为 ℹ；**表外**的静态未现仍打 ⚠ 并点名——
    #   降级只对「查过并写清通道」的 ID 生效，不是无条件静音（判据 35ve／35ys：宽容必须自带牙）。
    gap_h = sorted(set(reg_h) - lit_h)
    gap_u = sorted(set(reg_u) - lit_u)
    gap_u_unknown = [c for c in gap_u if c not in FORM3_U_KNOWN]
    if gap_h:
        print("  ℹ H 静态未现 %d 条（形态③走调查通道；探针已验 runtime 52/52 PASS）：%s"
              % (len(gap_h), ", ".join(gap_h)))
    if gap_u and not gap_u_unknown:
        print("  ℹ U 未解之物静态未现 %d 条 —— 全部在已判定形态③名单内（U120–U135："
              "12 条走 EVIDENCE_PRESENT、4 条走 TRIGGER_LINES，均 `add_clue(row[\"clue\"], silent=True)`）；"
              "⛔ 静态未现≠漏挂，⛔ 别据此改基线" % len(gap_u))
    elif gap_u:
        print("  ⚠ U 未解之物静态未现 %d 条，其中 **%d 条不在形态③名单** → 须逐个判形态②/③"
              "（⛔ 别直接判漏挂）：%s"
              % (len(gap_u), len(gap_u_unknown), ", ".join(gap_u_unknown)))
        if len(gap_u) > len(gap_u_unknown):
            print("      （另 %d 条已判定形态③，见 FORM3_U_KNOWN）" % (len(gap_u) - len(gap_u_unknown)))
    mounted_u = sorted(set(reg_u) & lit_u)
    print("  ✅ U 未解之物静态可判已挂 %d/%d 条" % (len(mounted_u), len(reg_u)))

    # ---- R 系列形态③盲区自检（2026-09-28 续）----
    # R_BASELINE 只核对字面挂点；reveal_layer_r_keys 走变量形式 add_clue(r_cid)，
    # 数据来自 LAYER_CONFIRMATION_GROUPS。若层门 R 钥匙不在 R_BASELINE 的 mount 集合，
    # 说明「删了字面挂点、只留层门」→ 仍可达但监控盲区，必须告警。
    print("\n--- R 系列形态③盲区自检：LAYER_CONFIRMATION_GROUPS ⊑ R_BASELINE(mount) ---")
    mount_r = set(t[0] for t in R_BASELINE if t[3] == "mount")
    lcg = layer_r_keys()
    if not lcg:
        print("  ⚠ LAYER_CONFIRMATION_GROUPS 解析为空，跳过")
    else:
        blind = sorted(lcg - mount_r)
        if blind:
            for b in blind:
                print("  %-4s ⚠ 盲区：层门 R 钥匙不在 R_BASELINE 的 mount 表（删字面挂点留层门？）" % b)
                drift += 1
        else:
            print("  层门 R 钥匙 %d 个全部 ∈ R_BASELINE(mount)：%s"
                  % (len(lcg), ", ".join(sorted(lcg))))

    # ---- 组合钥匙可达性自检（2026-09-28 新增）----
    #   🔴 立此自检的由来：R15/R16 曾因「在组合表里、却不在任何层组」而掉缝，
    #      导致 P1 分支 / 推理链 RC_L5_002·003 / E7「perfect」长期不可达；
    #      而 R_BASELINE 当时把二者标 anchor（期望零挂载）→ 本脚本永不报警。
    #   判据：凡 CLUE_COMBINATIONS 里的 R，必须有揭示路径（三者之一）：
    #     ① 出现在某层 LAYER_CONFIRMATION_GROUPS 中（走层门揭示）
    #     ② 有独立字面 add_clue
    #     ③ 由 attempt_combination 组合揭示（flags.rpy 该函数体内含 add_clue）
    print("\n--- 组合钥匙可达性自检：CLUE_COMBINATIONS 每条 R 须有揭示路径 ---")
    _flags_fp = os.path.join(GAME, "systems", "flags.rpy")
    _flags_txt = io.open(_flags_fp, encoding="utf-8").read() if os.path.exists(_flags_fp) else ""
    _attempt_body = extract_func_body(_flags_txt, "attempt_combination")
    _has_combo_reveal = "add_clue(" in _attempt_body
    _lit_all = set(lit.keys())
    _lcg_all = layer_r_keys()
    if not _combo_keys:
        print("  ⚠ CLUE_COMBINATIONS 解析为空，跳过")
    else:
        for _c in sorted(_combo_keys):
            _ways = []
            if _c in _lcg_all:
                _ways.append("层门揭示")
            if _c in _lit_all:
                _ways.append("字面挂点")
            if _has_combo_reveal:
                _ways.append("组合揭示")
            if _ways:
                print("  %-4s ✅ 揭示路径：%s" % (_c, "／".join(_ways)))
            else:
                print("  %-4s ⛔ 无揭示路径（不在层组／无字面挂点／attempt_combination 内无 add_clue）" % _c)
                drift += 1

    # ---- P 系列条件可达性自检（2026-09-28 新增）----
    #   🔴 立此自检的由来：P1 曾因条件 R16 不可获得而全链断裂（P1 / 推理链 / E7 perfect）。
    #   判据：凡 epilogue P 演出块的条件 Flag，必须 ① 已注册，且 ② 有获得路径（五者之一）：
    #     字面 add_clue ／ 组合表 keys ／ 层门 keys ／ 调查通道 clue_id ／ U 系列（全集群/普通）
    print("\n--- P 系列条件可达性自检：每条变体的条件 Flag 须有获得路径 ---")
    _p_cond = p_variant_conditions()          # 源A：epilogue 演出块（call pN_anti_ending）
    _p_prof = p_variant_conditions_profile()  # 源B：ending_profile.ending_variant()（return "pN"）
    _inv_clues = investigation_site_clue_ids()
    _p_all = dict(_p_prof)
    _p_all.update(_p_cond)
    if not _p_all:
        print("  ⚠ P 块解析为空，跳过")
    else:
        _reg_all = set(reg_h) | set(reg_r) | set(reg_u_all)
        for _pk in sorted(_p_all):
            _flags = _p_all[_pk]
            if not _flags:
                print("  %-4s ✅ 条件＝U 全集判定（has_all_unresolved；48 条均可达）" % _pk)
                continue
            _miss = [c for c in _flags if c not in _reg_all]
            _nopath = [c for c in _flags
                       if not (c in _lit_all or c in _combo_keys or c in lcg
                               or c in _inv_clues or c in reg_u)]
            if _miss:
                print("  %-4s ⛔ 条件 Flag 未注册：%s" % (_pk, ", ".join(_miss)))
                drift += 1
            elif _nopath:
                print("  %-4s ⛔ 条件 Flag 无获得路径：%s" % (_pk, ", ".join(_nopath)))
                drift += 1
            else:
                print("  %-4s ✅ 条件 %s 全部有获得路径" % (_pk, "＋".join(_flags)))
        # 双源一致性：同一 p 在「演出块」与「ending_variant」的条件应相同
        for _pk in sorted(set(_p_cond) & set(_p_prof)):
            if set(_p_cond[_pk]) != set(_p_prof[_pk]):
                print("  %-4s ⚠ 双源条件不一致：演出 %s ／ 追记 %s"
                      % (_pk, "＋".join(_p_cond[_pk]), "＋".join(_p_prof[_pk])))
                drift += 1
                _add("双源条件不一致", _pk, None, None, file="epilogue.rpy ＋ ending_profile.rpy")
    print("  注：双源＝epilogue P 演出块（call → 独立独白）＋ ending_profile.ending_variant（return → 手帐追记）；"
          "P4 仅见于追记源；P7 走 has_all_unresolved()。")

    print("\n--- 真相圣经/看板引用文件存在性 ---")
    for rel in ["脚本/角色设定/有翼之暗_角色设定集.md", "脚本/剧本/有翼之暗_脚本格式规范.md",
                "design/art-bible/资产规格与命名规范.md", "docs/03_质检与审计/_check_rpy_latest.md",
                "docs/03_质检与审计/UI诊断报告_20260915.md", "design/art-bible/案发现场CG_补图执行单_20260915.md",
                "design/art-bible/麦卡托登场CG_外发AI生成说明_20260915.md",
                "docs/01_剧本与改编/密室庄剧本_新旧全文对照_20260915.md"]:
        print("  %-58s %s" % (rel, "存在" if os.path.exists(os.path.join(ROOT, rel)) else "⛔ 缺失"))

    print("\n--- check_rpy 报告内 WARN 条目行号（看板 §一 已注明以本报告为准） ---")
    rpt = os.path.join(ROOT, "docs", "03_质检与审计", "_check_rpy_latest.md")
    if os.path.exists(rpt):
        for line in io.open(rpt, encoding="utf-8"):
            if "C-05" in line:
                m = re.search(r"(`[^`]+`:?\d+)", line)
                print("  ", m.group(1) if m else line.strip()[:90])

    print("=" * 74)
    if _INFLIGHT_ROWS:
        print("⏳ 在途文件上的漂移 %d 条 —— 已降级 REVIEW（🔴 非豁免：过 %.0f 分钟仍存在即判红）"
              % (len(_INFLIGHT_ROWS), _gi_minutes()))
        for _label, _age in _INFLIGHT_ROWS:
            print("      · %-26s %.0f 分钟前刚写" % (_label, _age or 0.0))
    if drift:
        print("❌ 核对未通过：%d 处漂移/缺失（详见上方 ⚠ / ⛔ 行；本进程退出码＝%d）。"
              "请改看板或改基线后重跑。" % (drift, drift))
    else:
        _suf = ("（另有 %d 条在途降级见上，🔴 非豁免）" % len(_INFLIGHT_ROWS)) if _INFLIGHT_ROWS else ""
        print("✅ 核对通过：零真漂移%s（数字类 %d 项 ＋ R01–R28 挂载行号全覆盖 ＋ "
              "注册/挂载拆栏 3 行：H53/runtime 52-PASS（探针早于 H53）、R28/base26、U66注册/静态50（静态未现 16 条＝U120–U135 已逐条判为形态③，见 FORM3_U_KNOWN；11-01 订正）＋ "
              "R 形态③盲区自检 9/9 ⊆ mount）。" % (_suf, len(checks)))
    print("=" * 74)
    if drift:
        _print_owners(_FINDINGS)
    return drift if drift else (INFLIGHT_EXIT if _INFLIGHT_ROWS else 0)


def _main_json():
    """`--json`：stdout 只留一个 JSON 对象（人类可读行全部收进 `log` 字段）。"""
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        n = main()
    print(json.dumps({"checker": "_verify_progress_doc.py", "drifts": n,
                      "findings": _FINDINGS, "log": buf.getvalue()},
                     ensure_ascii=False))
    return n


if __name__ == "__main__":
    if "--json" in sys.argv:
        sys.exit(_main_json())
    sys.exit(main())
