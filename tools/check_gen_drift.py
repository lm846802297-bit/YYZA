#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成器漂移检查 —— 源改了但生成物没重跑 ⇒ 提示。

🔴 为什么要它（实测取证 2026-10-10）：
    `tools/gen_doc_map.py` **本身幂等可重跑**，但**没有任何机制提醒「该跑了」**
    ⇒ 实测重跑后产物变化：+4 份新文档未入图、-1 份已删文档仍在图、计数 489→492。
    ⇒ 同类风险：凡「源 → 生成物」链路，都可能悄悄漂移。

做法（⛔ 不靠 mtime 猜，**直接重跑比对**）：
    对每个生成器：
      ① 备份当前产物；
      ② 重跑生成器到原地；
      ③ 比对产物 md5；
      ④ **无论是否漂移，都还原产物**（本检查器只探测，⛔ 不改仓库）。
    ⚠️ 生成器必须幂等（同源同产物）——非幂等的生成器不适用，故登记表里逐条标注。

用法：
    python tools/check_gen_drift.py            # 检查全部登记的生成器
    python tools/check_gen_drift.py --fix      # ⚠️ 有漂移时**保留重跑结果**（真修）
    python tools/check_gen_drift.py --list
    python tools/check_gen_drift.py --retest-delay 0.5   # 漂移后隔 0.5s 重测一次
    python tools/check_gen_drift.py --no-retest          # 关掉重测（纯探测，不等待）

退出码：0 = 全部无漂移 ｜ 1 = 有漂移／产物缺失／**产物为空** ｜ 2 = 配置/环境问题

🔴 2026-11-03（主人 m03204 第②条）并发瞬时漂移重测：
    观测到的真实形态：全量跑判出漂移、紧接着**串行**重跑却 PASS —— 另一个会话正在写该产物，
    第一次读到的是「写了一半」的中间态。⇒ 判出漂移后**隔 `--retest-delay`（默认 2.0s）重测一次**：
      · 重测通过 ⇒ 降级为「🔄 瞬时漂移」提示，⛔ **不判红**（也不算绿——第一次确实不一致）；
      · 重测仍漂移 ⇒ 照原样判红（⛔ 重测不是万能豁免）。
    ⛔ **只对只读 `check_flag` 分支做重测**（重测＝再跑一次 `--check`，零写盘）。
      md5 分支的「漂移」语义是「磁盘产物落后于源」，重跑生成器必然再变 ⇒ 重测恒红、没有判别力；
      那条路的瞬时性由 `auto_regen`／`--fix` 处理（见 393–403 行注释）。

⚠️ 判红四类（2026-11-02 补第四类，判据 35lt·补7）：
    ① 产物**漂移**（源改了没重跑）｜② 生成器**崩溃**（非零退出，产物已还原）
    ｜③ 产物**缺失**｜④ 产物**存在但 0 字节**。
    第四类最容易被漏：空产物里没有可比对的内容 ⇒ md5 恒等、`--check` 报
    「幂等自检一致」⇒ 本器会**假绿**。实测事故：`MEMORY_DETAIL.md` 被
    `io.open(P, "w")` 截成 0 字节，本器照报「无漂移 19」。
    ⇒ 判空必须在跑生成器**之前**（走 `--check` 分支也一样会假绿）。
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

REGISTRY = os.path.join("tools", "generators.json")
# ⭐ 2026-10-26（主人 m01605 裁定）：auto_regen 自愈要留痕 —— 「已自愈几次」写进**旁路账本**。
#    ⛔ 为什么不直接写进产物头部：生成器重跑时不会产出这行 ⇒ 下次比对**恒判漂移**（自己造漂移）；
#    而 CSV/JSON 产物加注释会破坏下游解析。⇒ 账本落在 tools/ 下，`--stats` 随时查。
LEDGER = os.path.join("tools", "gen_autoregen_stats.json")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:   # ⛔ 不能硬依赖：对照沙箱里只有被测器＋夹具，没有 wb_io ⇒ 硬 import 会让阳性对照变 ENV
    import wb_io  # noqa: E402  （写账本走 write_checked：.bak ＋ 原子替换 ＋ 行尾校验）
except Exception:   # pragma: no cover
    wb_io = None
try:   # 🔴 2026-10-29（主人 m02916 第①条）：漂移/崩溃报告加**归属**（谁最后改的这条管道）。
    #    同样⛔ 不能硬依赖：沙箱里没有 drift_attrib ⇒ 硬 import 会把阳性对照打成 FAIL。
    #    拿不到就少打印一行，⛔ 绝不影响判定与退出码。
    import drift_attrib as _da  # noqa: E402
except Exception:   # pragma: no cover
    _da = None
PY = sys.executable
TIMEOUT = 600

# 🔴 2026-11-03（主人 m03204 第②条）：并发瞬时漂移的重测间隔（秒）。
#    观测到的真实形态：`check_gen_drift.py` 全量跑判出漂移、紧接着**串行**重跑却 PASS
#    —— 另一个会话正在写该产物，第一次读到的是「写了一半」的中间态。
#    ⇒ 判出漂移后**隔这么久再测一次**；重测通过则降级为「瞬时漂移」提示，⛔ 不判红。
#    ⛔ 只对**只读 `check_flag` 分支**做重测（重测 = 再跑一次 `--check`，零写盘）；
#       md5 分支的「漂移」语义是「磁盘产物落后于源」，重跑生成器必然再变 ⇒ 重测恒红，
#       那条路的瞬时性由 `auto_regen`／`--fix` 处理（见 393–403 行注释），⛔ 别在这里混。
RETEST_DELAY = 2.0

