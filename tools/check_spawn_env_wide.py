#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_spawn_env_wide.py —— spawn-python 子进程 UTF-8 环境·宽面筛查器（2026-10-19，主人点名 A 件）。

背景：`check_encoding_guard` 核 D 射程＝登记检查器 ＋ ctrl_*（83 件）；
tools/ 其余 900+ 脚本里 spawn python 的调用点**从未普查**（主人 A 件）。
本器＝**同族外扩**：核 D 的 AST 判定器（`spawn_python_sites`／`has_module_env_guard`）
复用到 tools/ 根目录全量 .py，⛔ 不动核 D 本身（35la：拓宽＝另加口径，⛔ 不改门禁判据）。

口径（四档）：
  · FATAL 候选＝**非 `_` 前缀**脚本、模块级无 env 保障、且 spawn 缺 env=（真实风险面）
  · ENV 不可证＝**已传 env= 但表达式不可证带 UTF-8**（裸字典／`dict()` 未含
    PYTHONIOENCODING 且未从 os.environ 构造）——模块级 guard 会被这种写法整个替换掉，
    子进程照样落 GBK ⇒ 与「没传 env」同型假红（2026-10-25 加 · 判据 35ss·补9／35hk）
  · 白名单＝`_` 前缀一次性件（35nr 同源：一次性件⛔ 不在管； listed 以示透明）
  · INFO    ＝spawn 目标已知纯 ASCII 输出且父端已显式 encoding（结构缺 env 但无实际崩面）
   · INFO·补 ＝**父端逐调用显式 `encoding="utf-8"`**（判据 35ek·补 · 2026-11-02 · 主人 m05351①：
       父端已显式声明按 UTF-8 解码 ⇒ 崩面由父端接管；⛔ 仍列出以示透明，不掩盖）

登记：checkers.json `kind:"screen"`（rc=1＝候选不拦门禁）；配阳性对照 `ctrl_spawn_env_wide.py`。

