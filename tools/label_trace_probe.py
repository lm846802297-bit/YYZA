#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/label_trace_probe.py —— 动态派发接线的**真机验收范式**（label_callbacks 轨迹取证）

⭐ 2026-10-23 从 `_probe_estate_flow.py`（探索玩法 B/C 接线抽验 3/3，看板 §七百六十二）推广。
   适用面：**一切 `jump expression`／变量派发／`call screen` 后分流**的接线——
   静态断言只能证「代码形态在」，本范式证「运行时真的走到了该到的 label」。

用法（新接线批次照抄）：

    from label_trace_probe import run_cases
    run_cases("<批次名>", cases=[...], timeout=110)

CASES 结构（list[dict]，每案＝一次真机启动）：

    {
      "id": "case1",                        # 案号（进 env 与报告；⛔ 重复）
      "setup": ["store.estate_from_map = True", ...],  # 跳转前置状态（python 语句）
      "jump": "search_portrait_hall",       # 派发入口 label（真实接线目标）
      "need": ["LABEL estate_map_loop"],    # 期望到达（"LABEL <label>" 子串）
      "ban":  ["LABEL d2_mitsue"],          # ⛔ 违禁（主线推进点／剧透段等，一个都不许出现）
    }

机制（详见看板 §七百六十二）：
  · `config.label_callbacks`（ast.py:1152，每 label 转移触发）落盘运行时标签轨迹
    ——⭐ 比截图强：35kx 无头截图恒黑，标签回调是引擎级事实。
  · skip=fast（interact 回调每轮强制）＋ `start_investigation` 在 skipping 下自动收集
    直返（flags.rpy:735）⇒ 对话与勘验屏全无交互穿行。
  · 到达终 label 后屏阻塞 ⇒ 驱动侧 timeout 杀窗（17j）；probe_scaffold 副本即隔离、
    跑完即清（判据 G：每副本 ≈1.4G）。
  · 入口（35mx）：副本 `_voice_probe.rpy` `label splashscreen` 分发 ＋ env
    `YYZA_LT_NAME=<name>`＋`YYZA_LT_CASE=<i>` 武装；⛔ 不用 --warp（批 BM 实证）。

CLI：
    python tools/label_trace_probe.py --check   # 静态自检（jump 目标全库存在＋表结构合法；
                                                # 35ny：rc=0 ≠ 射程里有东西，先证目标在）
    python tools/label_trace_probe.py selftest  # 生成器自检（不启动游戏）
