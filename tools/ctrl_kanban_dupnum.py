# -*- coding: utf-8 -*-
r"""阳性对照（沙箱）：tools/check_kanban_dupnum.py

⭐ 本对照存在的理由＝判据 35dh④／35ek「恒绿只有阳性对照能抓」。
   撞号这件事此前**没有任何门禁在查**（只有生成器 `gen_kanban_index.py` 会打印，而它不进门禁），
   实测 `§五百二十` 同号两份（L16338／L16347）跑了一整天 `run_checks --gate-only` 全绿。
   ⇒ 新门禁若不做阳性对照，就是把「没人查」换成「查了但没人证明它在查」。

判据命中目标：注入一处「同号两份」⇒ 门禁必须点名 `撞号 \`X\`` 并让 rc +1。

注入形态（⭐ 运行时现算，⛔ 不写死编号）
    取 `待办清单_20260915.md` 正文（剥掉 AUTO-INDEX 块后）**最后一个** `G.H2` 命中编号 `X`
    （实测该档 28 个 H2 编号、零百/千号段 ⇒ 门禁走「小编号号段」模式），
    然后在沙箱副本**文末**追加 `## X、ctrl 沙箱注入撞号（2026-10-14）`
    ⇒ 该号计数 1→2 ⇒ 打印 `撞号 \`X\` ×2（行 …）` ⇒ rc +1。
    ⚠️ 为什么选 `待办清单`：它 927 行（主看板 17,006 行）⇒ 对照最快；且它零百/千号段，
       顺带证明门禁的**射程扩展分支**（小编号模式）真的在生效，不是只测主路径。
    ⚠️ ⛔ 写死编号＝第二个事实源：文档一改号，本对照会退化成「注入不生效」的假象
       （先例：`ctrl_memory_ids.py` 因锚点漂移长期假通过，判据 35cw／35fu）。

退出码判定＝**差分式**（`base_rc=None`／`mut_rc_delta=+1`）
    基线可能被并行会话的**真撞号**弄脏（那是该修的问题，不是本对照的失败）；
    本器只问「对本次注入是否敏感」。门禁若整体失灵 ⇒ Δ＝0 ⇒ 依旧判红。

前置自证：先跑 `check_kanban_dupnum.py --selftest`（八例）⇒ rc 必须为 0，否则不进沙箱阶段。

⛔ 全程只改 `_st_ctrl/check_kanban_dupnum/` 沙箱副本，真实 `docs/**` 一字未动；跑完删沙箱。
⚠️ `extra_tools=["gen_kanban_index.py"]` 是**必需**的：门禁 import 它（单一事实源），
   ⛔ 漏带 ⇒ 沙箱里 `ModuleNotFoundError` ⇒ 假红（判据 35id：报错要能归因）。
   生成器 `ROOT` 按 `__file__` 推导 ⇒ 沙箱副本自带沙箱路径，读得到沙箱里的文档。
"""
import os
import subprocess
import sys

# 🔴 判据 35hk／check_encoding_guard 核 D：spawn python 子进程必须给它 UTF-8 环境。
#    只在父进程 `encoding="utf-8"` 解码是不够的——子进程（门禁本体）自己的 stdout
#    仍落 GBK，一 print emoji/生僻字就 UnicodeEncodeError ⇒ 对照假红且归因困难。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control           # noqa: E402
import gen_kanban_index as G                       # noqa: E402  ⭐ 文档清单与编号规则同源

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

GATE = "check_kanban_dupnum.py"
ROOT = G.ROOT
PY = sys.executable

# 镜像三份看板文档（清单从 G.TARGETS 现取 ⇒ 生成器加一份，本对照自动多一份，⛔ 不写死）
FILES = sorted(os.path.relpath(p, ROOT).replace("\\", "/") for p in G.TARGETS.values())
TARGET_PATH = G.TARGETS["待办清单"]
TARGET_REL = os.path.relpath(TARGET_PATH, ROOT).replace("\\", "/")

_lines, _eol = G.read_lines(TARGET_PATH)
_body = G.strip_block(G.strip_block(_lines, G.BEGIN, G.END), G.FULL_BEGIN, G.FULL_END)
_nums = [m.group("num") for m in (G.H2.match(l) for l in _body) if m]
if not _nums:
    print("🔴 取不到注入用的编号（扫描面异常）⇒ 放弃，不做无效对照")
    sys.exit(1)
DUP_NUM = _nums[-1]
INJECT_LINE = "## %s、ctrl 沙箱注入撞号（2026-10-14）\n" % DUP_NUM
EXPECT = ["撞号 `%s`" % DUP_NUM, "RESULT: FAIL"]

if __name__ == "__main__":
    print("=" * 92)
    print("〔前置自证〕python tools/%s --selftest" % GATE)
    st = subprocess.run([PY, os.path.join(ROOT, "tools", GATE), "--selftest"],
                        capture_output=True, text=True, encoding="utf-8", errors="replace",
                        cwd=ROOT)
    tail = [l for l in (st.stdout or "").split("\n") if l.strip()][-1:]
    print("   rc=%d ｜ %s" % (st.returncode, (tail[0] if tail else "(无输出)").strip()[:80]))
    if st.returncode != 0:
        print("🔴 器内八例自证未过 ⇒ 放弃（先修器，再谈对照）")
        sys.exit(1)
    print("   ✅ 八例反向自证通过")
    print("〔沙箱对照〕注入 %r ⇒ 期望点名「撞号 `%s`」｜镜像 %d 份文档"
          % (INJECT_LINE.strip()[:42], DUP_NUM, len(FILES)))
    rc = run_control(
        gate=GATE,
        files=FILES,
        extra_tools=["gen_kanban_index.py"],
        injections=[{"rel": TARGET_REL, "append": INJECT_LINE}],
        expect=EXPECT,
        base_rc=None,                    # 差分式：基线可被外部真撞号弄脏
        mut_rc_delta=1,
        note="文末追加同号标题 1 处（待办清单 %s，走小编号号段模式）" % DUP_NUM,
    )
    sys.exit(rc)
