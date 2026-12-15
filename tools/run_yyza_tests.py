#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run the in-game Ren'Py regression suites from an isolated project copy."""

from __future__ import annotations

import argparse
import atexit
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "YYZA"
PRODUCTION_PROFILE = "WingedDarkness-1788970333"
DEFAULT_RENPY = Path(os.environ.get("RENPY_SDK") or r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe")

sys.path.insert(0, str(ROOT / "tests"))
from _probe_helpers import isolate_probe_saves, probe_ignore  # noqa: E402


def digest(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def protected_sources() -> dict[str, Path]:
    paths = {
        "source_options": PROJECT / "game" / "options.rpy",
        "source_test_script": PROJECT / "game" / "tests_yyza.rpy",
        "source_project_persistent": PROJECT / "game" / "saves" / "persistent",
    }
    appdata = os.environ.get("APPDATA")
    if appdata:
        paths["player_appdata_persistent"] = (
            Path(appdata) / "RenPy" / PRODUCTION_PROFILE / "persistent"
        )
    return paths


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run Ren'Py's in-game tests from a disposable, isolated project copy."
    )
    parser.add_argument("testcase", nargs="?", default="yyza_smoke")
    parser.add_argument("test_args", nargs=argparse.REMAINDER)
    parser.add_argument(
        "--renpy-exe",
        default=str(DEFAULT_RENPY),
        help="Ren'Py executable (defaults to RENPY_SDK or the project SDK path).",
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="保留隔离工程与存档目录，供失败后人工排查；默认退出时自动删除。",
    )
    parser.add_argument(
        "--inject",
        action="append",
        default=[],
        metavar="RPY",
        help="额外注入临时工程 game/_injected_regression/ 的 .rpy 文件；可重复指定，不修改源工程。",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=240,
        help="单次 Ren'Py test 子进程超时秒数（默认 240；长流程可适当增大）。",
    )
    parser.add_argument(
        "--save-dir",
        default=None,
        help="使用指定存档目录并在多次 runner 调用间保留（链式套件用：存档与 persistent 都落在此目录，先跑 seed 套件再跑消费套件）；默认使用一次性临时目录并清理。",
    )
    args = parser.parse_args()

    renpy_exe = Path(args.renpy_exe)
    if not renpy_exe.is_file():
        print(f"ERROR: Ren'Py executable not found: {renpy_exe}", file=sys.stderr)
        return 2
    if not PROJECT.is_dir():
        print(f"ERROR: project directory not found: {PROJECT}", file=sys.stderr)
        return 2
    if args.timeout <= 0:
        print("ERROR: --timeout must be a positive number of seconds.", file=sys.stderr)
        return 2

    injected_sources: list[Path] = []
    for raw in args.inject:
        src = Path(raw)
        if not src.is_absolute():
            src = ROOT / src
        src = src.resolve()
        if not src.is_file() or src.suffix.lower() != ".rpy":
            print(f"ERROR: --inject requires an existing .rpy file: {raw}", file=sys.stderr)
            return 2
        injected_sources.append(src)

    # 共享辅助函数（dot_has_choice 等）自动注入：这些 helper 原先散落在某个测试文件里，
    # 单独注入使用者会因 NameError 假红。文件不存在时静默跳过，保持向后兼容。
    _shared_helpers = (ROOT / "tests" / "_qa_shared_helpers.rpy").resolve()
    if _shared_helpers.is_file() and _shared_helpers not in injected_sources:
        injected_sources.append(_shared_helpers)

    run_id = uuid.uuid4().hex[:12]
    temp_root = Path(tempfile.mkdtemp(prefix=f"YYZA-renpy-tests-{run_id}-"))
    clone = temp_root / "YYZA"
    if args.save_dir:
        save_dir = Path(args.save_dir).expanduser().resolve()
        save_dir.mkdir(parents=True, exist_ok=True)
        external_save_dir = True
    else:
        save_dir = temp_root / "saves"
        save_dir.mkdir()
        external_save_dir = False
    multi_persistent_dir = temp_root / "multi-persistent"
    if external_save_dir:
        # 2026-12-15：链式套件（先 seed 再消费，见各文件首行 "Seed with ..."）不仅需要
        # 存档，还需要同一份 persistent（内容警示已读、周目计数等）。--save-dir 时把
        # multipersistent 一并放进该目录，多次 runner 调用即可共享同一份持久态。
        multi_persistent_dir = save_dir / "_persistent"
    multi_persistent_dir.mkdir(parents=True, exist_ok=True)

    keep_temp = args.keep_temp or os.environ.get("YYZA_KEEP_TEST_TEMP") == "1"

    def _cleanup_temp_root() -> None:
        if keep_temp:
            print(f"KEPT_TEMP_ROOT={temp_root}")
            return
        # 2026-12-15：Windows 上 renpy.exe 刚退出时句柄释放有延迟，rmtree 一次常失败
        # （实测漏下 1.6 GB 副本）。重试 3 次、每次退避 0.5s，仍失败才告警。
        for _attempt in range(3):
            shutil.rmtree(temp_root, ignore_errors=True)
            if not temp_root.exists():
                print(f"CLEANED_TEMP_ROOT={temp_root}")
                return
            time.sleep(0.5)
        print(f"WARN: temporary root could not be fully removed: {temp_root}", file=sys.stderr)

    atexit.register(_cleanup_temp_root)

    before = {name: digest(path) for name, path in protected_sources().items()}

    try:
        shutil.copytree(PROJECT, clone, ignore=probe_ignore)
        isolated_profile = isolate_probe_saves(str(clone), tag=f"test-{run_id}")
        if isolated_profile is None:
            raise RuntimeError("Could not isolate config.save_directory in the project copy.")

        if injected_sources:
            injected_dir = clone / "game" / "_injected_regression"
            injected_dir.mkdir(parents=True, exist_ok=True)
            injected_names: set[str] = set()
            for src in injected_sources:
                if src.name in injected_names:
                    raise RuntimeError(f"Duplicate injected test filename: {src.name}")
                injected_names.add(src.name)
                shutil.copy2(src, injected_dir / src.name)
                print(f"INJECTED_TEST_SCRIPT={src}")

        env = dict(os.environ)
        env["RENPY_PATH_TO_SAVES"] = str(save_dir)
        env["RENPY_MULTIPERSISTENT"] = str(multi_persistent_dir)
        env.setdefault("SDL_AUDIODRIVER", "dummy")

        # 🔴 2026-12-14（F06 实测）：干净副本（无 .rpyc）直接 `test` 会让 renpy.exe
        # 以 0xC0000005 崩溃、无任何报告；同一副本先 `compile` 再 `test` 正常 PASS。
        # 且本机 compile 进程本身高频在退出时 0xC0000005 ⇒ 优先**复用源工程已编译缓存**
        # （这正是玩家/开发机平时的启动状态）；仅当副本存在未编译 .rpy 时才回退到 compile。
        for src in PROJECT.rglob("*.rpyc"):
            rel = src.relative_to(PROJECT)
            if rel.parts[0] != "game":
                continue
            dst = clone / rel
            if dst.parent.is_dir() and (clone / rel.with_suffix(".rpy")).is_file():
                shutil.copy2(src, dst)

        stale = []
        for rpy in (clone / "game").rglob("*.rpy"):
            rpyc = rpy.with_suffix(".rpyc")
            if not rpyc.is_file() or rpyc.stat().st_mtime < rpy.stat().st_mtime:
                stale.append(rpy)
        compile_save_dir = temp_root / "compile-saves"
        compile_save_dir.mkdir(exist_ok=True)
        compile_rc = 0
        if stale:
            print("NOTE: %d script(s) need compiling in the isolated copy." % len(stale))
            for attempt in range(1, 4):
                compile_result = subprocess.run(
                    [str(renpy_exe), "--savedir", str(compile_save_dir), str(clone), "compile"],
                    cwd=str(renpy_exe.parent),
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    timeout=240,
                )
                compile_rc = compile_result.returncode
                if compile_rc == 0:
                    break
                print("NOTE: compile attempt %d returned rc=%s; retrying." % (attempt, compile_rc))
            if compile_rc != 0:
                output = compile_result.stdout.decode("utf-8", "replace")
                if output:
                    print(output, end="" if output.endswith("\n") else "\n")
                print("ERROR: Ren'Py compile failed in the isolated copy (rc=%s)." % compile_rc, file=sys.stderr)
                return 2

        # 🔴 2026-12-16 实证：compile 子进程与 test 子进程共用同一份隔离副本，而
        # compile 进程退出时会把它的 persistent 写进克隆的 game/saves/（Ren'Py 的
        # gamedir/saves 位置之一）。随后 test 进程的 persistent.update() 在游戏
        # init 注册 union 合并函数**之前**运行，把这个更新鲜的副本 merge 进来
        # —— default_merge 按 _changed 时间戳「较新者胜」，于是 seed 进程写入的
        # achieved_endings=[3] 被 compile 进程刚生成的 [] 覆盖（同批 merge 里
        # foo_dbg=42 幸存：compile 副本没有该字段的 _changed 记录）。
        # ⇒ compile 结束后清掉克隆的 game/saves，测试进程必须从干净的多位置状态启动。
        compile_game_saves = clone / "game" / "saves"
        if compile_game_saves.exists():
            shutil.rmtree(compile_game_saves, ignore_errors=True)

        command = [
            str(renpy_exe),
            "--savedir",
            str(save_dir),
            str(clone),
            "test",
            args.testcase,
            *args.test_args,
        ]
        print(f"ISOLATED_PROJECT={clone}")
        print(f"ISOLATED_SAVEDIR={save_dir}")
        if external_save_dir:
            print("EXTERNAL_SAVEDIR_RETAINED=1")
        print(f"ISOLATED_PROFILE={isolated_profile}")
        print("COMMAND=" + subprocess.list2cmdline(command))

        result = None
        output = ""
        for attempt in range(1, 4):
            result = subprocess.run(
                command,
                cwd=str(renpy_exe.parent),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=args.timeout,
            )
            output = result.stdout.decode("utf-8", "replace")
            if "[rpytest]" in output:
                break
            # 本机 renpy.exe 偶发启动/退出阶段 0xC0000005，且不落任何报告 ⇒ 有限重试。
            print("NOTE: test attempt %d produced no report (rc=%s); retrying." % (attempt, result.returncode))
        if output:
            print(output, end="" if output.endswith("\n") else "\n")
    except subprocess.TimeoutExpired as exc:
        tail = (exc.stdout or b"").decode("utf-8", "replace")
        if tail:
            print(tail, end="" if tail.endswith("\n") else "\n")
        print(f"ERROR: Ren'Py test timed out after {args.timeout} seconds.", file=sys.stderr)
        return 124
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    after = {name: digest(path) for name, path in protected_sources().items()}
    changed = [name for name in before if before[name] != after.get(name)]
    if changed:
        print("ERROR: source or player persistence changed: " + ", ".join(changed), file=sys.stderr)
        return 3

    if (clone / "traceback.txt").exists():
        print(f"ERROR: Ren'Py created a traceback in the isolated copy: {clone / 'traceback.txt'}", file=sys.stderr)
        return result.returncode or 1

    # ⚠️ 2026-12-14 实测：本机 renpy.exe 偶发在**退出阶段**才 0xC0000005（报告先落 stdout）。
    # 判定以报告为准：有 `[rpytest] Status: PASSED` 且无 traceback ⇒ 通过；
    # rc≠0 只作附注（否则环境性退出崩溃会把整轮真回归判成失败）。
    if result.returncode != 0 and "[rpytest] Status: PASSED" in output:
        print("NOTE: renpy.exe exited with rc=%s after reporting PASSED (environmental exit crash)." % result.returncode)
    if "[rpytest] Status: PASSED" not in output:
        print("ERROR: Ren'Py did not report a passing test run.", file=sys.stderr)
        return result.returncode or 1

    print("PASS: test suite passed; source project and player persistence stayed unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