"""
import argparse
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probe_scaffold as _ps  # noqa: E402
import wb_io  # noqa: E402  （写盘全走 write_checked——35hz/35ia 硬闸，check_write_guard）
from probe_scaffold import ProbeSandbox  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.path.join(ROOT, "YYZA", "game")
NL = chr(92) + "n"


# ── 静态自检（⛔ 盲跑前先证 jump 目标存在：35ny 射程自检）──
def _all_labels():
    out = set()
    for dp, _dn, fns in os.walk(GAME):
        for fn in fns:
            if not fn.endswith(".rpy") or ".bak" in fn:
                continue
            try:
                s = io.open(os.path.join(dp, fn), encoding="utf-8", errors="replace").read()
            except Exception:
                continue
            out.update(re.findall(r"^label\s+([A-Za-z_]\w*)\s*:", s, re.M))
    return out


def check_cases(cases):
    """返回错误清单（空＝过）。35km 同族：判据/案例必须可达，⛔ 盲跑。"""
    errs = []
    if not cases:
        return ["cases 为空"]
    ids = [c.get("id", "") for c in cases]
    if len(set(ids)) != len(ids):
        errs.append("案号重复：%s" % ids)
    labels = _all_labels()
    for c in cases:
        cid = c.get("id", "?")
        if c.get("jump") not in labels:
            errs.append("%s：jump 目标 label 不存在：%s" % (cid, c.get("jump")))
        if not c.get("need"):
            errs.append("%s：need 为空（没有期望＝对照不成立，35fq①）" % cid)
        if not c.get("ban"):
            errs.append("%s：ban 为空（只证「到了」不证「没走岔」，35jg 两侧同证）" % cid)
        for st in c.get("setup", []):
            if not isinstance(st, str) or not st.strip():
                errs.append("%s：setup 语句非法：%r" % (cid, st))
    return errs


# ── 探针生成 ──
def build_probe(name, cases):
    """生成探针 .rpy 文本（LF；inject_probe 会按副本行尾转换）。"""
    res_path = default_result_path(name)
    L = []
    A = L.append
    A("# -*- coding: utf-8 -*-")
    A("# _%s_probe.rpy —— label_callbacks 轨迹取证（label_trace_probe 生成 · 一次性，驱动侧清场）" % name)
    A("# 入口：_voice_probe.rpy label splashscreen 分发（35mx）＋ YYZA_LT_NAME/%YYZA_LT_CASE")
    A("init python:")
    A("    import os as _lt_os0")
    A('    store._lt_armed = (_lt_os0.environ.get("YYZA_LT_NAME") == "%s")' % name)
    A("    def _lt_cb(label, abnormal):")
    A("        try:")
    A('            with open(r"%s", "a", encoding="utf-8") as _f:' % default_lblog_path(name))
    A('                _f.write("LABEL %%s|abnormal=%%s%s" %% (label, abnormal))' % NL)
    A("        except Exception:")
    A("            pass")
    A("    config.label_callbacks.append(_lt_cb)")
    A("")
    A("label _%s_probe_entry:" % name)
    A("    python:")
    A("        import os as _eo")
    A('        config.skipping = "fast"')
    A("        _preferences.text_speed = 99")
    A('        _lt_case = _eo.environ.get("YYZA_LT_CASE", "0")')
    A("        def _lt_interact():")
    A('            config.skipping = "fast"')
    A("        config.interact_callbacks.append(_lt_interact)")
    A('        with open(r"%s", "a", encoding="utf-8") as _f:' % res_path)
    A('            _f.write("case=%%s start%s" %% _lt_case)' % NL)
    for i, c in enumerate(cases):
        A('    if _lt_case == "%d":' % i)
        if c.get("setup"):
            A("        python:")
            for st in c["setup"]:
                A("            " + st)
        A("        jump %s" % c["jump"])
    A("")
    return "\n".join(L)


def default_result_path(name):
    return os.path.join(HERE, "_labeltrace_%s_result.txt" % name)


def default_lblog_path(name):
    return os.path.join(HERE, "_labeltrace_%s_labels.log" % name)


def _append_checked(path, text):
    """追加＝读-改-写，落 wb_io.write_checked（35hz/35ia 硬闸；结果文件统一 LF）。"""
    old = ""
    if os.path.exists(path):
        old = io.open(path, encoding="utf-8", newline="").read()
    wb_io.write_checked(path, old + text, eol="\n")


def inject_splashscreen(sb, name):
    """把分发分支插进副本 _voice_probe.rpy（35mx；⛔ 不碰真项目）。"""
    vp = os.path.join(sb.copy, "game", "_voice_probe.rpy")
    raw = io.open(vp, "rb").read()
    crlf = raw.count(b"\r\n")
    eol = b"\r\n" if crlf >= (raw.count(b"\n") - crlf) else b"\n"
    text = raw.decode("utf-8")
    anchor = "label splashscreen:" + eol.decode("ascii")
    assert anchor in text, "副本 _voice_probe.rpy 找不到 splashscreen 锚点"
    marker = "_lt_armed"
    if marker in text:
        sb.log("splashscreen 分发已存在，跳过")
        return
    branch = ("\n    if getattr(renpy.store, \"_lt_armed\", False):\n"
              "        jump _%s_probe_entry\n" % name)
    text = text.replace(anchor, anchor + branch.replace("\n", eol.decode("ascii")), 1)
    wb_io.write_checked(vp, text, eol=eol.decode("ascii"))
    pc = os.path.splitext(vp)[0] + ".rpyc"
    if os.path.exists(pc):
        os.remove(pc)
    sb.log("已在副本 _voice_probe.rpy 注入轨迹分发（eol=%s，已删 .rpyc）"
           % ("CRLF" if eol == b"\r\n" else "LF"))


# ── 主入口 ──
def _poll_run(sb, env, timeout, lb, stop_seq):
    """启动真机并轮询 labels 日志；**最后一个 need 标记出现即提前杀窗**。

    ⛔ 不等满超时的原因（2026-10-23 estatereplay case2 实证）：fast-skip 模式下引擎会
    **自动选项单/穿透屏**，到达终 label 后轨迹继续乱走（search_hub→鸦舍塔→…）——
    后段是 skip 噪声，混进 ban 检查会把正确的验收误判成违禁。提前杀＝噪声不产生。
    """
    if not os.path.exists(sb.flag):
        wb_io.write_checked(sb.flag, __import__("time").strftime("%Y-%m-%d %H:%M:%S"),
                            eol="\n")
    e = dict(os.environ)
    e["RENPY_SKIP_MAIN_MENU"] = "1"
    e.update(env)
    import subprocess as _sp
    import time as _t
    p = _sp.Popen([_ps.SDK, sb.copy, "run"], env=e,
                  stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
    t0 = _t.time()
    try:
        while _t.time() - t0 < timeout:
            if p.poll() is not None:
                break
            if os.path.exists(lb):
                try:
                    got = io.open(lb, encoding="utf-8", errors="replace").read()
                except Exception:
                    got = ""
                if stop_seq and all(x in got for x in stop_seq):
                    break
            _t.sleep(1.5)
        if p.poll() is None:
            p.wait(timeout=timeout)  # 再给一次机会自然退出
    except Exception:
        pass
    if p.poll() is None:
        sb._kill_pids([p.pid])
        sb.notes.append("终标记后/超时被杀")
    sb.killed = sb.kill_leftovers()
    sb.run_seconds = _t.time() - t0


def run_cases(name, cases, timeout=110, report=True):
    """跑全部案例。返回 True＝全过。⛔ 每副本 ≈1.4G，跑完自动清（判据 G）。

    语义（2026-10-23 修）：need 须**按序**出现；ban 只核「最后一个 need 之前」——
    终标记后的 skip 乱走是噪声（见 _poll_run 注）。
    """
    errs = check_cases(cases)
    if errs:
        print("⛔ 静态自检未过：")
        for e in errs:
            print("   " + e)
        return False
    res_path = default_result_path(name)
    probe_src = build_probe(name, cases)
    sb = ProbeSandbox(name)
    ok_all = True
    try:
        sb.link_copy()
        sb.inject_probe(probe_src)
        inject_splashscreen(sb, name)
        if not sb.lint():
            print("⛔ 副本 lint 未过，中止（详见副本 _lint_probe.log）")
            return False
        wb_io.write_checked(res_path, "label_trace 真机验收：%s（%d 案）\n"
                            % (name, len(cases)), eol="\n")
        for i, c in enumerate(cases):
            lb = default_lblog_path(name)
            if os.path.exists(lb):
                os.remove(lb)
            _poll_run(sb, {"YYZA_LT_NAME": name, "YYZA_LT_CASE": str(i)},
                      timeout, lb, c["need"])
            got = ""
            if os.path.exists(lb):
                got = io.open(lb, encoding="utf-8", errors="replace").read()
            seq = [l.split("|")[0] for l in got.splitlines() if l.startswith("LABEL")]
            # need 按序出现（子序列匹配）
            it = iter(seq)
            need_in_order = all(any(x == y for y in it) for x in c["need"])
            # ban 只核最后一个 need 之前的段
            if need_in_order and c["need"][-1] in seq:
                cut = len(seq) - 1 - seq[::-1].index(c["need"][-1])
            else:
                cut = len(seq)
            ban_hit = [x for x in c["ban"] if x in seq[:cut]]
            ok = need_in_order and not ban_hit
            ok_all = ok_all and ok
            line = ("%s %s｜need 按序命中=%s｜违禁 %s"
                    % (c["id"], "✅" if ok else "⛔", need_in_order,
                       ban_hit or "无"))
            print("   " + line)
            _append_checked(res_path, line + "\n  轨迹: " + " → ".join(seq) + "\n")
    finally:
        sb.clean()
    tail = "✅ 对照成立：%d/%d" % (len(cases), len(cases)) if ok_all else "⛔ 有 case 未成立"
    if report:
        print(tail)
    _append_checked(res_path, tail + "\n")
    return ok_all


def _selftest():
    """生成器自检（不启动游戏）：结构合法＋关键机制在文本里。"""
    demo = [{"id": "c1", "setup": ["store.x = True"], "jump": "start",
             "need": ["LABEL a"], "ban": ["LABEL b"]}]
    assert not check_cases(demo), check_cases(demo)
    t = build_probe("selftest", demo)
    for key in ("config.label_callbacks.append", 'config.skipping = "fast"',
                "interact_callbacks", "YYZA_LT_CASE", "jump start",
                "store.x = True", "_selftest_probe_entry"):
        assert key in t, "生成文本缺关键机制：%s" % key
    assert check_cases([{"id": "c1", "jump": "nowhere_xyz", "need": ["x"], "ban": ["y"]}]), \
        "自检必须抓出不存在目标"
    print("✅ selftest 通过（结构校验＋生成文本机制齐全＋坏案例可抓）")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="静态自检（不启动游戏）")
    args = ap.parse_args()
    if args.check:
        # 缺省演示面：无 cases 可给时只验证机制文本
        sys.exit(_selftest())
    sys.exit(_selftest())
