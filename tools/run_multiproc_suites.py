#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多进程夹具回归：每个 testcase 一个独立 Ren'Py 进程，共享隔离存档目录。

为什么需要它
------------
tests/ 下有 5 个回归套件必须**跨进程**跑（先 seed，再在全新进程里读档 / 导入）：
  · dot_save_delete（renpy_save_delete_regression.rpy）
  · dot_save_delete_keys（renpy_save_delete_keys_regression.rpy，伴生 dot_save_delete::seed）
  · dot_ending_replay（renpy_ending_replay_regression.rpy）
  · dot_shortcut_trust（renpy_shortcut_save_trust_regression.rpy）
  · dot_persistent_inherit（renpy_persistent_inherit_regression.rpy，2026-12-16 加：冷进程必须原样
    继承 seed 写的 persistent——守护 runner 的 compile 子进程隔离修复，回归红＝修复被回退）
同进程整跑时 Ren'Py 的 Rollback 内存态仍在，读档落点/签名信任判定与真实冷启动不是一回事，
单进程跑出来的绿不能作数（2026-12-16 实测：dot_slot_coexistence 同进程 PASS、
但新进程冷读落在更早的夹具行）。

本脚本只做编排：建临时共享存档目录 → 逐条 subprocess 调 tools/run_yyza_tests.py
（`suite::case` + `--inject` + `--save-dir`）→ 汇总 PASS/FAIL → 退出时清掉临时存档目录。
场景步骤除 `case` 外还支持两种文件操作：
  · `{"op": "copy", "dir_from": ..., "dir_to": ..., "files": [...]}`——只拷指定槽位到另一 profile；
  · `{"op": "corrupt", "dir": ..., "file": ..., "member": "log"}`——把存档 ZIP 里指定成员的
    压缩流翻一个字节（2026-12-16 加：给 damaged_log_falls_back 造「故事日志 CRC 坏死」夹具；
    只坏 log，json/截图保持可读 ⇒ can_load 仍 True 而 named_resume_slot_available() 读 log 抛错）。

用法
----
    python -X utf8 tools/run_multiproc_suites.py                 # 全部场景
    python -X utf8 tools/run_multiproc_suites.py dot_save_delete # 只跑指定场景
    python -X utf8 tools/run_multiproc_suites.py --keep-saves    # 失败排查：保留临时存档目录