# ── ⑩ 射程自检锚点（判据 35ny：0 违规 ≠ 扫了 0 个文件）──
# 本器从 `generators.json` 的 `generators` 清单推导；⛔ 但没有任何东西检查
# 「登记表本身是不是完整的」。若 generators.json 被截断/损坏，`drifted`/`missing`
# 恒空 ⇒ 本器恒绿但射程萎缩（同族漏检：35ny）。
# ⇒ 锚点 + 下限是机器可读的读数，也是把「登记表没被截断」变成一行可核对的断言。
ANCHOR_GENERATORS = {
    "tools/gen_doc_map.py":             "文档地图",
    "tools/gen_kanban_index.py":        "看板索引",
    "tools/gen_memory_index.py":        "记忆索引",
    "tools/gen_solution_cards_rpy.py":  "解答卡",
    "tools/gen_art_counts.py":          "美术计数",
}
# 未分类兜底标签（锚点表是 dict 但缺 key／调用方传 set/list 时用）
_ANCHOR_UNLABELED = "未分类"
# 射程下限：登记条目当前 8（含 gen_art_counts.py 两个产物）⇒ 门槛取 5。
# ⛔ 这是**自检口径**，不是本器「漂移/缺失」的判定阈值——只用来发现「登记表被截断」。
MIN_GENERATORS = 5

# 🔴 2026-11-07（判据 36bp）：`--check` 子进程的退出码是**三义**的，⛔ 不能把 rc=1 一律当漂移。
#   实测：主 python 缺 PIL ⇒ `gen_estate_plan.py --check` 抛 ModuleNotFoundError（Python 未捕获
#   异常的退出码恰好也是 1）⇒ 旧实现判「有漂移」，并诱导人跑 `--fix`（会用缺依赖的解释器
#   裸跑、把崩溃当「已重跑落盘」）。`envs/default`（PIL 12.3.0）同命令 rc=0 ⇒ 产物其实完全正确。
#   ⇒ 只认 **stderr 里的 Python 崩溃特征**，且要求 Traceback 或明确的异常类；⛔ 不看 stdout
#   （生成器的正常输出里出现「Error」字样不该被吞），⛔ 不把 rc=2「不可比」当 ENV。
_CRASH_MARKERS = (
    "Traceback (most recent call last)",
    "ModuleNotFoundError:",
    "ImportError:",
    "SyntaxError:",
    "IndentationError:",
)


def classify_check_rc(rc, stderr_bytes=b"", stdout_bytes=b""):
    """把 `--check` 子进程结果分成 "ok" / "drift" / "env" / "unknown" 四态（纯函数，供白盒自证）。

    ⛔ 窄口径：只有 stderr 含崩溃特征才判 env；rc=0 一律 ok；rc=1 且无崩溃特征 ⇒ 仍是真漂移；
       rc=2（不可比）与其它未知码 ⇒ unknown（沿旧路「按崩处理」，⛔ 不许被 ENV 吞掉）。
    `stdout_bytes` 只作签名占位以便对照件喂反例，⛔ 不参与判定。
    """
    if rc == 0:
        return "ok"
    if rc != 1:
        return "unknown"
    err = (stderr_bytes or b"").decode("utf-8", "replace")
    if any(m in err for m in _CRASH_MARKERS):
        return "env"
    return "drift"


def _label_of(anchors, name):
    """锚点类别标签：非 dict（旧喂法 set/list）或缺 key ⇒ 「未分类」——⛔ 不假装知道。"""
    if isinstance(anchors, dict):
        return anchors.get(name, _ANCHOR_UNLABELED)
    return _ANCHOR_UNLABELED


def self_check(n_gens, gen_names, is_real_repo, anchors=None, min_gens=None):
    """⑩ 射程自检（判据 35ny：0 违规 ≠ 扫了 0 个文件）。

    ⛔ 纯函数：无 I/O、无子进程、无全局副作用 —— 阳性对照
       `ctrl_gen_drift.py` 的白盒直接喂参数测它。
    · `n_gens`＝登记 `generators` 列表长度；`gen_names`＝其 `gen` 字段（如 `tools/gen_doc_map.py`）集合。
    · `is_real_repo`＝只对真实仓库侧生效（本器 cwd 已 `os.chdir(ROOT)`，故恒真）。
    · `min_gens` 缺省取模块常量（防被调用方写 0 绕过）。
    返回 (fails, line)：fails 非空 ⇒ 射程被削；line＝机器可读的一行读数。
    """
    if not is_real_repo:
        return [], None
    if anchors is None:
        anchors = ANCHOR_GENERATORS
    if min_gens is None:
        min_gens = MIN_GENERATORS
    fails = []
    if n_gens < min_gens:
        fails.append("登记条目数塌到 %d（下限 %d）—— generators.json 可能被截断"
                     % (n_gens, min_gens))
    _lost = [a for a in anchors if a not in gen_names]
    if _lost:
        _tagged = ["%s: %s" % (_label_of(anchors, a), a) for a in sorted(_lost)]
        fails.append("锚点生成器不在登记表 %d 个：%s" % (len(_lost), "、".join(_tagged)))
    line = ("射程自检（判据 35jm 恒绿不可信）：登记 %d（≥%d）｜锚点 %d/%d"
            % (n_gens, min_gens, len(anchors) - len(_lost), len(anchors)))
    return fails, line


