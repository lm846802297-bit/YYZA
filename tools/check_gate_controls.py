#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_gate_controls.py —— 第 89 条门禁：**全部登记门禁 ↔ 阳性对照 覆盖元门禁**（判据 35dh④／35ek／35fg②／35je）

🔴 为什么需要它：
   判据 35dh④ 要求「每条判据都要阳性对照」，35ek 记载「检查器聚合计数漏 `if o` ＝恒绿，
   **只有阳性对照能抓**」。但本项目实测（2026-10-12）：89 条登记检查器里 62 条标 `gate`，
   其中 38 条**没有任何** `ctrl_*` 对照 ⇒ 没人能证明它们红得起来；另有 2 条登记 note
   **自称**「已做阳性对照」而脚本早已删除 ⇒ 回归时跑不了。
   ⇒ 本器把「缺口」变成**每次回归可见的红灯**，一时不补的缺口必须写成
   **白名单＋理由**（判据 35ei：清单类判据 ⛔ 勿硬编码掩盖覆盖面）。

核：
    ① 登记为 gate 的条目数（覆盖全表；分支族单列，预期 ≥20）
    ② 每条 gate 都有可跑的对照（命名：`check_x.py → ctrl_x.py`；无 `check_` 前缀则
       去掉前导 `_`，如 `_verify_progress_doc.py → ctrl_verify_progress_doc.py`）
    ③ 白名单条目必须**确实缺对照**（防「过期白名单」＝把已补齐的缺口继续豁免）＋理由 ≥20 字
    ④ 对照件静态健全：≥800 B、正文里写明其门禁文件名、含 `sys.exit(`
    ⑤ **实跑全部对照**，要求 rc=0（`--static` 可只做静态核）；
      失败**当场留证据＋分类**（safe-delete 护栏拦截／基线脏／真失效，判据 35je）；
      ⭐ 2026-10-17 判据 35lr：**两阶段实跑**——沙箱对照有界并行（`--jobs N`，默认 16；
      `--jobs 1`＝纯串行排查路径）→ 真实写入对照（`UNSAFE_REAL_WRITERS` 表）串行独占；
      ⚠️ 2026-10-25 已知环境限制：桌面端 deletions guard 按**文件数**计费
        （每文件 ≈30ms socket 往返）⇒ 本器 ⑤ 段会过载或超时，属环境而非代码（判据 35tw）；
      输出按 covered 原序缓冲打印（与串行版逐行一致，可 diff 对账）
    ⑥ 本器自证（别名解析／命名规则／白名单新鲜与过期可检出）
    ⑦ **每条 gate 自己都必须能红**：源码里要有 `sys.exit(`／`SystemExit(`
       （2026-10-12 m06545 加：`check_clues.py` 此前**跑完就正常结束** ⇒ rc 恒 0、
       红旗只印在 stdout ⇒ `run_checks.py` 汇总里永远看不见；这不是「对照」问题，
       而是**门禁本身不可失败**）
    ⑧ 真实写入对照表健全（`UNSAFE_REAL_WRITERS` 条目存在且已覆盖；新增「写真实仓库」
       对照必须同步登记进该表，否则并行化会把它变成假红源·判据 35lr）
    ⑨ 候选语义门的对照件「基线三态」对齐（判据 35mi，2026-10-17）：
       被检器 rc 有三态语义（0＝通过／`review_rc`＝候选／N＝违规）。门禁若登记了
       `review_rc`，其**基线态就可能 rc≠0** ⇒ 对照件仍用默认 `base_rc=0` 时，一有候选
       就判「基线不干净」⇒ **元门禁被候选打死**（2026-10-17 实测：`ctrl_lessons_compliance.py`
       令整套门禁永红）。⇒ 候选语义门的对照件必须显式 `base_rc=None`，且**另有基线侧验证**
       （`expect=`／`base_expect=`／`mut_rc_delta=` 之一，⛔ 防「不看基线＝恒绿」）。
       纯静态扫描（复用 ④ 已读源码，⛔ 不 spawn）⇒ 零额外耗时（主人 2026-10-17 要求）。

