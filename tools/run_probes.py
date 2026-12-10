#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/run_probes.py —— 《有翼之暗》校验聚合入口（2026-10-10）

一条命令依次跑两组校验，任一失败即退出码非零（供 CI / pre-commit / 手动回归）：

  1) tools/check_rpy.py    —— 静态检查（C-01…C-14 可自动检查项）
                              🔴 判定口径 = **"零新增 FATAL"**（项目纪律）：
                              基线 FATAL=6（历史遗留探针文件，非本次引入）；
                              check_rpy 自身退出码 1 ＝"存在 FATAL"，但基线存在时
                              恒为 1——故聚合入口解析其输出的 FATAL 计数，
                              仅当 **FATAL > 基线 6** 才判失败。
  2) tests/_iwin_probe.py  —— 自由调查窗 A′ 运行时探针（副本实跑 Ren'py）
                              静态断言（earliest_day/jump_label/desc/current_day/
                              段尾分叉/语义不变式/B-1b 重读表）＋
                              运行时（开屏 d2 不崩 ＋ 主线流零回归双跳对拍）
                              退出码 0 = 全过；1 = 有失败

用法：
    python tools/run_probes.py              # 跑全部（check_rpy 快＋探针慢）
    python tools/run_probes.py --static     # 只跑 check_rpy
    python tools/run_probes.py --runtime    # 只跑探针
    python tools/run_probes.py --keep       # 失败也保留探针副本目录（调试用）
    python tools/run_probes.py --only <片段>  # 只跑台名含该片段的台（如 --only iwin）
    python tools/run_probes.py --help       # 只打印用法，⛔ 不执行任何探针（判据 35nq）

基线常量：FATAL_BASELINE = 6（2026-10-10 锁定：_d7_church_flow_probe / _a_flag_shot /
    _nb_pages_audit 探针类 FATAL＋C-02 R01/R06 双写＋C-06 Hxx，见 check-report.md）。
    若既有 FATAL 被修复，应同步下调此常量。