def _has_check_flag_def(path):
    """生成器是否**定义了** `--check`（扫 add_argument / `in` / `==` 三种写法）。

    ⛔ 只看**代码**，不看注释与文档字符串——`gen_task_record.py:288` 的注释
       写着「⛔ 别给它加 `--check`」，那是**禁令**不是定义。
    """
    try:
        txt = io.open(path, encoding="utf-8", errors="replace").read()
    except Exception:
        return False
    return ('add_argument("--check"' in txt or "add_argument('--check'" in txt
            or '"--check" in' in txt or "'--check' in" in txt
            or '"--check" ==' in txt or "'--check' ==" in txt)


def scan_check_flag_defs(root=None):
    """扫盘：哪些 `tools/gen_*.py` 定义了 `--check`（返回 gen 相对路径集合）。

    ⛔ 只扫**已登记口径的同一目录**（tools/），⛔ 不递归 —— 本器的射程就是登记表。
    """
    root = root or ROOT
    d = os.path.join(root, "tools")
    out = set()
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if not (fn.startswith("gen_") and fn.endswith(".py")):
            continue
        p = os.path.join(d, fn)
        if _has_check_flag_def(p):
            # 🔴 必须用**正斜杠**：登记表里的 `gen` 一律是 `tools/xxx.py`（正斜杠），
            #    而 `os.path.join` 在 Windows 上给 `tools\xxx.py` ⇒ 比较恒不相等、
            #    自检会把所有已登记的生成器都点名（2026-11-03 实测 18/18 假红）。
            out.add("tools/" + fn)
    return out


def check_registered_check_flags(gens, defines_check):
    """⑬ 只读入口自检（判据 35nq／35jm 一族）：登记表里「文件自带 `--check`」
    但「条目没登记 `check_flag`」的条目。

    **为什么这是假绿**：`--check` 是「裸 argv 只读」的生成器**唯一**的漂移判据。
    没登记 ⇒ 本器走 md5 分支跑裸 argv；裸 argv 只读 ⇒ 产物不变 ⇒ md5 恒等
    ⇒ **恒「无漂移」**（本器替一个根本没在比的生成器发合格证）。
    2026-11-03 实测三例：`gen_presence_matrix.py`／`gen_co_conspiracy.py`／
    `gen_dead_relay.py` 都是「默认只读打印、`--write-rpy` 才写」。

    ⛔ 纯函数：不做 I/O（扫盘由调用方 `scan_check_flag_defs` 做）——
        `ctrl_gen_drift.py` 的白盒直接喂集合测它。
    返回 (fails, line)。
    """
    fails = []
    for g in gens:
        if not isinstance(g, dict):
            continue
        gen = (g.get("gen") or "").strip()
        if not gen or not g.get("idempotent", True):
            continue
        if (g.get("check_flag") or "").strip():
            continue
        if gen not in defines_check:
            continue
        fails.append("%s 自带 `--check` 却没登记 `check_flag` ⇒ 本器会跑裸 argv；"
                     "若该器裸跑只读（只有 `--write-*` 才写）⇒ md5 恒等 ⇒ **恒假绿**" % gen)
    line = ("只读入口自检（判据 35jm）：登记 %d 条 ｜ 自带 --check 未登记 %d 条"
            % (len(gens), len(fails)))
    return fails, line


def check_unowned_check_flag_defs(defines_check, gens, exempted):
    """⑬·补（判据 35jm 一族）：**定义了 `--check` 却不在登记表、也不在显式豁免表**
    的 `tools/gen_*.py`。

    与上一个函数互补：上一个管「登记了但没接 `check_flag`」；这一个管「压根没登记」。
    没登记的生成器有两种**都是故意的**——① 作者明说「不引入漂移门禁」（如
    `gen_estate_icons.py` L8）；② 它的 `--check` 不判漂移（如 `gen_investigation_tests.py`
    只校验源可解析）⇒ 登记进去只会恒绿。这两种都必须**显式写进 `_not_registered`**
    把理由记下来，否则「未登记」和「忘了登记」无法区分 ⇒ 又长出一茬假绿。

    ⛔ 纯函数：不做 I/O（扫盘与读豁免表由调用方做）——`ctrl_gen_drift.py` 白盒直接喂集合。
    返回 (fails, line)。
    """
    fails = []
    owned = set()
    for g in gens:
        if isinstance(g, dict) and (g.get("gen") or "").strip():
            owned.add(g["gen"].strip())
    exempt = set()
    for k in (exempted or {}):
        if isinstance(k, str) and k.strip():
            exempt.add(k.strip())
    for path in sorted(defines_check):
        if path in owned or path in exempt:
            continue
        fails.append("%s 定义了 `--check` 却既不在登记表、也不在 `_not_registered` "
                     "⇒ 「忘了登记」与「故意不登记」无法区分（判据 35jm）" % path)
    line = ("只读入口自检⑬·补：自带 --check 的 gen_*.py %d 个 ｜ 未登记且未豁免 %d 个"
            % (len(defines_check), len(fails)))
    return fails, line