退出码：0＝通过 ｜ 1＝有 FAIL
"""
import ast
import io
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

try:  # 判据 35uz：门禁器⛔ 硬依赖兄弟模块——对照沙箱只镜像脚本、不镜像 wb_io
    import wb_io
except Exception:  # pragma: no cover —— 沙箱内降级：只读账本、不写
    wb_io = None
try:  # 判据 35lt·补5·补4（2026-11-03 · 主人 m06671①）：⑤a 要先判「是不是并行改脏」
    import gate_inflight as _gi
except Exception:  # pragma: no cover —— 拿不到就退化为「不判并行改脏」（保持原分类）
    _gi = None
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NL = chr(10)  # 判据 35vi：本文件拼多行文本一律用它，⛔ 不写转义换行
TOOLS = os.path.join(ROOT, "tools")
PY = sys.executable

# 命名不规则的对照（门禁 → 对照）
# ⚠️ 这张表**不是笔误登记表**，是「对照件的通用名被第一个占用」的登记表：
#   `check_branch_d3_morning.py` 与其对照 `ctrl_branch_d3.py` 是**同一提交**（53cf955e·10-11）
#   一起入库的——当时 d3 只有「morning」这一条，对照件直接拿了不带后缀的通用名
#   `ctrl_branch_d3.py`（其 docstring L3 明写它是 `check_branch_d3_morning.py` 的对照）。
#   后来才补的 `check_branch_d3_deadlock.py`／`check_branch_d3_mitsue.py` 走了
#   标准命名（同提交 8c0905a5／1507a0a3）⇒ 反而让这条例外显眼。
# ⛔ 别把 `ctrl_branch_d3.py` 改名成 `ctrl_branch_d3_morning.py`「图整齐」——
#   那会让 ⑧ 表（UNSAFE_REAL_WRITERS）与 ⑨ 基线豁免里的既有条目全部错位；
#   真要统一命名，必须**同时**改 ⑧／⑨ 两张表并复跑 `--static`。
# 🔑 判据（可复用）：新增对照件**一律**用 `ctrl_<去 check_ 前缀的同名>`，
#   ⛔ 别再往这张表里加条目——每加一条，就多一处「看代码会以为是笔误」的暗坑。
ALIAS = {
    "check_branch_d3_morning.py": "ctrl_branch_d3.py",
    # 🔴 2026-10-28 补：`_verify_*` 族的 ctrl 命名**历史上没带 `verify_`**。
    #   `ctrl_for()` 的规则是「去掉 `check_`/`_` 前缀再拼 `ctrl_`」⇒ 对
    #   `_verify_occupancy_boundary.py` 会推成 `ctrl_verify_occupancy_boundary.py`，
    #   而实际文件叫 `ctrl_occupancy_boundary.py` ⇒ 元门禁 ② 报「未覆盖」。
    #   ⚠️ 这不是「对照件缺失」（该 ctrl 存在且能跑、`--static` 前单独跑 rc=0
    #     「原版全绿 · 三种坏版本逐一被检出」），纯粹是**命名对不上号**。
    #   ⛔ 也试过把 ctrl 改名成推导名 —— 被运行时拒绝（文件与聊天引用绑定，不可移动）
    #     ⇒ 走 ALIAS 是本例唯一可行的正解。**这条是既有文件的历史命名，不是新增违规**；
    #     新增对照件仍须遵守上面「一律用 ctrl_<去前缀同名>」的约定。
    "_verify_occupancy_boundary.py": "ctrl_occupancy_boundary.py",
}

# 一时不补的缺口：必须写明理由（≥20 字）；条目若已补齐 ⇒ FAIL（过期白名单）
WHITELIST = {
    # 由本批体检结果填入（⛔ 每条都要有实测证据，见 checkers.json note）
}

# 允许「没有退出码」的 gate（须写明理由 ≥20 字；补齐后仍在 ⇒ FAIL）
WHITELIST_NOEXIT = {
    # 由本批体检结果填入；目标＝空
}

# ── ⑨ 基线态豁免（判据 35mi）─────────────────────────────────────────────
# 已登记 `review_rc`（候选语义）但对照件仍靠默认 `base_rc=0` 的**存量**对照：
# ⚠️ 它们此刻全绿只因「这一刻没有候选」；一旦候选出现即假红并打死元门禁。
# ⇒ 每条须写明理由（≥20 字）；**修好后必须删除本条目**（⑨ 有「过期豁免」检查）。
WHITELIST_BASELINE = {}  # ✅ 2026-10-17 已清零（判据 35mi：11 条存量豁免全部改为差分式；⛔ 新缺口必须当场修，⛔ 不许再挂豁免）

# ── 真实写入对照（🔴 并行化安全边界·判据 35lr）─────────────────────────────
# 这些对照会**直接改写真实仓库文件**（改前快照 → 改后还原），⛔ 绝不可与其他对照并发：
# 并发窗口内其他对照可能读到「半写状态」的真实 .rpy ⇒ 双向假红（或更糟：互相覆盖还原）。
# ⇒ 本器两阶段实跑：① 沙箱对照有界并行 ② 这表里的对照**串行独占**。
# ⛔ 新增「写真实仓库路径」的对照必须同步登记进本表（⑧ 项自检会核对存在性与覆盖性）。
UNSAFE_REAL_WRITERS = {
    "ctrl_bad_end_handling.py",       # wr() 回写 YYZA/game 下 9 个真实剧本文件
    "ctrl_branch_rejoin_logic.py",    # 改写 YYZA/game/script/ch3_branch_rejoin.rpy
    "ctrl_draft_history_marks.py",    # 改写草稿标记文件（design/script/重写草案/*.md）
}
# ⚠️ 另有两个**真实写入**对照——`ctrl_mainline_invented_dialogue.py`、
#    `ctrl_mainline_narration_facts.py`（改写主线文件，含 os.remove(NOHU) 还原）——
#    但登记为 `kind: "screen"`（checkers.json:964/:986），⑤ 只实跑 gate 对照
#    ⇒ 从不进 covered、不受本表约束（由 run_checks.py 以筛查器身份串行跑）。
#    ⛔ 若日后改登记为 gate，必须同步移进本表。

# ── ⑩ 射程自检锚点（判据 35ny：0 违规 ≠ 扫了 0 个文件）─────────────────────
# ②③⑧⑨ 全部从 `reg` 里的 gate 清单推导：如果 `checkers.json` 被截断／结构被破坏，
#   它们会**跟着一起萎缩** ⇒ 元门禁恒绿但射程萎缩（35ny 族的「元门禁自己没有自检」漏检）。
# ⇒ 本器必须有自己的射程自检，跟 `check_argv_help_guard.py` 的三道闸同族。
# 锚点＝按类别挑一批稳定 gate（⛔ 剔掉随用随删的一次性件），任一不在登记表即红。
# 数字会漂（加新器就变），⛔ 别当固定值引用；门槛 60 留足余量，同时「掉了一大半」仍会红。
ANCHOR_GATES = {
    "check_branch_d3_morning.py":   "分支族",  # ALIAS 别名解析锚点
    "check_action_endings.py":      "结局族",
    "check_style_prose.py":         "文风族",
    "check_kanban_dupnum.py":       "看板族",
    "check_nohu_dlc.py":            "DLC族",
    "check_clues.py":               "线索族",
    "check_displayable_refs.py":    "UI引用族",
    "check_eol_corruption.py":      "行尾族",
    "check_gate_controls.py":       "元门禁",  # 本器自身
    "check_gen_drift.py":           "生成器漂移族",
    "check_glyph_coverage.py":      "字形族",
    "check_lint.py":                "RenPy lint",
    "check_memory_ids.py":          "记忆族",
    "check_rpy.py":                 "rpy族",
    "check_skill_meta.py":          "skill族",
    "check_write_guard.py":         "写盘族",
    "verify_agents_inject.py":      "AGENTS注入族",
}
# 未分类兜底标签（锚点表是 dict 但缺 key／调用方传 set/list 时用）
_ANCHOR_UNLABELED = "未分类"
# 射程下限：登记为 gate 的条目数。当前 84 ⇒ 门槛取 60（与 ① 项阈值一致，
#   但这里是**自检口径**——⛔ 两者不可混用，防「①过了但清单本身被削」漏检）。
MIN_GATES = 60

C = []


GUARD_OVERLOAD_MARK = "retention scan incomplete"


def _is_guard_overload(out):
    """⚠️ 严格判定：是否**仅**因 deletions guard 服务过载而失败（判据 35tw 推论 4）。

    为什么要这么严（2026-10-28 实证）：
      实测 4 个并发失败的对照件**逐个单跑**，3 个 rc=0（纯抖动），
      但 `ctrl_art_backup_dirs.py` rc=1 且 **guard 报错数为 0** —— 那是**真缺陷**
      （①②③ 三项全 FAIL）。若这里只看「有没有出现过 CHAT_REFERENCE_PROTECTED」
      或干脆「一律判 ENV」，就会把这条真缺陷一起掩盖掉。

    ⇒ 判定三条，缺一不可：
      ① 输出里必须出现 `retention scan incomplete`（服务级过载的**专属**文本）；
      ② ⛔ 不得出现 `cannot check retention for`（路径级拒绝＝真缺陷，见 35tw 正条）；
      ③ ⛔ 不得出现「对照不成立」/`RESULT: FAIL` 这类**结论性**失败标记
         —— 有它说明对照真的判了不成立，与 guard 无关。
    """
    if GUARD_OVERLOAD_MARK not in out:
        return False
    if "cannot check retention for" in out:
        return False
    for _bad in ("对照不成立", "RESULT: FAIL"):
        if _bad in out:
            return False
    return True


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


def missing_cleanup_provider(src):
    """判据 35vh：源码调 `cleanup_safe()` 但模块级没有来源 ⇒ 返回 True（缺导入）。

    ⛔ 必须用 AST：`ctrl_ctrl_mirror_fit.py` 的夹具字符串里就写着
       `from safe_rmtree import cleanup_safe`（喂给被测门禁的假源码）⇒ grep／文本匹配
       会把「没导入」看成「已导入」（实测假阴性）。
    · 只认模块级（`tree.body`）的 def／ImportFrom／Import；语法坏不归本项判（返回 False）。
    """
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return False
    called = any(isinstance(x, ast.Call) and isinstance(x.func, ast.Name)
                 and x.func.id == 'cleanup_safe' for x in ast.walk(tree))
    if not called:
        return False
    def _provides(stmts):
        """模块作用域内（含 try/if/with 的体）是否提供了 cleanup_safe。"""
        for node in stmts:
            if isinstance(node, ast.FunctionDef) and node.name == "cleanup_safe":
                return True
            if isinstance(node, ast.ImportFrom) and any(a.name == "cleanup_safe" for a in node.names):
                return True
            if isinstance(node, ast.Import) and any("safe_rmtree" in a.name for a in node.names):
                return True
            if isinstance(node, (ast.Try, ast.If, ast.With)):
                if _provides(node.body) or _provides(getattr(node, "orelse", [])):
                    return True
                if _provides(getattr(node, "finalbody", [])):
                    return True
                for h in getattr(node, "handlers", []) or []:
                    if _provides(h.body):
                        return True
        return False

    return not _provides(tree.body)


def ctrl_for(gate):
    if gate in ALIAS:
        return ALIAS[gate]
    stem = gate[:-3] if gate.endswith(".py") else gate
    if stem.startswith("check_"):
        stem = stem[len("check_"):]
    elif stem.startswith("_"):
        stem = stem[1:]
    return "ctrl_" + stem + ".py"


def can_fail(src):
    """门禁源码能否以非 0 退出码报错（判据 35fg⑦）。"""
    return ("sys.exit(" in src) or ("SystemExit(" in src)


def is_skipped_dirty(rc, out):
    """对照件的**第三态**：rc=2 ＋ 输出含 SKIPPED（判据 35vd）。

    ＝「基线被外部改动弄脏 ⇒ rc 判定跳过，只验注入敏感性是否仍成立」。
    ⛔ 与「放水」的区别：rc=1（注入抓不到/对照不成立）不在此列，照样判红。
    """
    return rc == 2 and "SKIPPED" in (out or "")


# 判据 35lt·补5（2026-11-02 · 主人 m04543 ①）：⑤ **拆两级**。
#   ⑤a（硬判 FAIL）＝对照件**自身缺陷**：
#      「对照不成立」（注入没被抓到 ⇒ 对照真失效候选）／Traceback／ModuleNotFoundError／
#      `No module named`（缺依赖导不进来）／沙箱无法清理／**未分类**
#      —— 最后一项是 fail-closed（判据 35jf）：判不出原因就不许放软，
#      否则「🔴 红但不知道为什么」会被悄悄归到在途里消失。
#   ⑤b（软汇总 REVIEW）＝其余红对照：基线脏（判据 35vd 的瞬时写脏）／SKIPPED／
#      safe-delete 守卫过载 ⇒ 逐件点名 ＋ 单跑门禁本体的指引，**不拦退出码**。
#   为什么必须拆：第十九轮 closeout 的唯一 FAIL 就是 ⑤ —— 6 个**他人域**对照红
#      被整批算进来，门禁作者（我）被拦在收尾外；而其中真正需要修的是另一批。
# 判据 35lt·补5·补2·补2（2026-11-02 · 主人 m06048②）：**唯一的一份软名单真源**。
#   原先 `_SOFT_ONLY_PATTERNS`（tuple）与 `_SOFT_REASONS`（dict）各写一份 ⇒ 加一条
#   软原因要改两处；漏一处就静默漂移（dict 缺键只退化成原串，tuple 漏键则整族不软）。
#   现在只维护**这一张 dict**（pattern → 人话说明），`_SOFT_ONLY_PATTERNS` 由它生成 ⇒
#   ⛔ 加软原因只改这里一处。（前面 ⑤a/⑤b 拆两级的说明不变。）
_SOFT_REASONS = {
    "基线不干净": "基线不干净（疑似并行会话写脏·调用层瞬时·判据 35vd）",
    "SKIPPED": "SKIPPED（在途或环境原因·判据 35vd）",
    "SAFE_DELETE_BULK_CONFIRM_REQUIRED":
        "safe-delete 批量守卫拦截（沙箱收尾 rmtree 被打死·判据 35je）",
    "SAFE_DELETE_FAIL_CLOSED": "safe-delete fail-closed",
    "SAFE_DELETE_BULK_GUARD_ERROR": "safe-delete 守卫自身错误",
}
_SOFT_ONLY_PATTERNS = tuple(_SOFT_REASONS)


def is_control_defect(out):
    """⑤a／⑤b 的分档器：红对照的输出是不是**对照件自身缺陷**。

    返回 `(is_defect, 分类说明)`；`is_defect=True` ⇒ ⑤a 硬判 FAIL。
    ⛔ 判不出 ⇒ `True`（fail-closed，判据 35jf）。
    """
    o = out or ""
    if "对照不成立" in o:
        return True, "对照不成立（注入没被抓到 ⇒ 对照真失效候选）"
    if "Traceback" in o:
        return True, "对照件崩溃（Traceback）"
    if "ModuleNotFoundError" in o or "No module named" in o:
        return True, "对照件缺依赖／导入失败（ModuleNotFoundError）"
    if "沙箱无法清理" in o:
        return True, "沙箱无法清理"
    if "锚点在沙箱副本命中 0 次" in o:
        # 判据 35lt·补5·补（2026-11-02 · 主人 m05351⑤）：原先落到「未分类」⇒ 只能归到
        # 「非对照件自身缺陷」。实测 `ctrl_report_index.py` 就是这一型：控制件往沙箱副本
        # 里注入锚点，锚点没命中 —— 要么镜像不全、要么锚点在正本里已漂移。两者都是
        # **对照件自己的 expectation 与现实不符** ⇒ 仍判硬（fail-closed），但分类说清原因。
        return True, "锚点在沙箱副本命中 0 次（镜像不全或锚点已漂移 ⇒ 对照件自身缺陷候选）"
    if "合法写法被打回" in o or "新口径过严" in o:
        # 判据 35lt·补5·补3（2026-11-03 · 主人 m06671①）：对照件的**阳性断言**被打回。
        # 但打回的根因是「断言假设的基线在镜像沙箱里不成立」，不是门禁新口径真的过严：
        # 实测 `ctrl_memory_ids.py` ⓸ 断言「注入 `### 35ex 补二` 后输出必须**零**真重复」，
        # 而真实 `MEMORY_DETAIL.md` 基线本身就含他人在途的 `35me ×2`／`35ug ×4`
        # ⇒ 该断言**恒假**（判据 35ca 恒真类）⇒ 对照件自身缺陷（断言假设过期）。
        # ⛔ 判硬（fail-closed）：归该对照件的作者复核假设，不是门禁作者。
        return True, "对照件基线假设过期（阳性断言被基线噪声击穿 ⇒ 归该对照件的作者复核假设）"
    for p in _SOFT_ONLY_PATTERNS:
        if p in o:
            return False, _SOFT_REASONS.get(p, p)
    return True, "未分类（⛔ fail-closed 判硬）"


def classify_control_defect(out, rel=None, gi=None):
    """⑤a 的**二级**分类器：先按对照输出分档，再判「是不是并行改脏」。

    判据 35lt·补5·补4（2026-11-03 · 主人 m06671①）：⑤a 的红对照里有一种与对照件无关 ——
    对照件自己（或它的门禁本体）在镜像沙箱里被**并行会话的未提交改动**影响。
    `is_control_defect()` 只读输出 ⇒ 这类会被判成「对照件自身缺陷」而**误归因**。

    判据（⛔ 只在能拿到 in-flight helper 时判）：
      · `gi.inflight_state(rel) == "inflight"`（未提交 且 mtime ≤ 窗口）⇒ 判**并行改脏**；
      · 拿不到 helper／`rel` 为空／非 inflight ⇒ **原分类不动**（不猜、不加戏）。
    ⛔ 判硬（fail-closed）不放宽：分类只是让 📌 归属落到正确的人（改动者），
        `is_defect` 仍为 True ⇒ ⑤a 继续拦。

    返回 `(is_defect, 分类说明)`。
    """
    _is_def, _why = is_control_defect(out)
    if _is_def and rel and gi is not None:
        try:
            if gi.inflight_state(rel) == "inflight":
                return True, ("并行改脏（对照件在途有未提交改动 ⇒ 归该文件的改动者；"
                              "对照红不是对照件缺陷）")
        except Exception:  # pragma: no cover —— 查询失败就不判（保持原分类）
            pass
    return _is_def, _why


def census_candidates():
    """⑤a 归属名单的**静态**交叉参考：`check_ctrl_mirror_census.census()` 的「待查」名单。

    判据 35lt·补6（2026-11-02 · 主人 m05170 ④）：⑤a 的 📌 归属行顺带告诉人
    「这个对照是不是也在 census 的待查名单里」——红灯归谁、census 怎么看，一次看全。

    ⛔ 只取**静态**名单（`census()` 不吃 `--run` 的实跑过滤）：实跑要跑 8 个对照、
    每个最长 240s，塞进元门禁里会把它自己拖死。要「真缺陷」结论就跑
    `python tools/check_ctrl_mirror_census.py --run`（判据 35vm）。
    拿不到（依赖缺失／解析坏了）⇒ 返回空集，⛔ 别让交叉参考把门禁打死。
    """
    try:
        import importlib.util as _ilu
        _p = os.path.join(ROOT, "tools", "check_ctrl_mirror_census.py")
        _spec = _ilu.spec_from_file_location("_census_probe", _p)
        _m = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_m)
        _buf = io.StringIO()
        _old = sys.stdout
        sys.stdout = _buf
        try:
            _rc, _rows = _m.census(verbose=False)
        finally:
            sys.stdout = _old
        return {os.path.basename(r["ctrl"]) for r in _rows}
    except Exception:                      # noqa: BLE001
        return set()


def census_defect_names(out):
    """从 `check_ctrl_mirror_census.py --run` 的输出里抽**实跑红**的对照件名（纯函数）。

    `empirical()` 的打印格式是 `"   %s %-38s rc=%-3s %s"`（mark 在前）⇒ 只认含 `🔴`
    的行、取**第一个** `.py` 结尾的 token（⛔ 别把结论里的 `.py` 也数进去）。
    抽不到 ⇒ 空集。
    """
    bad = set()
    for ln in (out or "").splitlines():
        if "🔴" not in ln:
            continue
        for tok in ln.split():
            if tok.endswith(".py"):
                bad.add(tok)
                break
    return bad


_CENSUS_DEFECT_CACHE = None
_CENSUS_DEFECT_CACHE_KEY = None


def census_defects(names=None):
    """⑤a 归属名单的**实跑**交叉参考：`check_ctrl_mirror_census.py --run` 的「真缺陷」名单。

    判据 35lt·补9（2026-11-02 · 主人 m05351②）：`census_candidates()` 只告诉你
    「这个对照在**静态待查**清单里」；要「是不是**真缺陷**」必须过实跑过滤（判据 35vm）。
    两者混起来会把「待查」当成「已确认缺陷」⇒ 归因虚高。

    判据 35lt·补9·补（2026-11-02 · 主人 m06202①）：`names` 给定时，子进程加 `--only`
    **只实跑这些对照**（实测全量 `--run` 约 25s，而 ⑤a 只需要「红 ∩ 候选」那几个，
    其中多数秒绿）⇒ 5s 量级。`names` 为空时维持全量 `--run`（向后兼容）。

    ⛔ **只在 ⑤a 有红时才跑**（本函数只在 `if _hard_bad:` 块里被调）。
    结果在**单进程内缓存**（模块级 `_CENSUS_DEFECT_CACHE`，**按 `names` 分键**）：
    ⛔ **不落盘** —— 落盘会引入「台账过期却仍被当成结论」的新问题（判据 35lt·补7 的假绿族）。
    拿不到（依赖缺失／超时／解析坏了）⇒ 返回空集，⛔ 别让交叉参考把门禁打死。
    抽名字的逻辑单独放在纯函数 `census_defect_names()` 里 —— `ctrl_gate_controls.py`
    用它做**注入式对照**（判据 35u），⛔ 别把解析糊在子进程调用里，否则没法注入。
    """
    global _CENSUS_DEFECT_CACHE, _CENSUS_DEFECT_CACHE_KEY
    _key = frozenset(names) if names else None
    if _CENSUS_DEFECT_CACHE is not None and _CENSUS_DEFECT_CACHE_KEY == _key:
        return _CENSUS_DEFECT_CACHE
    bad = set()
    try:
        _env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        _cmd = [sys.executable, os.path.join(ROOT, "tools", "check_ctrl_mirror_census.py"), "--run"]
        if names:
            _cmd += ["--only", ",".join(sorted(names))]
        _p = subprocess.run(_cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=300, env=_env)
        _out = (_p.stdout or "") + (_p.stderr or "")
        bad = census_defect_names(_out)
    except Exception:                      # noqa: BLE001
        bad = set()
    _CENSUS_DEFECT_CACHE = bad
    _CENSUS_DEFECT_CACHE_KEY = _key
    return bad


def census_defects_from_results(results, candidates, red_names):
    """⑤a 交叉参考的**零成本**路径：从 ⑤ 已收集的对照结果里算「真缺陷」名单。

    判据 35lt·补9·补（2026-11-02 · 主人 m05170①）：census 的「真缺陷」口径就是
    判据 35vm 的「实跑 rc≠0」。而这条交叉参考要回答的只有一件事——「⑤a 里那些红对照，
    有没有落在 census 候选里、且实跑确实红」⇒ ⛔ 只需要**这些**对照的 rc，
    不必为了这句话再起一个子进程把 8 个候选重跑一遍（实测 `--run` 约 25s）。

    ⛔ 需要的对照**不在 `results` 里**（例如其门禁未登记为 gate）⇒ 返回 `None`，
    让调用方回落到 `census_defects()`（子进程实跑）—— 猜 ＝ 假绿（判据 35u）。
    ⛔ `red_names` 与候选无交集 ⇒ 返回空集（这是**合法答案**，不是「拿不到」）。
    纯函数：无 I/O、无全局副作用 ⇒ `ctrl_gate_controls.py` 可注入对照。
    """
    if not results or not candidates:
        return None
    _by_name = {}
    for _cf, _res in results.items():
        _by_name.setdefault(os.path.basename(_cf), _res)
    need = {n for n in red_names if n in candidates}
    if not need:
        return set()
    if not need <= set(_by_name):
        return None
    return {n for n in need if _by_name[n][1] != 0}


def strip_comments(src):
    """剔文档串与行注释——⛔ 只信代码：注释里写 `base_rc=None` 不算声明（判据 35mi）。"""
    src = re.sub(r'""".*?"""', "", src, flags=re.S)
    src = re.sub(r"\'\'\'.*?\'\'\'", "", src, flags=re.S)
    return "\n".join(l.split("#")[0] for l in src.split("\n"))


def _label_of(anchors, name):
    """锚点类别标签：非 dict（旧喂法 set/list）或缺 key ⇒ 「未分类」——⛔ 不假装知道。"""
    if isinstance(anchors, dict):
        return anchors.get(name, _ANCHOR_UNLABELED)
    return _ANCHOR_UNLABELED


def self_check(n_gates, gate_names, is_real_repo, anchors=None,
               min_gates=None):
    """⑩ 射程自检（判据 35ny：0 违规 ≠ 扫了 0 个文件）。

    ⛔ 纯函数：无 I/O、无 argv、无全局副作用 —— 阳性对照 `ctrl_gate_controls.py`
       的白盒 `check_self_check_logic()` 直接喂参数测它。
    · gate 清单从 `checkers.json` 读 ⇒ 若清单被截断/破坏，②③⑧⑨ 会**跟着一起萎缩**，
      这正是「元门禁自己没有自检」的漏检：本器必须自己确认自己的射程下限。
    · `n_gates`＝登记 kind=gate 的条目数；`gate_names`＝gate 文件名字符串集合。
    · `is_real_repo`＝只对真实仓库侧生效；`--root` 沙箱侧跳过（沙箱本来就只放样本）。
    · `min_gates` 缺省取模块常量（防被调用方写 0 绕过）。
    返回 (fails, line)：fails 非空 ⇒ 射程被削；line＝机器可读的一行读数。
    """
    if not is_real_repo:
        return [], None
    if anchors is None:
        anchors = ANCHOR_GATES
    if min_gates is None:
        min_gates = MIN_GATES
    fails = []
    if n_gates < min_gates:
        fails.append("gate 数塌到 %d（下限 %d）—— 登记表可能被截断" % (n_gates, min_gates))
    _lost = [a for a in anchors if a not in gate_names]
    if _lost:
        _tagged = ["%s: %s" % (_label_of(anchors, a), a) for a in sorted(_lost)]
        fails.append("锚点 gate 不在登记表 %d 个：%s" % (len(_lost), "、".join(_tagged)))
    line = ("射程自检（判据 35jm 恒绿不可信）：gate %d（≥%d）｜锚点 %d/%d"
            % (n_gates, min_gates,
               len(anchors) - len(_lost), len(anchors)))
    return fails, line


def note_reporters(sources):
    """⑫ 静态判定：这几个 gate 源文件里，哪些会自报事实（含 `NOTE:` 字面）。

    判据 **35vs**（2026-10-27）：`run_checks.py` 摘要只取末两行前 90 字 ⇒ 「普查器跑完了、
    18 对已结案、待查 0」与「这个器一次没出过候选」在摘要里一模一样（都是 `✅ PASS rc=0`）。
    ⇒ 检查器要把「守住了什么」印成 `NOTE: …` 行，汇总侧收进「📝 备注」块。

    本函数＝**静态**近似（只看源文件里出现过 `NOTE:` 字面），⛔ 不实跑；
    目的不是验收某个器一定打了 NOTE，而是把「有多少器在自报」变成一行可核对的覆盖率读数。
    """
    return sorted(k for k, v in (sources or {}).items() if "NOTE:" in (v or ""))


COVERAGE_LEDGER = os.path.join(TOOLS, "note_coverage_stats.json")
COVERAGE_KEEP = 90  # 只留最近 90 天，账本别长成日志


def coverage_trend(records, reporters, total, today):
    """⑫ 读数 → **按天一行**的趋势账本（判据 35vt·补，2026-10-27）。

    返回 `(new_records, prev_reporters, days)`：
      `prev_reporters` ＝ **今天之前**最近一天的 `reporters`（无历史 ⇒ None）；
      `days` ＝ 新账本里的记录条数。
    ⛔ 同一天重复跑只更新当天那行（否则一天跑十次会把趋势压平成噪声）。
    ⛔ 纯函数、无 IO ⇒ 可在 ⑥自证 里用内存样本验（判据 35vi：纯函数才验得动）。
    """
    recs = [dict(r) for r in (records or []) if isinstance(r, dict) and r.get("date")]
    prev = None
    for r in reversed(recs):
        if r.get("date") != today:
            prev = r.get("reporters")
            break
    recs = [r for r in recs if r.get("date") != today]
    recs.append({"date": today, "reporters": int(reporters), "total": int(total)})
    return recs[-COVERAGE_KEEP:], prev, len(recs[-COVERAGE_KEEP:])


def _load_coverage():
    try:
        with io.open(COVERAGE_LEDGER, encoding="utf-8") as f:
            d = json.load(f)
        return d.get("records") or [] if isinstance(d, dict) else []
    except Exception:
        return []


def _save_coverage(recs):
    """写账本。⛔ 失败只返回 False（⛔ 不让元门禁因为「记不了日志」变红）。"""
    if wb_io is None:
        return False
    body = json.dumps({
        "schema": 1,
        "note": "⑫ 自报事实覆盖率趋势（判据 35vs／35vt·补）：按天一行，⛔ 手改无意义，跑元门禁自动更新",
        "records": recs,
    }, ensure_ascii=False, indent=2) + NL
    try:
        wb_io.write_checked(COVERAGE_LEDGER, body, NL, backup_tag="covtrend")
        return True
    except Exception:
        return False


def main():
    static_only = "--static" in sys.argv
    show = "--list" in sys.argv
    # ── 判据 35ss·补3（2026-10-25）：**试过把 ⑤ 段 98 个对照拆给外层 run_checks 并行调度，
    #    机制等价（FAIL 集合与 rc 逐条一致）但墙钟 3/3 不更快 ⇒ **已撤除**，只留本条记录。**
    #    做法回放：本器加 `--emit-controls`（吐去重后清单 sandbox 95／real 3／共 98）＋
    #    `--child-results`（外层跑完注入回来，分类/ck/退出码仍在本器，缺的照旧补跑 ⇒ 不会静默漏跑）；
    #    `run_checks.py` 加 `--flatten-gate-controls`（同一 worker 池）。实测 `--gate-only` 交替 3 对：
    #    base **15.8／15.9／16.7s** ↔ 扁平 **21.5／17.2／37.7s**。
    #    ⭐ 原因：摊进同一个池**没减少超订**——对照自身还起子进程，重活（8.7s／8.8s）始终在关键路径。
    #    ⇒ 与本器 LPT 同族教训：提速只能靠「把各检查器本身改快」，⛔ 别在调度层找收益。
    # 判据 35lr：--jobs N 控制沙箱对照并行度（默认 8＝2026-10-17 实测最优：16 核机
    # 4→8 实测 10.3s→7.1s，8→12 无再增益 ⇒ 临界路径＝最慢对照 5.1s＋真实写入对照串行段；
    # --jobs 1＝纯串行排查路径）。
    # 2026-10-19 复测（主人 m03530「优化门禁时间」）：16 核机 jobs=8 实跑 8.5–9.0s、
    # jobs=16 实跑 7.6–8.2s（连续 4 次稳定 ≈ −1s）⇒ 默认提到 16；jobs=24 无再增益。
    # ⭐ 2026-10-25（判据 35ss·补 · 嵌套并行超订）：本器自己也会 16 worker 跑 98 个
    #   对照，而 run_checks.py 外层还有 16 worker ⇒ 最坏 256 个 python 互抢
    #   （实测全套墙钟 18.9s，而「串行合计/16」理论只有 ~6.2s）。⇒ 允许外层用
    #   `YYZA_INNER_JOBS` 压低本器内部并行度。
    # 🔴🔴 2026-10-25 **默认 16 → 4**（本轮实测，原因与「提速」无关，是**正确性**）：
    #   症状：默认 16 时本器 ⑤ 段 **87 个对照全部 rc=1 崩溃**，报
    #     `PermissionError: CHAT_REFERENCE_PROTECTED: retention scan incomplete for
    #      C:\…\Temp\st_ctrl_有翼之暗开…`
    #   而**逐个单跑全部 rc=0**（`ctrl_memory_ids.py` 单跑「对照全部成立」）。
    #   根因（读运行时注入的 `sitecustomize.py` 才看清）：桌面端给每个 python 进程装了
    #     `sys.addaudithook`，**每一次 `shutil.rmtree` 都要同步请求本地 guard 服务**
    #     （`socket.create_connection(("127.0.0.1", port), timeout=5)` 后发 JSON）——
    #     16 worker × 98 对照 × 每个多次 rmtree ⇒ 打满该服务 ⇒ 回 `retention scan incomplete`。
    #   ⚠️ 关键区分：这**不是**「工作区路径被拒」（那是 `cannot check retention for <工作区>`，
    #     selftest 那次是它）；本次是**临时目录 + 服务过载**，两者报错只差两个词：
    #       `cannot check retention for <path>`      ⇒ 路径级拒绝（改落点能解）
    #       `retention scan incomplete for <path>`    ⇒ 服务级超载（**降并发才能解**）
    #   ⇒ 实测对照（本机，2026-10-25；⚠️ 下面的 `jobs=4 → 0` 已被复测证伪，见后）：
    #       jobs=16 → guard 报错 **87**；jobs=4 → 首测 0，**复测 3/24→15/24→20/24**
    #   ⚠️⚠️ 阈值必须按**多轮分布**看，⛔ 单轮读数（判据 35ra 现场，我连犯两次）：
    #       纯串行（单进程顺序） 0 / 20 = **0%**      ← 唯一稳定安全
    #       线程池 1 路          7 / 144 ≈ **5%**     ← 底噪不为零
    #       线程池 2 路          115 / 144 ≈ **80%**
    #       线程池 4 路          65 / 96 ≈ 68%
    #       线程池 6 路          95 / 96 ≈ 99%
    #     ⇒ 所谓「降并发就好」是错的：**除串行外没有安全区**。
    #   ⚠️ 「按文件数计费」也已修正：固定成本 ≈ 每次 400–650ms（清 1 个文件也要这么多），
    #     文件数只在此基础上叠加（1→342ms／5→426ms／20→921ms／50→1782ms）。
    #   ⇒ 真正的解**已落地**（2026-10-25 第二批）：新增 `tools/safe_rmtree.py`，
    #     把 47 个文件里 72 处裸 `shutil.rmtree` 改为 `cleanup_safe()`（内部重试 4 次）。
    #     实测收敛：崩溃 **37 → 9**、guard 报错 **37 → 4**（jobs=16 同条件）。
    #     关键前提＝**拒绝是瞬时抖动、重试必成**（281 个残留逐项重试全部清空；20/20 带重试成功）。
    #   📌 残余 9 个崩溃只在 `jobs=16` 并发下出现；**逐个单跑 guard 报错全为 0**
    #     （已留证 `.probe_evidence/`，含 `ctrl_bg_visibility` 等 10 件）。
    #     ⇒ 定性＝**环境并发上限**，⛔ 不是代码缺陷，⛔ 也不是「器失效」。
    #   ⇒ 默认值保持 **16**：单跑最优（7.6–8.2s），且在串行/低并发下会自己收敛。
    #     ⛔ 别把 16 改成 2/4 —— 那只会把「过载红」换成「超时红」（jobs=4 实测 790s > TIMEOUT=300s）。
    #   📌 结论（已接受为已知环境限制）：本器在本桌面环境下**无法稳定全绿**；
    #     需要绝对绿灯时请在**未装 guard 的机器**上验收，⛔ 不要为绿灯改本器判据。
    jobs = 16
    _env_jobs = os.environ.get("YYZA_INNER_JOBS", "").strip()
    if _env_jobs:
        try:
            jobs = max(1, int(_env_jobs))
        except ValueError:
            pass
    for _i, _a in enumerate(sys.argv):
        if _a == "--jobs" and _i + 1 < len(sys.argv):
            try:
                jobs = max(1, int(sys.argv[_i + 1]))
            except ValueError:
                pass
        elif _a.startswith("--jobs="):
            try:
                jobs = max(1, int(_a.split("=", 1)[1]))
            except ValueError:
                pass

    cj = os.path.join(TOOLS, "checkers.json")
    reg = json.load(io.open(cj, encoding="utf-8"))["checkers"]
    gates = sorted(c["file"] for c in reg if c.get("kind") == "gate")
    branch = [g for g in gates if g.startswith("check_branch_")]
    ck("①登记为 gate 的条目 ≥60（覆盖全表，非只看分支族）",
       len(gates) >= 60, "n=%d" % len(gates))
    ck("①分支门禁已登记（预期 ≥20）", len(branch) >= 20, "n=%d" % len(branch))

    # ── ⑩ 射程自检（判据 35ny：0 违规 ≠ 扫了 0 个文件）──
    # 本器靠上面 ②③⑧⑨ 从 `reg` 推导，⛔ 但没有任何东西检查「清单本身是不是完整的」。
    # 若 checkers.json 被截断，那些块会**跟着一起萎缩** ⇒ 元门禁恒绿但射程萎缩。
    # ⇒ 锚点 + 下限是机器可读的读数，也是把「覆盖到每个 gate」变成一行可核对的断言。
    # 纯静态，`--static` 下照跑（不依赖实跑对照）。
    _gates_set = set(gates)
    _self_fails, _self_line = self_check(len(gates), _gates_set,
                                         os.path.abspath(TOOLS)
                                         == os.path.join(os.path.abspath(ROOT), "tools"))
    ck("⑩射程自检（判据 35ny）", not _self_fails, " | ".join(_self_fails))
    print(_self_line)

    # ── ⑪ 提示：对照件比登记表新（判据 35vi · 2026-10-27 加）────────────────
    # 症状（2026-10-27 实测）：改了 `ctrl_*.py` 却只跑默认档 ⇒ 元判据 ②③⑧⑨
    #   静默变旧，红/绿都不代表现状（判据 35vi：改对照件必复跑 `--static`）。
    # ⛔ 本段**只提示**：不进 PASS/FAIL、不改退出码（是「该复跑什么」的提醒，不是缺陷）。
    try:
        _reg_m = os.path.getmtime(cj)
        _newer = sorted({
            cf for cf in (ctrl_for(g) for g in gates)
            if cf and os.path.exists(os.path.join(TOOLS, cf))
            and os.path.getmtime(os.path.join(TOOLS, cf)) > _reg_m
        })
        if _newer:
            print("⑪ 提示（判据 35vi）：%d 个对照件比 checkers.json 新 ⇒ 建议复跑 "
                  "`python tools/check_gate_controls.py --static`" % len(_newer))
            for _c in _newer[:8]:
                print("      · %s" % _c)
    except Exception as _e:
        print("⑪ 提示段跳过：%s" % _e)

    # ── ⑫ 提示：有多少 gate 会自报事实（判据 35vs · 2026-10-27 加）─────────────
    # 判据 35vs 要求检查器把「守住了什么」印成 `NOTE:` 行；但「要求」没有读数就等于没人管
    #   ⇒ 本段静态统计「110 个 gate 里 N 个会自报」，把个案变成**可审计的覆盖率**。
    # ⛔ 只提示：不进 PASS/FAIL、不改退出码（自报与否不改变门禁是否有效）。
    try:
        # 口径：**全部登记检查器**（gate ＋ screen），⛔ 不只 gate ——
        #   本轮新加的两处自报（`check_ctrl_mirror_census.py`／`check_mirror_review_stale.py`）
        #   都是 `screen` 档；只统计 gate 会把它们漏掉、读数永远停在 1/110（假低）。
        _all_files = sorted({c["file"] for c in reg if c.get("file")})
        _srcs = {}
        for _g in _all_files:
            _p = os.path.join(TOOLS, _g)
            try:
                with open(_p, encoding="utf-8", errors="replace") as _f:
                    _srcs[_g] = _f.read()
            except OSError:
                pass
        _rep = note_reporters(_srcs)
        _silent = sorted(set(_all_files) - set(_rep))
        if gates:
            print("⑫ 提示（判据 35vs）：%d/%d 个检查器会自报事实（源内含 `NOTE:`）"
                  "⇒ 其余 %d 个在摘要里只留 rc，看不出它守住了什么"
                  % (len(_rep), len(_all_files), len(_silent)))
            if _silent:
                print("      静默（前 8 个）：%s" % "、".join(_silent[:8]))
            # 趋势（判据 35vt·补）：单点分数看不出「自报者在不在增长」
            _today = time.strftime("%Y-%m-%d")
            _recs, _prev, _days = coverage_trend(_load_coverage(), len(_rep),
                                                 len(_all_files), _today)
            _saved = _save_coverage(_recs)
            if _prev is None:
                print("      趋势：首次记录（本日 %d/%d）" % (len(_rep), len(_all_files)))
            else:
                print("      趋势：较上次 %+d（上次 %s ｜ 账本 %d 天）"
                      % (len(_rep) - int(_prev), int(_prev), _days))
            if not _saved:
                print("      ⚠ 趋势账本未写（沙箱无 wb_io 或写失败）⇒ 只影响趋势，不影响判定")
    except Exception as _e:
        print("⑫ 提示段跳过：%s" % _e)

    # ── ②/③ 覆盖 ──
    missing, covered = [], []
    for g in gates:
        cf = ctrl_for(g)
        if os.path.exists(os.path.join(TOOLS, cf)):
            covered.append(g)
        else:
            missing.append(g)
    unlisted = [g for g in missing if g not in WHITELIST]
    ck("②未覆盖且未入白名单＝0", not unlisted, str(unlisted))
    stale = [g for g in WHITELIST if g not in missing]
    ck("③白名单无过期项（已补齐仍在豁免＝红灯）", not stale, str(stale))
    ck("③白名单条目均写明理由（≥20 字）",
       all(len(WHITELIST[g].strip()) >= 20 for g in WHITELIST))
    ck("③覆盖数 ≥ 全表 − 白名单数",
       len(covered) >= len(gates) - len(WHITELIST),
       "covered=%d missing=%d whitelist=%d" % (len(covered), len(missing), len(WHITELIST)))
    if show:
        print("③未覆盖清单（%d）：" % len(missing))
        for g in missing:
            print("   - %s -> %s%s" % (g, ctrl_for(g), "（白名单）" if g in WHITELIST else ""))


    # ── ④ 对照件静态健全 ──
    thin, nomb, noexit = [], [], []
    for g in covered:
        cf = ctrl_for(g)
        p = os.path.join(TOOLS, cf)
        src = io.open(p, encoding="utf-8", errors="replace").read()
        if len(src.encode("utf-8")) < 800:
            thin.append(cf)
        if g not in src:
            nomb.append(cf)
        if "sys.exit(" not in src:
            noexit.append(cf)
    ck("④对照件体积 ≥800 B", not thin, str(thin))
    ck("④对照件正文写明其门禁文件名", not nomb, str(nomb))
    ck("④对照件含 sys.exit(", not noexit, str(noexit))

    # ── ⑦ 门禁自身必须能红（有退出码）──
    can_fail_src = {}
    for g in gates:
        p = os.path.join(TOOLS, g)
        if not os.path.isfile(p):
            can_fail_src[g] = False
            continue
        src = io.open(p, encoding="utf-8", errors="replace").read()
        can_fail_src[g] = can_fail(src)
    no_rc = [g for g in gates if not can_fail_src.get(g) and g not in WHITELIST_NOEXIT]
    ck("⑦每条 gate 都能以非 0 退出码报错（sys.exit／SystemExit）", not no_rc, str(no_rc))
    stale_noexit = [g for g in WHITELIST_NOEXIT if can_fail_src.get(g)]
    ck("⑦无退出码白名单无过期项（已有退出码仍豁免＝红灯）", not stale_noexit, str(stale_noexit))
    ck("⑦无退出码白名单条目均写明理由（≥20 字）",
       all(len(WHITELIST_NOEXIT[g].strip()) >= 20 for g in WHITELIST_NOEXIT))

    # 🔴 2026-10-26（判据 29ey「存在性判据问内容」的收尾）：本行原为
    #    `ck("⑦白名单长度读数", True, "WHITELIST=%d …")` ＝ **条件恒真**，靠
    #    `check_ck_tautology.py` 的例外表 READING_OK 挂着（例外理由自称
    #    「真正的栅栏是同段历史对照」—— 实测**并不存在**那段对照，属自我安慰）。
    #    三张白名单已于 2026-10-17 全部清零（判据 35mi）⇒ 读数可以升级成真判据：
    #    「负债表＝0」就是当前事实，⛔ 不是「读多少都行」。
    #    ⇒ 以后要新增豁免，必须**同时改本行**（diff 里显式可见 ＋ 写理由），
    #      ⛔ 不能静默加一条白名单却仍全绿。
    ck("⑦两张白名单清零（负债表＝0 · 判据 35mm 只许减不许增）",
       not WHITELIST and not WHITELIST_NOEXIT,
       "WHITELIST=%d ｜ WHITELIST_NOEXIT=%d%s"
       % (len(WHITELIST), len(WHITELIST_NOEXIT),
          "" if not WHITELIST and not WHITELIST_NOEXIT
          else "（新增豁免 ⇒ 本行红：先去修门禁本身，别挂豁免）"))

    # ── ⑧ 真实写入对照表健全（判据 35lr）──
    #    表里的条目必须真实存在且确在覆盖内——防表过期（文件改名/删除后表里还留着
    #    ⇒ 该对照会被错误分类或漏跑）。
    _uns_missing = sorted(cf for cf in UNSAFE_REAL_WRITERS
                          if not os.path.exists(os.path.join(TOOLS, cf)))
    _uns_notcovered = sorted(cf for cf in UNSAFE_REAL_WRITERS
                             if cf not in set(ctrl_for(g) for g in covered))
    ck("⑧真实写入对照表条目均存在且已覆盖（新增写实对照须同步登记）",
       not _uns_missing and not _uns_notcovered,
       "missing=%s uncovered=%s" % (_uns_missing, _uns_notcovered))


    # ── ⑨ 候选语义门的对照件基线三态对齐（判据 35mi）──
    #    🔴 纯静态：复用 ④ 已读源码，⛔ 不 spawn 子进程 ⇒ 零额外耗时（主人 2026-10-17 要求）。
    review_gates = sorted(c["file"] for c in reg
                          if c.get("kind") == "gate" and c.get("review_rc"))
    # 自建沙箱型对照的「基线枪」形态：chk("A"/'A', … rc == 0) 或断言 rc == 0 的语句。
    # ⚠️ 这是**等价判据**不是放宽：目的仍是「证明器不恒红」，只是写法不同（判据 35xo）。
    import re as _re_mod
    # ⚠️ 形态要够全，但**不能宽到「任何 rc 比较都算基线」**——否则「无基线」会假绿。
    #    认这几种（都是「断言 rc 等于某个期望值」的等价写法）：
    #      · ck("A", …) / chk("A", …)            —— 显式 A 枪
    #      · rc == 0 / rc==0                      —— 基线必须绿的字面
    #      · rc == want_rc（表驱动参数化，如 ctrl_probe_env.py:97）——实测漏网的第 4 种
    _re_base = _re_mod.compile(
        r'(chk\(|ck\()\s*["\']A["\']'
        r'|rc\s*==\s*0\b'
        r'|rc\s*==\s*(?:want|expected|exp|want_rc)\w*')
    base_missing, base_noverify = [], []
    for g in review_gates:
        cf = ctrl_for(g)
        p = os.path.join(TOOLS, cf)
        if not os.path.isfile(p):
            continue
        code = strip_comments(io.open(p, encoding="utf-8", errors="replace").read())
        # 🔴 2026-10-29 修（判据 35xo 配套）：原实现要求**所有** ctrl_ 都含字面
        #    `base_rc=None`，但那个参数只存在于 `run_control` 驱动式对照里。
        #    实测 19 个候选语义门中 **5 个是自建沙箱型**（`run_control` 0 次：
        #    ctrl_journal_flip_static / ctrl_bg_layout / ctrl_bg_namemap_reality /
        #    ctrl_audio_spread / ctrl_tier_parity）⇒ 它们**没有 base_rc 参数可写**，
        #    旧判据对它们**必然误报**（而且这 5 个都各自有基线枪，并非「假设基线干净」）。
        #    ✅ 改为按驱动形态分流：
        #       · run_control 型 ⇒ 仍要求 `base_rc=None`（差分式），并须有侧证键；
        #       · 自建沙箱型   ⇒ 要求**自己声明了基线注入**（出现 base 枪的典型写法），
        #                        否则按「未验证基线」计入 noverify。
        if "run_control" in code:
            if "base_rc=None" not in code:
                base_missing.append(cf)
            elif not any(k in code for k in ("expect=", "base_expect=", "mut_rc_delta=")):
                base_noverify.append(cf)
        else:
            # 自建沙箱：认「有基线枪」的任一写法（chk("A"...rc == 0) / base_expect / 基线字样）
            _has_base = (("base_rc=None" in code)
                         or ("base_expect=" in code)
                         or ("mut_rc_delta=" in code)
                         or bool(_re_base.search(code)))
            if not _has_base:
                base_noverify.append(cf)
    _debt = sorted(cf for cf in base_missing if cf not in WHITELIST_BASELINE)
    ck("⑨候选语义门的对照件须声明 base_rc=None（⛔ 别假设基线干净）", not _debt, str(_debt))
    _stale_base = sorted(cf for cf in WHITELIST_BASELINE if cf not in base_missing)
    ck("⑨基线豁免白名单无过期项（已修仍挂豁免＝红灯）", not _stale_base, str(_stale_base))
    ck("⑨基线豁免白名单条目均写明理由（≥20 字）",
       all(len(WHITELIST_BASELINE[cf].strip()) >= 20 for cf in WHITELIST_BASELINE))
    ck("⑨base_rc=None 的对照件必须另有基线侧验证（expect／base_expect／mut_rc_delta）",
       not base_noverify, str(base_noverify))
    ck("⑨候选语义门已被扫描到（≥1，防规则空转·判据 35ga④）",
       len(review_gates) >= 1, "n=%d 合规=%d 豁免=%d"
       % (len(review_gates), len(review_gates) - len(base_missing), len(WHITELIST_BASELINE)))

    # 🔴 2026-10-26（判据 29ey · 与 ⑦ 同批收敛）：本行原为「恒真读数」，靠 READING_OK 例外挂着。
    #    `WHITELIST_BASELINE` 已于 2026-10-17 清零（判据 35mi 的落地态）⇒ 升级成真判据。
    ck("⑨基线豁免白名单清零（负债表＝0 · 判据 35mm 只许减不许增）",
       not WHITELIST_BASELINE,
       "n=%d%s" % (len(WHITELIST_BASELINE),
                   "" if not WHITELIST_BASELINE
                   else "（存量豁免：%s ⇒ 本行红：改差分式／base_expect，别挂豁免）"
                   % ",".join(sorted(WHITELIST_BASELINE))))

    # ── ⑤ 实跑 ──
    # 🔴 2026-10-13 加「瞬时竞态容忍 · 失败重试 1 次」（判据 35fu 姊妹条）：
    #    元门禁顺序实跑 67 个对照需数十秒，期间**并行会话可能在写 `YYZA/game/`**
    #    ⇒ 写真实仓库的旧式对照（如 `ctrl_ai_slop_style.py`）其「基线/注入」会被**瞬时弄脏**
    #    ⇒ 实测 3 次里红 1 次，而**真器本身单独跑 EXIT=0 零命中**（仓库是干净的）⇒ 属假红。
    #    ⛔ 只重试 1 次且**只对失败的对照**重试：稳定失效（真失效）重试仍红 ⇒ **不放过**。
    #    （⛔ 不动各对照内部的 `base_rc=0` 断言——常规 0/1 型门禁基线本就该恒为 0，
    #      按判据 35ft 边界**不该**改成分差式；这里在**调用层**容忍瞬时抖动才是正解。）
    if static_only:
        print("⑤ 实跑对照：跳过（--static）")
    else:
        bad = []
        retried_ok = []
        skipped_dirty = []
        def _run_one(cf):
            """跑单个对照（含 35fu 瞬时重试 1 次）。

            返回 (ok, rc, out, tag, env_miss, skipped_dirty)。
            """

            cmd = [PY, os.path.join(TOOLS, cf)]
            r = subprocess.run(cmd, cwd=ROOT,
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace")
            out = (r.stdout or "") + (r.stderr or "")
            # 成功契约＝对照脚本**自身退出码 0**（各对照成功文案不统一：
            # 沙箱式打印「对照成立」、重建式打印「阳性对照总结：PASS」）
            # ⇒ ⛔ 不按文案判定（否则会像首版那样把 rc=0 的合格对照误判为红）
            ok = (r.returncode == 0 and bool(out.strip()))
            # 🟡 判据 35vd（2026-10-26）：三态——对照件可显式返回 **rc=2 ＋ SKIPPED 标记**
            #    ＝「注入敏感性仍成立，但基线被并行改动弄脏、rc 判定已跳过」。
            #    ⛔ 这**不是**放水：rc=1（注入抓不到 / 对照不成立）照样判红，见 ctrl_gate_common。
            #    ⛔ 也**不重试**：基线脏是真实外部状态，重试只会白等 1 秒。
            skip_dirty = is_skipped_dirty(r.returncode, out)
            tag = ""
            if not ok and not skip_dirty:
                time.sleep(1.0)          # 让并行会话的写入落定
                r2 = subprocess.run(cmd, cwd=ROOT,
                                    capture_output=True, text=True, encoding="utf-8",
                                    errors="replace")
                out2 = (r2.stdout or "") + (r2.stderr or "")
                if r2.returncode == 0 and bool(out2.strip()):
                    ok = True
                    out = out2
                    tag = "（重试后通过·曾瞬时红）"
            # 🟡 判据 35st 延伸（2026-10-25）：对照件自己 import numpy/cv2/Pillow 失败
            #    ⇒ 这是**环境不满足**（ENV），不是对照失效（FAIL）。
            #    与 run_checks 的 `env_rc` 同一口径：⛔ 不计 FAIL、单列明细供换解释器复跑。
            env_miss = None
            if not ok and not skip_dirty:
                _mm = re.search(r"No module named '([A-Za-z0-9_.]+)'", out)
                if _mm:
                    env_miss = _mm.group(1)
                elif _is_guard_overload(out):
                    # 🟡 2026-10-28（判据 35tw 推论 4）：桌面端 deletions guard 被并发打满
                    #    ⇒ 对照在**清理阶段**被打死（不是对照失效、也不是门禁有病）。
                    #    ⚠️ 只认 `retention scan incomplete` 这一种**服务级**过载文本；
                    #       ⛔ **不认** `cannot check retention for`（那是路径级拒绝，真缺陷）
                    #       ⛔ **不认**单纯含 CHAT_REFERENCE_PROTECTED 的其它形态。
                    env_miss = "deletions-guard 过载"
            return ok, r.returncode, out, tag, env_miss, skip_dirty

        # ⭐ 判据 35lr：两阶段实跑（沙箱对照有界并行 → 真实写入对照串行独占）。
        # 按 ctrl 文件去重（一个 ctrl 可能被多个 gate 经 ALIAS 共用，如
        # ctrl_branch_d3.py ← check_branch_d3.py + check_branch_d3_morning.py；
        # 并行下同名沙箱会互删文件 ⇒ 每个 cf 只跑一次，输出再映射回各 gate 行）。
        cf_order = []
        for g in covered:
            cf = ctrl_for(g)
            if cf not in cf_order:
                cf_order.append(cf)
        sandbox_cfs = [cf for cf in cf_order if cf not in UNSAFE_REAL_WRITERS]
        real_cfs = [cf for cf in cf_order if cf in UNSAFE_REAL_WRITERS]

        results = {}
        if jobs > 1 and len(sandbox_cfs) > 1:
            # 🔴 2026-10-25（判据 35ss 第三批 · **已证伪的优化，⛔ 别再试**）：
            #   试过「按对照件体积降序提交」（LPT 调度启发式，想把最重的几个先投进池子拉平尾部），
            #   同机交替 A/B 三对实测 **反而更慢**：orig **11.27 / 11.27 / 13.09s** ↔
            #   LPT **14.66 / 13.77 / 14.99s**（14 次里 3 次全差）。
            #   ⭐ 为什么理论反了：最重的几个对照（`ctrl_bg_visibility` 8.8s、
            #      `ctrl_ai_slop_style` 8.7s）贵在**自身内部还要再起子进程/并行**，
            #      16 个 worker 一开始就全塞重活 ⇒ 同时抢 CPU/磁盘，整段变慢；
            #      按登记顺序跑反而让轻活先出队、重活错峰。
            #   ⇒ 保留原始提交顺序（下面这个 `ex.map(sandbox_cfs)` 就是最优解）。
            #   📌 结论：本器 11.3s 已接近**任务下限**——109 次真实子进程（98 对照 + 11 重试），
            #      串行合计 132s、16 worker 理论下限≈8.3s ＝ 最重的**单个**对照的耗时。
            #      要更快只能减少真跑次数（⛔ 等于删对照，红线）或把各**检查器**本身改快
            #      （本轮已做：`check_lessons_compliance` 7.6→4.1s、`check_my_text_style` 6.8→1.0s，
            #       它们的 ctrl 也跟着变快 ⇒ 才是本器真正的提速途径）。
            with ThreadPoolExecutor(max_workers=jobs) as ex:
                for cf, res in zip(sandbox_cfs, ex.map(_run_one, sandbox_cfs)):
                    results[cf] = res
        else:
            for cf in sandbox_cfs:
                results[cf] = _run_one(cf)
        # 阶段②：真实写入对照串行独占（后跑 ⇒ 其半写真实文件的窗口内无沙箱对照在读）
        for cf in real_cfs:
            results[cf] = _run_one(cf)

        # 按 covered 原序缓冲输出（保持与串行版逐行可 diff；retried/bad 也按此序收集；
        # 共用 ctrl（如 ctrl_branch_d3.py）每个 gate 各打一行，结果同源、逐行对齐基线）
        env_skipped = []
        for g in covered:
            cf = ctrl_for(g)
            ok, rc, out, tag, env_miss, skip_dirty = results[cf]
            if tag:
                retried_ok.append(cf)
            if skip_dirty:
                # 🟡 判据 35vd：基线脏 ⇒ 只验注入敏感性，rc 判定已标注跳过（⛔ 不计 FAIL）
                skipped_dirty.append(cf)
                print("   🟡 %-40s rc=2 ← 基线脏·仅验敏感性通过（判据 35vd）"
                      % cf)
                continue
            if not ok and env_miss:
                env_skipped.append((cf, env_miss))
                _kind = ("guard 过载" if env_miss == "deletions-guard 过载"
                         else "缺依赖 %s" % env_miss)
                print("   🟡 %-40s rc=%d ← %s（判 ENV·⛔ 不计 FAIL）"
                      % (cf, rc, _kind))
                continue
            if not ok:
                bad.append((cf, rc, out))
            print("   %s %-40s rc=%d%s" % ("✅" if ok else "🔴", cf,
                                           rc if not ok else 0, tag))
            # 🔴 2026-10-15（判据 35je）：失败必须**当场留证据＋分类**——
            #    否则下一轮红又要重跑一遍「单跑全绿」的排查（本轮 56 红白查 40 分钟，
            #    真因是 safe-delete 批量守卫在沙箱收尾 rmtree 时把对照进程打死）。
            # 🔴 判据 35lt·补5·补2（2026-11-02 · 主人 m05170③）：这份**行内分类**与
            #    ⑤a 的分档器**同源**——原先这里是另一张 marker 表（7 条），漏了
            #    「锚点在沙箱副本命中 0 次」⇒ `ctrl_report_index.py` 在行内被印成
            #    「未分类」，而 ⑤a 却给出显式分类 ⇒ 双事实源漂移。改调 `is_control_defect()`。
            if not ok:
                _is_def, _why = is_control_defect(out)
                print("      ↳ 分类：%s" % _why)
                for l in out.strip().split("\n")[-6:]:
                    print("      | %s" % l.strip()[:120])
        if env_skipped:
            _dep = [(c, d) for c, d in env_skipped if d != "deletions-guard 过载"]
            _gd = [c for c, d in env_skipped if d == "deletions-guard 过载"]
            print("   🟡 ENV：%d 个对照未判红（判据 35st／35tw 推论 4）：" % len(env_skipped))
            if _dep:
                print("      · 缺依赖 %d 个（换装了 numpy/cv2/Pillow 的解释器可复跑）：%s"
                      % (len(_dep), "、".join("%s(缺 %s)" % (c, d) for c, d in _dep)))
            if _gd:
                print("      · deletions-guard 过载 %d 个（并发打满服务 ⇒ 对照在**清理阶段**被打死）：%s"
                      % (len(_gd), "、".join(_gd)))
                print("        ↳ ⛔ 这不是对照失效，也不是门禁有病：逐个单跑应 rc=0。"
                      "复跑用 `--jobs 2`（或串行），本桌面环境除串行外无安全区（判据 35tw）。")
        if retried_ok:
            print("   ℹ️  重试后通过（疑似并行会话瞬时改脏，非对照失效）：%s"
                  % "、".join(retried_ok))
        if skipped_dirty:
            print("   🟡 SKIPPED：%d 个对照因**基线被外部改动弄脏**只验了注入敏感性"
                  "（rc 判定跳过·判据 35vd）：%s"
                  % (len(skipped_dirty), "、".join(skipped_dirty)))
            print("      ↳ 含义：注入仍被抓到＝对照本身没坏；该门禁当前是否绿"
                  "请看它自己的输出（它在 checkers.json 有独立登记）。")
        # ── 判据 35lt·补5（2026-11-02 · 主人 m04543 ①）：⑤ **拆两级** ──
        #   ⑤a 硬判（对照件自身缺陷）／⑤b 软汇总（在途、基线脏 ⇒ 列清单不拦退出码）。
        #   分档器 `is_control_defect()` 是模块级纯函数，`ctrl_gate_controls.py` 有注入式对照。
        _hard_bad = []      # 对照件自身缺陷 ⇒ 硬判 FAIL
        _review_red = []    # 在途／基线脏 ⇒ REVIEW 列清单、不拦退出码
        for _c, _rc, _out in bad:
            _is_def, _why = classify_control_defect(_out, _c, _gi)
            (_hard_bad if _is_def else _review_red).append((_c, _rc, _why))
        _parallel_dirty = [c for c, _, w in _hard_bad if w.startswith("并行改脏")]
        if _parallel_dirty:
            print("   🟡 ⑤a 红里有 %d 个属**并行改脏**（判据 35lt·补5·补4）：%s"
                  "（未提交且在窗口内 ⇒ 归改动者，非对照件缺陷）"
                  % (len(_parallel_dirty), "、".join(os.path.basename(c)
                                                    for c in _parallel_dirty)))
        ck("⑤a 对照自证：对照件自身缺陷数＝0（对照不成立／崩溃／缺依赖／沙箱无法清理／未分类）",
           not _hard_bad, str([(c, r, w) for c, r, w in _hard_bad]))
        if _review_red:
            print("   🟡 ⑤b 在途软汇总（判据 35lt·补5）：%d 个对照红但**非对照件自身缺陷**"
                  " ⇒ REVIEW，⛔ 不拦退出码：" % len(_review_red))
            for _c, _rc, _why in _review_red:
                print("      · %s rc=%s（%s）" % (_c, _rc, _why))
            print("      ↳ 判门禁有没有病请**单跑门禁本体**（判据 35vo）：%s"
                  % "、".join("python tools/%s"
                              % re.sub(r"^ctrl_", "check_", os.path.basename(c))
                              for c, _, _ in _review_red[:6]))
        # 判据 35lt·补9·补2（2026-11-02 · 主人 m06202③）：未分类的红对照**点名**。
        #   `is_control_defect()` 的兜底分支（判据 35jf：判不出原因就不许放软）仍在，
        #   但本轮 4/4 红都有显式分类 ⇒ 它是**死码却不许删**（删了就变「猜」）。
        #   攒几次就能看到「还有多少对照没归类」——`run_checks.py --summary-json` 的
        #   `unclassified` 字段认的就是这条 `📌 未分类：` 协议行（与 `📌 归属：` 同族，
        #   ⛔ 纯输出：不改计数、不改退出码）。
        _unclassified = [(c, r) for c, r, w in _hard_bad if w.startswith("未分类")]
        for _c, _rc in _unclassified:
            print("📌 未分类：tools/%s（对照实跑红 rc=%s ⇒ is_control_defect 判不出原因，"
                  "按 fail-closed 判硬 ⇒ 归该对照件的作者归类）"
                  % (os.path.basename(_c), _rc))
        print("   ℹ️ 未分类红对照 %d 个（判据 35jf 的 fail-closed 兜底；攒几次就能看到"
              "还有几个没归类）" % len(_unclassified))
        # 🔴 2026-10-28（判据 35tw 推论 4）：把「⑤ 的失败是否**全部**归因于 guard 过载」
        #   传到 main 末尾判退出码 3。⛔ 前提极严：**⑤a 必须为空**（有任何「对照不成立」
        #   就仍判红）；且 env_skipped 里必须**至少一个**是 guard 过载。
        _guard_env_names = [c for c, d in env_skipped if d == "deletions-guard 过载"]
        _all_red_are_guard_env = (not _hard_bad) and bool(_guard_env_names)
        if _hard_bad:
            # 判据 35vo（2026-10-27 立）：⑤ 红≠门禁有病。症状与结论之间必须是「自己跑门禁」的读数。
            print("      ↳ 🔎 判据 35vo：⑤ 红只说明**对照**跑挂了，判门禁有问题前请先**单跑门禁本体**取退出码：")
            for _c, _rc, _why in _hard_bad[:4]:
                _g = re.sub(r"^ctrl_", "check_", os.path.basename(_c))
                print("         · python tools/%s   （对照 rc=%s）" % (_g, _rc))
            print("         ⛔ 别拿对照件的输出当门禁症状——对照里印「射程自检失败」多半是注入用例的正常输出。")
            # 判据 35lt·补3（2026-10-30 · 主人 m04204 ④）：⑤ 的失败逐件打「📌 归属」——
            #   对照跑挂 ⇒ 归**该对照件的作者**（不是门禁作者）；run_checks 的
            #   `collect_overdue_owners` 认的就是同一套 `📌 归属：<路径>（原因）` 协议。
            for _c, _rc, _why in _hard_bad[:6]:
                _g2 = re.sub(r"^ctrl_", "check_", os.path.basename(_c))
                print("      📌 归属：tools/%s（对照实跑红 rc=%s ｜ %s ⇒ 归该文件的改动者；"
                      "门禁本体另跑 `python tools/%s` 判定）"
                      % (os.path.basename(_c), _rc, _why, _g2))
            # 判据 35lt·补6（2026-11-02 · 主人 m05170 ④）：📌 归属行顺带挂 census 的静态
            #   「待查」名单 —— 红灯归谁、census 怎么看，一次看全。⛔ 只在有 ⑤a 红时才跑
            #   （`census_candidates()` 是静态分析，秒级；⛔ 不吃 `--run` 的实跑过滤）。
            _census_cands = census_candidates()
            if _census_cands:
                _hit = [os.path.basename(c) for c, _, _ in _hard_bad
                        if os.path.basename(c) in _census_cands]
                print("      ℹ️ census 静态「待查」名单里有：%s"
                      "（`python tools/check_ctrl_mirror_census.py --run` 可实跑确认是否真缺陷）"
                      % ("、".join(_hit) if _hit else "（无）"))
            # 判据 35lt·补9（2026-11-02 · 主人 m05351②）：同一处再挂**实跑**结论 ——
            #   静态「待查」≠「真缺陷」（判据 35vm）。
            # 判据 35lt·补9·补（2026-11-02 · 主人 m05170①）：**先试零成本路径**
            #   （⑤ 已经跑过这些对照 ⇒ 直接用它的 rc，见 `census_defects_from_results()`）；
            #   ⛔ 并且**只在 ⑤a 的红里真的有 census 候选时**才付那 25s——否则这次
            #   交叉参考压根用不上，跑它就是白等。
            _census_def = set()
            _red_names = {os.path.basename(c) for c, _, _ in _hard_bad}
            _need = _red_names & _census_cands
            if _need:
                _from_res = census_defects_from_results(results, _census_cands, _red_names)
                _census_def = _from_res if _from_res is not None else census_defects(_need)
            if _census_def:
                _def_hit = [os.path.basename(c) for c, _, _ in _hard_bad
                            if os.path.basename(c) in _census_def]
                print("      🔴 census 实跑「真缺陷」里有：%s"
                      "（判据 35vm：候选≠缺陷，归因按这一行）"
                      % ("、".join(_def_hit) if _def_hit else "（无）"))

    # ── ⑥ 自证（纯内存）──
    _s = "Traceback (most recent call last):\nModuleNotFoundError: No module named 'cv2'\n"
    ck("⑥自证·缺依赖归 ENV 的识别器",
       re.search(r"No module named '([A-Za-z0-9_.]+)'", _s).group(1) == "cv2")
    _NL2 = chr(10)
    _nrs = note_reporters({
        "check_note_yes.py": "print('NOTE: 守住了 18 条')" + _NL2,
        "check_note_no.py": "print('RESULT: PASS')" + _NL2,
        "check_note_comment.py": "# 以后要加 NOTE: 行" + _NL2,
        "check_note_empty.py": "",
    })
    ck("⑥自证·自报事实检测器（判据 35vs：有 NOTE 命中／无 NOTE 不命中／注释里的 NOTE 也算命中（静态近似，宁多勿漏）／空源不炸）",
       _nrs == ["check_note_comment.py", "check_note_yes.py"], str(_nrs))
    ck("⑥自证·别名解析", ctrl_for("check_branch_d3_morning.py") == "ctrl_branch_d3.py")
    ck("⑥自证·常规命名规则",
       ctrl_for("check_branch_d5_sunset.py") == "ctrl_branch_d5_sunset.py")
    ck("⑥自证·下划线前缀命名规则",
       ctrl_for("_verify_progress_doc.py") == "ctrl_verify_progress_doc.py")
    _fake_missing = ["a.py"]
    _wl_fresh = {"a.py": "理由够长够长够长够长够长够长"}
    _wl_stale = {"c.py": "理由够长够长够长够长够长够长"}
    ck("⑥自证·白名单新鲜（仍在缺 ⇒ 不算过期）",
       [g for g in _wl_fresh if g not in _fake_missing] == [])
    ck("⑥自证·白名单过期可被检出（已补齐仍豁免 ⇒ 命中）",
       [g for g in _wl_stale if g not in _fake_missing] == ["c.py"])
    ck("⑥自证·对照名一律不带 check_ 前缀（命名规则）",
       all("check_" not in ctrl_for(g) for g in gates))
    ck("⑥自证·退出码检测（无 sys.exit／SystemExit ⇒ 判「不可红」）",
       can_fail("print('x')\n") is False
       and can_fail("import sys\nsys.exit(1)\n") is True
       and can_fail("raise SystemExit(main())\n") is True)
    ck("⑥自证·注释剥离（注释/文档串里的 base_rc=None 不算声明，判据 35mi）",
       "base_rc=None" not in strip_comments("# base_rc=None\nx = 1\n")
       and "base_rc=None" not in strip_comments('"""doc base_rc=None"""\nx = 1\n')
       and "base_rc=None" in strip_comments("run_control(base_rc=None)\n"))
    # 🔴 判据 35vh（2026-10-26 主人 m01946 裁定）：对照件的清理器必须真的导入过。
    #    `cleanup_safe` 来自 `tools/safe_rmtree.py`，缺导入只在**清理步**才崩 ⇒
    #    器前半段照样打印「✅ 阳性对照通过」，人眼极易当成绿（本轮实测 3 件）。
    _NL = chr(10)
    _BAD = _NL.join(['def f():', '    cleanup_safe(x)', ''])
    _OK_IMPORT = _NL.join(['from safe_rmtree import cleanup_safe', 'def f():', '    cleanup_safe(x)', ''])
    _TRAP = _NL.join(["FAKE = 'from safe_rmtree import cleanup_safe'", 'def f():', '    cleanup_safe(x)', ''])
    _NO_CALL = _NL.join(['from safe_rmtree import cleanup_safe', 'x = 1', ''])
    # 判据 35vt·补（2026-10-27）：趋势账本的纯函数必须能证明「它真的在比较两天」
    _r1, _p1, _d1 = coverage_trend([], 3, 178, "2026-10-27")
    _r2, _p2, _d2 = coverage_trend(_r1, 4, 178, "2026-10-28")
    _r3, _p3, _d3 = coverage_trend(_r2, 9, 178, "2026-10-28")
    _r4, _p4, _d4 = coverage_trend(_r3, 5, 180, "2026-10-29")  # 从「已更新的账本」推，才验得出跨日取上次
    ck("⑥自证·覆盖率趋势账本（判据 35vt·补：首日无历史／跨日取上次／同日只留一行／超上限截断）",
       _p1 is None and len(_r1) == 1
       and _p2 == 3 and len(_r2) == 2
       and _p3 == 3 and len(_r3) == 2 and [r for r in _r3 if r["date"] == "2026-10-28"][0]["reporters"] == 9
       and _p4 == 9 and len(_r4) == 3
       and len(coverage_trend([{"date": "d%03d" % i, "reporters": 1, "total": 2}
                               for i in range(120)], 1, 2, "d999")[0]) == COVERAGE_KEEP)
    ck("⑥自证·清理器导入检测器（判据 35vh：缺导入命中／已导入放过／夹具字符串骗不过）",
       missing_cleanup_provider(_BAD) is True
       and missing_cleanup_provider(_OK_IMPORT) is False
       and missing_cleanup_provider(_TRAP) is True
       and missing_cleanup_provider(_NO_CALL) is False)
    # 只在真实仓库侧扫（沙箱侧 tools/ 只有样本，扫它＝假绿）；
    # 判定式与 ⑩ 射程自检同一口径：TOOLS 就是仓库根的 tools/。
    _in_real = (os.path.abspath(TOOLS) == os.path.join(os.path.abspath(ROOT), "tools"))
    if _in_real:
        _miss = []
        _tdir = os.path.dirname(os.path.abspath(__file__))
        for _fn in sorted(os.listdir(_tdir)):
            if not (_fn.startswith("ctrl_") and _fn.endswith(".py")):
                continue
            try:
                _src = io.open(os.path.join(_tdir, _fn), encoding="utf-8", errors="replace").read()
            except Exception:
                continue
            if missing_cleanup_provider(_src):
                _miss.append(_fn)
        ck("⑥自证·仓内对照件清理器导入完整（判据 35vh）", not _miss, str(_miss))
    # 🟡 判据 35vd 的自证：第三态必须**只**认「rc=2 ＋ SKIPPED」，
    #    ⛔ 不能把 rc=1（注入抓不到）也收编 —— 否则本器就成了洗白通道。
    ck("⑥自证·基线脏 SKIPPED 三态识别器（rc=2 且含标记才算，判据 35vd）",
       is_skipped_dirty(2, "⏭️ SKIPPED（基线不干净·仅验敏感性通过）") is True
       and is_skipped_dirty(1, "SKIPPED") is False
       and is_skipped_dirty(2, "对照成立") is False
       and is_skipped_dirty(0, "SKIPPED") is False)

    # 🔴 2026-10-27 加（主人 m00708）：**写盘器的自证也要有人跑**。
    #    `tools/mem_sink.py --selftest` 自证 5/5，但它「手动才跑」⇒ 没人跑就等于没有。
    #    这里把它变成元门禁的一项：⛔ 不读真实记忆文件（自证在 `tools/memsink_selftest_*/`
    #    沙箱里建假 MEMORY/MEMORY_DETAIL 后 rmtree），⛔ 不因为它红就去改记忆文件。
    if _in_real:
        _ms = os.path.join(TOOLS, "mem_sink.py")
        if not os.path.exists(_ms):
            ck("⑥自证·写盘器自证（mem_sink --selftest 5/5）", False, "缺 %s" % _ms)
        else:
            try:
                _t1 = time.time()      # ⑥·补：泄漏断言的 mtime 截点（2026-11-01）
                _p2 = subprocess.run(
                    [sys.executable, "-X", "utf8", _ms, "--selftest"],
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                    env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=120)
                _o2 = (_p2.stdout or "") + (_p2.stderr or "")
                _okline = [l for l in _o2.splitlines() if "mem_sink --selftest：" in l]
                # ⚠️ 别把 "5/5" 写死在这里（实证：加一条自证用例 ⇒ 本项假红、且症状看着像写盘器坏了）
                _m = re.search(r"(\d+)/(\d+) 通过", _okline[-1] if _okline else "")
                _allpass = bool(_m) and _m.group(1) == _m.group(2) and int(_m.group(1)) >= 5
                _cnt = ("%s/%s" % (_m.group(1), _m.group(2))) if _m else "5/5"
                ck("⑥自证·写盘器自证（mem_sink --selftest %s：幂等／余量硬闸／静默守卫／兄弟号边界）" % _cnt,
                   _p2.returncode == 0 and _allpass,
                   ("rc=%s %s" % (_p2.returncode,
                                 _okline[-1].strip() if _okline else _o2.strip()[:160])))
            except Exception as _e:            # ⛔ 自证跑不起来＝这一项红，⛔ 不静默放过
                ck("⑥自证·写盘器自证（mem_sink --selftest）", False, "跑不起来：%s" % _e)
            # ⑥·补（2026-11-01 主人裁定）：selftest 沙箱零残留断言 —— 根因＝桌面端
            #    audit hook 拦 cleanup_safe，7bb5b047 把崩溃改成静默后泄漏无声积累。
            #    只认「本次起跑（_t1）后新出现」的 memsink_selftest_*（%TEMP%＋tools/），
            #    历史残渣不牵连；命中 ⇒ 本项红（可见信号）；mem_sink 侧同步计数上报。
            #
            # 🟡 2026-11-15 主人裁定（判据 35tw 同款 ENV）：本桌面 deletions-guard
            #    过载 ⇒ cleanup_safe 重试 4 次仍失败 ⇒ 本项每次跑必红，且 46 个残留
            #    被 CHAT_REFERENCE_PROTECTED 拦住清不掉 ⇒ keep_red / 连续 N 次均
            #    无收益。改为：泄漏 **且** mem_sink selftest 输出报了「沙箱清理失败 +
            #    audit hook」时归 ENV 豁免（PASS＋🟡 备注）；泄漏但 selftest 没报
            #    audit hook ⇒ 仍判红（防真泄漏被洗白）。
            import tempfile as _tf
            _leaked = []
            for _d in (_tf.gettempdir(), TOOLS):
                if not os.path.isdir(_d):
                    continue
                for _n in os.listdir(_d):
                    _fp = os.path.join(_d, _n)
                    if (_n.startswith("memsink_selftest_") and os.path.isdir(_fp)
                            and os.path.getmtime(_fp) >= _t1):
                        _leaked.append(_fp)
            # 归因护栏：只有 mem_sink selftest 明确报了 audit hook 拦截才走 ENV 豁免
            _hook_leak_reported = ("沙箱清理失败" in _o2 and "audit hook" in _o2)
            _leak_env_exempt = bool(_leaked) and _hook_leak_reported
            ck("⑥自证·selftest 沙箱零残留（fresh 泄漏·guard 过载归 ENV）",
               not _leaked or _leak_env_exempt,
               ("🟡 ENV 豁免：guard 过载致 %d 处泄漏（selftest 自己报了 audit hook 拦截，判据 35tw）"
                "｜%s%s" % (len(_leaked), "；".join(os.path.basename(p) for p in _leaked[:3]),
                            "…" if len(_leaked) > 3 else ""))
               if _leak_env_exempt else
               ("泄漏 %d 处（selftest 未报 audit hook ⇒ 真泄漏，需排查）：%s%s"
                % (len(_leaked), "；".join(_leaked[:3]),
                   "…" if len(_leaked) > 3 else ""))
               if _leaked else "")

    _ok = sum(1 for _, o, _ in C if o)
    print()
    for t, o, d in C:
        print("%s %s%s" % ("PASS" if o else "FAIL", t, (" | " + d) if d else ""))
    print()
    print("汇总: PASS=%d FAIL=%d（gate %d ｜ 分支 %d ｜ 已覆盖 %d ｜ 白名单 %d ｜ 无退出码 %d）"
          % (_ok, len(C) - _ok, len(gates), len(branch), len(covered), len(WHITELIST), len(no_rc)))

    # 🟡 2026-10-28（判据 35st／35tw 推论 4）：**唯一因 deletions-guard 过载而红的器**
    #    ⇒ 退出码 3（ENV），供 run_checks 判「环境不满足」而非 FAIL。
    #    严格前提（缺一不可，⛔ 不放宽）：
    #      ① 红项**只有** `⑤实跑全部对照`（其余 36 项全绿）；
    #      ② 该段的失败项**全部**被归因为 deletions-guard 过载（`env_skipped` 里那批），
    #         且 `bad` 为空（⛔ 有任何「对照不成立」就仍然判红）。
    #    ⛔ 这样做的代价已写在 checkers.json 的 note 里：⑤ 段的 guard 过载不再拦收尾，
    #       但**真缺陷（如 ctrl_art_backup_dirs 三项全 FAIL）依然判红**，不被掩盖。
    _only_five_red = (len(C) - _ok == 1
                      and all(o for t, o, _ in C if not t.startswith("⑤")))
    _all_red_are_guard = locals().get("_all_red_are_guard_env", False)
    # ⚠️ 该变量只在「⑤ 实跑分支」内定义（`--static` 时不跑 ⑤）⇒ 用 locals 兜底 False
    if _only_five_red and _all_red_are_guard:
        print()
        print("🟡 ENV：本器唯一的红项（⑤）**全部**由 deletions-guard 服务过载造成"
              "（判据 35tw 推论 4）⇒ 退出码 3「环境不满足」，⛔ 不计 FAIL。")
        print("   ↳ 这不是门禁有病：对照件逐个单跑应 rc=0；并发档请用 `--jobs 2`。")
        return 3
    return 0 if _ok == len(C) else 1


if __name__ == "__main__":
    sys.exit(main())