退出码：0 = 全部通过；1 = 任一失败（FATAL 超基线 / 探针失败 / 工具异常）。
"""
import os
import re
import subprocess
import sys

# 🔴 2026-10-16 修（三缺陷之一·既有雷）：GBK 控制台**直跑**本脚本时，子探针输出含
#   🔴（U+1F534）等非 GBK 字符，`_run` 内 `sys.stdout.write(r.stdout)` 即
#   UnicodeEncodeError 自崩（崩点在写子进程输出处 ⇒ 末行点名根本执行不到）。
#   经 run_checks.py 跑时其 CHILD_ENV 已给 PYTHONIOENCODING=utf-8 ⇒ 不炸，
#   故此雷只在直跑暴露。同 run_checks.py:31-33 加护栏。
#   ⛔ 护栏必须晚于 `import sys`（判据 35hk：历史批量补丁插在 import 前 ⇒ 31 工具 NameError）。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)

# 🔴 2026-11-06 补（判据 35nq）：本器一跑就开窗跑真机探针（分钟级），原先没有 --help
#   ⇒ 任何「查一下用法」的尝试都会把整套探针真的跑起来（实测 `--help` 被当成未知参数、
#   static+runtime 全跑）。⇒ 补只读出口 `--help`／`-h` 与作用域开关 `--only <片段>`。
ONLY = None
_KNOWN = (
    "check_rpy", "iwin_probe", "ep_runtime_probe", "ep_func_probe",
    "fin_jump_probe", "screen_sweep_probe", "transform_sweep_probe",
)

_USAGE = "\n".join([
    "run_probes.py —— 校验聚合入口（静态 check_rpy ＋ 6 台真机探针）",
    "",
    "用法：",
    "    python tools/run_probes.py                 # 跑全部（慢，会开窗）",
    "    python tools/run_probes.py --static        # 只跑 check_rpy（只读，秒级）",
    "    python tools/run_probes.py --runtime       # 只跑 6 台运行时探针",
    "    python tools/run_probes.py --only <片段>   # 只跑台名含该片段的台（如 --only iwin）",
    "    python tools/run_probes.py --keep          # 失败也保留探针副本目录（调试用）",
    "    python tools/run_probes.py --help          # 只打印本用法，⛔ 不执行任何探针",
    "",
    "台清单（--only 可匹配）：",
    "    check_rpy             静态检查（口径＝零新增 FATAL，基线 {base}）",
    "    iwin_probe            自由调查窗 A′ 运行时",
    "    ep_runtime_probe      出示问询屏",
    "    ep_func_probe         出示函数级",
    "    fin_jump_probe        Jump 语义",
    "    screen_sweep_probe    全屏渲染扫描",
    "    transform_sweep_probe 变换属性求值",
    "",
    "退出码：0＝全过；1＝任一失败；2＝--only 不匹配任何台（射程为空，⛔ 不算通过）。",
])


def _usage():
    # ⚠️ FATAL_BASELINE 定义在本函数之后 ⇒ 必须运行期求值（⛔ 别在模块级 % 格式化）
    print(_USAGE.format(base=FATAL_BASELINE))


def _want(name):
    """--only 过滤：None ⇒ 全跑；否则台名含该片段才跑。"""
    return ONLY is None or ONLY in name.lower()

# 基线：既有 FATAL 数（"零新增"纪律；修复既有项后下调）
FATAL_BASELINE = 6

# 🔴 2026-10-16：末行点名用**紧凑台名**（三缺陷之二/三）。run_checks.py 的 tail 契约：
#   正常案 = stdout 末 2 行 [:
# 90]；CRASH 案 = stderr 末行 [:
#70]；且 run_checks **不写任何日志**（全文仅两处 open() 均为读）⇒ tail 是唯一留存记录。
#   全名 6 台 145 字符必被 [:
# 90] 截断丢 3/6（fin_jump/screen_sweep/transform_sweep）。
#   紧凑预算（最坏 7 项含 check_rpy）：正常案 30(并发行)+3+50=83<90 ；CRASH 案 50<70 。
#   ⚠️ 查无此键 ⇒ 原样全名兜底（新探针忘登记短名只会回到旧行为，不会崩）。
_STAGE_SHORT = {
    "check_rpy（静态）": "check_rpy",
    "iwin_probe": "iwin",
    "ep_runtime_probe": "ep_rt",
    "ep_func_probe": "ep_fn",
    "fin_jump_probe": "fin",
    "screen_sweep_probe": "screen",
    "transform_sweep_probe": "xform",
}


def _run(name, cmd, cwd):
    """跑一个子进程，返回 (进程退出码, stdout+stderr 全文)。stdout 透传。"""
    print("\n===== [%s] =====" % name)
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError as e:
        print("!! 找不到可执行文件：%s（%s）" % (cmd[0], e))
        return 2, ""
    out = (r.stdout or "") + (r.stderr or "")
    sys.stdout.write(r.stdout or "")
    sys.stderr.write(r.stderr or "")
    print("===== [%s] 退出码 %d =====" % (name, r.returncode))
    return r.returncode, out


def _extract_fatal_count(text):
    """从 check_rpy 输出提取 FATAL 计数（形如 'FATAL=6' 或含 FATAL 的行）。"""
    m = re.search(r"FATAL\s*=\s*(\d+)", text)
    if m:
        return int(m.group(1))
    return -1  # 未解析到（check_rpy 未输出计数或异常）


def _snapshot_mtimes():
    """记录游戏源文件 mtime（用于检测探针运行期间的并发编辑）。

    🔴 2026-10-10：多次出现"外部进程并发编辑项目文件"（story_flowchart.rpy /
       turtle_soup.rpy / 遗留探针），探针抓到编辑中间态 → SyntaxError 假阳性
       EXIT=1。此快照用于跑完比对，若期间有文件被改 → 明确提示"结果可能受并发
       编辑影响"，避免把环境噪声误判成代码回归。
    """
    _root = os.path.join(PROJ, "YYZA", "game")
    _snap = {}
    for _dp, _ds, _fs in os.walk(_root):
        for _fn in _fs:
            if _fn.endswith(".rpy") and not _fn.startswith("_"):
                try:
                    _snap[os.path.join(_dp, _fn)] = os.path.getmtime(os.path.join(_dp, _fn))
                except OSError:
                    pass
    return _snap


def _report_concurrent_edits(snap_before):
    """比对 mtime 快照，报告探针运行期间被改动的源文件（非遗留探针）。"""
    _snap_after = _snapshot_mtimes()
    _changed = []
    for _p, _t0 in snap_before.items():
        _t1 = _snap_after.get(_p)
        if _t1 is not None and _t1 > _t0:
            _changed.append(os.path.relpath(_p, PROJ))
    return _changed


def main():
    global ONLY
    argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        _usage()
        return 0
    args = set(argv)
    for _i, _a in enumerate(argv):
        if _a == "--only" and _i + 1 < len(argv):
            ONLY = argv[_i + 1].strip().lower()
        elif _a.startswith("--only="):
            ONLY = _a.split("=", 1)[1].strip().lower()
    if ONLY is not None and not any(ONLY in _k.lower() for _k in _KNOWN):
        print("❌ --only「%s」不匹配任何台（已知：%s）" % (ONLY, "、".join(_KNOWN)))
        return 2
    want_static = "--runtime" not in args
    want_runtime = "--static" not in args
    keep = "--keep" in args
    print("▶ 作用域：%s%s%s" % (
        "全台" if ONLY is None else ("仅台名含「%s」" % ONLY),
        "｜静态" if want_static else "",
        "｜运行时" if want_runtime else "",
    ))

    code = 0
    failed = []  # 🔴 2026-10-16：收集失败台名，末行点名（run_checks 只取末 2 行 tail）
    # 🔴 2026-10-10：快照源文件 mtime，跑完比对——检测探针期间的并发编辑
    #   （外部进程同时改项目会让探针抓到中间态 → 假阳性，见 _report_concurrent_edits 说明）
    _snap_before = _snapshot_mtimes()

    if want_static and _want("check_rpy"):
        rc, out = _run("check_rpy（静态）",
                       [sys.executable, os.path.join(HERE, "check_rpy.py")], PROJ)
        # 🔴 零新增 FATAL 纪律：解析计数，仅超过基线才失败；
        #   进程退出码 1 是"存在 FATAL"的常值（基线即有 6 个），不直接判失败。
        fatal_n = _extract_fatal_count(out)
        if fatal_n == -1:
            print("!! 无法从 check_rpy 输出解析 FATAL 计数（check_rpy 可能异常退出）")
            code = 1
            failed.append("check_rpy（静态）")
        elif fatal_n > FATAL_BASELINE:
            print("❌ check_rpy FATAL=%d 超过基线 %d（新增 FATAL）" % (fatal_n, FATAL_BASELINE))
            code = 1
            failed.append("check_rpy（静态）")
        else:
            print("✅ check_rpy FATAL=%d ≤ 基线 %d（零新增，通过）" % (fatal_n, FATAL_BASELINE))
            if rc not in (0, 1):
                print("⚠ check_rpy 退出码异常 %d（非 0/1），请人工确认" % rc)
                code = 1
                failed.append("check_rpy（静态）")

    if want_runtime:
        # 探针默认清理副本目录；--keep 时保留（副本在 tests/_iwin_probe/YYZA）
        probe_cmd = [sys.executable, os.path.join(PROJ, "tests", "_iwin_probe.py")]
        if keep:
            probe_cmd.append("--keep")
        rc, _ = _run("iwin_probe（运行时）", probe_cmd, PROJ) if _want("iwin_probe") else (0, "")
        if rc != 0:
            code = 1
            failed.append("iwin_probe")
        # 轻井泽出示问询屏运行时（专项：headless 主探针点不了屏内按钮，须直入屏验证 UI 栈）
        ep_cmd = [sys.executable, os.path.join(PROJ, "tests", "_ep_runtime_probe.py")]
        rc2, _ = _run("ep_runtime_probe（出示问询屏）", ep_cmd, PROJ) if _want("ep_runtime_probe") else (0, "")
        if rc2 != 0:
            code = 1
            failed.append("ep_runtime_probe")
        # 轻井泽出示问询函数级（专项：直接调 use_evidence_on_person/P2 门控，不走屏）
        epf_cmd = [sys.executable, os.path.join(PROJ, "tests", "_ep_func_probe.py")]
        rc3, _ = _run("ep_func_probe（出示函数级）", epf_cmd, PROJ) if _want("ep_func_probe") else (0, "")
        if rc3 != 0:
            code = 1
            failed.append("ep_func_probe")
        # A′ 窗 Bug#55 语义探针（专项：Ren'Py Jump 是否穿过 try/except 清 active——
        #   须自动 Jump（on show）无需点击；断言 20 静态防 finally，本探针防 Ren'Py 升级改语义）
        fj_cmd = [sys.executable, os.path.join(PROJ, "tests", "_fin_jump_probe.py")]
        rc4, _ = _run("fin_jump_probe（Jump语义）", fj_cmd, PROJ) if _want("fin_jump_probe") else (0, "")
        if rc4 != 0:
            code = 1
            failed.append("fin_jump_probe")
        # 全 screen 渲染扫描（专项：Bug#56/#57/#58 类「屏渲染才炸」的 NameError 兜底——
        #   编译期不报、静态 grep 难判、headless 探针未必触达 → 运行时逐个渲染筛查）
        ss_cmd = [sys.executable, os.path.join(PROJ, "tests", "_screen_sweep_probe.py")]
        rc5, _ = _run("screen_sweep_probe（全屏渲染）", ss_cmd, PROJ) if _want("screen_sweep_probe") else (0, "")
        if rc5 != 0:
            code = 1
            failed.append("screen_sweep_probe")
        # 全 transform 属性求值扫描（专项：transform 体内属性表达式也是独立失败面——
        #   只挂屏上的 transform 平时从不求值，属性级 NameError/TypeError 会潜伏）
        tf_cmd = [sys.executable, os.path.join(PROJ, "tests", "_transform_sweep_probe.py")]
        rc6, _ = _run("transform_sweep_probe（变换属性）", tf_cmd, PROJ) if _want("transform_sweep_probe") else (0, "")
        if rc6 != 0:
            code = 1
            failed.append("transform_sweep_probe")

    # 🔴 并发编辑检测：探针运行期间若有源文件被改，结果可能反映"编辑中间态"
    _changed = _report_concurrent_edits(_snap_before)
    if _changed:
        print("\n⚠️ **并发编辑告警**：探针运行期间以下源文件被外部进程修改——"
              "结果可能受中间态影响（建议待编辑稳定后重跑）：")
        for _p in _changed[:10]:
            print("   · %s" % _p)
        if len(_changed) > 10:
            print("   · …另 %d 个" % (len(_changed) - 10))
    else:
        print("\n✅ 并发编辑检测：探针运行期间无源文件被外部修改（结果可信）")

    if code == 0:
        print("✅ 全部校验通过（static + runtime）")
    else:
        # 🔴 2026-10-16 末行点名（三修）：
        #  ① 紧凑台名（_STAGE_SHORT）——防 run_checks [:
        # 90]/[:
        #70] 截断丢台名（全名 6 台实测只存活 3/6）；
        #  ② stdout+stderr **双写**——正常案 run_checks 读 stdout 末 2 行、
        #     CRASH 案（子探针 Traceback 经 _run 转入 stderr）只读 stderr 末行，
        #     单写 stdout 时崩溃场景（恰是最需要点名的场景）点名行必被丢弃；
        #  ③ 行首加 \n——防上一子进程输出无结尾换行时点名行被黏进行尾
        #     （会被 [:
        # 70]/[:
        # 90] 一刀切掉台名）。
        _names = ",".join(_STAGE_SHORT.get(x, x) for x in failed) if failed else "未知"
        _line = "❌ 存在失败：" + _names
        print("\n" + _line)
        sys.stderr.write("\n" + _line + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
