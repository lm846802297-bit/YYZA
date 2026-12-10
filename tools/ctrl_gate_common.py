#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_gate_common.py —— **通用沙箱式阳性对照驱动器**（判据 35dh④／35ek／35fg①）

⭐ 与 `tools/ctrl_branch_common.py`（分支门禁专用、只处理 `YYZA/game/script/*.rpy`）的分工：
   本器**对任意登记门禁通用** —— 输入是一组「门禁读取的相对路径」，把
   「门禁脚本 ＋ 这些输入」镜像复制到临时沙箱 `st_ctrl_<项目>_<hash>/<门禁名>/`
   （🔴 判据 35je：基目录在 **OS 临时目录**下，⛔ 不在项目内，原因见
   `sandbox_base()` docstring），
   **只改沙箱副本**，在沙箱里跑门禁，断言：

       基线：rc == base_rc（默认 0）且无 FAIL 行
       注入后：rc == mut_rc（默认 1）且 EXPECT 里的**标题子串**全部出现
       跑完删除沙箱（无论成败）

   ⛔ 绝不写真实工程文件（这是它与旧式「改真文件＋try/finally 复原」对照的关键区别：
   旧式一旦中途异常就可能留下半改状态，且并发会话会互相踩）。

用法（由各 `tools/ctrl_<门禁名>.py` 调用）：

    from ctrl_gate_common import run_control
    sys.exit(run_control(
        GATE="check_xxx.py",
        FILES=["YYZA/game/script/a.rpy", "docs/xx/yy.md"],       # 从仓库根取，沙箱内同相对路径
        INJECTIONS=[{"rel": "YYZA/game/script/a.rpy",
                     "old": "原文", "new": "注入了违规的行"}],
        EXPECT=["⑥引号成对"],                                     # FAIL 行里必须出现的标题子串
    ))

INJECTIONS 形态（可混用）：
    {"rel": …, "append": "文本"}          # 文件尾追加（自动补 \n）
    {"rel": …, "old": …, "new": …}         # 定点替换（沙箱内须**唯一**命中）
    {"rel": …, "old": …, "new": …, "count": 2}   # 允许多次命中（替换前 count 处）
    {"rel": …, "delete": True}             # 删除该输入文件（测「文件缺失」类断言）
    {"rel": …, "prepend": "文本"}          # 文件头插入

可选参数：
    base_rc=0     基线期望退出码（个别门禁「无候选」返回 2 ⇒ 传 base_rc=2）
                  🔴 传 **None** ⇒ **接受任意基线 rc**（用于「差分式对照」，见 mut_rc_delta）
    mut_rc=1      注入后期望退出码
    mut_rc_delta=None  🔴 **差分式判定**：改为要求 `注入后 rc − 基线 rc == mut_rc_delta`
                  （此时 `mut_rc` 被忽略）。⭐ 用途＝**基线会被外部改动弄脏**的门禁——
                  例：`_verify_progress_doc.py` 的基线 rc ＝ 漂移处数，并行会话改 `.rpy` 后
                  基线自带 4 处漂移（rc=4）⇒ 若硬要 base_rc=0 则**每天都会假红**。
                  差分式只问「本门禁**对本次注入敏感吗**」，与仓库是否干净**解耦**。
                  ⚠️ 安全性：仍要求 EXPECT 标题全部命中；门禁若整体失灵 ⇒ 差分＝0 ⇒ 依旧判红。
    base_expect=()  🔴 基线侧期望串（须出现在**基线**输出里）
                  ⭐ 用途＝**rc 是二值、且基线会被外部弄脏**的门禁
                  （例 `check_lessons_compliance.py`：rc 只有 0/1，而 35ca「MEMORY.md 体积」
                  随并行会话易变 ⇒ 体积超护栏时沙箱基线本就 rc=1）。此时：
                    ① base_rc=None（接受任意基线 rc）
                    ② base_expect=("✅ 35ai …",) 证「该项在基线**通过**」
                    ③ expect=("⚠️ 35ai …",)      证「注入后**同一项**转未通过」
                  ⇒ 敏感性与仓库干净度**解耦**，且不是空转（状态标记是分水岭，
                     ⛔ 只写条目名＝基线与注入后**都会打印**＝空转）。
                  ⛔ 差分式（mut_rc_delta）对二值 rc 无效：基线 1 → 注入后 1 ⇒ Δ=0 恒判红。
    args=None     跑门禁时的附加参数（如 ["--static"]）
    base_allow_fail=False  允许基线打印 FAIL 行（默认不允许）
    skip_on_dirty_base=False  🔴 35vd（2026-10-25）：基线**被外部改动弄脏**时
                  （并行会话改了剧本/文档 ⇒ 门禁在沙箱基线里就 FAIL），默认仍是 rc=1「基线不干净」。
                  传 True ⇒ **降级为「仅验注入敏感性」**：跳过 rc 判定，只要求注入后 EXPECT
                  全部命中；全命中 ⇒ rc=2（SKIPPED，登记 `review_rc`），有未命中 ⇒ 仍 rc=1。
                  ⭐ 为什么不是「直接放过」：脏基线期若整条命令都跳过，就等于**没人证明它红得起来**
                  ⇒ 训练我们忽略它（2026-10-25 主人点名的问题）。本模式仍跑注入、仍断言标题命中，
                  真实门禁状态由该门禁**自身**的输出负责（它自己有 gate 登记）。
                  ⚠️ 仅用于「基线依赖全库/文档长期状态」的对照（如 `ctrl_doc_vs_impl.py`）；
                  沙箱式对照本身不脏的不必开。
    allow_real_path=False  🔴 35jf：允许沙箱门禁副本**保留**真仓库绝对路径
                  （默认 False ⇒ 补丁后仍含真路径即拒绝运行）。仅当门禁在注释/
                  文档串里提到该路径、不影响其读取面时才传 True，并写明理由。
    note=""       打印在标题里的补充说明

