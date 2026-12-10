#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：生成器漂移检查 check_gen_drift.py（判据 35dh④：每条判据都要阳性对照）。

设计：**全部工装都建在沙箱里**（⛔ 仓库零新增文件、⛔ 既有门禁零改动）
------------------------------------------------------------------
`check_gen_drift.py` 的「测什么」由登记表决定，而真实登记表 `tools/generators.json` 的 5 条
生成器全都依赖仓库里的大批源料（`脚本/真相圣经/*.md`、`docs/**`、`tools/docmap_roles.json`…），
沙箱无法低成本复现 ⇒ 用真实登记表**基线必不干净**（探针实测见文末）。
故本对照用 `patch_gate` 把**沙箱门禁副本**的 `REGISTRY` 换成沙箱内自建的最小登记表，
并在同一段补丁里把三件工装写进沙箱（生成器／登记表／产物种子）：

    <沙箱>/tools/_ctrl_gen.py        最小生成器（幂等：恒定写 "A\\nB\\nC\\n" 到沙箱根产物）
    <沙箱>/tools/_ctrl_generators.json  只登记这一条
    <沙箱>/_ctrl_out.txt             产物种子（门禁要求产物先存在，否则记「产物缺失」rc=1）

判定链（**与真门禁同一段代码**：`before=md5(产物)` → 备份 → 子进程重跑 → `after=md5(产物)`
        → 未漂移则删备份 / 有漂移则 `shutil.move(bak, out)` 还原，见 check_gen_drift.py:94-118）
    基线：产物现读 == 重跑 ⇒ ✅ 无漂移 ⇒ rc=0
    注入：产物尾追加 `NOISE-DRIFT-INJECTED`（＝「源已改、产物未重跑」的漂移态）
          ⇒ 重跑写回 "A\\nB\\nC\\n" ≠ 漂移态 ⇒ 门禁打印
             `❌ … ⚠️ 产物漂移（已还原）⇒ 请重跑生成器`、`以下生成物与源不一致`
          ⇒ rc=1

收尾复核（沙箱内 `atexit` 钩子，同样写在沙箱门禁副本里）：进程退出前打印产物终态与生成器执行次数
    `CTRL-FINAL NOISE-ABSENT 注入已还原 ran=2`
  ⇒ 一条断言同时证明「漂移确实被探测出来」＋「注入已被还原」＋「生成器真的在沙箱里跑过」。
