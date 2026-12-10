#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_estate_click.py —— 探索玩法「点立绘→播遭遇→记 seen」整链真机点击探针

为什么存在（判据 35qf）：
  2026-10-23 第 5 件套上线后，「点立绘说话」这条链**只有静态门禁锁**
  （`check_estate_map.py` ⑬ 组核代码在场），运行期是裸奔——屏上按钮画了没画、
  点了有没有反应、播完有没有记 seen，静态检查一律看不见。
  真机截图也只证明「画上屏了」，证明不了「点得动」。

🔴 形态：用 **Ren'Py 官方 test 框架**（`renpy.exe <proj> test <case>` ＋ `testcase` DSL
   ＋ `renpy.test.testmouse`），⛔ 不是自造 timer 屏／⛔ 不是 `renpy.pause` 试凑。
  实测对照（2026-10-23 本机）：
    · timer 屏驱动一帧能截图，但**发不出真实点击**；
    · `advance`（dismiss 键）在 modal 屏上**永不满足**（dismiss 被屏吃掉）⇒ 卡死超时；
    · 官方框架 + `click` 真发 pygame 鼠标事件、`exit` 语句干净退出：全程 10s、rc=0、
      `[rpytest] Status: PASSED`。

case 注册表（`--case` 选一；`--all` 三个全跑；2026-10-23 主人批「探针参数化 + 多 case」）：
  solo   一人一地：点立绘→播→再点幂等（原始五判据）
  empty  窗外无人：场内一个人都没有，点空处**不误触**（边界①）
  pair   同点两人：各点各的、互不抢、各自幂等（边界②；d3 黄昏肖像廊 kanae＋shizuma）

判据（solo 四态，缺一不可）：
  ① **入场基线**：进场景屏那一刻 `estate_cast_seen` 为空（否则②的「增长」无从谈起）
  ② **阳性**：点在场立绘 ⇒ 该人当刻遭遇被播 ⇒ `estate_cast_seen` 真增长（且增的是那一条）
  ③ **幂等**：同一人再点一次 ⇒ `estate_cast_seen` 不再增长（`estate_cast_seen_mark` 生效）
     🔴 **必须配反证**：只看「不再增长」会被「第二次其实没点中」冒充成通过 ⇒
        另核运行时轨迹里 `estate_cast_talk` 出现 **≥2 次**、`estate_cast_play` **只有 1 次**。
        前者证明第二次点击真被屏接住，后者证明是幂等在拦，不是没点到。
  ④ **干净退出**：进程自行退出 rc=0 ＋ 官方框架 `Status: PASSED`。
empty 另核：点完全场仍空 ＋ talk=0/play=0（连分派都没进——不是「进了分派没播」）；
  反证＝官方框架保证每个 click 语句真发了事件（PASSED）＋ HERE/TIME 与参数一致（真进了那个场）。
pair 另核：seen 依次长成 {A}→{A,B}→{A,B}（各点各的、各点不再长）；
  反证＝talk≥4 且 play==2（四次点击全被接住、各播一次，不是「没点中」）。

入口：副本 `game/_voice_probe.rpy` 的 `label splashscreen` 分发（35mx/35pz 同族），
  ⛔ 不挂 main.rpy 的 `label start`（boot 链只在 splashscreen，实证挂 start 永不执行）。

⚠️ 本探针**只改副本**：立绘 id 已固化在生产场景屏（纯测试锚点，不影响渲染），
  其余（探针 rpy、splashscreen 分发）全部注入副本，`clean()` 连副本一起删。

产物：
  tools/_estate_click_probe_<case>.txt   各 case 三态读数＋轨迹（结论摘要，≤40 行）
  tools/_estate_click_rpytest_<case>.txt 官方 test 报告全文（仅在失败时供查）

用法：
  python tools/probe_estate_click.py                 # 默认 solo
  python tools/probe_estate_click.py --case pair     # 跑同点两人
  python tools/probe_estate_click.py --all           # 三个 case 顺序全跑
  python tools/probe_estate_click.py --keep          # 保留副本（排障用）