退出码：0 全过 / 1 有失败 / 2 参数或运行器异常。
"""

from __future__ import annotations

import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile
from pathlib import Path

# 模块级 UTF-8 护栏（判据 35ek）：子进程 run_yyza_tests.py 若继承 GBK 管道编码会崩面。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "tools" / "run_yyza_tests.py"

SD = "tests/renpy_save_delete_regression.rpy"
SDK = "tests/renpy_save_delete_keys_regression.rpy"
ER = "tests/renpy_ending_replay_regression.rpy"
ST = "tests/renpy_shortcut_save_trust_regression.rpy"
PI = "tests/renpy_persistent_inherit_regression.rpy"

# 场景表（顺序即执行顺序；同一场景的步骤按列表顺序执行、共用同一存档目录）。
SCENARIOS: dict[str, dict] = {
    "dot_save_delete": {
        "inject": [SD],
        "default_timeout": 150,
        "steps": [
            {"label": "seed", "case": "dot_save_delete::seed"},
            {"label": "context_cancel", "case": "dot_save_delete::context_cancel", "timeout": 90},
            {"label": "context_confirm", "case": "dot_save_delete::context_confirm", "timeout": 90},
            {"label": "cold_survivors_and_back", "case": "dot_save_delete::cold_survivors_and_back", "timeout": 120},
            {"label": "in_game_save_cancel", "case": "dot_save_delete::in_game_save_cancel"},
        ],
    },
    "dot_save_delete_keys": {
        # 伴生套件：文件头写明「Run companion dot_save_delete::seed first, then hover_confirm last」。
        "inject": [SD, SDK],
        "default_timeout": 150,
        "steps": [
            {"label": "seed (companion)", "case": "dot_save_delete::seed"},
            {"label": "hover_cancel", "case": "dot_save_delete_keys::hover_cancel", "timeout": 90},
            {"label": "outside_noop", "case": "dot_save_delete_keys::outside_noop", "timeout": 90},
            {"label": "hover_confirm", "case": "dot_save_delete_keys::hover_confirm", "timeout": 90},
            {"label": "in_game_cancel", "case": "dot_save_delete_keys::in_game_cancel"},
        ],
    },
    "dot_ending_replay": {
        "inject": [ER],
        "default_timeout": 150,
        "steps": [
            {"label": "seed_base (ending-E3)", "case": "dot_ending_replay::seed_base"},
            {"label": "cold_missing_higher", "case": "dot_ending_replay::cold_missing_higher"},
            {"label": "seed_higher (ending-E4)", "case": "dot_ending_replay::seed_higher", "timeout": 90},
            {"label": "cold_priority", "case": "dot_ending_replay::cold_priority"},
            {"label": "cold_higher_not_unlocked", "case": "dot_ending_replay::cold_higher_not_unlocked"},
            {"label": "cold_none_available", "case": "dot_ending_replay::cold_none_available"},
            {"label": "layer_legality", "case": "dot_ending_replay::layer_legality", "timeout": 90},
            {"label": "resume_selection", "case": "dot_ending_replay::resume_selection", "timeout": 90},
        ],
        # damaged_log_falls_back 等依赖「CRC 损坏的存档副本」的用例本表暂不覆盖。
    },
    "dot_shortcut_trust": {
        "inject": [ST],
        "default_timeout": 150,
        "steps": [
            {"label": "seed (profile A)", "case": "dot_shortcut_trust::seed", "dir": "A", "timeout": 90},
            # profile B＝全新存档/令牌目录，只拷入署名不同的 chapter-d7（模拟换机导入）。
            {"op": "copy", "dir_from": "A", "dir_to": "B", "files": ["chapter-d7-LT1.save"]},
            {"label": "browse_imported (profile B)", "case": "dot_shortcut_trust::browse_imported", "dir": "B"},
            # profile A 再把 chapter-d7 的 log 压缩流翻坏一字节（d6 保持完好）：
            # named_resume_slot_available() 读 log 必报 CRC 错 ⇒ 章节按钮应回退 chapter-d6。
            {"op": "corrupt", "dir": "A", "file": "chapter-d7-LT1.save", "member": "log"},
            {"label": "damaged_log_falls_back (profile A)", "case": "dot_shortcut_trust::damaged_log_falls_back", "dir": "A"},
        ],
    },
    # 2026-12-16 加：守护 runner 的 compile 子进程 persistent 隔离修复（seed 写的 [3] 冷进程必须读回 [3]）。
    "dot_persistent_inherit": {
        "inject": [PI],
        "default_timeout": 150,
        "steps": [
            {"label": "seed", "case": "dot_persistent_inherit::seed", "timeout": 90},
            {"label": "cold", "case": "dot_persistent_inherit::cold", "timeout": 90},
        ],
    },
}


def _corrupt_zip_member(path: Path, member: str = "log") -> None:
    """把存档 ZIP 里指定成员的压缩流翻一个字节（不改头里 CRC ⇒ 读它必校验失败）。

    只坏 `log` 成员；json / 截图 / signatures 保持原样 ⇒ can_load 仍为 True、
    slot_json 仍可读，而 named_resume_slot_available() 的 location.load() 抛错返回 False。
    """
    raw = bytearray(path.read_bytes())
    with zipfile.ZipFile(path) as zf:
        info = zf.getinfo(member)
    off = info.header_offset
    sig, _ver, _flag, _method, _mt, _md, _crc, _csize, _usize, nlen, elen = struct.unpack_from(
        "<IHHHHHIIIHH", raw, off
    )
    if sig != 0x04034B50:
        raise RuntimeError(f"bad local header for {member} in {path}")
    data_start = off + 30 + nlen + elen
    csize = info.compress_size
    if csize <= 0:
        raise RuntimeError(f"empty compressed payload for {member} in {path}")
    raw[data_start + csize // 2] ^= 0xFF
    path.write_bytes(bytes(raw))
    with zipfile.ZipFile(path) as zf:
        try:
            zf.read(member)
        except Exception:
            return
    raise RuntimeError(f"corrupting {member} in {path} did not break its CRC")


def _run_step(scenario_name: str, step: dict, injects: list[str], save_dir: Path, timeout: int) -> tuple[bool, float, str]:
    cmd = [sys.executable, "-X", "utf8", str(RUNNER)]
    for rel in injects:
        cmd += ["--inject", rel]
    cmd += ["--save-dir", str(save_dir), "--timeout", str(timeout), step["case"]]
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=timeout + 120)
        out = proc.stdout.decode("utf-8", "replace")
        ok = proc.returncode == 0
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or b"").decode("utf-8", "replace") + "\n[driver] step subprocess timeout"
        ok = False
    return ok, time.time() - t0, out


def main() -> int:
    parser = argparse.ArgumentParser(description="多进程夹具回归编排器（见文件头说明）。")
    parser.add_argument("scenarios", nargs="*", help="要跑的场景名；省略＝全部")
    parser.add_argument("--keep-saves", action="store_true", help="保留临时存档目录（失败排查用）")
    parser.add_argument("--only-step", default="", help="只跑该 label 的步骤（配合单场景调试）")
    args = parser.parse_args()

    if not RUNNER.is_file():
        print(f"ERROR: runner not found: {RUNNER}", file=sys.stderr)
        return 2
    names = args.scenarios or list(SCENARIOS)
    unknown = [n for n in names if n not in SCENARIOS]
    if unknown:
        print(f"ERROR: unknown scenario(s): {', '.join(unknown)}; known: {', '.join(SCENARIOS)}", file=sys.stderr)
        return 2

    run_id = uuid.uuid4().hex[:10]
    temp_root = Path(tempfile.mkdtemp(prefix=f"yyza-multiproc-{run_id}-"))

    results: list[tuple[str, str, bool, float]] = []
    failed_outputs: list[tuple[str, str]] = []
    try:
        for name in names:
            spec = SCENARIOS[name]
            scenario_dir = temp_root / name
            scenario_dir.mkdir(parents=True)
            dirs = {"": scenario_dir}
            print(f"\n=== {name} ===")
            for step in spec["steps"]:
                if step.get("op") == "copy":
                    src_dir = dirs.setdefault(step["dir_from"], scenario_dir / step["dir_from"])
                    dst_dir = dirs.setdefault(step["dir_to"], scenario_dir / step["dir_to"])
                    dst_dir.mkdir(parents=True, exist_ok=True)
                    for fn in step["files"]:
                        src = src_dir / fn
                        if not src.is_file():
                            print(f"[COPY-MISS] {src}", file=sys.stderr)
                        else:
                            shutil.copy2(src, dst_dir / fn)
                            print(f"[COPY] {fn}: {step['dir_from']} -> {step['dir_to']}")
                    continue
                if step.get("op") == "corrupt":
                    cdir = dirs.setdefault(step["dir"], scenario_dir / step["dir"])
                    target = cdir / step["file"]
                    member = step.get("member", "log")
                    if not target.is_file():
                        print(f"[CORRUPT-MISS] {target}", file=sys.stderr)
                    else:
                        _corrupt_zip_member(target, member)
                        print(f"[CORRUPT] {step['file']}::{member} (CRC broken, other members intact)")
                    continue
                label = step.get("label") or step["case"]
                if args.only_step and args.only_step not in (label, step["case"]):
                    continue
                dkey = step.get("dir", "")
                sdir = dirs.setdefault(dkey, scenario_dir / dkey) if dkey else dirs[""]
                sdir.mkdir(parents=True, exist_ok=True)
                timeout = step.get("timeout", spec.get("default_timeout", 150))
                ok, dt, out = _run_step(name, step, spec["inject"], sdir, timeout)
                results.append((name, label, ok, dt))
                print(f"[{'PASS' if ok else 'FAIL'}] {name} :: {label}  ({dt:.1f}s)")
                if not ok:
                    failed_outputs.append((f"{name} :: {label}", out))
    finally:
        if args.keep_saves:
            print(f"\nKEPT_SAVES={temp_root}")
        else:
            # 判据 35xo：finally 里清理抛错不得作废已算好的结果 ⇒ 包 try/except。
            try:
                shutil.rmtree(temp_root, ignore_errors=True)
            except Exception as exc:
                print(f"\nWARN: rmtree raised: {exc!r}", file=sys.stderr)
            if temp_root.exists():
                print(f"\nWARN: could not remove temp dir: {temp_root}", file=sys.stderr)
            else:
                print(f"\nCLEANED_TEMP_ROOT={temp_root}")

    if failed_outputs:
        print("\n================ failed step output tails ================")
        for label, out in failed_outputs:
            print(f"\n----- {label} -----")
            tail = out.strip().splitlines()[-25:]
            print("\n".join(tail))

    total = len(results)
    passed = sum(1 for _, _, ok, _ in results if ok)
    print(f"\nSUMMARY: {passed}/{total} steps passed across {len(names)} scenario(s)")
    return 0 if passed == total and total > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())