"""
import io
import json
import os
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import sys

# 🔴 2026-10-29（判据 35nq 家族的核 D）：本对照会 spawn python 子进程（白盒③④ 跑生成器副本／
#    被判器副本），⛔ 不给子进程 UTF-8 环境 ⇒ 它 stdout 落 GBK，一 print 非 GBK 字符就
#    UnicodeEncodeError（假红）。模块级 setdefault 让所有子进程继承。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GEN_REL = "tools/_ctrl_gen.py"
REG_REL = "tools/_ctrl_generators.json"
OUT_REL = "_ctrl_out.txt"
RAN_REL = "_ctrl_ran.log"
NOISE = "NOISE-DRIFT-INJECTED"
SEED = "A\\nB\\nC\\n"          # 生成器恒定写出的内容（两处必须一致）

# ── 沙箱最小生成器源码（写进沙箱 tools/_ctrl_gen.py；幂等：同源同产物）──
GEN_SRC = (
    "#!/usr/bin/env python3\n"
    "# -*- coding: utf-8 -*-\n"
    '"""阳性对照临时生成器（**只存在于沙箱**）：幂等写产物 + 追加一次运行见证。"""\n'
    "import io\n"
    "import os\n"
    "\n"
    "D = os.path.dirname(os.path.abspath(__file__))\n"
    "SB = os.path.dirname(D)\n"
    "\n"
    'with io.open(os.path.join(SB, "_ctrl_out.txt"), "w", encoding="utf-8", newline="") as f:\n'
    '    f.write("A\\nB\\nC\\n")\n'
    'with io.open(os.path.join(SB, "_ctrl_ran.log"), "a", encoding="utf-8", newline="\\n") as f:\n'
    '    f.write("run\\n")\n'
)

# ── 沙箱门禁副本补丁：把 REGISTRY 换成沙箱自建登记表，并把三件工装写进沙箱 ──
PATCH = [
    (
        'REGISTRY = os.path.join("tools", "generators.json")',
        "# ── 阳性对照沙箱工装（由 tools/ctrl_gen_drift.py 注入；⛔ 仓库零新增文件）──\n"
        "_CTRL_D = os.path.dirname(os.path.abspath(__file__))\n"
        "_CTRL_SB = os.path.dirname(_CTRL_D)\n"
        'with open(os.path.join(_CTRL_D, "_ctrl_gen.py"), "w", encoding="utf-8", newline="\\n") as _f:\n'
        "    _f.write(" + repr(GEN_SRC) + ")\n"
        'with open(os.path.join(_CTRL_D, "_ctrl_generators.json"), "w", encoding="utf-8", newline="\\n") as _f:\n'
        "    _f.write(json.dumps({'generators': [{'gen': 'tools/_ctrl_gen.py',\n"
        "                                        'out': '_ctrl_out.txt',\n"
        "                                        'desc': '阳性对照临时生成器（沙箱内构造漂移）',\n"
        "                                        'idempotent': True}]}, ensure_ascii=False, indent=2))\n"
        'if not os.path.exists(os.path.join(_CTRL_SB, "_ctrl_out.txt")):\n'
        '    with open(os.path.join(_CTRL_SB, "_ctrl_out.txt"), "w", encoding="utf-8", newline="") as _f:\n'
        '        _f.write("A\\nB\\nC\\n")\n'
        "import atexit as _atexit\n"
        "\n"
        "\n"
        "def _ctrl_final():\n"
        "    _p = os.path.join(_CTRL_SB, \"_ctrl_out.txt\")\n"
        "    _t = open(_p, encoding=\"utf-8\", newline=\"\").read() if os.path.exists(_p) else \"<MISSING>\"\n"
        "    _r = os.path.join(_CTRL_SB, \"_ctrl_ran.log\")\n"
        "    _n = len(open(_r, encoding=\"utf-8\").read().splitlines()) if os.path.exists(_r) else 0\n"
        "    print(\"CTRL-FINAL \" + (\"终态=注入态（已还原：备份被 move 回原位，非 --fix 保留）\"\n"
        "                           if \"NOISE-DRIFT-INJECTED\" in _t\n"
        "                           else \"终态=生成器输出（未走还原分支）\")\n"
        "          + \" ran=%d\" % _n)\n"
        "\n"
        "\n"
        "_atexit.register(_ctrl_final)\n"
        'REGISTRY = os.path.join("tools", "_ctrl_generators.json")',
    ),
]

def check_self_check_logic():
    """白盒：self_check() 纯函数（判据 35ny「恒绿不可信」射程自检自己的射程）。"""
    import check_gen_drift as mod
    A = mod.ANCHOR_GENERATORS
    ok_sw = sorted(A) + ["tools/_pseudo_gen_%02d.py" % i for i in range(40 - len(A))]
    bad = []
    # ① 正常世界（条目够、锚点全在）不许红
    f1, _ = mod.self_check(8, set(ok_sw), True)
    if f1:
        bad.append(("白盒①正常世界误报红", f1))
    # ② 条目数塌下限 ⇒ 必须红
    f2, _ = mod.self_check(3, set(ok_sw), True)
    if not f2:
        bad.append("白盒②条目塌下限未报红")
    # ③ 锚点丢 1 个 ⇒ 必须红且点名**类别**
    lost_name = sorted(A)[0]
    f3, _ = mod.self_check(8, [x for x in ok_sw if x != lost_name], True)
    if not f3 or not any(lost_name in s for s in f3):
        bad.append("白盒③锚点丢失未红或未点名：%s" % f3)
    elif ("%s: %s" % (mod._label_of(A, lost_name), lost_name)) not in " ".join(f3):
        bad.append("白盒③锚点丢失未点出类别（应出现「%s: %s」）：%s"
                   % (mod._label_of(A, lost_name), lost_name, f3))
    # ④ 传 set（旧喂法）兜底「未分类」且不崩
    fs, _ = mod.self_check(8, [x for x in ok_sw if x != lost_name], True, anchors=set(A))
    if not fs:
        bad.append("白盒④传 set 未报红（旧喂法兼容路径失效）")
    elif ("%s: %s" % (mod._ANCHOR_UNLABELED, lost_name)) not in " ".join(fs):
        bad.append("白盒④传 set 未兜底「未分类」：%s" % fs)
    # ⑤ 沙箱侧（is_real_repo=False）必须跳过 ⇒ 不红
    f5, l5 = mod.self_check(0, set(), False)
    if f5 or l5 is not None:
        bad.append("白盒⑤沙箱侧未跳过（应返回 ([], None)）：%s / %s" % (f5, l5))
    if bad:
        print("🔴 白盒自检失败 %d 项：%s" % (len(bad), bad))
        return False
    print("✅ 白盒自检 5 项全过（①正常不红 ②塌下限必红 ③锚点丢必红且点名类别 ④set 兜底未分类 ⑤沙箱跳过）")
    return True


def check_autoheal_logic():
    """白盒（判据 35wk·补4）：`run_checks.is_autoindex_drift` 只对 **AUTO-INDEX 型**漂移为真。

    ⚠️ 必须用**子进程**评估：`tools/run_checks.py` 在模块级 `os.chdir(ROOT)`，
    本进程直接 `import` 会把工作目录拽回真仓库根、打断本对照沙箱里的相对路径。
    做法＝把断言脚本写进临时文件再 spawn（⛔ 不拼中文进 `-c` 命令行：argv 编码受控制台影响）。
    """
    import json
    import subprocess
    import tempfile
    snippet = (
        "import json, sys\n"
        "sys.path.insert(0, 'tools')\n"
        "import run_checks as R\n"
        "cases = {\n"
        "    'autoindex': '用途: MEMORY_DETAIL 节索引（写入头部 AUTO-INDEX 区）',\n"
        "    'genmod': 'tools/gen_memory_index.py',\n"
        "    'other': '✅ tools/gen_doc_map.py 0.1s 无漂移',\n"
        "    'empty': '',\n"
        "}\n"
        "out = {k: bool(R.is_autoindex_drift(v)) for k, v in cases.items()}\n"
        "out['_files'] = sorted(R.AUTOHEAL_FILES)\n"
        "out['_callable'] = callable(R.selfheal_autoindex)\n"
        "# ── 注入式驱动 maybe_autoheal_gen_drift（假 runner/healer，⛔ 不碰真仓库）──\n"
        "TAIL = cases['autoindex']\n"
        "GEN = {'file': 'check_gen_drift.py'}\n"
        "OTHER = {'file': 'check_doc_map.py'}\n"
        "calls = []\n"
        "def healer_ok():\n"
        "    calls.append('fix')\n"
        "    return True, '✅ 全部生成物与源一致'\n"
        "def runner_pass(_e):\n"
        "    calls.append('run')\n"
        "    return ('PASS', 0, 1.0, '✅ 无漂移 19')\n"
        "def runner_fail(_e):\n"
        "    calls.append('run')\n"
        "    return ('FAIL', 1, 1.0, '❌ 有漂移 1')\n"
        "def dirty_clean(_g):\n"
        "    return False, []\n"
        "h1, rc1, n1 = R.maybe_autoheal_gen_drift(GEN, TAIL, runner_pass, healer_ok, dirty_fn=dirty_clean)\n"
        "out['_heal_ok'] = [h1, rc1, bool(n1), calls[:]]\n"
        "calls[:] = []\n"
        "h2, _rc2, _n2 = R.maybe_autoheal_gen_drift(GEN, TAIL, runner_fail, healer_ok, dirty_fn=dirty_clean)\n"
        "out['_heal_still_red'] = [h2, calls[:]]\n"
        "calls[:] = []\n"
        "h3, _rc3, _n3 = R.maybe_autoheal_gen_drift(OTHER, TAIL, runner_pass, healer_ok, dirty_fn=dirty_clean)\n"
        "h4, _rc4, _n4 = R.maybe_autoheal_gen_drift(GEN, '其他生成物漂移', runner_pass, healer_ok, dirty_fn=dirty_clean)\n"
        "out['_no_heal'] = [h3, h4, calls[:]]\n"
        "# ── 归属先判（35lt·补）：产物在途 ⇒ 拒绝 --fix，且 healer ⛔ 零调用 ──\n"
        "calls[:] = []\n"
        "def dirty_yes(_g):\n"
        "    return True, ['MEMORY_DETAIL.md']\n"
        "def dirty_unknown(_g):\n"
        "    return False, []\n"
        "h5, rc5, n5 = R.maybe_autoheal_gen_drift(GEN, TAIL, runner_pass, healer_ok, dirty_fn=dirty_yes)\n"
        "out['_refuse'] = [h5, rc5, bool(n5 and n5.startswith('[拒绝自愈')), calls[:]]\n"
        "calls[:] = []\n"
        "h6, rc6, n6 = R.maybe_autoheal_gen_drift(GEN, TAIL, runner_pass, healer_ok, dirty_fn=dirty_unknown)\n"
        "out['_unknown_keeps_heal'] = [h6, rc6, calls[:]]\n"
        "out['_gens'] = [R.autoindex_generators(TAIL),\n"
        "                R.autoindex_generators('`tools/gen_bg_stock_index.py` 产物 x 漂移')]\n"
        "# ── 自愈记录必须是 dict（35wk·补4 修）：曾 3 元组 vs 4 元组解包 ⇒ 真自愈时 ValueError ──\n"
        "ra = R.heal_record('check_gen_drift.py', 1, 0)\n"
        "rb = R.heal_record('check_gen_drift.py', 1, 1)\n"
        "rc_ = R.heal_record('check_gen_drift.py', 1, 0, False)\n"
        "out['_rec'] = [sorted(ra), ra['fix_ok'], rb['fix_ok'], rc_['fix_ok']]\n"
        "out['_json'] = json.loads(json.dumps({'autoheal': [ra, rb]},\n"
        "                                      ensure_ascii=False))['autoheal'][0]['was']\n"
        # ── 📌 协议行（判据 35lt·补3）：只认门禁自报的归属行，且要剥掉尾部括号原因 ──\n"
        "#    实测 bug：不剥「（原因）」⇒ isfile 落空 ⇒ paths_in() 恒空 ⇒ 📮 只剩 tail 兜底 1 条。\n"
        "out['_proto'] = [\n"
        "    R.paths_in('📌 归属：tools/run_checks.py（未提交且已过 30 分钟窗口 ⇒ 归该文件的改动者）'),\n"
        "    R.paths_in('普通一行，提到 tools/run_checks.py 但没协议前缀'),\n"
        "    R.paths_in('📌 归属：tools/_archive_bak_20261029/x.rpy（夹具：归档区应跳过）'),\n"
        "    R.overdue_rel('tools/run_checks.py') != '',\n"
        "]\n"
        "print(json.dumps(out, ensure_ascii=False))\n"
    )
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fd, path = tempfile.mkstemp(prefix="ctrl_autoheal_", suffix=".py", dir=None)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(snippet)
        r = subprocess.run([sys.executable, path], cwd=root, env=env,
                           capture_output=True, timeout=120)
        out = (r.stdout or b"").decode("utf-8", "replace").strip()
        if r.returncode != 0 or not out:
            return False, ("子进程评估失败 rc=%s：%s"
                           % (r.returncode,
                              (r.stderr or b"").decode("utf-8", "replace")[:160]))
        try:
            got = json.loads(out.splitlines()[-1])
        except Exception:
            return False, "子进程输出不可解析：%s" % out[:160]
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    want = {"autoindex": True, "genmod": True, "other": False, "empty": False}
    bad = [(k, got.get(k), v) for k, v in want.items() if bool(got.get(k)) != v]
    if bad:
        return False, "判别口径不对（键, 实际, 期望）：%s" % bad
    _proto_want = [["tools/run_checks.py"], [], [], True]
    if got.get("_proto") != _proto_want:
        return False, ("📌 协议行解析不对（实际, 期望）：%r vs %r —— "
                       "`overdue_rel` 必须先剥掉 `（原因）`，且归档区路径要跳过"
                       % (got.get("_proto"), _proto_want))
    if got.get("_files") != ["check_gen_drift.py"]:
        return False, "AUTOHEAL_FILES 应只含 check_gen_drift.py，实际 %r" % got.get("_files")
    if not got.get("_callable"):
        return False, "run_checks.selfheal_autoindex 不可调用"
    # ② 自愈**修好了**才返回 handled=True，且必须「--fix → 复跑」两次调用
    h = got.get("_heal_ok") or []
    if list(h[:3]) != [True, 0, True]:
        return False, ("自愈成功路径返回不对（应为 [True, 0, 有备注]；"
                       "⚠️ 本用例已注入「产物干净」，若拿到 (True, None, …) ＝归属判定误拦）：%r"
                       % (h[:3],))
    if list(h[3] or []) != ["fix", "run"]:
        return False, "自愈应先 --fix 再复跑，实际调用序列 %r" % (h[3] if len(h) > 3 else None)
    # ③ 修完仍红 ⇒ ⛔ 不得降级（handled=False，FAIL 必须保留）
    r2 = got.get("_heal_still_red") or []
    if r2[:1] != [False]:
        return False, "修完仍红却降级了（handled=%r）⇒ 会掩盖真漂移" % (r2[:1],)
    # ④ 非 gen_drift 文件／非 AUTO-INDEX 形态 ⇒ 一次都别动（⛔ 不白跑生成器）
    n4 = got.get("_no_heal") or []
    if n4[:2] != [False, False] or list(n4[2] or []):
        return False, "不该自愈的场景动了手（结果 %r／调用 %r）" % (n4[:2], n4[2] if len(n4) > 2 else None)
    # ⑤ 自愈记录＝dict（跨「打印 / JSON」两处消费）；fix_ok 由 now==0 推出、可显式覆盖
    r5 = got.get("_rec") or []
    keys = r5[0] if r5 else []
    if list(keys) != ["file", "fix_ok", "now", "was"]:
        return False, "heal_record 键集不对（应 file/fix_ok/now/was）：%r" % (keys,)
    if list(r5[1:]) != [True, False, False]:
        return False, "heal_record.fix_ok 推导不对（应 now==0⇒True／now!=0⇒False／显式覆盖）：%r" % (r5[1:],)
    if got.get("_json") != 1:
        return False, "自愈记录无法 JSON 往返（was=%r）" % (got.get("_json"),)
    src = ""
    try:
        with open(os.path.join(root, "tools", "run_checks.py"), encoding="utf-8") as f:
            src = f.read()
    except OSError:
        pass
    if "for f, a, b, ok in _healed" in src or "for f, rc_a, rc_b in _healed" in src:
        return False, "run_checks.py 又按**位置元组**解包 `_healed`（35wk·补4 的 ValueError 会复发）"
    # ⑥ 归属先判（35lt·补）：产物在途 ⇒ 拒绝自愈（handled=True 降级 REVIEW）且 healer 零调用
    rf = got.get("_refuse") or []
    if list(rf[:3]) != [True, None, True]:
        return False, ("产物在途时没有拒绝自愈（应 [True, None, note 以 [拒绝自愈 开头]）：%r"
                       % (rf[:3],))
    if list(rf[3] or []):
        return False, "产物在途却仍跑了 --fix（调用序列 %r）⇒ 会重写别人在途的产物" % (rf[3],)
    # ⑦ 判不出归属 ⇒ 保持原行为（⛔ 不能因为判不出就不修）
    uk = got.get("_unknown_keeps_heal") or []
    if list(uk[:2]) != [True, 0] or list(uk[2] or []) != ["fix", "run"]:
        return False, "判不出产物归属时应保持原自愈行为，实际 %r" % (uk,)
    # ⑧ 生成器归属：AUTO-INDEX 读数 ⇒ 至少含 gen_memory_index；点名了别的 gen ⇒ 也要查
    gg = got.get("_gens") or []
    if not (gg and gg[0] and gg[0][0] == "tools/gen_memory_index.py"):
        return False, "autoindex_generators 未把 gen_memory_index.py 算进来：%r" % (gg[:1],)
    if len(gg) > 1 and "tools/gen_bg_stock_index.py" not in (gg[1] or []):
        return False, "autoindex_generators 没认出读数里点名的生成器：%r" % (gg[1],)
    print("✅ 自动自愈 4 例全对（AUTO-INDEX／gen_memory_index 判真；无关漂移／空判假；"
          "修好才降级、仍红不降级、不该动手时零调用）＋自愈入口可调用＋记录为 dict 可 JSON 往返"
          "＋归属先判 3 例（产物在途必拒且零调用／判不出照旧修／点名生成器一并查）")
    return True


def check_docmap_check_flag():
    """白盒 ③：`gen_doc_map.py --check` 的三条语义 ＋ **真只读**（判据 35jm 一族）。

    为什么不靠 `run_control` 的注入夹具：本器沙箱夹具是「自建最小生成器」，覆盖不到
    真实生成器的 `--check` 实现 ⇒ 那一路会退化成「只测了自家 mock」的假绿。
    ⇒ 这里直接对**真生成器**跑三次，全在 OS 临时目录里造 cwd（⛔ 不碰仓库产物）：
      ① 陈旧产物 ⇒ 必须 rc=1 且点名 CHECK-DRIFT
      ② 无产物   ⇒ 必须 rc=2 且点名 CHECK-RC2
      ③ 真仓库   ⇒ 必须 rc=0 且**产物 md5 不变**（证明是只读，不是又一次「以为只读」）
    """
    import hashlib
    import shutil
    import subprocess
    import tempfile

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gen = os.path.join(root, "tools", "gen_doc_map.py")
    annot = os.path.join(root, "tools", "docmap_roles.json")
    if not (os.path.exists(gen) and os.path.exists(annot)):
        return False, "生成器或注解表不在：%s / %s" % (gen, annot)
    outrel = os.path.join("docs", "00_看板与总览", "文档地图_20260918.md")

    # 🔴 沙箱必须**跑生成器的副本**：`gen_doc_map.py` 的 `ROOT` 取自 `__file__`
    #    （L9 `ROOT = dirname(dirname(abspath(__file__)))`）⇒ 只改 cwd 无效（实测：
    #    cwd 指向临时目录时它仍写出真仓库路径、返回 rc=0 ⇒ ①② 双双假绿）。
    def run(gen_path, cwd):
        r = subprocess.run([sys.executable, gen_path, "--check"], cwd=cwd,
                           capture_output=True, timeout=300)
        return r.returncode, ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")

    ok = True
    tmp = tempfile.mkdtemp(prefix="docmapchk_")
    try:
        os.makedirs(os.path.join(tmp, "tools"), exist_ok=True)
        shutil.copyfile(gen, os.path.join(tmp, "tools", "gen_doc_map.py"))
        shutil.copyfile(annot, os.path.join(tmp, "tools", "docmap_roles.json"))
        # 判据 36as（并行会话给 gen_doc_map.py 加了 `from argv_guard import guard`）：
        #    依赖模块必须随件镜像，否则沙箱副本 ImportError ⇒ ①② 两例假红（实测踩过）。
        _argv_guard = os.path.join(root, "tools", "argv_guard.py")
        if os.path.exists(_argv_guard):
            shutil.copyfile(_argv_guard, os.path.join(tmp, "tools", "argv_guard.py"))
        gen_tmp = os.path.join(tmp, "tools", "gen_doc_map.py")
        p = os.path.join(tmp, outrel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write("# STALE PRODUCT\n")
        rc, out = run(gen_tmp, tmp)
        if rc != 1 or "CHECK-DRIFT" not in out:
            print("❌ ① 陈旧产物没判出漂移：rc=%s out=%r" % (rc, out[:160]))
            ok = False
        os.remove(p)
        rc, out = run(gen_tmp, tmp)
        if rc != 2 or "CHECK-RC2" not in out:
            print("❌ ② 产物缺失没返回 rc=2：rc=%s out=%r" % (rc, out[:160]))
            ok = False
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED（收尾崩掉整个对照）⇒ 用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    real = os.path.join(root, outrel)
    with open(real, "rb") as fb:
        h1 = hashlib.md5(fb.read()).hexdigest()
    rc, out = run(gen, root)
    with open(real, "rb") as fb:
        h2 = hashlib.md5(fb.read()).hexdigest()
    if rc != 0 or "CHECK-OK" not in out:
        print("❌ ③ 真仓库 --check 没返回 rc=0：rc=%s out=%r" % (rc, out[:160]))
        ok = False
    if h1 != h2:
        print("❌ ③ --check **改写了产物**（md5 变了）⇒ 不是只读，判定不可信")
        ok = False
    if ok:
        print("✅ 白盒 ③ 通过（gen_doc_map --check：陈旧=rc1／缺失=rc2／一致=rc0 且真只读）")
    return ok


def _sandbox_rel(target, sandbox, root):
    """把生成器给出的目标路径映射进沙箱，并**断言不越界**。

    🔴 2026-11-03 事故（本函数存在的唯一理由）：`TARGETS` 的值是
       `os.path.join(DOCS, "开发进度.md")` 这种**绝对**路径，而原写法是
       `os.path.join(sandbox, rel)` —— `os.path.join` 遇到绝对第二参会**直接丢弃第一参**，
       于是「沙箱化」实为「写回真仓库」：`docs/00_看板与总览/` 下三份看板文档被覆盖成
       3 行种子（开发进度.md／待办清单_20260915.md／历史轮次章节_归档_20260929.md）。
       靠 TEMP 里的对照镜像才完整找回（读数与事发前逐字一致：1172/30/192 章）。
       ⇒ 任何「把仓库路径放进沙箱」的地方都必须先算相对路径，再断言落点在沙箱内。
    """
    rel = target if not os.path.isabs(target) else os.path.relpath(target, root)
    p = os.path.join(sandbox, rel)
    pa, sa = os.path.abspath(p), os.path.abspath(sandbox)
    if not (pa == sa or pa.startswith(sa + os.sep)):
        raise AssertionError("⛔ 沙箱越界：%s 不在 %s 内（target=%r）" % (p, sandbox, target))
    return p


def check_readonly_check_flags():
    """白盒 ⑤：三个「只读生成器」的 `--check` 必须**能红**（判据 35jm 一族）。

    为什么非它不可（2026-11-03 真机实证）：`gen_kanban_index.py` 的**裸跑本来就是
    只读**（体检模式不改文件）⇒ 过去 `check_gen_drift.py` 跑裸 argv 再比 md5 ⇒
    **恒「无漂移」＝假绿**。登记 `check_flag` 之后，若 `--check` 写成「无论如何都
    rc=0」，只是把恒绿换了件外衣——比原来更糟（原来至少没人信它）。
    ⇒ 每条都必须演示三种态：**能绿（产物最新）／能红（正文变了）／不可比（产物缺失）**。

    做法：OS 临时目录里放**生成器副本**（三个生成器的 `ROOT` 都取自 `__file__`
    ⇒ 只改 cwd 无效，实测踩过），先裸跑/`--write` 把产物写到位 ⇒ `--check` 验绿，
    再改正文 ⇒ 验红，再删产物 ⇒ 验不可比。
    ⛔ 全程不碰仓库产物；真仓库那一侧另外单独验「rc=0 且 md5 不变」。
    """
    import hashlib
    import shutil
    import subprocess
    import tempfile

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tmp = tempfile.mkdtemp(prefix="readonlychk_")
    ok = True
    try:
        # (生成器, 产物相对路径, 写到位用的参数, 种子正文, 产物缺失时的 rc)
        CASES = [
            ("gen_kanban_index.py",
             os.path.join("docs", "00_看板与总览", "开发进度.md"),
             ["--write"], u"## 一、甲\n\n正文甲。\n", 2),
            ("gen_memory_index.py",
             os.path.join(".workbuddy", "memory", "MEMORY_DETAIL.md"),
             # 🔴 必须有 head：`assemble()` 把索引块插在「第一个 `## ` 之前」。
             #    若正文首个 `## ` 就在第 1 行（head 为空），索引块的插入/剥离不闭合
             #    ⇒ 生成器自己的「幂等自检」报不一致 ⇒ `--check` 恒过期（实测踩过）。
             [], u"# 细则\n\n头部。\n\n## §1｜标题\n\n正文一。\n", 1),
            ("gen_bg_stock_index.py",
             os.path.join("design", "art-bible", "背景库存索引_20261021.md"),
             [], u"# 占位\n", 2),
        ]
        # 🔴 gen_kanban_index 的 `--check` 遍历**全部** TARGETS ⇒ 缺任一份即 rc=2。
        #    ⇒ 它必须在一个「三份都齐」的沙箱里跑（其余两条只认自己那份产物）。
        for gen_name, out_rel, bare_args, seed, rc_missing in CASES:
            label = gen_name
            gen = os.path.join(root, "tools", gen_name)
            if not os.path.exists(gen):
                print("❌ %s：生成器不在" % label)
                ok = False
                continue
            t = os.path.join(tmp, gen_name + "_case")
            os.makedirs(os.path.join(t, "tools"), exist_ok=True)
            shutil.copyfile(gen, os.path.join(t, "tools", gen_name))
            # 判据 36as：三个生成器都 `from argv_guard import guard`。
            #    依赖模块必须随件镜像，否则沙箱副本 ImportError ⇒ ①②③ 全例假红（实测踩过）。
            _ag = os.path.join(root, "tools", "argv_guard.py")
            if os.path.exists(_ag):
                shutil.copyfile(_ag, os.path.join(t, "tools", "argv_guard.py"))
            gen_tmp = os.path.join(t, "tools", gen_name)

            # 🔴 gen_bg_stock_index.py 会读 `YYZA/game/**` 与 `美术/**`。
            #    Windows 下建**目录联接**（`mklink /J`，不需管理员）指向真仓库 ⇒
            #    沙箱里既有真实源料、又不复制几百 MB。缺了它 ⇒ FileNotFoundError ⇒ rc=1
            #    （看起来「判红」实则崩，属假红，实测踩过）。
            for jun_name in ("YYZA", "美术"):
                _src = os.path.join(root, jun_name)
                if os.path.isdir(_src) and not os.path.exists(os.path.join(t, jun_name)):
                    _r = subprocess.run(["cmd", "/c", "mklink", "/J",
                                         os.path.join(t, jun_name), _src],
                                        capture_output=True)
                    if _r.returncode != 0:
                        print("ℹ️ %s：建联接失败（⛔ 该条改用只读单测）" % jun_name)

            if gen_name == "gen_kanban_index.py":
                # TARGETS 从生成器本体取（单一事实源）：自己另抄一份 ⇒ 生成器改了本器就瞎。
                sys.path.insert(0, os.path.join(root, "tools"))
                try:
                    import gen_kanban_index as _GKI      # noqa: E402
                    kanban_targets = dict(getattr(_GKI, "TARGETS", {}) or {})
                finally:
                    sys.path.pop(0)
                if not kanban_targets:
                    print("❌ gen_kanban_index.py：读不到 TARGETS")
                    ok = False
                    continue
                for rel in kanban_targets.values():
                    p = _sandbox_rel(rel, t, root)          # 🔴 见 _sandbox_rel 的事故注
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with open(p, "w", encoding="utf-8", newline="") as f:
                        f.write(seed)
            out = _sandbox_rel(out_rel, t, root)   # 🔴 同样过 _sandbox_rel（防绝对路径逃逸）
            if not os.path.exists(out):
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with open(out, "w", encoding="utf-8", newline="") as f:
                    f.write(seed)

            def run(args, _t=t, _g=gen_tmp):
                r = subprocess.run([sys.executable, _g] + args, cwd=_t,
                                   capture_output=True, timeout=300)
                return r.returncode, ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")

            # ① 产物刚写到位 ⇒ 必须 rc=0
            run(bare_args)
            rc, o = run(["--check"])
            if rc != 0:
                print("❌ %s ① 产物刚写到位 --check 却不是 rc=0：rc=%s out=%r"
                      % (label, rc, o[:200]))
                ok = False
            # ② 改正文 ⇒ 必须判漂移（rc=1 且点名 DRIFT）
            with open(out, "a", encoding="utf-8", newline="") as f:
                f.write(u"## 二、乙\n\n正文乙。\n" if gen_name != "gen_memory_index.py"
                        else u"## §2｜标题\n\n正文二。\n")
            rc, o = run(["--check"])
            # 漂移文案各器不同：kanban/bg_stock 打 CHECK-DRIFT，memory 打「⚠️ 过期」。
            if rc != 1 or not ("DRIFT" in o or "过期" in o):
                print("❌ %s ② 正文改了 --check 没判漂移：rc=%s out=%r"
                      % (label, rc, o[:200]))
                ok = False
            # ③ 产物缺失 ⇒ 必须「不可比」（rc=2，或 memory 的 rc=1「索引块不存在」）
            if os.path.exists(out):
                os.remove(out)
            rc, o = run(["--check"])
            if rc != rc_missing:
                print("❌ %s ③ 产物缺失 rc=%s（期望 %d）：out=%r"
                      % (label, rc, rc_missing, o[:200]))
                ok = False
            shutil.rmtree(t, ignore_errors=True)
    finally:
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    # 真仓库：登记了 check_flag 的入口必须**只读**（rc=0 且产物 md5 不变）
    REAL = [
        ("gen_kanban_index.py", os.path.join("docs", "00_看板与总览", "开发进度.md")),
        ("gen_memory_index.py", os.path.join(".workbuddy", "memory", "MEMORY_DETAIL.md")),
        ("gen_bg_stock_index.py", os.path.join("design", "art-bible", "背景库存索引_20261021.md")),
    ]
    for gen_name, rel in REAL:
        gen = os.path.join(root, "tools", gen_name)
        prod = os.path.join(root, rel)
        if not (os.path.exists(gen) and os.path.exists(prod)):
            continue                      # 产物缺失 ⇒ 真仓库这一侧不适用（上面③已覆盖）
        with open(prod, "rb") as fb:
            h1 = hashlib.md5(fb.read()).hexdigest()
        r = subprocess.run([sys.executable, gen, "--check"], cwd=root,
                           capture_output=True, timeout=300)
        with open(prod, "rb") as fb:
            h2 = hashlib.md5(fb.read()).hexdigest()
        out = ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")
        if r.returncode != 0:
            print("❌ %s 真仓库 --check 不是 rc=0：rc=%s out=%r"
                  % (gen_name, r.returncode, out[:200]))
            ok = False
        if h1 != h2:
            print("❌ %s --check **改写了产物**（md5 变了）⇒ 不是只读，判定不可信" % gen_name)
            ok = False
    if ok:
        print("✅ 白盒 ⑤ 通过（三个只读生成器 --check：能绿／能红／不可比 ＋ 真仓库只读）")
    return ok


def check_checkflag_branch():
    """白盒 ④：登记了 `check_flag` ⇒ 门禁必须走「读退出码」，未登记 ⇒ 仍走「写盘 + md5」。

    为什么非要它：`run_control` 的沙箱夹具生成器**没有** `--check` 开关 ⇒ 新分支在
    「对照」眼里是死代码（写错了也没人红）。这里自建一个假生成器，四种情形各跑一次：
      A 一致(rc0)      ⇒ rc=0，且点明「（--check，产物未写）」
      B 漂移(rc1)      ⇒ rc=1，点明「--check 判出」，且产物**一个字节都没动**
      C 不可比(rc2)    ⇒ rc=1，点明「2=不可比」
      D 摘掉 check_flag ⇒ 回到老路（裸 argv 真写 ⇒ md5 判漂移 ⇒ 再还原）

    另加两组「提示文案」的牙（判据 36ar，2026-11-01）——它们不改判定、不改退出码，
    删了也没任何东西会红，所以只能显式钉住：
      E 漂移单行（B、D 两条路径）**各自**必须带「不必等原改动者」＋汇总块 ⓘ 行同样；
        ⛔ 断言必须**按行**取 —— 用整份输出会被汇总块兜住（实测变异体 M1／M4 就是这么漏的）。
      F 归属行必须是「↳ 最近改动（⛔ 非责任人）」，⛔ 裸「归属」会被读成「这条欠在前任头上」
        （实测代价：`gen_bg_stock_index` 漂移因此挂了 8 天无人认领）。
        ⛔ 反向牙：**崩溃**分支绝不许带 E 那句 —— 崩了要真查代码，「重跑即可」会放走真缺陷。
    ⚠️ 这几条只有文案、没有判定后果 ⇒ 上线前用变异体逐条打坏过一次（6/6 如期报红），
       取证过程见看板 §U120–U135 同批记账节；⛔ 别在没打过变异的情况下相信它们有牙。
    """
    import shutil
    import subprocess
    import tempfile

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gate_src = os.path.join(root, "tools", "check_gen_drift.py")
    ok = True

    # ⑧ 归属行文案（判据 36ar · 静态）：⛔ 不得退回裸「↳ 归属」——
    #   裸「归属」二字会被读成「这条欠在前任头上」（实测代价：8 天无人认领）。
    #   必须自带两处限定：标签写「最近改动」＋行尾明注「非责任人」。
    _gsrc = ""
    try:
        with open(gate_src, encoding="utf-8") as f:
            _gsrc = f.read()
    except OSError as e:
        print("❌ 读不到被测器源码：%s" % e)
        ok = False
    if _gsrc:
        # ⛔ 「含某个字」不算数（29ey）：限定语必须紧贴标签，⛔ 不许飘到行尾——
        #   真机上提交标题很长，行尾的说明会被推到 100+ 字符外，等于没写（实测）。
        if "↳ 最近改动（⛔ 非责任人）" not in _gsrc:
            print("❌ 归属行的「非责任人」没紧贴标签：须写 `↳ 最近改动（⛔ 非责任人）{gen}：`，"
                  "⛔ 别把限定语挂到行尾（真机标题一长就被挤出视野）")
            ok = False
        if "{pad}↳ 归属" in _gsrc:
            print("❌ 归属行退回了裸「↳ 归属」——⛔ 该标签与「谁欠着这笔」无关，必须改回「最近改动」")
            ok = False

    tmp = tempfile.mkdtemp(prefix="chkflag_")
    try:
        tdir = os.path.join(tmp, "tools")
        os.makedirs(tdir, exist_ok=True)
        shutil.copyfile(gate_src, os.path.join(tdir, "check_gen_drift.py"))
        fake = (
            "import os, sys\n"
            "H = os.path.dirname(os.path.abspath(__file__))\n"
            "mode = open(os.path.join(H, '_fake_mode.txt')).read().strip()\n"
            "out = os.path.join(H, '_fake_out.txt')\n"
            "if '--check' in sys.argv[1:]:\n"
            "    if mode == 'clean':\n"
            "        sys.exit(0)\n"
            "    if mode == 'dirty':\n"
            "        sys.exit(1)\n"
            "    sys.exit(2)\n"
            "open(out, 'w', encoding='utf-8').write('WROTE\\n')   # 裸 argv 必须写盘（老路靠它判漂移）\n"
            "sys.exit(0)\n"
        )
        with open(os.path.join(tdir, "_fake_gen.py"), "w", encoding="utf-8", newline="\n") as f:
            f.write(fake)
        with open(os.path.join(tdir, "_fake_out.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("STABLE\n")

        def write_reg(with_flag):
            reg = {"_README": "夹具", "generators": [
                {"gen": "tools/_fake_gen.py", "out": "tools/_fake_out.txt",
                 "desc": "夹具生成器", "idempotent": True}]}
            if with_flag:
                reg["generators"][0]["check_flag"] = "--check"
            import json
            with open(os.path.join(tdir, "generators.json"), "w", encoding="utf-8", newline="\n") as f:
                json.dump(reg, f, ensure_ascii=False, indent=2)

        def set_mode(m):
            with open(os.path.join(tdir, "_fake_mode.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(m)

        def run_gate():
            r = subprocess.run([sys.executable, os.path.join(tdir, "check_gen_drift.py")],
                               cwd=tmp, capture_output=True, timeout=300)
            return r.returncode, ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")

        def out_text():
            with open(os.path.join(tdir, "_fake_out.txt"), encoding="utf-8") as f:
                return f.read()

        write_reg(True)
        # 🔴 2026-11-01（判据 36ar）：漂移行必须自带「重跑即闭环，⛔ 不必等原改动者」。
        #   为什么这算牙：这句话的全部作用就是**阻止下个会话把漂移当「别人的锅」绕过**
        #   （实测 `gen_bg_stock_index` 因此挂了 8 天）。它一旦被重构掉，本行的作用归零，
        #   而判定、退出码全都不变 ⇒ 没有任何东西会红。⇒ 用子串断言把它钉住。
        #   ⛔ 反向牙见 C：**崩溃**（rc≠0/1）绝不许带这句话 —— 崩了是真要看代码，
        #   用「重跑即可」劝退等于放走一个真缺陷。
        _HINT = "不必等原改动者"

        def _drift_line(o):
            """取「产物漂移」的**单行**（❌ 开头）。⛔ 别用整份输出做断言——
            汇总块那两行 ⓘ 也含这句话，会把「单行提示被删」兜成绿（实测 M1 变异体）。"""
            return [ln for ln in o.splitlines()
                    if ln.strip().startswith("❌") and "产物漂移" in ln]

        for mode, want_rc, want_txt, label, want_hint in (
                ("clean", 0, "无漂移（--check，产物未写）", "A 一致", False),
                ("dirty", 1, "产物漂移（--check 判出", "B 漂移", True),
                ("boom", 1, "2=不可比", "C 不可比", False),
        ):
            set_mode(mode)
            rc, out = run_gate()
            if rc != want_rc or want_txt not in out:
                print("❌ %s 分支行为不符：rc=%s（期望 %s）｜缺「%s」\n%s"
                      % (label, rc, want_rc, want_txt, out[-600:]))
                ok = False
            if want_hint:
                _dl = _drift_line(out)
                if not _dl:
                    print("❌ %s 没打出「产物漂移」单行 ⇒ 单行提示无从验证\n%s"
                          % (label, out[-600:]))
                    ok = False
                elif not any(_HINT in ln for ln in _dl):
                    print("❌ %s 的漂移**单行**缺「%s」（整份含不算数：汇总块 ⓘ 会兜住）\n   %s"
                          % (label, _HINT, _dl[0][:170]))
                    ok = False
                # 🔴 汇总块那句必须**自己**带提示，⛔ 不能靠单行那句兜（实测 M4 变异体）：
                #   删掉 ⓘ 行后「整份输出含提示」仍为真 ⇒ 那种断言恒绿、等于没验（29ex）。
                #   ⇒ 只认「ⓘ 行本身」。这里原本还有一条 `_HINT not in out`，
                #   因同样恒真已删 —— 留恒真断言比没断言更糟：它会让下个读者以为有牙。
                _info = [ln for ln in out.splitlines() if "ⓘ 本清单每一项" in ln]
                if not _info:
                    print("❌ %s 的漂移汇总块没有「ⓘ 本清单每一项」说明行 ⇒ 单行那句挡不住误读\n%s"
                          % (label, out[-600:]))
                    ok = False
                elif not any(_HINT in ln for ln in _info):
                    print("❌ %s 的汇总块 ⓘ 行没写「%s」\n   %s"
                          % (label, _HINT, _info[0][:170]))
                    ok = False
            elif _HINT in out:            # ⛔ 反向牙：崩溃/一致都不许出现
                print("❌ %s 不得出现「%s」——崩溃要真查代码，用「重跑即可」劝退会放走真缺陷\n%s"
                      % (label, _HINT, out[-600:]))
                ok = False
            if out_text() != "STABLE\n":       # 🔴 关键：--check 分支 ⛔ 不许写盘
                print("❌ %s 分支把产物写掉了（不是只读）：%r" % (label, out_text()))
                ok = False
        # D 摘掉 check_flag ⇒ 老路仍然有效（裸 argv 真写 ⇒ md5 判漂移 ⇒ 还原）
        write_reg(False)
        set_mode("clean")
        rc, out = run_gate()
        if rc != 1 or "以下生成物与源不一致" not in out:
            print("❌ D 摘掉 check_flag 后老路失效：rc=%s\n%s" % (rc, out[-600:]))
            ok = False
        _dl = _drift_line(out)    # D 是另一条漂移路径 ⇒ 单行同样必须带那句提示
        if not _dl:
            print("❌ D 老路没打出「产物漂移」单行\n%s" % (out[-600:],))
            ok = False
        elif not any(_HINT in ln for ln in _dl):
            print("❌ D 老路的漂移**单行**缺「%s」（两条漂移路径口径必须一致）\n   %s"
                  % (_HINT, _dl[0][:170]))
            ok = False
        if out_text() != "STABLE\n":
            print("❌ D 老路没把产物还原：%r" % (out_text(),))
            ok = False
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED（收尾崩掉整个对照）⇒ 用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))
    if ok:
        print("✅ 白盒 ④ 通过（check_flag：一致/漂移/不可比 三态只看退出码且零写盘；摘掉后退回 md5 老路并还原）")
    return ok


def check_owners_logic():
    """白盒 ⑤（判据 35lt·补4 · 主人 m04021 ②）：run_checks 归属名单两处消费同一份。

    · `collect_overdue_owners([])` == []（无 FAIL ⇒ 空名单，⛔ 不许凭空报归属）
    · 注入 fake gi：stale ⇒ 恰一条 `(rel, age, checker)`；clean ⇒ 空
    · `remind_overdue_owners(rows=…)` 人话侧不崩（与机器侧同源）
    · 端到端：`--only check_encoding_guard --summary-json` 的 JSON 必含 `owners` 键且为 list
    ⛔ 注入式：不碰真实仓库状态（dirty/gi 全部注入）。
    """
    import importlib.util
    import json as _json
    import subprocess
    import tempfile as _tf
    rc_abs = os.path.abspath(os.path.join("tools", "run_checks.py"))
    code = """# -*- coding: utf-8 -*-