"""
import argparse
import ast
import io
import os
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_scaffold import ProbeSandbox, SDK  # noqa: E402
import wb_io                                    # noqa: E402  ★ 安全写盘（check_write_guard）

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")


def res_path(case):
    return os.path.join(TOOLS, "_estate_click_probe_%s.txt" % case)


def rpytest_path(case):
    return os.path.join(TOOLS, "_estate_click_rpytest_%s.txt" % case)


## ── case 注册表 ──────────────────────────────────────────────────────────
##   谁·哪天·哪个时段·在哪，必须与 data/estate_cast.rpy 里真存在的条目对齐
##   ⚠️ 换角色前先核：该 (day,time,place,who) 是否有 cast 条目，否则阳性判据永远不成立（假红）。
##   steps 语义：("dump", tag) 记三态｜("talk", who) 点立绘＋推台词｜("click", (x,y)) 点空处。
CASES = {
    # ── solo：一人一地（原始 case）──
    "solo": {
        "title": "一人一地 · 点立绘→播→再点幂等",
        "day": 3, "place": "portrait_hall", "time": "黄昏",
        "eids": ["cast_kanae_portrait_d3"],
        "steps": [
            ("dump", "T0_入场"),
            ("talk", "kanae"),
            ("dump", "T1_点立绘后"),
            ("talk", "kanae"),
            ("dump", "T2_再点一次后"),
        ],
    },
    # ── empty：窗外无人（边界①）——hall 在 d3 没有任何 cast 登记 ⇒ 投影零在场 ──
    #   点三处「若有立绘本该站人」的横位 ＋ 一处角落空地，全部应当无事发生。
    #   ⛔ 别换成「有人但没话说」的场：那是 idle 线，不是本 case 要守的「点空处不误触」。
    "empty": {
        "title": "窗外无人 · 点空处不误触",
        "day": 3, "place": "hall", "time": "昼",
        "eids": [],
        "steps": [
            ("dump", "T0_入场"),
            ("click", (0.34, 0.62)),
            ("click", (0.50, 0.62)),
            ("click", (0.66, 0.62)),
            ("click", (0.03, 0.03)),
            ("dump", "T1_点空处后"),
        ],
    },
    # ── pair：同点两人各点各的（边界②）──
    #   d3 黄昏肖像廊：加奈绘＋静马两条遭遇同时段同地点并立（estate_cast.rpy 已核）。
    #   点 A 播 A、点 B 播 B、再点各不再播 —— 互不抢占、各自幂等。
    "pair": {
        "title": "同点两人 · 各点各的互不抢",
        "day": 3, "place": "portrait_hall", "time": "黄昏",
        "eids": ["cast_kanae_portrait_d3", "cast_shizuma_portrait_d3"],
        "steps": [
            ("dump", "T0_入场"),
            ("talk", "kanae"),
            ("dump", "T1_点了A"),
            ("talk", "shizuma"),
            ("dump", "T2_点了B"),
            ("talk", "kanae"),
            ("talk", "shizuma"),
            ("dump", "T3_各再点一次"),
        ],
    },
    # ── miyako：新立绘专项（2026-10-23 批 A）──
    #   宫古原是 who="" 死数据（无立绘⇒场景屏跳过⇒无触发点）。本批出了
    #   spr_miyako_01 并接线五处 ⇒ 本 case 守「死数据变活立绘」这条判据：
    #   入场投影得到 cast_miyako_storage_d3、点立绘推进、再点幂等。
    #   ⚠️ 宫古无 Character（角色集：无直接台词）⇒ 播的是 head/tail 旁白，
    #      判据仍按 seen 记账，⛔ 不依赖 speaker 非 None（那也是合法形态）。
    "miyako": {
        "title": "新立绘专项 · 宫古死数据已盘活",
        "day": 3, "place": "storage_room", "time": "昼",
        "eids": ["cast_miyako_storage_d3"],
        "steps": [
            ("dump", "T0_入场"),
            ("talk", "miyako"),
            ("dump", "T1_点立绘后"),
            ("talk", "miyako"),
            ("dump", "T2_再点一次后"),
        ],
    },
}

PROBE_HEAD = '''# -*- coding: utf-8 -*-
# _estateclick_probe.rpy —— 探索玩法点立绘整链真机点击探针（由 tools/probe_estate_click.py 生成）
# 跑完随副本一起删（⛔ 不在真实项目留 .rpy/.rpyc）
init python:
    import os as _ek_os
    store._ek_armed = _ek_os.environ.get("YYZA_ESTATE_CLICK") == "1"

    def _ek_w(msg):
        try:
            with open(r"__RES__", "a", encoding="utf-8") as _ek_f:
                _ek_f.write(str(msg) + "\\n")
                _ek_f.flush()
        except Exception:
            pass

    def _ek_seen():
        return list(getattr(store, "estate_cast_seen", []) or [])

    def _ek_dump(tag):
        _ek_w("%s SEEN=%r HERE=%r TIME=%r" % (
            tag, _ek_seen(),
            getattr(store, "estate_here", "?"), getattr(store, "estate_time", "?")))

    def _ek_lbl(label, abnormal):
        _ek_w("LABEL " + str(label))
    config.label_callbacks.append(_ek_lbl)

label _estateclick_entry:
    python:
        _ek_w("entry reached")
        store.ai_config["current_day"] = __DAY__
        store.estate_from_map = True
        store.estate_here = "__PLACE__"
        store.estate_time = "__TIME__"
        store.estate_cast_seen = []
    jump estate_scene_view

testcase estate_click:
'''

## 推台词（对话/旁白推进）：modal 屏上 `advance` 永不满足 ⇒ 点屏角空白推（35qf 实测）
_ADV = ('    click pos (0.03, 0.03)\n'
        '    pause 0.8\n') * 4


def render_steps(steps):
    """把 case 的 steps 渲染成 testcase DSL 体。"""
    out = ["    pause 2.5\n"]
    for st in steps:
        k = st[0]
        if k == "dump":
            out.append('    run Function(_ek_dump, "%s")\n' % st[1])
        elif k == "talk":
            out.append('    click id "estate_cast_%s"\n' % st[1])
            out.append("    pause 1.2\n")
            out.append(_ADV)
            out.append("    pause 1.4\n")
        elif k == "click":
            out.append("    click pos (%.2f, %.2f)\n" % (st[1][0], st[1][1]))
            out.append("    pause 0.8\n")
        else:
            raise ValueError("未知 step 类型：%r" % (st,))
    out.append("    exit\n")
    return "".join(out)


def build_probe(case):
    return PROBE_HEAD + render_steps(case["steps"])


def fill_placeholders(sb, case, res):
    """占位符替换：__RES__/__DAY__/__PLACE__/__TIME__（⛔ 不在模板里散落 .replace 链）。"""
    vp = os.path.join(sb.copy, "game", "_estateclick_probe.rpy")
    raw = io.open(vp, "rb").read()
    crlf = raw.count(b"\r\n")
    eol = "\r\n" if crlf >= (raw.count(b"\n") - crlf) else "\n"
    text = raw.decode("utf-8")
    for k, v in (("__RES__", res.replace(chr(92), "/")),
                 ("__DAY__", str(case["day"])),
                 ("__PLACE__", case["place"]),
                 ("__TIME__", case["time"])):
        text = text.replace(k, v)
    with io.open(vp, "wb") as f:
        f.write(text.encode("utf-8"))
    pc = os.path.splitext(vp)[0] + ".rpyc"
    if os.path.exists(pc):
        os.remove(pc)
    sb.log("占位符已替换（eol=%s day=%d place=%s time=%s）"
           % ("CRLF" if eol == "\r\n" else "LF", case["day"], case["place"], case["time"]))


def inject_splashscreen(sb):
    """在副本 _voice_probe.rpy 的 `label splashscreen:` 下注入分发（35mx）。"""
    vp = os.path.join(sb.copy, "game", "_voice_probe.rpy")
    raw = io.open(vp, "rb").read()
    crlf = raw.count(b"\r\n")
    eol = "\r\n" if crlf >= (raw.count(b"\n") - crlf) else "\n"
    text = raw.decode("utf-8")
    anchor = "label splashscreen:" + eol
    if anchor not in text:
        raise RuntimeError("副本 _voice_probe.rpy 找不到 splashscreen 锚点")
    if "_ek_armed" in text:
        sb.log("splashscreen 分发已存在，跳过")
        return
    branch = (eol + '    if getattr(renpy.store, "_ek_armed", False):'
              + eol + "        jump _estateclick_entry" + eol)
    text = text.replace(anchor, anchor + branch, 1)
    with io.open(vp, "wb") as f:
        f.write(text.encode("utf-8"))
    pc = os.path.splitext(vp)[0] + ".rpyc"
    if os.path.exists(pc):
        os.remove(pc)
    sb.log("已注入 splashscreen 分发（eol=%s）" % ("CRLF" if eol == "\r\n" else "LF"))


def parse_marks(text):
    """从结果文件抠出各 T* 三态的 SEEN/HERE/TIME（ast.literal_eval，⛔ 不 eval）。

    ⚠️ tag 动态识别（`T\\S+`）：case 多样化后⛔ 再写死三 tag（pair 有 T3）。
    """
    out = {}
    for line in text.splitlines():
        if not line.startswith("T") or " SEEN=" not in line:
            continue
        tag = line.split(" ", 1)[0]
        i = line.find("SEEN=")
        j = line.find(" HERE=")
        if not (i >= 0 and j > i):
            continue
        rec = {}
        try:
            rec["seen"] = ast.literal_eval(line[i + 5:j])
        except Exception:
            rec["seen"] = None
        k = line.find("TIME=", j)
        if k >= 0:
            try:
                rec["here"] = ast.literal_eval(line[j + 6:k])
            except Exception:
                rec["here"] = None
            try:
                rec["time"] = ast.literal_eval(line[k + 5:])
            except Exception:
                rec["time"] = None
        out[tag] = rec
    return out


def _fmt_marks(marks):
    return " ".join("%s=%r" % (t, marks[t].get("seen")) for t in sorted(marks))


def judge(case_name, case, marks, got, rpytest, rc, secs):
    """按 case 分派判据；返回 (ok, lines)。"""
    t0 = marks.get("T0_入场")
    base = t0.get("seen") if t0 else None
    n_talk = got.count("LABEL estate_cast_talk")
    n_play = got.count("LABEL estate_cast_play")
    c_exit = (rc == 0) and ("Status: PASSED" in rpytest)
    # 参数真生效：进了 case 指定的场（empty 的反证地基——别把「压根没进场景」当「点空处没事」）
    c_param = bool(t0) and t0.get("here") == case["place"] and t0.get("time") == case["time"]
    lines = ["case：%s（day=%d place=%s time=%s）"
             % (case.get("title", case_name), case["day"], case["place"], case["time"])]

    if case_name == "solo" or len(case["eids"]) == 1:
        # ⚠️ 2026-10-23：pagi 由「case 名 == solo」改为「eids 只有一条」——
        #   新增单人 case（如 miyako 新立绘专项）只要照 solo 的 marks 命名
        #   （T1_点立绘后／T2_再点一次后）就自动复用本判据，⛔ 不必再抄一份。
        t1 = (marks.get("T1_点立绘后") or {}).get("seen")
        t2 = (marks.get("T2_再点一次后") or {}).get("seen")
        eid = case["eids"][0]
        c0 = base == []
        c1 = bool(t1) and len(t1) == 1 and t1[0] == eid
        c2 = bool(t2) and t2 == t1
        c2b = (n_talk >= 2) and (n_play == 1)
        lines.append("① 入场基线 SEEN 为空（点之前确实没播过）      : %s %r"
                     % ("✅" if c0 else "⛔", base))
        lines.append("② 点立绘 → 该条遭遇被播并记 seen（阳性）      : %s %r"
                     % ("✅" if c1 else "⛔", t1))
        lines.append("③ 同一人再点 → seen 不再增长（幂等）           : %s %r"
                     % ("✅" if c2 else "⛔", t2))
        lines.append("④ 幂等反证：第二次真点到了、是幂等在拦         : %s talk=%d play=%d"
                     % ("✅" if c2b else "⛔", n_talk, n_play))
        lines.append("⑤ 进程自行退出 rc=0 且官方框架 PASSED          : %s rc=%s %.1fs"
                     % ("✅" if c_exit else "⛔", rc, secs))
        ok = c0 and c1 and c2 and c2b and c_exit and c_param
    elif case_name == "empty":
        t1 = (marks.get("T1_点空处后") or {}).get("seen")
        c0 = base == []
        c1 = t1 == []
        c2 = (n_talk == 0) and (n_play == 0)
        lines.append("① 入场基线 SEEN 为空（现场确实没人）          : %s %r"
                     % ("✅" if c0 else "⛔", base))
        lines.append("② 点完四处空位 → SEEN 仍为空（不误触）        : %s %r"
                     % ("✅" if c1 else "⛔", t1))
        lines.append("③ 轨迹 talk=0/play=0（连分派都没进）          : %s talk=%d play=%d"
                     % ("✅" if c2 else "⛔", n_talk, n_play))
        lines.append("④ 参数真生效：HERE/TIME＝case 指定场          : %s %r/%r"
                     % ("✅" if c_param else "⛔",
                        (t0 or {}).get("here"), (t0 or {}).get("time")))
        lines.append("⑤ 进程自行退出 rc=0 且官方框架 PASSED          : %s rc=%s %.1fs"
                     % ("✅" if c_exit else "⛔", rc, secs))
        ok = c0 and c1 and c2 and c_exit and c_param
    else:  # pair（eids 两条）
        t1 = (marks.get("T1_点了A") or {}).get("seen")
        t2 = (marks.get("T2_点了B") or {}).get("seen")
        t3 = (marks.get("T3_各再点一次") or {}).get("seen")
        ea, eb = case["eids"][0], case["eids"][1]
        c0 = base == []
        c1 = t1 == [ea]
        c2 = bool(t2) and sorted(t2) == sorted([ea, eb])
        c3 = bool(t3) and t3 == t2
        c4 = (n_talk >= 4) and (n_play == 2)
        lines.append("① 入场基线 SEEN 为空                          : %s %r"
                     % ("✅" if c0 else "⛔", base))
        lines.append("② 点 A → 只播 A 那条（各点各的其一）          : %s %r"
                     % ("✅" if c1 else "⛔", t1))
        lines.append("③ 点 B → B 也播、seen 长成两条（不互相抢）    : %s %r"
                     % ("✅" if c2 else "⛔", t2))
        lines.append("④ 各再点一次 → 都不再增长（各自幂等）         : %s %r"
                     % ("✅" if c3 else "⛔", t3))
        lines.append("⑤ 反证：四次点击全被接住、各播一次            : %s talk=%d play=%d"
                     % ("✅" if c4 else "⛔", n_talk, n_play))
        lines.append("⑥ 进程自行退出 rc=0 且官方框架 PASSED          : %s rc=%s %.1fs"
                     % ("✅" if c_exit else "⛔", rc, secs))
        ok = c0 and c1 and c2 and c3 and c4 and c_exit and c_param

    if not c_param:
        lines.append("⛔ 参数没生效（HERE/TIME ≠ case）——上面的增长读数全部存疑")
    lines.append("")
    lines.append("三态：%s" % _fmt_marks(marks))
    lines.append("VERDICT: %s" % ("PASS" if ok else "FAIL"))
    return ok, lines


def run_case(case_name, keep=False):
    case = CASES[case_name]
    res = res_path(case_name)
    rpy_out = rpytest_path(case_name)
    for p in (res, rpy_out):
        if os.path.exists(p):
            os.remove(p)
    ## ⚠️ 写盘一律走 `wb_io.write_checked`（判据 35hz/35ia：裸 io.open("w") 是
    ##    `check_write_guard` 的红灯来源）——本器每轮写盘都走它。
    ##    · 首写：无 .bak 可备份 ⇒ backup_tag=None
    ##    · 必须含种别串，防「写成功但内容错位」
    wb_io.write_checked(
        res,
        "探索玩法点立绘整链真机点击探针 %s\n" % time.strftime("%Y-%m-%d %H:%M:%S")
        + "case=%s 参数：day=%d place=%s time=%s 期望遭遇=%s\n"
        % (case_name, case["day"], case["place"], case["time"],
           ",".join(case["eids"]) or "（无）"),
        "\n", backup_tag=None, must_contain=("真机点击探针",))

    sb = ProbeSandbox("estateclick", timeout=150, keep=keep)
    rpytest = ""
    rc = None
    secs = 0.0
    try:
        sb.link_copy()
        sb.inject_probe(build_probe(case))
        fill_placeholders(sb, case, res)
        inject_splashscreen(sb)
        if not sb.lint():
            print("⛔ 副本 lint 未过，中止（探针语法错会静默堵死启动）")
            return False, ["⛔ 副本 lint 未过", "VERDICT: FAIL"]
        env = dict(os.environ)
        env["RENPY_SKIP_MAIN_MENU"] = "1"
        env["YYZA_ESTATE_CLICK"] = "1"
        t0 = time.time()
        try:
            pr = subprocess.run([SDK, sb.copy, "test", "estate_click"], env=env,
                                capture_output=True, timeout=120)
            rc = pr.returncode
            rpytest = ((pr.stdout or b"").decode("utf-8", "replace")
                       + "\n--- STDERR ---\n"
                       + (pr.stderr or b"").decode("utf-8", "replace"))
        except subprocess.TimeoutExpired:
            rc = "TIMEOUT"
        secs = time.time() - t0
        sb.kill_leftovers()
        ## 官方 test 报告全文：只在失败时给人看，但每轮都落盘（供事后回溯）
        wb_io.write_checked(rpy_out, rpytest or "（无输出）\n", "\n",
                            backup_tag=None, must_contain="rpytest")
    finally:
        sb.clean()

    got = (io.open(res, encoding="utf-8", errors="replace").read()
           if os.path.exists(res) else "")
    marks = parse_marks(got)
    ok, lines = judge(case_name, case, marks, got, rpytest, rc, secs)

    print("=" * 78)
    print("探索玩法点立绘整链真机点击探针 · case=%s" % case_name)
    print("=" * 78)
    print("\n".join(lines))
    for ln in got.splitlines():
        if ln.startswith("LABEL "):
            print("  " + ln)
    with io.open(res, "a", encoding="utf-8", newline="") as f:
        f.write("\n".join(lines) + "\n")
    if not ok:
        print("\n⚠️ 官方 test 全文见：%s" % rpy_out)
    return ok, lines


def main(argv=None):
    ap = argparse.ArgumentParser(description="探索玩法点立绘整链真机点击探针")
    ap.add_argument("--case", choices=sorted(CASES), default="solo",
                    help="跑哪个 case（默认 solo）")
    ap.add_argument("--all", action="store_true", help="三个 case 顺序全跑")
    ap.add_argument("--keep", action="store_true", help="保留副本排障（默认全清）")
    a = ap.parse_args(argv)

    names = sorted(CASES) if a.all else [a.case]
    results = []
    for nm in names:
        ok, _lines = run_case(nm, keep=a.keep)
        results.append((nm, ok))
    if len(results) > 1:
        print("=" * 78)
        for nm, ok in results:
            print("  case %-6s : %s" % (nm, "PASS" if ok else "FAIL"))
        print("汇总：%d/%d case 通过" % (sum(1 for _n, o in results if o), len(results)))
    return 0 if all(o for _n, o in results) else 1


if __name__ == "__main__":
    sys.exit(main())
