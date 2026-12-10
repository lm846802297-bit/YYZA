#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playtest 探针副本排除规则共享模块（2026-09-23 新建）

所有 copytree 探针统一使用此排除规则，防止 .bak/*.rpyc 副本导致 Ren'Py 标签重复。

用法：
    from _probe_helpers import probe_ignore
    shutil.copytree(SRC, DST, ignore=probe_ignore)
    shutil.copytree(os.path.join(SRC, "game", "script"), DST_SCRIPT,
                    dirs_exist_ok=True, ignore=probe_ignore)
"""
import os
import re
import shutil
import sys


def probe_fixture_rpy(*, say_timer=0.02, include_say_choice=False, force_skip=False,
                      include_legacy_investigation=False):
    """公共阻塞屏夹具（RPy 文本），供各探针在注入副本时拼接。

    2026-11-23 从 rt_d0／rt_d3／rt_d5 的三份重复实现抽取：
      · `call screen` 全屏按钮（evidence_rotate_view）→ 自动 Return；
      · `start_investigation_phase → call screen investigation_map(day)` → 自动 Return；
      · `call screen ai_character_select()` → 自动 Return(None)；
      · `show_screen` 的 modal（interrogation_screen）→ 自动 Hide。
    `include_say_choice=True` 时另给 say/choice 自动推进（视觉类探针⛔ 不要开，
    否则 choice 屏会秒关、截图全废）。
    `force_skip=True` 时每轮 interaction 强制 `config.skipping="fast"`：用于会走
    `chapter_reflect` 的路线探针（它的 prompt 首项值为 None，auto-choice 会死循环）；
    ⛔ 剧情演算/视觉探针不要开。

    :param say_timer: say 屏自动 Return 秒数（仅 include_say_choice）
    :param include_say_choice: 是否覆盖 say/choice（默认 False，视觉探针安全档）
    :param force_skip: 是否每轮强制 fast-skip（默认 False）
    :param include_legacy_investigation: 是否覆盖旧 `investigation(site_id)` 屏（d3/d5）
    """
    lines = [
        "# ---- 公共探针夹具（tests/_probe_helpers.py · 2026-11-23 抽取）----",
        "init 999:",
    ]
    if force_skip:
        lines += [
            "    python:",
            '        config.skipping = "fast"',
            "        def _probe_force_skip():",
            '            config.skipping = "fast"',
            "        config.start_interact_callbacks.append(_probe_force_skip)",
            "",
        ]
    if include_say_choice:
        lines += [
            "    screen say(who, what):",
            '        style_prefix "say"',
            "        window:",
            '            id "window"',
            "            if who is not None:",
            '                text who id "who"',
            '            text what id "what"',
            "        timer %s action Return()" % say_timer,
            "",
            "    screen choice(items):",
            '        on "show" action items[0].action',
            "        vbox:",
            "            for i in items:",
            "                textbutton i.caption action i.action",
            "",
        ]
    if include_legacy_investigation:
        lines += [
            "    screen investigation(site_id):",
            "        timer 0.1 action Return()",
            "",
        ]
    lines += [
        "    screen evidence_rotate_view(cid):",
        "        timer 0.2 action Return()",
        "",
        "    screen investigation_map(day):",
        "        timer 0.2 action Return()",
        "",
        "    screen ai_character_select():",
        "        timer 0.2 action Return(None)",
        "",
        "    screen interrogation_screen():",
        "        modal True",
        '        timer 0.2 action Hide("interrogation_screen")',
        "",
    ]
    return "\n".join(lines)


def link_or_copy(a, b):
    """copytree 的 copy_function：硬链接优先（省盘），跨卷/权限失败逐文件回退 copy2。"""
    try:
        os.link(a, b)
    except OSError:
        shutil.copy2(a, b)


def break_copy(a, b):
    """刷新副本专用：先删 dst 断链，再 copy2。

    ⛔ 直接 copy2 会打开同一 inode 截断写入 ⇒ 反写源资产（硬链接沙箱的必防坑）。
    """
    try:
        if os.path.exists(b):
            os.remove(b)
    except OSError:
        pass
    shutil.copy2(a, b)


def probe_ignore(d, names):
    """递归排除规则，应用于所有 copytree 调用。

    排除目标：
    - saves/：所有层级的存档目录（包括嵌套在 data/saves 等路径中）
    - persistent：所有层级的存档文件
    - cache/__pycache__：非源码目录
    - _voice_probe.rpy/.rpyc：标签撞名（label splashscreen）
    - *.bak / *.bak_* / *.rpyc：备份文件，导致标签重复定义
    - _bak/：旧备份目录
    - errors.txt / log.txt / traceback.txt：运行时产物
    """
    excluded = set()
    for name in names:
        # 排除所有层级的敏感目录和文件
        if name == "saves":
            excluded.add(name)
        elif name == "persistent":
            excluded.add(name)
        elif name == "persistent.new":
            excluded.add(name)
        elif name in ("cache", "__pycache__", "_bak"):
            excluded.add(name)
        elif name in ("_voice_probe.rpy", "_voice_probe.rpyc"):
            excluded.add(name)
        # 🔴 2026-10-10：通用排除正项目内**所有** `_` 开头的 .rpy/.rpyc 遗留调试探针
        #    （_site_shot_probe / _modal_hide2_probe / _attribution_probe 等，游戏运行不依赖）。
        #    它们语法不稳定（曾出现 label 顶层裸 for、default 误置 init 块），曾让副本编译
        #    崩溃（errors.txt），且与外部进程改写产生竞态 → 一律不进副本。
        elif name.startswith("_") and name.endswith((".rpy", ".rpyc")):
            excluded.add(name)
        # 排除会硬编码宿主机路径的探针（运行时创建 YYZA/game/saves/persistent）
        elif name in ("_char_probe.rpy", "_click_probe.rpy", "_end_probe.rpy",
                      "_m4_probe.rpy", "_mr_probe.rpy", "_rc_probe.rpy",
                      "_end_probe.rpyc", "_click_probe.rpyc", "_m4_probe.rpyc",
                      "_mr_probe.rpyc", "_rc_probe.rpyc", "_char_probe.rpyc"):
            excluded.add(name)
        elif name.endswith((".bak", ".bak_", ".rpyc")) or ".bak_" in name:
            excluded.add(name)
        elif name in ("errors.txt", "log.txt", "traceback.txt"):
            excluded.add(name)
        # 🔴 额外排除：Ren'Py 编译缓存（避免使用旧编译结果）
        elif name == "__pycache__" or name.endswith(".pyc"):
            excluded.add(name)
    return excluded


def build_probe_copy(src, dst, extra_scripts=None):
    """构建探针副本的便捷函数。

    参数：
        src: 源 YYZA 目录路径
        dst: 目标副本目录路径
        extra_scripts: 额外要拷贝的脚本目录列表（如 ["systems", "data"]）

    返回值：
        目标项目根目录（供 subprocess 使用）
    """
    import shutil
    if os.path.exists(dst):
        shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(dst, exist_ok=True)

    # 主目录拷贝（递归应用排除规则）
    shutil.copytree(src, dst, ignore=probe_ignore)

    # 脚本子目录单独拷贝（dirs_exist_ok 用于增量刷新）
    script_src = os.path.join(src, "game", "script")
    script_dst = os.path.join(dst, "game", "script")
    if os.path.exists(script_src):
        if os.path.exists(script_dst):
            shutil.copytree(script_src, script_dst,
                           dirs_exist_ok=True, ignore=probe_ignore)
        else:
            shutil.copytree(script_src, script_dst, ignore=probe_ignore)

    # 额外脚本目录
    if extra_scripts:
        for sub in extra_scripts:
            sub_src = os.path.join(src, "game", sub)
            sub_dst = os.path.join(dst, "game", sub)
            if os.path.exists(sub_src):
                if os.path.exists(sub_dst):
                    shutil.copytree(sub_src, sub_dst,
                                   dirs_exist_ok=True, ignore=probe_ignore)
                else:
                    shutil.copytree(sub_src, sub_dst, ignore=probe_ignore)

    return dst


def isolate_probe_saves(dst, tag=None):
    """把副本的 `config.save_directory` 改成探针专属名——⛔ 不写进玩家真实 persistent。

    🔴 为什么必须有（2026-11-21 实证 · 判据 ⑳）：本仓探针副本默认继承生产
    `config.save_directory = "WingedDarkness-1788970333"`，于是探针的 persistent／存档
    落在**玩家真实目录**，且多个探针共享同一份 ⇒ 结果随运行顺序漂移。

    :param dst: 副本工程根（含 game/ 的那一层）
    :param tag: 探针标识（默认取副本目录名）；会被规整成 [A-Za-z0-9_-]
    :return: 新目录名；无法定位定义行时返回 None（调用方应打印告警，⛔ 静默放过）
    """
    if tag is None:
        tag = os.path.basename(os.path.normpath(dst))
    tag = re.sub(r"[^0-9A-Za-z_\-]", "-", tag)[:40] or "anon"
    name = "WingedDarkness-probe-" + tag
    path = os.path.join(dst, "game", "options.rpy")
    try:
        raw = open(path, "rb").read().decode("utf-8")
    except OSError:
        return None
    new, n = re.subn(r'define config\.save_directory = "WingedDarkness[^"]*"',
                     'define config.save_directory = "%s"' % name, raw)
    if n != 1:
        return None
    with open(path + ".tmp", "w", encoding="utf-8", newline="") as f:
        f.write(new)
    os.replace(path + ".tmp", path)
    return name


if __name__ == "__main__":
    # 自检
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        test_dir = os.path.join(tmp, "test")
        os.makedirs(test_dir)
        # 创建测试文件
        open(os.path.join(test_dir, "good.rpy"), "w").close()
        open(os.path.join(test_dir, "bad.bak"), "w").close()
        open(os.path.join(test_dir, "bad.rpyc"), "w").close()
        os.makedirs(os.path.join(test_dir, "_bak"))
        os.makedirs(os.path.join(test_dir, "saves"))
        names = os.listdir(test_dir)
        result = probe_ignore(test_dir, names)
        assert "bad.bak" in result, f"Expected 'bad.bak' excluded, got {result}"
        assert "bad.rpyc" in result, f"Expected 'bad.rpyc' excluded, got {result}"
        assert "_bak" in result, f"Expected '_bak' excluded, got {result}"
        assert "saves" in result, f"Expected 'saves' excluded, got {result}"
        assert "good.rpy" not in result, f"Expected 'good.rpy' included, got {result}"
        print("✓ probe_ignore 自检通过")

    # 夹具模板自检（2026-11-23 加）：默认档必须保持「四阻塞屏、零 skip、不覆盖 say/choice」
    default = probe_fixture_rpy()
    assert "screen say" not in default, "默认档不应覆盖 say"
    assert "screen choice" not in default, "默认档不应覆盖 choice"
    assert "config.skipping" not in default, "默认档不应写 config.skipping"
    for _name in ("evidence_rotate_view", "investigation_map",
                  "ai_character_select", "interrogation_screen"):
        assert "screen %s" % _name in default, "默认档缺 %s" % _name
    full = probe_fixture_rpy(include_say_choice=True, force_skip=True,
                             include_legacy_investigation=True)
    assert "screen say" in full and "screen choice" in full
    assert 'config.skipping = "fast"' in full
    assert "screen investigation(site_id)" in full
    print("✓ probe_fixture_rpy 自检通过")


def cleanup_probe_copy(rt, keep=None):
    """探针运行**结束**后清理副本目录 rt；`--keep` 时保留供调试。返回 True＝已清理。

    🔴 为什么需要（2026-10-15 实证）：tests/ 下六个 copytree 探针此前只在 main() 里
    **开头** `shutil.rmtree(RT)` 清「上一次」的副本，**结尾不清** ⇒ 每轮
    `python tools/run_probes.py --runtime` 结束后必留 6 个副本目录（各 ≈1438 MB，
    合计 ≈8.6 GB），且当时未被 .gitignore 命中（`git status -uall -- tests` 27564 行噪声）。
    ⛔ 六个探针一律走本函数，⛔ 别在各自文件里另写一份 rmtree（双事实源）。
    """
    if keep is None:
        keep = "--keep" in sys.argv[1:]
    if keep:
        print("  （--keep：副本目录保留于 %s）" % rt)
        return False
    if os.path.isdir(rt):
        shutil.rmtree(rt, ignore_errors=True)
    return True