import importlib.util, sys
sys.stdout.reconfigure(encoding="utf-8")
spec = importlib.util.spec_from_file_location("rc", r'%(rc)s')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
class FakeGI:
    def __init__(self, state, age):
        self.state, self.age = state, age
    def git_dirty(self):
        return {"YYZA/game/script/zz_stale.rpy"}
    def inflight_state(self, rel, dirty=None):
        return (self.state, self.age)
fails = [({"file": "fake_gate.py"}, "FAIL", 1, "tail（注入）")]
m._PATHS_OF["fake_gate.py"] = ["YYZA/game/script/zz_stale.rpy"]
rows = m.collect_overdue_owners(fails, gi=FakeGI("stale", 61.0))
ok1 = rows == [("YYZA/game/script/zz_stale.rpy", 61.0, "fake_gate.py")]
rows2 = m.collect_overdue_owners(fails, gi=FakeGI("clean", None))
ok2 = rows2 == []
ok3 = m.collect_overdue_owners([]) == []
m.remind_overdue_owners(fails, rows=rows)
ok4 = True
print("OWNERS_OK", ok1, ok2, ok3, ok4)
""" % {"rc": rc_abs}
    tmp = _tf.mkdtemp(prefix="ctrl_gen_drift_owners_")
    fails = []
    try:
        ep = os.path.join(tmp, "_eval.py")
        with open(ep, "w", encoding="utf-8", newline="\n") as f:
            f.write(code)
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"    # 判据 35nn：子进程必须 UTF-8
        env["PYTHONUTF8"] = "1"
        r = subprocess.run([sys.executable, ep], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env, timeout=300)
        out = (r.stdout or "") + (r.stderr or "")
        if r.returncode != 0 or "OWNERS_OK True True True True" not in out:
            fails.append("归属白盒不符（rc=%d）：%s"
                         % (r.returncode, out.strip().splitlines()[-1][:90] if out.strip() else "无输出"))
        # 端到端：summary-json 的 owners 键
        r2 = subprocess.run(
            [sys.executable, os.path.join("tools", "run_checks.py"),
             "--only", "check_encoding_guard", "--summary-json", "--quiet"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=env, timeout=300)
        js = None
        for line in (r2.stdout or "").splitlines():
            s = line.strip()
            if s.startswith("{") and s.endswith("}"):
                try:
                    js = _json.loads(s)
                except Exception:            # noqa: BLE001
                    js = None
        if not isinstance(js, dict) or not isinstance(js.get("owners"), list):
            fails.append("--summary-json 缺 owners 键（或非 list）")
    finally:
        import shutil
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass
    if not fails:
        print("✅ 归属名单白盒 4 例全对（空 FAIL⇒空名单／stale⇒恰一条／clean⇒空／"
              "summary-json 含 owners 键）")
    return fails


def check_retest_branch():
    """白盒 ⑥：并发瞬时漂移重测（2026-11-03 · 主人 m03204 第②条）。

    为什么非它不可：`--retest-delay` 是**新加的判定路径**。若它写错
    （重测通过也判红、或重测被无条件跳过），真机上只表现为「漂移偶发」，
    **没有任何东西会红** —— 判据 35jm「恒绿不可信」的判定路径版。
    四种情形各跑一次（假生成器用计数文件决定第几次 `--check` 返回什么）：
      A 第一次 rc=1、重测 rc=0 ⇒ 必须降级「🔄 瞬时漂移」且整体 rc=0
      B 两次都 rc=1            ⇒ 必须判红且点名「重测 …s 后仍漂移」
      C --no-retest           ⇒ 只跑一次、直接判红（⛔ 不许睡一遍再判）
      D 第一次就 rc=0         ⇒ 绿且**不**触发重测（⛔ 别把绿也睡一遍）
    全程在 OS 临时目录里，⛔ 不碰仓库。
    """
    import json
    import shutil
    import subprocess
    import tempfile

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gate_src = os.path.join(root, "tools", "check_gen_drift.py")
    ok = True
    tmp = tempfile.mkdtemp(prefix="retest_")
    try:
        tdir = os.path.join(tmp, "tools")
        os.makedirs(tdir, exist_ok=True)
        shutil.copyfile(gate_src, os.path.join(tdir, "check_gen_drift.py"))
        # 假生成器：`--check` 时按 `_mode.txt` 决定返回码，并把调用计数 +1；
        #           裸 argv 时写产物（保住「裸 argv 必须写盘」的老路语义）。
        fake = (
            "import os, sys\n"
            "H = os.path.dirname(os.path.abspath(__file__))\n"
            "mode = open(os.path.join(H, '_mode.txt')).read().strip()\n"
            "nf = os.path.join(H, '_n.txt')\n"
            "n = int(open(nf).read().strip() or '0') + 1\n"
            "open(nf, 'w').write(str(n))\n"
            "out = os.path.join(H, '_fake_out.txt')\n"
            "if '--check' in sys.argv[1:]:\n"
            "    if mode == 'clean':\n"
            "        sys.exit(0)\n"
            "    if mode == 'dirty':\n"
            "        sys.exit(1)\n"
            "    sys.exit(1 if n == 1 else 0)        # flakey：第一次红、重测绿\n"
            "open(out, 'w', encoding='utf-8').write('WROTE\\n')\n"
            "sys.exit(0)\n"
        )
        with open(os.path.join(tdir, "_fake_gen.py"), "w", encoding="utf-8", newline="\n") as f:
            f.write(fake)
        with open(os.path.join(tdir, "_fake_out.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("STABLE\n")
        with open(os.path.join(tdir, "generators.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump({"_README": "夹具", "generators": [
                {"gen": "tools/_fake_gen.py", "out": "tools/_fake_out.txt",
                 "desc": "夹具生成器", "idempotent": True, "check_flag": "--check"}]},
                f, ensure_ascii=False, indent=2)

        def set_mode(m):
            with open(os.path.join(tdir, "_mode.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(m)

        def reset_n():
            with open(os.path.join(tdir, "_n.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("0")

        def n_calls():
            return int(open(os.path.join(tdir, "_n.txt"), encoding="utf-8").read().strip() or "0")

        def run_gate(extra):
            r = subprocess.run([sys.executable, os.path.join(tdir, "check_gen_drift.py")] + extra,
                               cwd=tmp, capture_output=True, timeout=300)
            return r.returncode, ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")

        def case(name, mode, extra, want_rc, want_mark, want_calls):
            nonlocal ok
            set_mode(mode)
            reset_n()
            rc, o = run_gate(extra)
            good = (rc == want_rc) and (want_mark in o) and (n_calls() == want_calls)
            if not good:
                print("❌ %s：rc=%s(期望%s) 含%r=%s calls=%d(期望%d)"
                      % (name, rc, want_rc, want_mark, want_mark in o, n_calls(), want_calls))
                for ln in o.splitlines():
                    if "🔄" in ln or "❌" in ln or "瞬时" in ln or "重测" in ln:
                        print("      |", ln)
                ok = False
            else:
                print("✅ %s：rc=%d 含%r，调用 %d 次" % (name, rc, want_mark, n_calls()))

        case("A 瞬时漂移重测通过 ⇒ 不判红", "flakey", ["--retest-delay", "0.05"],
             0, "瞬时漂移", 2)
        case("B 重测仍漂移 ⇒ 判红", "dirty", ["--retest-delay", "0.05"],
             1, "仍漂移", 2)
        case("C --no-retest ⇒ 不重测、判红", "dirty", ["--no-retest"],
             1, "请重跑生成器", 1)
        case("D 一次通过 ⇒ 绿且不重测", "clean", ["--retest-delay", "0.05"],
             0, "无漂移", 1)
    finally:
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass
    return ok


def check_unregistered_check_flag():
    """白盒 ⑬：只读入口自检（判据 35nq／35jm）——自带 `--check` 却没登记 `check_flag`。

    **为什么要这条**：`--check` 是「裸 argv 只读」的生成器**唯一**的漂移判据。
    没登记 ⇒ 本器走 md5 分支跑裸 argv ⇒ 产物不变 ⇒ md5 恒等 ⇒ **恒「无漂移」假绿**。
    2026-11-03 实测三例：`gen_presence_matrix.py`／`gen_co_conspiracy.py`／
    `gen_dead_relay.py` 都是「默认只读打印、`--write-rpy` 才写」。

    四态（纯函数，喂集合不扫盘 ⇒ 沙箱零写）：
      A 自带 --check 且未登记 ⇒ **必须点名**（真缺陷）
      B 已登记 ⇒ 不点名
      C 不自带 --check ⇒ 不点名（否则误报）
      D 非幂等（该生成器本身要写盘）⇒ 不点名（md5 老路本就有效）
    """
    # 模块级 L38 已 `sys.path.insert(0, dirname(abspath(__file__)))` ⇒ 直接 import
    import check_gen_drift as C

    cases = [
        ("A 自带 --check 且未登记 ⇒ 点名",
         [{"gen": "tools/gen_x.py", "out": "o.md", "idempotent": True}],
         {"tools/gen_x.py"}, True),
        ("B 已登记 check_flag ⇒ 不点名",
         [{"gen": "tools/gen_x.py", "out": "o.md", "idempotent": True, "check_flag": "--check"}],
         {"tools/gen_x.py"}, False),
        ("C 不自带 --check ⇒ 不点名（否则误报）",
         [{"gen": "tools/gen_y.py", "out": "o.md", "idempotent": True}], set(), False),
        ("D 非幂等 ⇒ 不点名（md5 老路本就有效）",
         [{"gen": "tools/gen_x.py", "out": "o.md", "idempotent": False}],
         {"tools/gen_x.py"}, False),
    ]
    bad = []
    for title, gens, defs, want in cases:
        f, line = C.check_registered_check_flags(gens, defs)
        if bool(f) != want:
            bad.append("%s：判错（want_fail=%s got=%s）" % (title, want, bool(f)))
        print("✅ %s ⇒ %s" % (title, "FAIL 点名" if f else "通过"))
    # E 真仓库基线：真登记表 + 真扫盘 ⇒ 必须 0 条（沙箱里 tools/gen_*.py 不全时自动跳过）
    _ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _reg_p = os.path.join(_ROOT, "tools", "generators.json")
    if os.path.exists(_reg_p):
        _reg = json.loads(io.open(_reg_p, encoding="utf-8").read())
        _defs = C.scan_check_flag_defs(root=_ROOT)
        _f, _line = C.check_registered_check_flags(_reg["generators"], _defs)
        if _f:
            bad.append("真仓库基线 FAIL：%s" % "; ".join(_f))
        print("✅ E 真仓库基线：%s（扫到 %d 个自带 --check 的 gen_*.py）"
              % (_line, len(_defs)))
    else:
        print("⚠ E 真仓库基线：跳过（ROOT/tools/generators.json 不存在）")
    # F–I：⑬·补「定义了 --check 却既不登记也不豁免」⇒ 把「忘了登记」与「故意不登记」分开
    #      （2026-11-03 · 主人 m03988 授权②：7 个未登记自带 --check 的生成器逐条裁定）
    _cases2 = [
        ("F 定义 --check 且未登记未豁免 ⇒ 点名",
         [],
         {"tools/gen_z.py"}, {}, True),
        ("G 已登记 ⇒ 不点名",
         [{"gen": "tools/gen_z.py", "out": "o.md", "idempotent": True, "check_flag": "--check"}],
         {"tools/gen_z.py"}, {}, False),
        ("H 在 _not_registered 里（显式豁免）⇒ 不点名",
         [{"gen": "tools/gen_z.py", "out": "o.md", "idempotent": True}],
         {"tools/gen_z.py"}, {"tools/gen_z.py": "作者明说不引入漂移门禁"}, False),
        ("I 不定义 --check（不在 defs 集合里）⇒ 不点名",
         [{"gen": "tools/gen_z.py", "out": "o.md", "idempotent": True}],
         set(), {}, False),
    ]
    for title, gens, defs, exempt, want in _cases2:
        f2, line2 = C.check_unowned_check_flag_defs(defs, gens, exempt)
        if bool(f2) != want:
            bad.append("%s：判错（want_fail=%s got=%s）" % (title, want, bool(f2)))
        print("✅ %s ⇒ %s" % (title, "FAIL 点名" if f2 else "通过"))
    if os.path.exists(_reg_p):
        _f2, _line2 = C.check_unowned_check_flag_defs(
            _defs, _reg["generators"], _reg.get("_not_registered") or {})
        if _f2:
            bad.append("真仓库基线⑬·补 FAIL：%s" % "; ".join(_f2))
        print("✅ J 真仓库基线⑬·补：%s" % _line2)
    if bad:
        print("🔴 白盒⑬失败 %d 项：%s" % (len(bad), bad))
        return bad
    print("✅ 白盒⑬通过（自带 --check 未登记必点名；已登记／不自带／非幂等都不误报）"
          "＋ ⑬·补（未登记且未豁免必点名）")
    return []


def check_empty_product_logic():
    """端到端正向注入（判据 35lt·补7 · 主人 m04937①）：**产物存在但 0 字节**必须判红。

    做法：真沙箱（`tempfile.mkdtemp`）→ 拷入真 `check_gen_drift.py`（它模块级
    `os.chdir(ROOT)`、`ROOT` 由 `__file__` 推出 ⇒ 沙箱自洽，⛔ 不用 patch_gate 改路径）
    → 写最小登记表 `tools/generators.json` ＋ 最小生成器 `tools/_ctrl_gen.py`。
      · 正向：`_ctrl_out.txt` 造 **0 字节** ⇒ 期望 rc=1 且点名「产物为空」、汇总行
        「⚠️ 产物为空 1」、且**生成器没被跑**（`_ctrl_ran.log` 不存在）——⛔ 否则
        「判空」可能只是「根本没跑到」，判据 35u 要求注入真的生效。
      · 反向①：产物正常 ⇒ rc=0、**不**点名「产物为空」（⛔ 别过度外推）。
      · 反向②：产物缺失 ⇒ rc=1、点名「产物缺失」、**不**点名「产物为空」
        （⛔ 别把「缺失」错报成「为空」）。
    """
    import json as _json
    import shutil as _shutil
    import subprocess
    import tempfile as _tf

    GEN_SRC = (
        "# -*- coding: utf-8 -*-\n"
        "import io, os\n"
        "D = os.path.dirname(os.path.abspath(__file__))\n"
        "SB = os.path.dirname(D)\n"
        'with io.open(os.path.join(SB, "_ctrl_out.txt"), "w", encoding="utf-8", newline="") as f:\n'
        '    f.write("A\\nB\\nC\\n")\n'
    )
    REG = {"generators": [{"gen": "tools/_ctrl_gen.py", "out": "_ctrl_out.txt",
                           "idempotent": True, "desc": "空产物正向注入（判据 35lt·补7）"}]}

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gate_src = os.path.join(root, "tools", "check_gen_drift.py")
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"          # 判据 35nn：子进程必须 UTF-8
    env["PYTHONUTF8"] = "1"
    tmp = _tf.mkdtemp(prefix="ctrl_gen_drift_empty_")
    fails = []
    try:
        os.makedirs(os.path.join(tmp, "tools"))
        _shutil.copyfile(gate_src, os.path.join(tmp, "tools", "check_gen_drift.py"))
        with open(os.path.join(tmp, "tools", "_ctrl_gen.py"), "w", encoding="utf-8", newline="\n") as f:
            f.write(GEN_SRC)
        with open(os.path.join(tmp, "tools", "generators.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(_json.dumps(REG, ensure_ascii=False, indent=2))

        def _run():
            r = subprocess.run([sys.executable, os.path.join("tools", "check_gen_drift.py")],
                               cwd=tmp, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", env=env, timeout=300)
            return r.returncode, ((r.stdout or "") + (r.stderr or ""))

        # ── 正向：产物存在但 0 字节 ──
        with open(os.path.join(tmp, "_ctrl_out.txt"), "w", encoding="utf-8", newline="") as f:
            pass                      # ⛔ 故意 0 字节（`io.open(..., "w")` 不写任何东西）
        rc1, out1 = _run()
        if rc1 != 1:
            fails.append("空产物期望 rc=1，实得 rc=%d" % rc1)
        if "⚠️ 产物为空（0 字节）" not in out1:
            fails.append("空产物未点名「⚠️ 产物为空（0 字节）」")
        if "⚠️ 产物为空 1" not in out1:
            fails.append("汇总行未计「⚠️ 产物为空 1」")
        if os.path.exists(os.path.join(tmp, "_ctrl_ran.log")):
            fails.append("空产物却跑了生成器（判空短路失效）")

        # ── 反向①：产物正常 ⇒ rc=0 ──
        # ⛔ 断言必须打在**逐件行**（`⚠️ 产物为空（0 字节）`）上：汇总行里
        # 「⚠️ 产物为空 0」恒定存在（计数为 0），拿它当「没点名」会假红。
        with open(os.path.join(tmp, "_ctrl_out.txt"), "w", encoding="utf-8", newline="") as f:
            f.write("A\nB\nC\n")
        rc2, out2 = _run()
        if rc2 != 0:
            fails.append("正常产物期望 rc=0，实得 rc=%d" % rc2)
        if "⚠️ 产物为空（0 字节）" in out2:
            fails.append("正常产物却被点名「⚠️ 产物为空（0 字节）」（⛔ 别过度外推）")
        if "⚠️ 产物为空 0" not in out2:
            fails.append("正常产物的汇总行应计「⚠️ 产物为空 0」")

        # ── 反向②：产物缺失 ⇒ rc=1、点名「产物缺失」、不点名「产物为空」 ──
        os.remove(os.path.join(tmp, "_ctrl_out.txt"))
        rc3, out3 = _run()
        if rc3 != 1:
            fails.append("缺失产物期望 rc=1，实得 rc=%d" % rc3)
        if "产物缺失" not in out3:
            fails.append("缺失产物未点名「产物缺失」")
        if "⚠️ 产物为空（0 字节）" in out3:
            fails.append("缺失产物被错报成「⚠️ 产物为空（0 字节）」")
    finally:
        _shutil.rmtree(tmp, ignore_errors=True)
    if not fails:
        print("✅ 空产物判红 3 组全对（0 字节⇒rc=1＋点名＋生成器未跑／正常⇒rc=0／缺失⇒rc=1 不误报为空）")
    return fails


def check_env_classifier():
    """白盒 ⑦：`classify_check_rc()` 三义化（判据 36bp · 2026-11-07）。

    为什么非它不可：给门禁加「宽容态」时，识别器本身必须自证（判据 35ve）——
    否则把真漂移也吞成 ENV 就是**假绿**，比原来的假红更危险。
      ✅ 正例  rc=1 ＋ stderr 含 `Traceback` / `ModuleNotFoundError:` ⇒ "env"
      ❌ 反例① rc=1 ＋ stderr 空／普通输出（真漂移）⇒ 仍 "drift"，⛔ 不许被吞
      ❌ 反例② stdout 里出现 "Error"/"Traceback" 字样但 stderr 干净 ⇒ 仍 "drift"
      ❌ 反例③ rc=2（不可比）／其它未知码 ⇒ "unknown"，⛔ 不许被当成 ENV
      ✅ 基线  rc=0 ⇒ "ok"（不受影响）
    另做**端到端**：真沙箱里造一个 `--check` 抛 ModuleNotFoundError 的假生成器，
    验证本器返回 rc=3、汇总点名 ENV、且**产物一字未改**（⛔ 不许落到 --fix 裸跑）。
    """
    import check_gen_drift as mod
    import json as _json
    import shutil as _sh
    import subprocess as _sp
    import tempfile as _tf

    bad = []
    cases = [
        ("正例 Traceback", 1, b"Traceback (most recent call last):\n  File x\n", b"", "env"),
        ("正例 ModuleNotFound", 1, b"ModuleNotFoundError: No module named 'PIL'\n", b"", "env"),
        ("反例① 真漂移", 1, b"", b"CHECK-DRIFT\n", "drift"),
        ("反例① 普通报错", 1, b"WARNING: stale product\n", b"", "drift"),
        ("反例② stdout 含字样", 1, b"", b"Traceback (most recent call last): ERROR\n", "drift"),
        ("反例③ rc=2 不可比", 2, b"CHECK-RC2\n", b"", "unknown"),
        ("反例③ rc=7 未知", 7, b"Traceback (most recent call last):\n", b"", "unknown"),
        ("基线 rc=0", 0, b"", b"", "ok"),
    ]
    for name, rc, err, out, want in cases:
        got = mod.classify_check_rc(rc, err, out)
        if got != want:
            bad.append("%s：期望 %s 实得 %s" % (name, want, got))
    if bad:
        print("🔴 白盒⑦ 分类失败 %d 项：%s" % (len(bad), bad))
        return bad
    print("✅ 白盒⑦ 分类 8/8（正例 2／反例① 2／反例② 1／反例③ 2／基线 1）")

    # ── 端到端：证明「判 ENV」真的接进了主流程，且产物零改写 ──
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gate_src = os.path.join(root, "tools", "check_gen_drift.py")
    tmp = _tf.mkdtemp(prefix="ctrl_gen_drift_env_")
    try:
        tools = os.path.join(tmp, "tools")
        os.makedirs(tools)
        _sh.copyfile(gate_src, os.path.join(tools, "check_gen_drift.py"))
        fake = (
            "import sys\n"
            "if '--check' in sys.argv:\n"
            "    import definitely_missing_module_for_36bp\n"
            "else:\n"
            "    open('_ctrl_out.txt', 'w').write('REWRITTEN-BY-FIX')\n"
        )
        with open(os.path.join(tools, "_ctrl_gen.py"), "w", encoding="utf-8") as f:
            f.write(fake)
        with open(os.path.join(tools, "generators.json"), "w", encoding="utf-8") as f:
            f.write(_json.dumps({"generators": [{
                "gen": "tools/_ctrl_gen.py", "out": "_ctrl_out.txt",
                "idempotent": True, "check_flag": "--check",
                "desc": "白盒⑦ ENV 端到端"}]}, ensure_ascii=False))
        with open(os.path.join(tmp, "_ctrl_out.txt"), "w", encoding="utf-8") as f:
            f.write("ORIGINAL\n")
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        r = _sp.run([sys.executable, os.path.join(tools, "check_gen_drift.py"),
                     "--no-retest"], cwd=tmp, env=env, capture_output=True, timeout=180)
        txt = ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")
        product = open(os.path.join(tmp, "_ctrl_out.txt"), encoding="utf-8").read()
        if r.returncode != 3:
            bad.append("E2E：期望 rc=3（ENV），实得 rc=%s" % r.returncode)
        if "🟡 ENV 1" not in txt or "环境不满足" not in txt:
            bad.append("E2E：汇总未点名 ENV／环境不满足")
        if "有漂移 1" in txt or "生成器崩溃 1" in txt:
            bad.append("E2E：ENV 被误算成漂移或崩溃（假红未消）")
        if product != "ORIGINAL\n":
            bad.append("E2E：产物被改写（--fix 裸跑没被拦住）⇒ %r" % product)
        if bad:
            print("🔴 白盒⑦ E2E 失败：%s" % bad)
        else:
            print("✅ 白盒⑦ E2E：rc=3 ＋ 汇总 ENV 1 ＋ 产物逐字未改（ORIGINAL）")
    finally:
        try:
            _sh.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass
    return bad


def check_env_classifier_md5():
    """白盒 ⑧：md5 老路（未登记 `check_flag`、裸 argv 会写盘）的 ENV 分类（判据 36bp）。

    ⚠️ 与白盒⑦ 的关键差别：这条路径**生成器已经写过盘**才崩溃 ⇒
      除了「判 ENV」，还必须验证 **产物被还原**，否则就是把半截产物留在仓库里。
      · ✅ 正例  裸 argv 先写坏产物再抛 ModuleNotFoundError ⇒ rc=3、汇总 ENV 1、产物还原 ORIGINAL
      · ❌ 反例① 裸 argv 非零退出但 stderr 无崩溃特征（真 bug）⇒ 仍判 crashed／rc=1，⛔ 不许被 ENV 吞
      · ❌ 反例② rc=2 且 stderr 含崩溃字样 ⇒ 仍按崩处理（unknown 不被吞）
      · ✅ 基线  裸 argv 正常写盘且幂等 ⇒ rc=0、不出现 ENV
    全程在 OS 临时目录，⛔ 不碰仓库。
    """
    import json as _json
    import shutil as _sh
    import subprocess as _sp
    import tempfile as _tf

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gate_src = os.path.join(root, "tools", "check_gen_drift.py")
    bad = []
    tmp = _tf.mkdtemp(prefix="ctrl_gen_drift_md5env_")
    try:
        tools = os.path.join(tmp, "tools")
        os.makedirs(tools)
        _sh.copyfile(gate_src, os.path.join(tools, "check_gen_drift.py"))
        reg = {"generators": [{"gen": "tools/_ctrl_gen.py", "out": "_ctrl_out.txt",
                               "idempotent": True, "desc": "白盒⑧ md5 老路 ENV"}]}
        with open(os.path.join(tools, "generators.json"), "w", encoding="utf-8") as f:
            f.write(_json.dumps(reg, ensure_ascii=False))
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        product = os.path.join(tmp, "_ctrl_out.txt")

        def run(fake_src, seed="ORIGINAL\n"):
            with open(os.path.join(tools, "_ctrl_gen.py"), "w", encoding="utf-8",
                      newline="\n") as f:
                f.write(fake_src)
            with open(product, "w", encoding="utf-8", newline="") as f:
                f.write(seed)
            r = _sp.run([sys.executable, os.path.join("tools", "check_gen_drift.py"),
                         "--no-retest"], cwd=tmp, env=env, capture_output=True,
                        timeout=180)
            txt = ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")
            return r.returncode, txt, open(product, encoding="utf-8").read()

        # ① 正例：先写坏产物，再抛缺依赖异常（stderr 含 Traceback）
        fake_env = (
            "import os, sys\n"
            "H = os.path.dirname(os.path.abspath(__file__))\n"
            "SB = os.path.dirname(H)\n"
            "open(os.path.join(SB, '_ctrl_out.txt'), 'w').write('HALF-WRITTEN')\n"
            "import definitely_missing_module_probe\n"
        )
        rc, out, prod = run(fake_env)
        if rc != 3:
            bad.append("正例：期望 rc=3（ENV），实得 rc=%s" % rc)
        if "🟡 ENV 1" not in out or "裸 argv 崩溃" not in out:
            bad.append("正例：汇总未点名 ENV／裸 argv 崩溃")
        if "生成器崩溃 1" in out or "有漂移 1" in out:
            bad.append("正例：ENV 被误算成崩溃或漂移")
        if prod != "ORIGINAL\n":
            bad.append("正例：产物未还原（残留 %r）" % prod)

        # ② 反例：非零退出但 stderr 干净（真 bug）⇒ 必须仍判 crashed
        fake_bug = (
            "import sys\n"
            "sys.stderr.write('BUSINESS ERROR: bad product\\n')\n"
            "sys.exit(1)\n"
        )
        rc, out, prod = run(fake_bug)
        if rc != 1:
            bad.append("反例①：真 bug 期望 rc=1，实得 rc=%s" % rc)
        if "生成器崩溃 1" not in out or "🟡 ENV 1" in out:
            bad.append("反例①：真 bug 被吞成 ENV（假绿）")

        # ③ 反例：rc=2 且 stderr 含崩溃字样 ⇒ unknown 不许被吞
        fake_rc2 = (
            "import sys\n"
            "sys.stderr.write('Traceback (most recent call last):\\n')\n"
            "sys.exit(2)\n"
        )
        rc, out, prod = run(fake_rc2)
        if rc != 1 or "生成器崩溃 1" not in out:
            bad.append("反例②：rc=2 期望仍按崩处理 rc=1，实得 rc=%s" % rc)

        # ④ 基线：正常幂等生成器 ⇒ 绿、无 ENV
        # ⚠️ 夹具自身口径必须与 seed 逐字节一致：Windows 上 `open(...,'w')` 默认把 `\n`
        #   转成 `\r\n` ⇒ 产物 md5 必变 ⇒ 基线假红（判据 36bl：取证对象自身先得是目标）。
        #   故显式 `newline=''`（与 run() 里写 seed 的口径一致）。
        fake_ok = (
            "import os\n"
            "H = os.path.dirname(os.path.abspath(__file__))\n"
            "SB = os.path.dirname(H)\n"
            "open(os.path.join(SB, '_ctrl_out.txt'), 'w', encoding='utf-8', newline='')"
            ".write('ORIGINAL\\n')\n"
        )
        rc, out, prod = run(fake_ok)
        if rc != 0 or "🟡 ENV 1" in out:
            bad.append("基线：正常生成器期望 rc=0 且无 ENV，实得 rc=%s" % rc)
    finally:
        try:
            _sh.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass

    if bad:
        print("🔴 白盒⑧ 失败 %d 项：%s" % (len(bad), bad))
    else:
        print("✅ 白盒⑧ md5 老路 4/4（正例 rc=3＋产物还原／反例① 真 bug 仍红／反例② rc=2 仍红／基线绿）")
    return bad


def _ok_of(v, label="白盒自检"):
    """白盒自检函数可能返回 bool / `(ok, msg)` / **错误列表**。

    ⛔ 三个陷阱（2026-11-02 实测踩了第三个）：
      · 别把 `(False, msg)` 当非空元组＝真；
      · 别把**空列表**当 False（`bool([])`=False ⇒ 真绿被读成假红）；
      · 别把**非空列表**当 True（`bool(['…'])`=True ⇒ **假绿**：对照其实失败了，
        却因为列表非空而判成通过 —— 本函数原先就是这样，`check_owners_logic`
        一直返回错误列表，而 rc 恒为 0）。
    """
    if isinstance(v, list):
        if not v:
            return True
        for _x in v:
            print("❌ %s：%s" % (label, _x))
        return False
    if isinstance(v, tuple):
        ok = bool(v[0]) if v else False
        if not ok and len(v) > 1:
            print("❌ %s：%s" % (label, v[1]))
        return ok
    return bool(v)


if __name__ == "__main__":
    _ok_wb = (_ok_of(check_self_check_logic(), "白盒自检（check_gen_drift）")
              and _ok_of(check_autoheal_logic(), "自动自愈自检（35wk·补4／35lt·补）")
              and _ok_of(check_docmap_check_flag(), "白盒自检（gen_doc_map --check 三条语义 ＋ 真只读）")
              and _ok_of(check_checkflag_branch(), "白盒自检（check_flag 分支三态 ＋ 老路回归）")
              and _ok_of(check_readonly_check_flags(), "白盒自检（三个只读生成器 --check 能绿／能红／不可比）")
              and _ok_of(check_retest_branch(), "白盒自检（并发瞬时漂移重测 四态）")
              and _ok_of(check_owners_logic(), "归属名单白盒（35lt·补4 · 主人 m04021 ②）")
              and _ok_of(check_unregistered_check_flag(), "白盒⑬（自带 --check 未登记 ⇒ 假绿点名）")
              and _ok_of(check_empty_product_logic(), "空产物判红（35lt·补7 · 主人 m04937①）")
              and _ok_of(check_env_classifier(), "白盒⑦ 三义化 36bp（正例＋三种反例＋E2E 产物零改写）")
              and _ok_of(check_env_classifier_md5(), "白盒⑧ md5 老路 ENV（36bp · 产物还原＋三种反例）"))
    _rc = run_control(
        gate="check_gen_drift.py",
        files=[],                                  # ⛔ 不镜像任何仓库文件（工装全在沙箱内自建）
        injections=[{"rel": OUT_REL, "append": NOISE + "\n"}],
        expect=[
            "⚠️ 产物漂移（已还原）",                 # 核心判据：点出漂移并声明已还原
            "以下生成物与源不一致",                   # 结论段
            OUT_REL,                                # 漂移产物被点名
            GEN_REL,                                # 漂移生成器被点名
            "CTRL-FINAL 终态=注入态",                     # 收尾复核：真还原 ＋ 生成器真跑过两轮
            "ran=2",
        ],
        base_rc=0,
        mut_rc=1,
        note="漂移门禁：沙箱内自建最小生成器／登记表 + 构造真漂移 ⇒ 应红灯",
        patch_gate=PATCH,
    )
    if not _ok_wb:
        print("❌ 白盒自检未通过 ⇒ ⛔ 本次对照结论不可信")
    else:
        print("✅ 白盒自检通过（check_gen_drift 本体 ＋ 自动自愈／归属先判 ＋ 归属名单）")
    sys.exit(1 if not _ok_wb else _rc)

# 实测记录（真仓库基线，`python tools/check_gen_drift.py`）：rc=0，5 个生成器全部「无漂移」。
# 沙箱直接复现真实 5 条登记项的障碍（探针实测）：
#   · gen_doc_map.py         → rc=1  FileNotFoundError: tools/docmap_roles.json（14469 B，未镜像）
#   · gen_truth_bible_json.py→ rc=1  FileNotFoundError 脚本/真相圣经/…
#   · gen_solution_cards_rpy → rc=0  但把 YYZA/game/data/solution_cards.rpy 重写成 **0 卡** ⇒ 基线即报漂移
#   · gen_kanban_index.py    → rc=2  沙箱内报编号问题；无 --write 不落盘 ⇒ 产物不变
#   · gen_memory_index.py    → rc=0  不加 --check 时恒写盘（先 .bak_genindex 再 os.replace）
#   ⇒ 结论：门禁本身可沙箱化（本对照已覆盖其漂移判定主干），但**真实 5 条登记项的全链路对照**
#      须在真仓库做或镜像全部源料——这是本对照唯一的方法学让步，已在此登记。