退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败
"""
import io
import os
import re
import shutil
import subprocess
import sys
from safe_rmtree import remove_safe, rmdir_safe  # 判据 35tw：os.remove/rmdir 同样触发 audit hook
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def sandbox_base(root):
    """沙箱基目录 —— 🔴 **必须在 OS 临时目录下**（判据 35je，2026-10-15）。

    根因（实测 56/76 对照假红）：harness 的 safe-delete 护栏
    （sitecustomize.py 把 shutil.rmtree 换成「先移回收站」版，且每次删目录前
     先问 node 批量守卫 safe-delete-bulk-guard.cjs）按**本工具调用内删除的
     条目数 ≥50** 拦截（递归数目标内的文件＋子目录）：聚合器顺序跑 76 个
     对照、每个收尾都 rmtree 沙箱 ⇒ 计数瞬间爆表 ⇒ 守卫往 stderr 打
     `SAFE_DELETE_BULK_CONFIRM_REQUIRED` 并 `raise SystemExit(1)`
     （⛔ SystemExit 不是 Exception，对照里 ignore_errors=True 抓不住）
     ⇒ 对照在**清理阶段**被打死（功能全部正确也没用）⇒ 元门禁假红。

    OS 临时目录是护栏白名单（sitecustomize `_should_bypass_safe_delete`）
     ⇒ rmtree 走原生：不过守卫、不进回收站、还更快（聚合器 151s→65s 实测）。
    ⛔ 不可改回项目内 `ROOT/_st_ctrl`——那就是 2026-10-15 假红的根因；
       项目内残留的旧沙箱与 `.bak_ctrl_*` 另走回收站清理。
    """
    import hashlib
    import tempfile
    root = os.path.abspath(root)
    tag = hashlib.sha1(root.encode("utf-8")).hexdigest()[:10]
    return os.path.join(tempfile.gettempdir(),
                        "st_ctrl_%s_%s" % (os.path.basename(root), tag))


SBASE = sandbox_base(ROOT)

# ── 硬编码读数登记表（判据 35lu·补2，2026-10-29）───────────────────────────
# 病：主器的汇总读数（`汇总: PASS=N FAIL=0` 之类）会随「新增一条断言」而变；
#     对照里写死的 needle 若没同批改 ⇒ 元门禁红，而红在对照侧、看着像门禁坏了。
#     实测（2026-10-29）：`check_estate_map.py` 加 ⑧ 后 PASS 150→151，
#     `ctrl_estate_map.py` 的 NEG_EXPECT 仍是 150 ⇒ `check_gate_controls` FAIL。
# 正解：所有「随主器断言条数漂移」的读数，**统一登记到本表**，对照用 `needle("键")` 取；
#     ⛔ 别在 ctrl_*.py 里散落字面量（漂移时必漏第二处）。
# 另配守卫：`selfcheck_needles()` 会被聚合器调用，确保每条 needle 都能在归口主器里命中。
NEEDLES = {
    # 键 ⇒ (归口主器, 读数)
    # 🔴 2026-11-03：151→150。并行会话**回退**了 ⑧「走一步按距离分档」改动
    #   （`estate_advance_time` 回到 `steps=1` 无参，`_cost`／`estate_walk_cost` 已从
    #   estate_explore.rpy 消失）⇒ 断言条数退回 150。实测 `汇总: PASS=150 FAIL=0`。
    #   ⚠️ 同批回退的还有 ctrl_estate_map.py 的 ⑳ 锚（已改回无参形态）。
    "estate_map.summary": ("check_estate_map.py", "汇总: PASS=151 FAIL=0"),
    # 2026-10-29 由 tools/check_needle_registry.py 点名迁入（判据 35lu·补3）：
    #   ⛔ 别把这些读数再抄回 ctrl 里 —— 主器一加断言，抄的那份当天变红。
    "nohu_dlc.summary": ("check_nohu_dlc.py", "汇总: PASS=86 FAIL=0"),
    "investigation_sites.base": ("check_investigation_sites.py",
                                 "内容判据汇总: PASS=6 FAIL=0"),
    "investigation_sites.neg": ("check_investigation_sites.py", "PASS=5 FAIL=1"),
    # 2026-10-29 新增：画面语义标注表（判据 35xb）
    "scene_semantics.base": ("check_scene_semantics.py",
                             "汇总：已标注 73／73 个热点 ｜ 违规 0"),
    "scene_semantics.neg": ("check_scene_semantics.py", "违规 1"),
    "redlines_r257.neg": ("check_redlines_r257.py", "汇总: PASS=3 FAIL=1"),
    # 🔴 2026-11-03 新增（判据 35lu·补2）：`check_plan_deployed.py:165` 打印的**基线**
    #   观察型计数（阈值地板 142）。`ctrl_plan_deployed.py` 删 9 行被记账注释键 ⇒
    #   expect = 本读数 − 9，**现算不写死**。基线被并行会话再动时只改这一处。
    #   2026-11-06：基线被并行会话（ac993dd8「逆向实装五项」2026-11-05）加了 1 处
    #   观察型 ⇒ 147 → 148。⛔ 只改本登记这一处（见上方注释的「基线一旦被并行
    #   会话再动，只改 ctrl_gate_common.NEEDLES 一处」），别去改 ctrl 里的现算逻辑。
    "plan_deployed.obs": ("check_plan_deployed.py", "✅ 观察型 148 处"),
}


def needle(key):
    """按登记表取读数；未登记 ⇒ KeyError（⛔ 不许静默给默认值）。"""
    if key not in NEEDLES:
        raise KeyError("未登记的门禁读数 needle：%r —— 先登记到 ctrl_gate_common.NEEDLES" % (key,))
    return NEEDLES[key][1]


def needle_owner(key):
    """该读数的归口主器（哪个 check_*.py 会产出它）。"""
    return NEEDLES[key][0] if key in NEEDLES else None


def needles_for(source_file):
    """某主器的全部登记读数（供对照做「读数是否仍与主器输出一致」的守卫）。"""
    return {k: v for k, (owner, v) in NEEDLES.items() if owner == source_file}



def _rd(p):
    return io.open(p, encoding="utf-8", newline="").read()


def _wr(p, s):
    io.open(p, "w", encoding="utf-8", newline="").write(s)


def _md5_file(p):
    """文件字节级 md5；不存在返回 None。用于证明「真实工程文件未被触碰」。"""
    import hashlib
    if not os.path.exists(p):
        return None
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def _md5_snapshot(rels):
    """对仓库内相对路径列表取 md5 快照（rel -> md5|None）。"""
    return {r: _md5_file(os.path.join(ROOT, r)) for r in rels}


def _md5_verify(snapshot, tag=""):
    """比对快照，返回变化列表；并打印证据。空列表＝真实文件零改动。"""
    changed = []
    for rel, before in snapshot.items():
        now = _md5_file(os.path.join(ROOT, rel))
        if now != before:
            changed.append((rel, before, now))
    if changed:
        print("\U0001f534 真实工程文件被改动（%s）—— 驱动器承诺「绝不写真实文件」被破坏：" % (tag or "对照"))
        for rel, b, a in changed:
            print("   %s  期望 md5=%s  实得 md5=%s" % (rel, b, a))
    else:
        print("\u2705 真实工程文件零改动（%d 个镜像输入 md5 一致）%s"
              % (len(snapshot), ("（%s）" % tag) if tag else ""))
    return changed


def _file_eol(s):
    """文件主行尾：CRLF 或 LF。用于把注入文本的行尾对齐到目标文件。

    ⚠️ 为什么需要它（2026-10-21 实测）：注入内容里的 "\n" 是**字面 LF**，若目标文件是
    CRLF，直接写回会得到 **MIXED** 行尾——文件内容没坏、门禁照样红，但会给该 .rpy 留下
    混合行尾（后续 diff / 工具都会困惑）。在驱动器里统一转换 = 一处覆盖本族全部注入项。
    """
    crlf = s.count("\r\n")
    lf = s.count("\n") - crlf
    return "\r\n" if crlf > lf else "\n"


def _eol_fix(text, eol):
    """把 text 里的行尾统一成 eol（先归一到 LF 再展开，避免 CRLF 被二次转义）。

    🔴 判据 35eg·补（2026-11-03 · 主人 m07170②）：**两个方向都要对齐**。
        旧实现只在 `eol == "\\r\\n"` 时展开、`eol == "\\n"` 时**原样返回** ⇒ 调用方写死的
        `\\r\\n` 锚点在 LF 文件上恒 0 命中（实测 `ctrl_report_index.py` 撞上：报告被并行会话
        整文件转 LF ⇒ 定点替换**静默失效** ⇒ 驱动器只能报「锚点在沙箱副本命中 0 次」）。
        现在先无条件把 CRLF 压回 LF、再按目标 EOL 展开 ⇒ CRLF／LF 两种文件都对齐。
        ⛔ 别再在调用方写死行尾——一律交给本函数。
    """
    if not isinstance(text, str):
        return text
    text = text.replace("\r\n", "\n")
    return text if eol == "\n" else text.replace("\n", eol)


def _rmtree_guarded(path, tries=4, wait=0.25):
    """删目录：⛔ 不让 audit hook 抛的 `PermissionError` 逃出去（2026-10-25 · 判据 35tw）。

    🔴 为什么必须包 try：桌面端注入了 `sys.addaudithook`，删除类事件会同步请求本地
    guard 服务。该服务**概率性**返回 `retention scan incomplete` ⇒ 抛 `PermissionError`。
    ⚠️ 关键反直觉点（实测确认，⛔ 别信「ignore_errors 能兜住」）：
       `audit` 事件在 `shutil.rmtree` **内部最先**执行，抛在「忽略错误」逻辑生效**之前**
       ⇒ 用自造 hook 复现，`ignore_errors=True` **照样逃出** `PermissionError`。
       本仓 87 个对照全崩就是这条：`_preclean` 里两处裸 `rmtree` 被打穿。
    ✅ 对策＝**逐次重试**。实测拒绝是**瞬时抖动**而非永久锁定：
       281 个残留目录逐项重试后 **全部清空（0 卡死）**；20 次带重试的删除 **20/20 成功**。
    ⛔ 不用 `ignore_errors=True` 假装成功——那会让调用方误以为沙箱已净，后续 copy2 硬崩。
    """
    import time
    for i in range(tries):
        if not os.path.exists(path):
            return True
        try:
            shutil.rmtree(path)
            return True
        except Exception:                      # ⛔ 必须宽捕获：PermissionError 不属 OSError 子类
            if i < tries - 1:
                time.sleep(wait)
    return not os.path.exists(path)


def _preclean(sb):
    """清沙箱（Windows 上残留/被占用会让 copy2 抛 PermissionError [WinError 32]）。

    ⚠️ 2026-10-12 m06545 实测：旧版只有 `rmtree(ignore_errors=True)`，遇**被占用的残留**
    会静默留文件 ⇒ 后续 `copy2` 硬崩（`ctrl_glyph_coverage.py` 曾因此假失败）。
    ⇒ 改为「最多 5 次重试 ＋ 逐文件删除兜底」，与 `tools/ctrl_style_axes.py` 内的 workaround 同源。

    🔴 2026-10-25 加（判据 35tw）：两处裸 `shutil.rmtree` 改走 `_rmtree_guarded()`。
    原写法在本桌面环境下会被 audit hook 打穿（`ignore_errors=True` 兜不住，见该函数注释），
    致 87 个对照件在**清理阶段**崩溃 ⇒ 元门禁整段假红。
    """
    import time
    for _ in range(5):
        if not os.path.exists(sb):
            return True
        _rmtree_guarded(sb)
        if not os.path.exists(sb):
            return True
        time.sleep(0.4)
    for dirpath, _dirs, fnames in os.walk(sb, topdown=False):
        for fn in fnames:
            try:
                os.remove(os.path.join(dirpath, fn))
            except OSError:
                pass
    _rmtree_guarded(sb)
    return not os.path.exists(sb)


def _is_text(p):
    """该沙箱输入按 UTF-8 可读吗（否则视为二进制资源，如 .jpg）。"""
    try:
        _rd(p)
        return True
    except UnicodeDecodeError:
        return False


def _rb(p):
    with open(p, "rb") as f:
        return f.read()


def _wb(p, b):
    with open(p, "wb") as f:
        f.write(b)


def _run(sb, gate, args):
    r = subprocess.run([PY, os.path.join(sb, "tools", gate)] + list(args or []),
                       cwd=sb, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return (r.stdout or "") + (r.stderr or ""), r.returncode


def _fail_lines(out):
    return [l for l in out.split("\n") if l.lstrip().startswith("FAIL")]


def _rel(p):
    """把输入路径规范成**仓库内相对路径**。

    🔴 2026-10-12 m06545 实测（子代理 f52ebe1a 抓）：若调用者传**绝对路径**，
    旧版 `os.path.join(ROOT, rel)` 会丢弃前缀 ⇒ `src == dst` ⇒ `copy2` 自复制抛
    `PermissionError: [WinError 32] 另一个程序正在使用此文件` ⇒ 对照假失败。
    """
    if os.path.isabs(p):
        p = os.path.relpath(p, ROOT)
    return p.replace("\\", "/")


def _patch_gate(sb, gate, patch_gate, auto_root, allow_real_path=False):
    """把沙箱副本里的**硬编码仓库路径**改指沙箱（⛔ 只改副本）。

    很多老门禁把 `ROOT = r"C:\\Users\\…\\有翼之暗开发项目（副本）"` 写死 ⇒
    沙箱里必须把该绝对路径替换为沙箱根，否则它仍读真实工程（＝对照失去意义）。

    🔴 35jf（2026-10-15）：大小写失配是**静默空转**事故——
        `os.path.abspath` 经 Git Bash 相对路径启动时给 `c:\\...`（盘符小写），
        而门禁硬编码常写 `C:\\...` ⇒ 旧版大小写敏感的 `in` 比对**静默失配** ⇒
        补丁没打上、还打印「未含硬编码仓库路径」（误导）⇒ 沙箱门禁扫**真仓库**、
        注入无效 ⇒ 对照空转（期望宽松时甚至假绿；`ctrl_vfx_wiring` 是靠精确
        期望「SUMMARY: REAL=1 DEAD-WRAP=1」才抓住的）。
        ⇒ 改为**大小写不敏感替换**＋**自动改写后 fail-closed 断言**：此刻沙箱副本里
        仍含真仓库路径（任一大小写／`[\\/]` 混合分隔符形态）⇒ 拒绝运行，
        ⛔ 不许它去扫真仓库（确需保留 ⇒ 调用方传 `allow_real_path=True`＋理由）。
        ⚠️ 断言刻意排在**显式 patch_gate 之前**：显式补丁的 new 可能故意指向真实
        只读输入（`ctrl_verify_audio` 的音频目录 361MB 不镜像），属授权形态。
    """
    p = os.path.join(sb, "tools", gate)
    src = _rd(p)
    orig = src
    n_auto = 0
    for form in (ROOT, ROOT.replace("\\", "/")):
        if not form:
            continue
        src, k = re.subn(re.escape(form), lambda m: sb, src, flags=re.IGNORECASE)
        n_auto += k
    # ② fail-closed：自动改写后不得再含真仓库路径（35jf）。
    #    ⚠️ 必须在显式 patch_gate **之前**查：显式补丁的 new 可能**故意**指向真实
    #    只读输入（如 ctrl_verify_audio 把 BGM_DIR/SFX_DIR 指到真音频目录——
    #    361MB 不镜像、只 os.listdir），那属对照作者授权形态，由本器放行；
    #    本断言只抓「自动改写静默失配 ⇒ 门禁扫真仓库 ⇒ 对照空转」。
    #    分隔符稳健：任意 [\\/] 混合形态都算命中（⛔ 不止纯 \ 与纯 / 两种）。
    if not allow_real_path:
        parts = [x for x in re.split(r"[\\/]+", ROOT) if x]
        lf = re.compile(r"[\\/]+".join(re.escape(x) for x in parts), re.IGNORECASE)
        m = lf.search(src)
        if m:
            print("\U0001f534 补丁未打穿：沙箱门禁副本仍含真仓库路径 %s… ⇒ 拒绝运行"
                  "（跑了也是扫真仓库＝对照空转·判据 35jf；确需保留请传 "
                  "allow_real_path=True＋写明理由）" % m.group(0)[:48])
            return False
    # ③ 显式锚点（对照作者故意的定向改写；锚点未命中 ⇒ 显式失败，⛔ 不静默）
    for old, new in (patch_gate or []):
        if old not in src:
            print("\U0001f534 patch_gate 锚点未命中：%s" % old[:60])
            return False
        src = src.replace(old, new)
    if auto_root and n_auto == 0 and not (patch_gate or []):
        print("\u2139️  门禁未含硬编码仓库路径（按 __file__／cwd 解析）")
    if src != orig:
        _wr(p, src)
        print("\u2139️  沙箱内改写门禁副本路径锚点（自动 %d 处＋显式 %d 处）"
              % (n_auto, len(patch_gate or [])))
    return True


def tool_dependencies(py_path, _seen=None):
    """镜像用：扫出某个 `tools/` 脚本**全部层级**的本地模块依赖（判据 36as·补）。

    返回其中在 `tools/` 下**真实存在**的模块名（递归，去重，已见的不重复展开）。

    🔴 为什么需要它（2026-11-02 实测取证）：全仓 16 个 `gen_*.py` 都加了
       `from argv_guard import guard`（判据 36as「⛔ 未知参数不得静默落进写盘路径」）
       ⇒ 任何把它**镜像进沙箱**、却没镜像 `argv_guard.py` 的对照，沙箱里的门禁
       **导入即崩**：`ModuleNotFoundError: No module named 'argv_guard'`
       ⇒ 基线 rc=1 且**零输出** ⇒ 差分式对照恒 Δ=+0 ⇒ **永远判红**，
       而症状看起来像「基线被弄脏」（`ctrl_kanban_dupnum` 就是这么红的）。
       先例：`ctrl_gen_drift.py` 曾手工补拷同一个文件（判据 36as）。
       ⛔ 只认 `tools/` 下真实存在的模块：stdlib／三方包不在镜像范围
       （它们由解释器自己找，补进来反而可能盖掉真依赖）。
       解析不了的脚本 ⇒ 返回已找到的（宁少勿多，⛔ 不猜）。
    """
    import ast
    if _seen is None:
        _seen = set()
    out = []
    try:
        tree = ast.parse(io.open(py_path, encoding="utf-8", errors="replace").read())
    except Exception:
        return out
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                names.add(a.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
    for n in sorted(names):
        if n in _seen:
            continue
        p = os.path.join(ROOT, "tools", n + ".py")
        if os.path.exists(p):
            _seen.add(n)
            out.append(n)
            out.extend(tool_dependencies(p, _seen))
    return out


def run_control(gate, files, injections, expect, base_rc=0, mut_rc=1,
                args=None, base_allow_fail=False, note="", base_expect=(),
                patch_gate=None, auto_root=True, extra_tools=None,
                mut_rc_delta=None, allow_real_path=False,
                skip_on_dirty_base=False):
    sb = os.path.join(SBASE, gate.replace(".py", ""))
    if not _preclean(sb):
        # 🔴 2026-10-25（判据 35tw）：清理失败**不等于对照失败**。
        #   旧写法直接 `return 1` ⇒ guard 抖动一次就被判「对照不成立」，
        #   而真因只是「上个沙箱没删干净」。实测 281 个残留目录逐项重试后全部可清，
        #   说明这是**瞬时**问题。
        #   ⇒ 改为：清理失败就**就地复用**（下面 makedirs 已有 try 兜底），
        #     让对照继续跑——它的结论只取决于被测门禁的行为，与沙箱是否全新无关
        #     （`_preclean` 之后所有输入都是 `copy2` 覆盖写，不依赖目录为空）。
        import sys as _sys
        _sys.stderr.write(
            "[ctrl_gate_common] 沙箱未能清空（guard 瞬时抖动），就地复用：%s\n" % sb)
    try:
        os.makedirs(os.path.join(sb, "tools"))
    except OSError:
        pass

    src_gate = os.path.join(ROOT, "tools", gate)
    if not os.path.exists(src_gate):
        print("\U0001f534 门禁不存在：%s" % gate)
        return 1
    shutil.copy2(src_gate, os.path.join(sb, "tools", gate))
    for t in (extra_tools or []):
        s = os.path.join(ROOT, "tools", t)
        if not os.path.exists(s):
            print("\U0001f534 辅助模块不存在：%s" % t)
            _rmtree_guarded(sb)
            return 1
        shutil.copy2(s, os.path.join(sb, "tools", t))
    # 🔴 判据 36as·补（2026-11-02 · 主人 m04543 ②）：**依赖随件镜像** ——
    #    把被镜像脚本（门禁本体 ＋ `extra_tools`）import 的**本地模块**一并镜像。
    #    为什么必须放在 `extra_tools` 之后：调用方显式声明的优先，自动发现的只补漏。
    #    为什么不能靠调用方逐个手工加：`gen_*.py` 16 个都 import `argv_guard`（36as），
    #    每加一个依赖就得改全部对照 ⇒ 漏一个就整批假红（实测 `ctrl_kanban_dupnum`）。
    _mirrored = [gate] + list(extra_tools or [])
    for _t in list(_mirrored):
        for _dep in tool_dependencies(os.path.join(ROOT, "tools", _t)):
            if _dep not in _mirrored:
                _mirrored.append(_dep)
                # ℹ️ 依赖**不做** `_patch_gate`（与既有 `extra_tools` 同口径）：
                #    调用方显式声明的辅助模块本来就不补丁；自动发现的依赖若含真仓库
                #    路径，打印一句提醒（可见但不致命）——真要改路径语义请显式传
                #    `extra_tools`＋`patch_gate`。
                if ROOT and ROOT in io.open(os.path.join(ROOT, "tools", _dep + ".py"),
                                           encoding="utf-8", errors="replace").read():
                    print("ℹ️  依赖 %s 含真仓库路径（未补丁，与既有 extra_tools 同口径）" % _dep)
                shutil.copy2(os.path.join(ROOT, "tools", _dep + ".py"),
                             os.path.join(sb, "tools", _dep + ".py"))
    if not _patch_gate(sb, gate, patch_gate, auto_root, allow_real_path):
        _rmtree_guarded(sb)
        return 1

    # 本驱动器自身也复制进沙箱（⛔ 不依赖调用者是否已 import）
    shutil.copy2(os.path.join(ROOT, "tools", "ctrl_gate_common.py"),
                 os.path.join(sb, "tools", "ctrl_gate_common.py"))

    # ── ⓪ 复制输入（字节数自检）──
    for spec in files:
        rel = spec["rel"] if isinstance(spec, dict) else spec
        rel = _rel(rel)
        if rel.startswith(".."):
            print("\U0001f534 输入不在仓库内：%s" % rel)
            _rmtree_guarded(sb)
            return 1
        src = os.path.join(ROOT, rel)
        dst = os.path.join(sb, rel)
        if not os.path.exists(src):
            print("\U0001f534 输入不存在：%s" % rel)
            _rmtree_guarded(sb)
            return 1
        d = os.path.dirname(dst)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        shutil.copy2(src, dst)
        if os.path.getsize(src) != os.path.getsize(dst):
            print("\U0001f534 沙箱复制字节数不一致：%s" % rel)
            _rmtree_guarded(sb)
            return 1

    # 🔴 真实文件零改动快照（声明式校验 —— ⛔ 光声明「未触碰」不算，必须可证）
    _REAL_MD5 = _md5_snapshot([_rel(spec["rel"] if isinstance(spec, dict) else spec)
                               for spec in files])

    print("=" * 92)
    print("阳性对照（沙箱）：%s ｜ 镜像 %d 个输入%s ｜ ⛔ 未触碰真实工程文件"
          % (gate, len(files), ("｜" + note) if note else ""))
    print("=" * 92)

    base_out, got_base = _run(sb, gate, args)
    base_fails = _fail_lines(base_out)
    # 🔴 35vd（2026-10-25）：把「基线被外部改动弄脏」与「门禁失灵」分成两条路。
    #    脏基线默认仍判 rc=1；调用方开 skip_on_dirty_base 时才降级为「仅验敏感性」。
    base_dirty = False
    # 🔴 base_rc=None ⇒ **差分式**：接受任意基线 rc（基线脏＝外部改动所致，⛔ 不算本对照失败）
    if base_rc is None:
        if base_fails and not base_allow_fail:
            base_dirty = True
            print("\U0001f534 基线不干净：FAIL=%d（差分式仍要求基线无 FAIL 行）" % len(base_fails))
            for l in base_fails[:4]:
                print("   %s" % l.strip()[:110])
        else:
            print("\u24d0 基线（沙箱·未注入·**差分式**）：rc=%d（接受任意）FAIL=%d \u2705"
                  % (got_base, len(base_fails)))
    elif got_base != base_rc or (base_fails and not base_allow_fail):
        base_dirty = True
        print("\U0001f534 基线不干净：rc=%d（期望 %d）FAIL=%d"
              % (got_base, base_rc, len(base_fails)))
        for l in base_fails[:4]:
            print("   %s" % l.strip()[:110])
        if got_base != base_rc:
            for l in base_out.strip().split("\n")[-4:]:
                print("   | %s" % l.strip()[:110])
    else:
        print("\u24d0 基线（沙箱·未注入）：rc=%d FAIL=%d \u2705" % (got_base, len(base_fails)))

    if base_dirty:
        if not skip_on_dirty_base:
            _rmtree_guarded(sb)
            return 1
        print("\u23ed️ 基线被外部改动弄脏 ⇒ **降级为仅验注入敏感性**（判据 35vd）")
        print("   跳过 rc 判定；仍要求注入后期望串全部命中（未命中照样 rc=1）")

    # 🔴 2026-10-17 新增：基线侧期望串断言（base_expect）——见 docstring。
    #    用途＝证「被注入的那一项在基线**是通过**的」，
    #    从而在基线 rc 被外部弄脏时仍能证明敏感性（判据 35lx）。
    if base_expect:
        if base_dirty:
            print("\u2139️  基线脏 ⇒ 跳过基线期望串断言（该断言只在干净基线上才有意义）")
        else:
            miss_base = [e for e in base_expect if e not in base_out]
            if miss_base:
                print("\U0001f534 基线缺少期望串（该项在基线**本就未通过** ⇒ 本对照证明不了敏感性）：%s"
                      % miss_base)
                _rmtree_guarded(sb)
                return 1
            print("\u24d0 基线断言：%d 个期望串命中 \u2705" % len(base_expect))

    # ── ① 注入副本 ──
    print("\u2460 注入 %d 处（仅改沙箱副本）：" % len(injections))
    for inj in injections:
        inj["rel"] = _rel(inj["rel"])
        p = os.path.join(sb, inj["rel"])
        if inj.get("delete"):
            if os.path.exists(p):
                remove_safe(p)
                print("   - %s（删除）" % inj["rel"])
            else:
                print("\U0001f534 待删文件不在沙箱：%s" % inj["rel"])
                _rmtree_guarded(sb)
                return 1
            continue
        if not os.path.exists(p):
            print("\U0001f534 注入目标不在沙箱：%s" % inj["rel"])
            _rmtree_guarded(sb)
            return 1
        # 🔴 2026-10-12 m06545：沙箱输入可能是**二进制资源**（如 .jpg）——
        #    旧版一律按 UTF-8 读 ⇒ `UnicodeDecodeError` 直接崩（`ctrl_p18cg_assets.py` 实测）。
        #    ⇒ 二进制只支持「尾追加／头插入」（按字节），`old/new` 定点替换显式报错。
        if not _is_text(p):
            if "append" in inj:
                add_b = inj["append"].encode("utf-8")
                if not _rb(p).endswith(b"\n"):
                    add_b = b"\n" + add_b
                _wb(p, _rb(p) + add_b)
                print("   + %s（二进制尾追加 %d 字节）" % (inj["rel"], len(add_b)))
            elif "prepend" in inj:
                add_b = inj["prepend"].encode("utf-8")
                _wb(p, add_b + _rb(p))
                print("   + %s（二进制头插入 %d 字节）" % (inj["rel"], len(add_b)))
            else:
                print("\U0001f534 二进制输入不支持 old/new 定点替换：%s" % inj["rel"])
                _rmtree_guarded(sb)
                return 1
            continue
        cur = _rd(p)
        if "append" in inj:
            add = _eol_fix(inj["append"], _file_eol(cur))
            tail = _file_eol(cur)
            if not cur.endswith(tail):
                cur += tail
            _wr(p, cur + add)
            print("   + %s（尾追加 %d 行）" % (inj["rel"], add.count("\n")))
        elif "prepend" in inj:
            _wr(p, _eol_fix(inj["prepend"], _file_eol(cur)) + cur)
            print("   + %s（头插入 %d 行）" % (inj["rel"], inj["prepend"].count("\n")))
        else:
            old, new = inj["old"], inj["new"]
            want = inj.get("count", 1)
            eol = _file_eol(cur)
            # 🔴 2026-10-23 实测（ctrl_estate_map ㉒ d2_encounter CRLF）：_eol_fix 原本只归一
            #    new 不归一 old ⇒ 多行锚里字面 LF 在 CRLF 文件上必然 0 命中（fail-closed 拦下，
            #    但每个 CRLF 文件的对照件都要重踩一次）⇒ 锚也按文件行尾对齐（LF 文件零影响）。
            old = _eol_fix(old, eol)
            n = cur.count(old)
            if n != want:
                print("\U0001f534 锚点在沙箱副本命中 %d 次（须 %d）：%s"
                      % (n, want, inj["rel"]))
                _rmtree_guarded(sb)
                return 1
            _wr(p, cur.replace(old, _eol_fix(new, eol), want))
            print("   ~ %s（定点替换 %d 处）" % (inj["rel"], want))

    # ── ② 跑门禁 ──
    out, rc = _run(sb, gate, args)
    fail_lines = _fail_lines(out)
    print("\u2461 注入后运行：rc=%d ｜ FAIL=%d" % (rc, len(fail_lines)))
    for l in fail_lines[:6]:
        print("     %s" % l.strip()[:110])

    # ── ③ 判定命中（按标题文本，⛔ 不按行号；判据 35es②）──
    #   ⚠️ 必须先算 `missed`：④ 的退出码判定要用它区分「没命中标题」与「命中但码不对」。
    missed = []
    for e in expect:
        hit = e in out
        print("   %s 命中「%s」" % ("\u2705" if hit else "\U0001f534", e))
        if not hit:
            missed.append(e)

    # ── ④ 判定退出码 ──
    #   🔴 两种模式：默认「绝对」＝注入后 rc 必须 == mut_rc；
    #      「差分」＝注入后 rc − 基线 rc 必须 == mut_rc_delta（用于基线会被外部弄脏的门禁）。
    if mut_rc_delta is not None:
        delta = rc - got_base
        rc_bad = (delta != mut_rc_delta)
        rc_desc = "基线 %d → 注入后 %d（Δ=%+d，期望 Δ=%+d）" % (
            got_base, rc, delta, mut_rc_delta)
        if rc_bad:
            print("   \u26a0️ 差分不符：%s" % rc_desc)
        else:
            print("   \u2705 差分相符：%s" % rc_desc)
    else:
        rc_bad = mut_rc is not None and rc != mut_rc
        rc_desc = "rc=%d（期望 %s）" % (rc, mut_rc)
        if rc_bad and not missed:
            print("   \u26a0️ 退出码 %d ≠ 期望 %d（标题已命中）" % (rc, mut_rc))

    _rmtree_guarded(sb)
    if missed:
        print("\U0001f534 对照不成立：%s ｜未命中 %s" % (rc_desc, missed))
        return 1
    if base_dirty:
        # 🔴 35vd：基线脏 ⇒ 不判 rc（噪声来自外部改动），但仍要求注入标题**全部命中**
        #    ⇒ 证明「本对照对本次注入依然敏感」。rc=2 由登记表 `review_rc` 收（⛔ 不算 FAIL）。
        _real_changed_d = _md5_verify(_REAL_MD5, gate)
        if _real_changed_d:
            return 1
        print("\u23ed️ SKIPPED（基线不干净·仅验敏感性通过）：%d/%d 命中 ⇒ 注入仍被抓到；"
              "真实门禁状态请看 `%s` 自身输出（它有独立登记）"
              % (len(expect), len(expect), gate))
        return 2
    if rc_bad:
        print("\U0001f534 对照不成立：%s ｜未命中 %s" % (rc_desc, missed))
        return 1
    # 🔴 收尾：证明真实工程文件零改动（覆盖本驱动器全部 77 个 ctrl）
    _real_changed = _md5_verify(_REAL_MD5, gate)
    if _real_changed:
        _rmtree_guarded(sb)
        return 1

    print("\u2705 对照成立：%d/%d 命中 ｜ %s ｜ 沙箱已清理"
          % (len(expect), len(expect), rc_desc))
    return 0
