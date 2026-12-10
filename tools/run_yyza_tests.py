#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run the in-game Ren'Py regression suites from an isolated project copy."""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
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
    args = parser.parse_args()

    renpy_exe = Path(args.renpy_exe)
    if not renpy_exe.is_file():
        print(f"ERROR: Ren'Py executable not found: {renpy_exe}", file=sys.stderr)
        return 2
    if not PROJECT.is_dir():
        print(f"ERROR: project directory not found: {PROJECT}", file=sys.stderr)
        return 2

    run_id = uuid.uuid4().hex[:12]
    temp_root = Path(tempfile.mkdtemp(prefix=f"YYZA-renpy-tests-{run_id}-"))
    clone = temp_root / "YYZA"
    save_dir = temp_root / "saves"
    multi_persistent_dir = temp_root / "multi-persistent"
    save_dir.mkdir()
    multi_persistent_dir.mkdir()

    before = {name: digest(path) for name, path in protected_sources().items()}

    try:
        shutil.copytree(PROJECT, clone, ignore=probe_ignore)
        isolated_profile = isolate_probe_saves(str(clone), tag=f"test-{run_id}")
        if isolated_profile is None:
            raise RuntimeError("Could not isolate config.save_directory in the project copy.")

        env = dict(os.environ)
        env["RENPY_PATH_TO_SAVES"] = str(save_dir)
        env["RENPY_MULTIPERSISTENT"] = str(multi_persistent_dir)
        env.setdefault("SDL_AUDIODRIVER", "dummy")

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
        print(f"ISOLATED_PROFILE={isolated_profile}")
        print("COMMAND=" + subprocess.list2cmdline(command))

        result = subprocess.run(
            command,
            cwd=str(renpy_exe.parent),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=240,
        )
        output = result.stdout.decode("utf-8", "replace")
        if output:
            print(output, end="" if output.endswith("\n") else "\n")
    except subprocess.TimeoutExpired as exc:
        tail = (exc.stdout or b"").decode("utf-8", "replace")
        if tail:
            print(tail, end="" if tail.endswith("\n") else "\n")
        print("ERROR: Ren'Py test timed out after 240 seconds.", file=sys.stderr)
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

    if result.returncode != 0 or "[rpytest] Status: PASSED" not in output:
        print("ERROR: Ren'Py did not report a passing test run.", file=sys.stderr)
        return result.returncode or 1

    print("PASS: test suite passed; source project and player persistence stayed unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
