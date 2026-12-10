#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ctrl_gl_shader_order.py —— `check_gl_shader_order.py` 的阳性对照（判据 35wc）。

两层：
  层 1（判定层）：直接调 `judge()`，造 4 组内存数据，断言每种候选都被识别、
                 且干净数据**不**产生候选（防「恒红」与「恒绿」两种坏法）。
  层 2（端到端层）：造临时目录（假 game + 假引擎表），真跑子进程，
                 断言退出码与结论行（防「判定对但接线错」）。

用法：python tools/ctrl_gl_shader_order.py [-v]
退出码：0＝全部通过 ｜ 1＝有失败
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

# 判据 35hk：子进程必须显式带 UTF-8 环境，否则其 stdout 落 GBK（check_encoding_guard 会抓）
UTF8_ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import check_gl_shader_order as chk  # noqa: E402

FAILS = []
VERBOSE = "-v" in sys.argv or "--verbose" in sys.argv


def check(label: str, ok: bool, detail: str = "") -> None:
    print(("  ✅ " if ok else "  ❌ ") + label + (f" ｜ {detail}" if detail and not ok else ""))
    if not ok:
        FAILS.append(f"{label} ｜ {detail}")


def codes(cands) -> set:
    return {c for c, _ in cands}


# ---------------------------------------------------------------- 层 1：判定层
def layer1() -> None:
    print("【层 1】judge() 判定层")

    engine = {
        "renpy.texture": {"vertex": [(200, 1)], "fragment": [(200, 1)]},
        "renpy.alpha": {"fragment": [(500, 1)]},
    }

    # ① 引用未注册的名字
    c = chk.judge({}, engine, [("yyza.nope", Path("a.rpy"), 7)])
    check("① 未注册引用被捕获", codes(c) == {"A"}, str(c))
    check("① 文案点名文件行号", any("a.rpy:7" in m for _, m in c), str(c))

    # ② 与内置撞同优先级且内置名排在后（"aaa.test" < "renpy.texture" ⇒ 内置排在项目之后）
    project = {"aaa.test": {Path("b.rpy"): {"fragment": [(200, 3)]}}}
    c = chk.judge(project, engine, [])
    check("② 同优先级字典序冲突被捕获", codes(c) == {"B"}, str(c))
    check("② 文案点出执行序", any("aaa.test` → `renpy.texture" in m for _, m in c), str(c))
    # 反例：项目名在字典序里**靠后**（yyza.* > renpy.*）⇒ 项目本来就在末位，不得报候选
    project = {"yyza.aaa": {Path("b.rpy"): {"fragment": [(200, 3)]}}}
    check("②b 项目名靠后时不误报", chk.judge(project, engine, []) == [], "应无候选")

    # ③ 项目内两个 shader 撞同优先级
    project = {
        "yyza.zzz": {Path("c.rpy"): {"fragment": [(450, 1)]}},
        "yyza.aaa": {Path("d.rpy"): {"fragment": [(450, 2)]}},
    }
    c = chk.judge(project, engine, [])
    check("③ 项目内同优先级被捕获（恰 1 条）", len([1 for k, _ in c if k == "C"]) == 1, str(c))
    check("③ 文案按字典序给出执行序",
          any("`yyza.aaa` → `yyza.zzz`" in m for _, m in c), str(c))

    # ④ 干净数据（本项目实况：fragment_450 独占）不得产生任何候选
    project = {"yyza.film": {Path("e.rpy"): {"fragment": [(450, 11)]}}}
    c = chk.judge(project, engine, [("yyza.film", Path("e.rpy"), 88)])
    check("④ 干净数据零候选（防恒红）", c == [], str(c))


# ---------------------------------------------------------------- 层 2：端到端
ENGINE_TXT = '''\
init python:
    renpy.register_shader("renpy.texture", variables="""
        uniform sampler2D tex0;
    """, vertex_200="""
        v_tex_coord = a_tex_coord;
    """, fragment_200="""
        gl_FragColor = texture2D(tex0, v_tex_coord);
    """)
    renpy.register_shader("renpy.alpha", variables="""
        uniform vec4 u_renpy_alpha;
    """, fragment_500="""
        gl_FragColor.a *= u_renpy_alpha.a;
    """)
'''

CLEAN_GAME = '''\
init -10 python:
    renpy.register_shader("yyza.film", variables="""
    uniform float u_time;
    """, fragment_450="""
    gl_FragColor.rgb += u_time * 0.0;
    """)

    def film_grain(child):
        return Transform(child, shader="yyza.film")
'''

BAD_GAME = '''\
init -10 python:
    renpy.register_shader("aaa.low", variables="""
    uniform float u_low;
    """, fragment_200="""
    gl_FragColor.rgb += u_low;
    """)
    renpy.register_shader("yyza.aaa", variables="""
    uniform float u_time;
    """, fragment_200="""
    gl_FragColor.rgb += u_time * 0.0;
    """)
    renpy.register_shader("yyza.bbb", variables="""
    uniform float u_x;
    """, fragment_200="""
    gl_FragColor.rgb += u_x;
    """)

    def boom(child):
        return Transform(child, shader="yyza.typo_name")
'''


def run_case(tmp: Path, name: str, game_src: str) -> tuple:
    gdir = tmp / name / "game"
    gdir.mkdir(parents=True)
    (gdir / "x.rpy").write_text(game_src, encoding="utf-8")
    env_file = tmp / "engine.rpym"
    if not env_file.exists():
        env_file.write_text(ENGINE_TXT, encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(TOOLS / "check_gl_shader_order.py"),
         "--game", str(gdir), "--engine", str(env_file)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=UTF8_ENV,
    )
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def layer2() -> None:
    print("【层 2】端到端（子进程 + 临时目录）")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        rc, out = run_case(tmp, "clean", CLEAN_GAME)
        check("⑤ 干净工程 rc=0", rc == 0, f"rc={rc} out={out[-300:]}")
        check("⑥ 干净工程打印通过结论", "未发现候选" in out, out[-300:])

        rc, out = run_case(tmp, "bad", BAD_GAME)
        check("⑦ 坏工程 rc=1", rc == 1, f"rc={rc} out={out[-400:]}")
        check("⑧ 抓到未注册引用", "yyza.typo_name" in out, out[-400:])
        check("⑨ 抓到与内置同优先级（B 类文案）",
              "不在末位" in out and "renpy.texture" in out, out[-400:])
        check("⑩ 抓到项目内争用", "yyza.aaa" in out and "yyza.bbb" in out, out[-400:])

        # 引擎表缺失 ⇒ 环境不满足 rc=3（判据 35st：不计 FAIL）
        r = subprocess.run(
            [sys.executable, str(TOOLS / "check_gl_shader_order.py"),
             "--game", str(tmp / "clean" / "game"), "--engine", str(tmp / "nope.rpym")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=UTF8_ENV,
        )
        check("⑪ 引擎表缺失 rc=3（环境不满足）", r.returncode == 3, f"rc={r.returncode}")


def main() -> int:
    print("=" * 74)
    print("阳性对照：check_gl_shader_order（判据 35wc）")
    print("=" * 74)
    layer1()
    layer2()
    print("-" * 74)
    if FAILS:
        print(f"❌ 失败 {len(FAILS)} 项：")
        for f in FAILS:
            print("   · " + f)
        return 1
    print("✅ 全部通过（层 1 共 7 项断言 ｜ 层 2 共 7 项断言）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