def md5(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def _load_ledger():
    """读自愈账本（⛔ 坏文件不抛：账本坏了最多丢历史，绝不该让门禁崩）。"""
    if not os.path.exists(LEDGER):
        return {}
    try:
        d = json.load(io.open(LEDGER, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _bump_ledger(gen, out):
    """自愈一次就记一次：返回该生成器的累计记录。

    字段：count＝累计自愈次数｜first／last＝首末次时间｜products＝受影响的产物清单。
    ⭐ 用途：月底看「哪个母本在频繁被改」——count 高的生成器＝上游在抖，不是产物有问题。
    """
    d = _load_ledger()
    rec = d.get(gen)
    if not isinstance(rec, dict):
        rec = {}
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    rec["count"] = int(rec.get("count") or 0) + 1
    rec["first"] = rec.get("first") or now
    rec["last"] = now
    prods = rec.get("products")
    if not isinstance(prods, list):
        prods = []
    if out not in prods:
        prods.append(out)
    rec["products"] = prods
    d[gen] = rec
    txt = json.dumps(d, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if wb_io is None:           # 沙箱（无 wb_io）只记内存：⛔ 不写盘、也不报错
        return rec
    try:
        wb_io.write_checked(LEDGER, txt, "\n", backup_tag="autoregen",
                            must_contain=('"count"', gen))
    except Exception as e:      # 账本写失败 ⛔ 不能把「自愈成功」变成门禁红
        print(f"   ⚠️ 自愈账本写入失败（不影响判定）：{e}")
    return rec


def print_stats():
    """`--stats`：按自愈次数倒序列出生成器（谁在抖）。"""
    d = _load_ledger()
    if not d:
        print("📒 自愈账本为空（尚无 auto_regen 自愈记录）：" + LEDGER)
        return 0
    rows = sorted(d.items(), key=lambda kv: (-int((kv[1] or {}).get("count") or 0), kv[0]))
    print("📒 auto_regen 自愈账本（次数高＝上游母本在频繁被改）：")
    print("%-42s %5s  %-19s %-19s" % ("生成器", "次数", "首次", "最近"))
    print("-" * 96)
    for gen, rec in rows:
        print("%-42s %5d  %-19s %-19s"
              % (gen, int(rec.get("count") or 0), rec.get("first") or "-", rec.get("last") or "-"))
        for pr in (rec.get("products") or []):
            print("      └─ " + pr)
    return 0


def _drop_temp(p):
    """删临时备份：⛔ 不用 os.remove（会被删除 shim 送回收站，遇占用即抛 0x2）。
    临时目录路径本就该直删 ⇒ 优先原生 unlink，失败再兜底忽略（不留垃圾更不假红）。"""
    try:
        os.unlink(p)
    except OSError:
        pass


def _attr(gen, pad="      "):
    """打印「这段生成器代码上次被谁碰过」——⛔ 只提示，不参与判定、不改退出码。
    取不到（沙箱无 drift_attrib／git 无记录）就打印原因，⛔ 不留空白让人以为是漏检。

    🔴 2026-11-01（主人点名「A（轻）」· 判据 36ar）：标签从「归属」改为「最近改动」。
       原标签只写「归属」二字，被读成「这条待办欠在前任头上」——实测后果：
       `gen_bg_stock_index.py` 的漂移挂了 8 天没人认领，每个会话查到的都是
       「归属 90da8234（10-24 改生成器代码）」，于是照「别人的产物不碰」绕过去。
       但 90da8234 改的是**生成器代码**，而产物在 10-29 还被 85848783 重算提交过 ——
       归属字段只是 `git log -1 -- <gen>`，**与「谁欠着这笔」没有任何关系**。
       ⇒ 标签必须自己说清口径，⛔ 别指望读者从字段名反推。"""
    if _da is None:
        return
    try:
        info = _da.describe([gen])
    except Exception as e:      # 归属是辅助信息 ⇒ 任何失败都⛔ 不能把门禁打成崩
        info = f"（取不到最近改动：{e}）"
    print(f"{pad}↳ 最近改动（⛔ 非责任人）{gen}：{info}")


def load():
    if not os.path.exists(REGISTRY):
        print(f"!! 生成器登记表不存在: {REGISTRY}")
        return None
    with open(REGISTRY, encoding="utf-8") as f:
        return json.load(f)


def main():
    args = sys.argv[1:]
    if "--stats" in args:          # 📒 只看自愈账本，⛔ 不重跑任何生成器
        return print_stats()
    reg = load()
    if reg is None:
        return 2
    gens = reg["generators"]

    # ── ⑩ 射程自检（判据 35ny：0 违规 ≠ 扫了 0 个文件）── 纯静态，⛔ 本器自身也不能逃。
    # 沙箱检测：ctrl_gate_common.sandbox_base() 把对照沙箱放到 OS 临时目录下
    # （判据 35je）⇒ ROOT 落在 tempfile.gettempdir() 下 ⇒ 不是真仓库 ⇒ 跳过。
    # ⛔ 不可硬编码 `True`：真仓库 8 条 vs 沙箱 `_ctrl_generators.json` 仅 1 条，
    #    硬编码会让沙箱基线也红 ⇒ 阳性对照的「干净基线」假红（元门禁 ① 会抓）。
    _is_real = not os.path.abspath(ROOT).startswith(
        os.path.abspath(tempfile.gettempdir()))
    _gen_names = {g["gen"] for g in gens if isinstance(g, dict) and g.get("gen")}
    _self_fails, _self_line = self_check(len(gens), _gen_names, _is_real)
    if _self_line is None:
        print("\n射程自检：跳过（沙箱 WB_REPO_UNDER_TEST 侧）")
    else:
        print(_self_line)
    if _self_fails:
        print("❌ FAIL 射程自检：")
        for p in _self_fails:
            print("   · %s" % p)
        return 1

    # ── ⑬ 只读入口自检（判据 35nq／35jm）：登记表里「文件自带 `--check`」却没登记
    #     `check_flag` 的条目 ⇒ 点名；以及「定义了 `--check`」却既不登记也不豁免的
    #     `tools/gen_*.py` ⇒ 点名（把「忘了登记」和「故意不登记」区分开）。
    #     ⛔ 沙箱侧跳过（沙箱里没有 tools/gen_*.py 全表）。
    _defs = scan_check_flag_defs() if _is_real else set()
    _exempt = (reg.get("_not_registered") or {}) if _is_real else {}
    _chk_fails, _chk_line = check_registered_check_flags(gens, _defs)
    if _chk_line is not None:
        print(_chk_line)
    _chk_fails2, _chk_line2 = check_unowned_check_flag_defs(_defs, gens, _exempt)
    if _chk_line2 is not None:
        print(_chk_line2)
    _all_chk = list(_chk_fails) + list(_chk_fails2)
    if _all_chk:
        print("❌ FAIL 只读入口自检：")
        for p in _all_chk:
            print("   · %s" % p)
        return 1

    if "--list" in args:
        print(f"{'生成器':40s} {'产物':44s} 幂等")
        print("─" * 100)
        for g in gens:
            print(f"{g['gen']:40s} {g['out']:44s} {'✅' if g.get('idempotent') else '⚠️'}")
        return 0

    fix = "--fix" in args
    no_auto = "--no-auto-regen" in args   # 纯探测模式：⛔ 不保留重跑结果
    # 🔴 2026-11-03（主人 m03204 第②条）：并发瞬时漂移重测。默认开启、间隔 2.0s。
    no_retest = "--no-retest" in args
    retest_delay = RETEST_DELAY
    for _i, _a in enumerate(args):
        if _a == "--retest-delay" and _i + 1 < len(args):
            try:
                retest_delay = float(args[_i + 1])
            except ValueError:
                print(f"❌ --retest-delay 需要数字，收到 {args[_i + 1]!r}")
                return 2
            if retest_delay < 0:
                print("❌ --retest-delay 不能为负")
                return 2
    retest = (not no_retest) and retest_delay > 0
    print("=" * 96)
    print(f"生成器漂移检查（{len(gens)} 个{' · --fix 保留重跑结果' if fix else ' · 仅探测，不改仓库'}）")
    print("=" * 96)

    drifted, missing, skipped, crashed, regened, empty = [], [], [], [], [], []
    env_unmet = []      # 🔴 判据 36bp：子进程缺依赖崩溃（ENV），⛔ 不计漂移、不计崩溃、不拦退出码
    transient = []      # 🔴 2026-11-03：并发瞬时漂移重测后通过（只提示，⛔ 不算红也不算绿）
    for g in gens:
        gen, out = g["gen"], g["out"]
        auto = bool(g.get("auto_regen"))
        if not os.path.exists(gen):
            print(f"⏭️  {gen:40s} 生成器不存在")
            skipped.append(gen)
            continue
        if not g.get("idempotent", True):
            print(f"⏭️  {gen:40s} 非幂等（登记为跳过）")
            skipped.append(gen)
            continue
        if not os.path.exists(out):
            print(f"⚠️  {gen:40s} 产物不存在: {out}")
            missing.append(gen)
            continue

        # 🔴 2026-11-02（判据 35lt·补7 · 主人 m04937①）：**产物存在但 0 字节**必须判红。
        #    事故：`io.open(P, "w")` 忘了把 text 传进去 ⇒ `MEMORY_DETAIL.md`
        #    （2,552,850 B / 26,676 行）被截成 0 字节；`gen_memory_index --check`
        #    报「0 -> 0 B（幂等自检 ✅）」、本器报「无漂移 19」——
        #    因为空产物里**根本没有 AUTO-INDEX 区域可比对** ⇒ md5 恒等 ⇒ 假绿。
        #    ⛔ 只判「存在且 0 字节」；非 0 的小文件不在此列（⛔ 别过度外推）。
        #    且必须**在跑生成器之前**判 ⇒ 空产物绝不该走到 --check / md5 分支。
        if os.path.getsize(out) == 0:
            print(f"❌ {gen:40s} ⚠️ 产物为空（0 字节）: {out}")
            empty.append((gen, out))
            continue

        # 🔴 2026-10-29（主人 m02916 第②条）：优先走生成器自带 `--check`（内存比对，⛔ 不写盘）。
        #   为什么这**不违反**下面 268 行那条禁令：那条禁的是「把生成器**默认（裸 argv）**行为
        #   改成只读」——那会让 md5 前后恒等、门禁恒绿。这里走的是**新增的独立入口**，
        #   裸 argv 语义完全不变（仍写盘），且判定改用**退出码**而非 md5 变化：
        #     0=产物已是最新 ／ 1=有漂移 ／ 2=不可比 ／ 其它=异常。
        #   ⛔ 退出码也可能被糊弄 ⇒ rc 原样打进报告；未知 rc 一律当红，⛔ 不静默放过。
        #   未登记 `check_flag` 的生成器仍走下面「裸 argv 重跑 + md5」老路（行为不变）。
        chk = (g.get("check_flag") or "").strip()
        if chk:
            t0 = time.time()
            try:
                r = subprocess.run([PY, gen, chk], capture_output=True, timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                print(f"❌ {gen:40s} 超时（{chk}）")
                crashed.append((gen, out, -1, "timeout"))
                continue
            dt = time.time() - t0
            _tail = ((r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
                     or (r.stdout or b"").decode("utf-8", "replace").strip().splitlines() or [""])[-1]
            if r.returncode == 0:
                print(f"✅ {gen:40s} {dt:5.1f}s  无漂移（{chk}，产物未写）")
                continue
            if r.returncode == 1:
                # 🔴 判据 36bp：rc=1 三义 ⇒ 先分清「真漂移」还是「缺依赖崩溃」。
                #   ENV 必须排在最前：⛔ 不许落到 --fix（会用缺依赖解释器裸跑、把崩溃当落盘成功），
                #   ⛔ 不许落进 auto_regen／retest（都是对「产物确实漂移」才成立的动作）。
                if classify_check_rc(r.returncode, r.stderr, r.stdout) == "env":
                    _msg = _tail[:160]
                    print(f"🟡 {gen:40s} {dt:5.1f}s  ENV 环境不满足（{chk} 崩溃，非漂移）"
                          f" ⇒ {_msg}")
                    env_unmet.append((gen, out, _msg))
                    continue
                if fix:
                    # --fix ⇒ 用裸 argv 真跑一次把产物写回最新（仍是「保留重跑结果」语义）
                    try:
                        rf = subprocess.run([PY, gen], capture_output=True, timeout=TIMEOUT)
                    except subprocess.TimeoutExpired:
                        print(f"❌ {gen:40s} --fix 重跑超时")
                        crashed.append((gen, out, -1, "timeout(--fix)"))
                        continue
                    if rf.returncode != 0:
                        print(f"❌ {gen:40s} --fix 重跑非零退出 rc={rf.returncode}")
                        crashed.append((gen, out, rf.returncode, _tail))
                    else:
                        print(f"🔧 {gen:40s} {dt:5.1f}s  有漂移 ⇒ **已重跑落盘**（--fix）")
                    continue
                if auto and not no_auto:
                    # 🔴 2026-11-03：`auto_regen` 生成器一旦登记了 `check_flag`，本分支
                    #    （只读 `--check`）会**接管**它的判定 ⇒ 若不在此重跑裸 argv，
                    #    `gen_cg_map.py` 的「源变即重跑」自愈会**静默失效**（漂移照报、不再自愈）。
                    #    rc=1 已判出漂移 ⇒ 裸 argv 重跑刷新产物，与下面 md5 分支（449–459 行）同语义。
                    try:
                        rf = subprocess.run([PY, gen], capture_output=True, timeout=TIMEOUT)
                    except subprocess.TimeoutExpired:
                        print(f"❌ {gen:40s} 自愈重跑超时（--check 判出漂移后）")
                        crashed.append((gen, out, -1, "timeout(auto-chk)"))
                        continue
                    if rf.returncode != 0:
                        _t2 = (rf.stderr or b"").decode("utf-8", "replace").strip().splitlines()
                        _t2 = _t2[-1] if _t2 else (rf.stdout or b"").decode("utf-8", "replace")[-200:]
                        print(f"❌ {gen:40s} 自愈重跑非零退出 rc={rf.returncode} ⇒ {_t2[:120]}")
                        crashed.append((gen, out, rf.returncode, _t2))
                        continue
                    _rec = _bump_ledger(gen, out)
                    regened.append((gen, out))
                    print(f"🔁 {gen:40s} {dt:5.1f}s  有漂移 ⇒ **源变即重跑，已自愈**"
                          f"（账本累计第 {_rec.get('count')} 次）")
                    continue
                # 🔴 2026-11-03（主人 m03204 第②条）：并发瞬时漂移重测。
                #    `--check` 是**只读**入口 ⇒ 重测零写盘、可安全再跑一次。
                #    另一个会话正在写该产物时，第一次读到的是中间态 ⇒ 重测通过即降级为提示。
                #    ⛔ 重测仍漂移 ⇒ 照原样判红（⛔ 重测不是「再给一次机会」的万能豁免）。
                if retest:
                    time.sleep(retest_delay)
                    try:
                        r2 = subprocess.run([PY, gen, chk], capture_output=True, timeout=TIMEOUT)
                    except subprocess.TimeoutExpired:
                        r2 = None
                    if r2 is not None and r2.returncode == 0:
                        print(f"🔄 {gen:40s} {dt:5.1f}s  瞬时漂移（疑似并发写）"
                              f"⇒ 隔 {retest_delay:.1f}s 重测通过（{chk}，产物未写）")
                        transient.append((gen, out))
                        continue
                    if r2 is not None and r2.returncode == 1:
                        print(f"❌ {gen:40s} {dt:5.1f}s  ⚠️ 产物漂移（{chk} 判出，⛔ 未写盘、无需还原）"
                              f"⇒ 重测 {retest_delay:.1f}s 后仍漂移"
                              f"⇒ 请重跑生成器（有一条命令即闭环，⛔ 不必等原改动者）")
                        drifted.append((gen, out, g.get("desc", "")))
                        continue
                print(f"❌ {gen:40s} {dt:5.1f}s  ⚠️ 产物漂移（{chk} 判出，⛔ 未写盘、无需还原）"
                      f"⇒ 请重跑生成器（有一条命令即闭环，⛔ 不必等原改动者）")
                drifted.append((gen, out, g.get("desc", "")))
                continue
            print(f"❌ {gen:40s} {dt:5.1f}s  {chk} 退出码 rc={r.returncode}"
                  f"（2=不可比／其它=异常）⇒ 按崩处理：{_tail[:120]}")
            crashed.append((gen, out, r.returncode, _tail))
            continue

        before = md5(out)
        # 🔴 2026-10-24 修并发撞车（判据新增「探测备份 ⛔ 不许落在仓库内」）：
        #    原写法 `bak = out + ".bak_genprobe"` ⇒ ① 备份落在**仓库内**、名字**全仓唯一**；
        #    ② 清理走 `os.remove` ⇒ 被删除 shim 拦进**回收站**。
        #    并行会话/两份回归同时跑本器时，两边抢同一路径 ⇒ 一方 `PermissionError`，
        #    另一方 `os.remove` 拿到占用句柄 ⇒ shim 抛 `OSError: SHFileOperationW 失败: 0x2`
        #    ⇒ **假红**（实测：双跑 1 绿 1 红，单跑连跑 3 次全绿）。
        #    ⇒ 备份改落 **OS 临时目录 + 进程内唯一名**（tempfile.mkstemp），清理走 `os.unlink`
        #      对临时目录路径（shim 的 `_should_bypass_safe_delete` 对 OS tmp 直放行）。
        bak_fd, bak = tempfile.mkstemp(prefix="gendrift_", suffix=".bak", dir=None)
        os.close(bak_fd)
        shutil.copyfile(out, bak)
        t0 = time.time()
        try:
            # 🔴 此处**故意无参调用**生成器：本器依赖「裸 argv ⇒ 默认写盘」语义
            #    （判据 35nq／35nv）。⛔ 别把生成器的默认行为改成「只读」——那样重跑不会落盘、
            #    md5 比对恒「无漂移」，本检查器就变成恒绿的空转（同族判据 35jm「恒绿不可信」）。
            #    ⚠️ 2026-10-29 修订（主人 m02916 第②条）：上面那条「也⛔ 别加 --check」已**收窄**——
            #    现在**允许**登记了 `check_flag` 的生成器走独立 `--check` 入口（判定看退出码、
            #    产物零写入，见上方 chk 分支）。禁令仍然有效的是：*裸 argv 必须仍写盘*，
            #    以及*不许让「不写盘的调用」冒充「md5 比对」*。
            r = subprocess.run([PY, gen], capture_output=True, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            shutil.copyfile(bak, out)   # 超时：还原产物（⛔ 不是 move，避免跨卷/占用）
            _drop_temp(bak)
            print(f"❌ {gen:40s} 超时")
            continue
        dt = time.time() - t0
        # 🔴 2026-10-24 新增（判据 35rb 家族）：生成器**崩了**也是红，⛔ 不能只看 md5。
        #    旧写法只比 md5 ⇒ 生成器抛异常时产物没变，被判「无漂移 ✅」——
        #    这是比「漂移」更危险的假绿：门禁替一个根本没跑完的生成器发合格证。
        if r.returncode != 0:
            shutil.copyfile(bak, out)   # 裸 argv 会写盘 ⇒ 无论崩溃还是 ENV，产物一律先还原
            _drop_temp(bak)
            tail = (r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
            tail = tail[-1] if tail else (r.stdout or b"").decode("utf-8", "replace")[-200:]
            # 🔴 判据 36bp（md5 老路同族）：未登记 check_flag 的生成器裸跑时若因缺依赖崩溃，
            #   旧实现一律记 crashed ⇒ 判红。与 check_flag 分支共用同一个分类纯函数，⛔ 别造第二份口径。
            #   ⚠️ 与 check_flag 分支的差别：这里**已经写过盘**，所以还原动作必须留在分类之前。
            if classify_check_rc(r.returncode, r.stderr, r.stdout) == "env":
                print(f"🟡 {gen:40s} {dt:5.1f}s  ENV 环境不满足（裸 argv 崩溃，产物已还原）"
                      f" ⇒ {tail[:120]}")
                env_unmet.append((gen, out, tail))
                continue
            print(f"❌ {gen:40s} {dt:5.1f}s  生成器非零退出 rc={r.returncode} ⇒ {tail[:120]}")
            crashed.append((gen, out, r.returncode, tail))
            continue
        after = md5(out)
        changed = before != after

        if changed:
            healed = False
            if fix:
                _drop_temp(bak)
                print(f"🔧 {gen:40s} {dt:5.1f}s  有漂移 ⇒ **已保留重跑结果**（--fix）")
            elif auto and not no_auto:
                # 🔁 2026-10-26（主人 m01476 裁定）：**源变即重跑**。
                #    生成器刚以裸 argv 重跑过 ⇒ 产物已是「源的最新投影」，保留它并判自愈成功，
                #    ⛔ 不再「还原后报红、等人手工重跑」（那样任何在途改源都会恒红）。
                #    牙还在：生成器崩溃走上面 crashed 分支、超时走上面超时分支，两路都不受此影响。
                _drop_temp(bak)
                healed = True
                regened.append((gen, out))
                _rec = _bump_ledger(gen, out)
                print(f"🔁 {gen:40s} {dt:5.1f}s  有漂移 ⇒ **源变即重跑，已自愈**"
                      f"（账本累计第 {_rec.get('count')} 次）")
            else:
                shutil.copyfile(bak, out)   # 还原，探测不留痕
                _drop_temp(bak)
                print(f"❌ {gen:40s} {dt:5.1f}s  ⚠️ 产物漂移（已还原）⇒ 请重跑生成器"
                      f"（有一条命令即闭环，⛔ 不必等原改动者）")
            if not healed:
                drifted.append((gen, out, g.get("desc", "")))
        else:
            _drop_temp(bak)
            print(f"✅ {gen:40s} {dt:5.1f}s  无漂移")

    print("=" * 96)
    n_ok = (len(gens) - len(drifted) - len(missing) - len(skipped)
            - len(crashed) - len(regened) - len(empty) - len(transient)
            - len(env_unmet))
    print(f"✅ 无漂移 {n_ok}   🔁 自动重跑 {len(regened)}   "
          f"❌ 有漂移 {len(drifted)}   💥 生成器崩溃 {len(crashed)}"
          f"   ⚠️ 产物缺失 {len(missing)}   ⚠️ 产物为空 {len(empty)}"
          f"   🟡 ENV {len(env_unmet)}   ⏭️ 跳过 {len(skipped)}")
    if transient:
        print(f"   🔄 瞬时漂移重测通过 {len(transient)}（⛔ 既不算绿也不算红，见下）")
        print()
        print("🔄 以下产物**第一次判漂移、隔 %.1fs 重测后通过**（疑似另一个会话正在写）："
              % retest_delay)
        print("   ⓘ 这不是「无漂移」——第一次确实读到过不一致；也不是红灯——重测已稳定。")
        print("     ⛔ 别把它当「门禁失效」：它恰恰说明本器能区分「瞬时中间态」与「真漂移」。")
        for gen, out in transient:
            print(f"   {gen}")
            print(f"      产物: {out}")
        print()

    if crashed:
        print()
        print("💥 以下生成器**非零退出**（产物已还原，状态不明 ⇒ 不能当无漂移）：")
        for gen, out, rc, tail in crashed:
            print(f"   {gen}  rc={rc}")
            print(f"      产物: {out}")
            print(f"      末行: {tail[:160]}")
            _attr(gen)
        print()
        print("⇒ 修复：单独跑该生成器看完整报错；⛔ 别用 --fix（它会把未完成的产物当结果保留）。")
        return 1

    if drifted:
        print()
        print("❌ 以下生成物与源不一致（源已改，产物未重跑）：")
        # 🔴 2026-11-01（判据 36ar）：这段是 A 方案的全部目的 ——
        #    「产物漂移」与「代码有 bug」是两件事：产物只是源的最新投影，重跑即闭环，
        #    ⛔ 不需要任何人去改代码，也⛔ 不需要等「原改动者」回来。
        #    实测代价：没人说这句话时，每个会话都把这条当「别人的锅」绕过 ⇒ 挂了 8 天。
        print("   ⓘ 本清单每一项**只需要重跑生成器**即闭环；⛔ 不必等原改动者，也⛔ 不用改任何代码。")
        print("     下面「↳ 最近改动」＝该生成器**代码**上次被谁碰过，⛔ 不是本项的责任归属。")
        for gen, out, desc in drifted:
            print(f"   {gen}")
            print(f"      产物: {out}")
            print(f"      用途: {desc}")
            _attr(gen)
        print()
        if fix:
            print("🔧 已用 --fix 保留重跑结果 ⇒ 记得 git add 这些产物并提交。")
        else:
            print("⇒ 修复：`python tools/check_gen_drift.py --fix`（或手工重跑各生成器）"
                  "——一条命令的事，⛔ 不属于任何人的未完成工作。")
        return 1

    if regened:
        print()
        print("🔁 以下生成物已按「源变即重跑」自动更新（登记 auto_regen）：")
        for gen, out in regened:
            print(f"   {gen}  →  {out}")
        print("   ⇒ 记得 git add 这些产物（本轮产物已被改写，不是脏改动）。")

    if empty:
        print()
        print("❌ 以下生成物**存在但为 0 字节**：")
        print("   ⓘ 空产物不是「缺失」——文件在，但里面没有可比对的内容 ⇒")
        print("     md5 前后恒等、`--check` 报「幂等自检一致」⇒ **本器会假绿**（判据 35lt·补7）。")
        for gen, out in empty:
            print(f"   {gen}")
            print(f"      产物: {out}")
            _attr(gen)
        print()
        print("⇒ 修复：重跑该生成器，并**当场核对字节数**（`os.path.getsize` 是否回到预期值）；"
              "⛔ 别只看一眼「无漂移」就当没事。")
        return 1

    if missing:
        print()
        print("⚠️ 产物缺失（生成器可能从未跑过）：")
        for gen in missing:
            print(f"   {gen}")
        return 1

    # 🔴 判据 36bp：ENV 是「环境不满足」，不是违规（35st）⇒ 单列明细、返回 rc=3，
    #   由 `checkers.json` 的 `env_rc:[3]` 交给 runner 判 ENV（⛔ 不计 FAIL、⛔ 不拦退出码）。
    #   ⛔ 绝不返回 0：那会把「这条生成器根本没参与漂移判定」伪装成「已验证无漂移」＝假绿。
    if env_unmet:
        print()
        print("🟡 以下生成器的 `--check` 因**运行环境缺依赖而崩溃**，未参与漂移判定（ENV，非违规）：")
        print("   ⓘ 这些产物**没有被改写**；⛔ 别用 --fix（会用同一个缺依赖解释器裸跑）。")
        print("   ✅ 正解＝换装了 requirements.txt 依赖的解释器复跑本器")
        print("      （`python tools/check_deps.py` 看哪个 python 有库；判据 35st／36bp）。")
        for gen, out, msg in env_unmet:
            print(f"   {gen}")
            print(f"      产物: {out}")
            print(f"      崩溃: {msg[:160]}")
        return 3

    print("✅ 全部生成物与源一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