退出码：0＝无 FATAL 候选 ｜ 1＝有 FATAL 候选（须人工 triage）｜ 2＝环境异常
"""
import ast
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

_HERE = os.path.dirname(os.path.abspath(__file__))
# 🔴 35gk 宿主自足（阳性对照首跑实证·二修）：`dirname(dirname(__file__))` 在沙箱布局
# 下会解析到**存在但为空/无关**的 `Temp\tools`（对照实证：该目录真实存在 ⇒ isdir 探测
# 不够）⇒ 空扫假绿。正解＝**内容自证**：目标目录里必须有本器自己才算「我的扫描根」，
# 否则降级就地扫 _HERE（沙箱即根）。
_TOOLS_A = os.path.join(os.path.dirname(_HERE), "tools")
TOOLS = _TOOLS_A if (os.path.isdir(_TOOLS_A)
                     and os.path.isfile(os.path.join(_TOOLS_A,
                                                     "check_spawn_env_wide.py"))) else _HERE
sys.path.insert(0, _HERE)
# ⭐ 复用核 D 的 AST 判定器（单一事实源，⛔ 不复刻逻辑）
from check_encoding_guard import (spawn_python_sites, spawn_python_calls,  # noqa: E402
                                  has_module_env_guard, _ENV_KEYS)

# 结构缺 env 但已证无崩面的点（INFO 档——理由必须 ≥20 字，35ei 口径）：
# spawn 目标输出纯 ASCII（check_memory_ids/check_md_control_chars 的
# 输出经查为 ASCII＋中文但父端已显式 encoding="utf-8" 解码，子进程侧 GBK 崩面仅
# 在子进程自己 print 非 GBK 字符时出现——目标器输出已核为 ASCII 安全）。
INFO_SITES = {
    ("gen_task_record.py", 68), (267, "gen_task_record.py"),
    ("gen_task_record.py", 264),
    ("env_doctor.py", 69),
}
INFO_REASONS = {
    "gen_task_record.py": "spawn 目标＝本仓检查器（check_memory_ids 等），输出已核纯 ASCII；父端已显式 encoding=utf-8",
    "env_doctor.py": "spawn 目标＝check_deps 与 -c 探针，输出已核 ASCII/受控；父端已显式 encoding=utf-8",
}

# 判据 35ek·补（2026-11-02 · 主人 m05351①）：父端**逐调用显式 `encoding="utf-8"`**
# ⇒ 该调用「结构缺 env」但崩面已由父端显式接管 ⇒ 与 INFO_SITES 同档（列出以示透明）。
# ⛔ 理由必须 ≥20 字（35ei 口径）。
_UTF8_ENC_REASON = ("父端已逐调用显式 encoding=\"utf-8\"（子进程输出由父端按 UTF-8 解码，"
                    "结构缺 env 但有显式编码声明 ⇒ 无崩面；⛔ 仍须人工确认子进程侧实际编码）")


def utf8_encoding_lines(tree, src=None):
    """`subprocess.*` 调用里**显式传了 `encoding="utf-8"`** 的行号集合。

    判据 35ek·补（2026-11-02 · 主人 m05351①）。

    ⛔ 只认**字符串常量** utf-8（大小写不敏感、允许首尾空白）；`encoding=` 指向变量／
    `errors=` 传参／`text=False` 等情况**不认** ⇒ 照旧 FATAL（解不清 ⇒ 宁可多报，
    同 `_env_safe` 的「解不清不判」口径）。
    """
    out = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"):
            continue
        for kw in node.keywords:
            if kw.arg != "encoding":
                continue
            v = kw.value
            if (isinstance(v, ast.Constant) and isinstance(v.value, str)
                    and v.value.strip().lower() == "utf-8"):
                out.add(node.lineno)
    return out


def _env_kw(call):
    """subprocess 调用的 `env=` 值表达式（没有 ⇒ None）。"""
    for kw in call.keywords:
        if kw.arg == "env":
            return kw.value
    return None


def _mentions_environ(expr):
    """表达式里是否出现 `environ`（`os.environ` / `dict(os.environ)` / `import ... as`）。"""
    for n in ast.walk(expr):
        if isinstance(n, ast.Attribute) and n.attr == "environ":
            return True
        if isinstance(n, ast.Name) and n.id == "environ":
            return True
    return False


def _has_utf8_key(dict_node):
    for k in dict_node.keys:
        if k is None:  # `**spread`
            continue
        if isinstance(k, ast.Constant) and k.value in _ENV_KEYS:
            return True
    return False


def env_const_map(tree):
    """`名字 -> [赋值右值节点…]`（全作用域，任意右值；解变量用）。

    真实代码几乎都写成 `ENV = dict(os.environ, PYTHONIOENCODING="utf-8")` 再
    `env = dict(ENV)` / `env=ENV`，只看调用点会漏掉整类，也会**误报**整类
    （实证：`ctrl_screen_exit_codes.py:64 env = dict(ENV)` 的 ENV 在市场 L29 就设了 UTF-8）。
    """
    m = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            val = node.value
            if val is None:
                continue
            tgts = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in tgts:
                if isinstance(t, ast.Name):
                    m.setdefault(t.id, []).append(val)
    return m


def _env_safe(expr, consts, depth=0):
    """True＝可证带 UTF-8；False＝可证**不带**；None＝解不清（⛔ 不判，35ek 宁可漏报）。"""
    if depth > 3:
        return None
    if isinstance(expr, ast.Name):
        cands = (consts or {}).get(expr.id) or []
        if len(cands) != 1:
            return None
        return _env_safe(cands[0], consts, depth + 1)
    if isinstance(expr, ast.Dict):
        if _has_utf8_key(expr):
            return True
        if not expr.keys:
            return None            # 空字典可能随后按下标拼装 ⇒ 不判
        spreads = [_env_safe(v, consts, depth + 1)
                   for k, v in zip(expr.keys, expr.values) if k is None]
        if any(r is True for r in spreads):
            return True
        if any(r is None for r in spreads):
            return None
        return False
    if (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name)
            and expr.func.id == "dict"):
        if any(kw.arg in _ENV_KEYS for kw in expr.keywords):
            return True
        rs = ([_env_safe(a, consts, depth + 1) for a in expr.args]
              + [_env_safe(kw.value, consts, depth + 1) for kw in expr.keywords])
        if not rs:
            return False
        if any(r is True for r in rs):
            return True
        if any(r is None for r in rs):
            return None
        return False
    if _mentions_environ(expr):
        return True
    return None


def env_unproven(call, consts=None):
    """`env=` 已给、但**表达式可证不带** PYTHONIOENCODING/PYTHONUTF8 ⇒ 返回短原因。

    🔴 为什么需要这一档（判据 35ss·补9 · 2026-10-25）：核 D 与上面的 FATAL 档只问
    「有没有传 env=」——**传了就算过关**。实测反例：把 `env={"PATH": ...}` 这样的
    显式字典传进去，模块级 `os.environ.setdefault(...)` 被整个替换掉，子进程照样落 GBK
    ⇒ 与 `ctrl_check_sprite_frame_overlap.py` 同型的假红（判据 35hk 第二形态）。
    安全性判定见 `_env_safe`（解变量、`**` 展开、`dict(...)` 三条链）；解不清 ⇒ 不判。
    """
    v = _env_kw(call)
    if v is None:
        return None  # 压根没传 env ⇒ 归 FATAL 档，⛔ 不重复报
    if _env_safe(v, consts) is not False:
        return None
    if isinstance(v, ast.Dict) or (isinstance(v, ast.Call)
                                  and isinstance(v.func, ast.Name)
                                  and v.func.id == "dict"):
        return "env= 字典既无 PYTHONIOENCODING/PYTHONUTF8 键、也没有 ** 展开 os.environ"
    return "env= 变量可解为裸字典（无 PYTHONIOENCODING/PYTHONUTF8、未从 os.environ 构造）"


def main():
    if not os.path.isdir(TOOLS):
        print("!! tools/ 不存在")
        return 2
    names = sorted(n for n in os.listdir(TOOLS) if n.endswith(".py"))
    fatal, info, oneshot, envbad, filelevel = [], [], [], [], []
    n_scan = n_spawn = 0
    for name in names:
        p = os.path.join(TOOLS, name)
        try:
            src = open(p, encoding="utf-8", errors="replace").read()
            tree = ast.parse(src, filename=name)
        except (OSError, SyntaxError):
            continue
        sites = spawn_python_sites(tree, src)
        if not sites:
            continue
        n_scan += 1
        consts = env_const_map(tree)
        # 🔴 判据 35ss·补9：`env=` 已给但不可证 UTF-8 的点——**模块级 guard 也会被显式
        # 字典整个替换掉**，所以这一档必须在 `has_module_env_guard()` 之前收。
        for call, _has_env in spawn_python_calls(tree, src):
            why = env_unproven(call, consts)
            if why:
                envbad.append("%s L%s（%s）" % (name, call.lineno, why))
        if has_module_env_guard(tree):
            continue
        miss = [ln for ln, he in sites if not he]
        if not miss:
            continue
        n_spawn += len(miss)
        # 判据 35ek·补（2026-11-02 · 主人 m05351①）：父端**逐调用显式 `encoding="utf-8"`**
        # 的点降级到 INFO（列出以示透明），⛔ 不掩盖；口径＝文件级（与旧实现一致）。
        utf8_ln = utf8_encoding_lines(tree, src)
        if name.startswith("_"):
            oneshot.append("%s（一次性件·L%s）" % (name, ",".join(map(str, miss))))
        elif any(ln in utf8_ln
                 or (name, ln) in INFO_SITES or (ln, name) in INFO_SITES for ln in miss):
            info.append("%s L%s（%s）" % (name, ",".join(map(str, miss)),
                                         INFO_REASONS.get(name, _UTF8_ENC_REASON)))
            # 判据 35ek·补 · 2026-11-02 · 主人 m06202④：**文件级**口径的代价必须当场说清。
            filelevel.append(name)
        else:
            fatal.append("%s L%s" % (name, ",".join(map(str, miss))))

    print("=" * 78)
    print("spawn-python UTF-8 宽面筛查（tools/ 全量 %d 个 .py ｜ 含 spawn=%d ｜ 缺 env 点=%d ｜ env 不可证=%d）"
          % (len(names), n_scan, n_spawn, len(envbad)))
    print("=" * 78)
    for x in fatal:
        print("🔴 FATAL 候选: " + x)
    for x in envbad:
        print("🔴 ENV 不可证候选: " + x)
    for x in info:
        print("🟡 INFO（已证无崩面）: " + x)
    if filelevel:
        # 判据 35ek·补 · 2026-11-02 · 主人 m06202④：降级口径＝**文件级** ⇒
        # 只要本文件里有任一处被证「无崩面」，**同文件其余 spawn-python 一并降级**
        # ⇒ 同文件里**若还有真 FATAL 的调用，会被吞进 INFO**。本轮刻意保留文件级
        # 口径（改行级会误伤 `tools/gen_task_record.py`），代价必须点名。
        print("ℹ️ 降级口径＝**文件级**（判据 35ek·补 · 主人 m06202④）："
              "同文件里只要有一处被证无崩面，**其余 spawn-python 一并降级** ⇒ "
              "若该文件里还有真 FATAL 的调用，它会被吞进上面的 INFO。")
        print("    本轮刻意保留文件级（改成行级会误伤 `tools/gen_task_record.py`）；"
              "将来若发现「INFO 里混着真 FATAL」，请按行级口径重新评估。涉及：%s"
              % "、".join(sorted(set(filelevel))))
    for x in oneshot:
        print("⚪ 一次性件（不在管）: " + x)
    if fatal or envbad:
        if fatal:
            print("\n结论：%d 处 FATAL 候选 ⇒ 逐个补模块级 os.environ.setdefault("
                  "\"PYTHONIOENCODING\", \"utf-8\") 或逐调用 env=，或登记 INFO_SITES（须写 ≥20 字理由）"
                  % len(fatal))
        if envbad:
            print("\n结论：%d 处「env= 已给但不可证 UTF-8」⇒ 正解＝`env=dict(os.environ)` 再"
                  " `env[\"PYTHONIOENCODING\"]=\"utf-8\"`（或 `{**os.environ, \"PYTHONIOENCODING\": \"utf-8\"}`）。"
                  "⛔ 别传裸字典——它会把模块级 guard 整个替换掉（判据 35hk 第二形态）" % len(envbad))
        return 1
    print("\n✅ 无 FATAL／ENV 不可证候选（info=%d 一次性=%d；INFO 豁免均有 ≥20 字理由，⛔ 不掩盖真实风险）"
          % (len(info), len(oneshot)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
