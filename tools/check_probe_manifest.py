#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_probe_manifest.py —— 探针清单完整性筛查器（screen · 只报候选不判红）

⭐ 为什么需要（本轮立项，防无序堆积）：
   `YYZA/game/*probe*.rpy` 被 `.gitignore` 忽略 ⇒ 70 个探针在 git 里是 0 个，
   其他会话/新克隆完全看不见它们。若没有登记表，探针会持续无序堆积、无人知其用途/生死。
   ⇒ 立一份唯一事实源 `tools/probe_manifest.json`；本器把「game/ 内的探针文件」与
     「登记表」对账：**未登记 ⇒ REVIEW**（防止加新探针却忘了登记）。

📌 与 check_probe_mount.py 的分工（⛔ 两者不是一回事）：
   · check_probe_mount（gate）＝探针**挂载位置**（必须挂 splashscreen、不许挂 label start）＋产物新鲜度；
     它内部的 `PROBE_MANIFEST` 是「探针→产物路径」映射，只覆盖 13 个 env 门控探针。
   · 本器（screen）＝探针**清单完整性**：扫描 game/ 下「顶层 _*.rpy」＋「任意子目录 _*probe*.rpy」
     是否在 probe_manifest.json 登记（含文件名不含 probe 的 `_xxx_shot.rpy` / `_xxx_walk.rpy`）。
     射程覆盖全部上述探针，不只是那 13 个 env 门控探针。

退出码（screen 惯例，⛔ 不判红）：
   0 = 全部已登记（或 manifest 缺失 ⇒ 提示，仍 0）
   1 = 有未登记候选（REVIEW，人工核）
   2 = 射程/前提为空（game/ 探针为 0 且 manifest 缺失，不可信）
   3 = 环境缺失（无 json/glob —— 实际标准库，通常不触发）

--selftest：内置阳性/阴性自证（判据：仅正常态通过不算验证完成）
   阳性 = 构造「未登记探针」样本 ⇒ 必须报出；
   阴性 = 正常「已登记」样本 ⇒ 必须通过。
用法：
  python tools/check_probe_manifest.py                 # 对账 game/ vs manifest
  python tools/check_probe_manifest.py --selftest      # 自证判据有牙
"""
import argparse
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_GAME = os.path.join(REPO, "YYZA", "game")
MANIFEST = os.path.join(REPO, "tools", "probe_manifest.json")


def _collect_probe_names(game_dir):
    """收集探针类文件：顶层 _*.rpy ＋ 任意子目录 *probe*.rpy（按 basename 去重）。"""
    names = set()
    try:
        for f in os.listdir(game_dir):
            if f.startswith("_") and f.endswith(".rpy"):
                names.add(f)
    except OSError:
        pass
    for dp, dn, fn in os.walk(game_dir):
        dn[:] = [d for d in dn if d not in ("cache", "saves", "__pycache__")]
        for f in fn:
            if f.endswith(".rpy") and f.startswith("_") and "probe" in f.lower():
                names.add(f)
    return sorted(names)


def _scan(game_dir, manifest_path):
    """核心对账：返回 (未登记列表, 已登记数, game探针总数, manifest存在)。"""
    probes = _collect_probe_names(game_dir)
    if not os.path.exists(manifest_path):
        return probes, 0, len(probes), False
    with open(manifest_path, encoding="utf-8") as fh:
        data = json.load(fh)
    registered = set()
    for e in data.get("probes", []):
        registered.add(os.path.basename(e.get("file", "")))
    unreg = [p for p in probes if p not in registered]
    return unreg, len(registered), len(probes), True


def main():
    ap = argparse.ArgumentParser(description="探针清单完整性筛查器（screen）")
    ap.add_argument("--game", default=DEFAULT_GAME)
    ap.add_argument("--manifest", default=MANIFEST)
    ap.add_argument("--selftest", action="store_true",
                    help="内置阳性/阴性对照，自证判据有牙")
    args = ap.parse_args()

    if args.selftest:
        return _selftest()

    print("=" * 72)
    print("check_probe_manifest —— 探针清单完整性（screen · 只报候选）")
    print("=" * 72)
    game = os.path.abspath(args.game)
    print("扫描面: %s" % game)
    print("登记表: %s" % os.path.abspath(args.manifest))

    if not os.path.isdir(game):
        print("\n❌ game 目录不存在 ⇒ 射程为空，不可信（判据 35ny）")
        print("=" * 72)
        return 2

    unreg, nreg, nprobe, has_mf = _scan(game, args.manifest)

    if not has_mf:
        print("\n⚠️ probe_manifest.json 不存在 ⇒ 无法对账")
        print("   game/ 内探针 %d 个，全部视为未登记" % nprobe)
        print("   ⇒ 立项：先跑登记生成流程建 manifest（schema 1）")
        print("=" * 72)
        return 1 if nprobe else 2

    print("\ngame/ 探针 %d 个 ｜ 登记表 %d 条 ｜ 未登记 %d 个"
          % (nprobe, nreg, len(unreg)))

    if unreg:
        print("\n❓ 未登记候选（REVIEW · 人工核）：")
        for f in unreg:
            print("   ⚠ %s —— game/ 内存在但登记表无记录" % f)
        print("\n   ⇒ 处置：判断其用途/生死后补进 probe_manifest.json"
              "（active/retired_zero/retired_inplace/onetime）")
        print("=" * 72)
        return 1

    print("\n✅ 全部已登记，无候选")
    print("=" * 72)
    return 0


def _selftest():
    """阳性/阴性自证：用手动临时目录构造样本，证明 _scan 有判别力。
    ⛔ 不用 TemporaryDirectory context manager——其 rmtree 会被运行时审计钩子
    拦成 CHAT_REFERENCE_PROTECTED（判据：自测清理失败不得崩整器）。"""
    import tempfile
    import shutil
    print("== selftest：check_probe_manifest 判据自证 ==")
    ok = True
    td = tempfile.mkdtemp(prefix="probe_manifest_selftest_")
    # 🔴 2026-11-07 修（判据 35hz/35ia）：本器自造样本原先走裸 open(...,"w")，
    #   被 check_write_guard 判「会写盘、却不自检」⇒ 门禁常驻 REVIEW（rc=2）。
    #   样本虽在临时目录，仍一律走 wb_io.write_checked（安全写盘的单点实现）。
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import wb_io
    _eol = "\n"
    try:
        gdir = os.path.join(td, "game")
        sub = os.path.join(gdir, "sub")
        os.makedirs(sub)
        # 阴性：已登记（顶层 _*.rpy 均在射程内，不只文件名含 probe 的）
        wb_io.write_checked(os.path.join(gdir, "_aaa_probe.rpy"), "# registered\n", _eol)
        mf = os.path.join(td, "probe_manifest.json")
        wb_io.write_checked(mf, json.dumps({"probes": [{"file": "_aaa_probe.rpy"}]}) + "\n", _eol)
        unreg, nreg, nprobe, has = _scan(gdir, mf)
        neg_pass = (unreg == [] and nreg == 1 and nprobe == 1 and has)
        print("阴性（已登记 _aaa_probe ⇒ 期望 0 未登记）: %s  unreg=%s"
              % ("PASS" if neg_pass else "FAIL", unreg))
        ok &= neg_pass
        # 阳性1：顶层下划线探针，文件名不含 probe（旧射程盲区）
        wb_io.write_checked(os.path.join(gdir, "_zzz_shot.rpy"),
                            "# not in manifest\n", _eol)
        unreg2, _, nprobe2, _ = _scan(gdir, mf)
        pos1_pass = (unreg2 == ["_zzz_shot.rpy"] and nprobe2 == 2)
        print("阳性1（顶层 _zzz_shot 无 probe 字样 ⇒ 期望报出）: %s  unreg=%s"
              % ("PASS" if pos1_pass else "FAIL", unreg2))
        ok &= pos1_pass
        # 阳性2：子目录 *probe*.rpy（旧 glob 只扫顶层）
        wb_io.write_checked(os.path.join(sub, "_zzz_probe.rpy"),
                            "# not in manifest\n", _eol)
        unreg3, _, nprobe3, _ = _scan(gdir, mf)
        pos2_pass = (unreg3 == ["_zzz_probe.rpy", "_zzz_shot.rpy"] and nprobe3 == 3)
        print("阳性2（子目录 sub/_zzz_probe ⇒ 期望报出）: %s  unreg=%s"
              % ("PASS" if pos2_pass else "FAIL", unreg3))
        ok &= pos2_pass
        # 阳性3：manifest 缺失 ⇒ 全部未登记
        mf_missing = os.path.join(td, "nope.json")
        unreg4, _, nprobe4, has4 = _scan(gdir, mf_missing)
        miss_pass = (has4 is False and nprobe4 == 3 and
                     unreg4 == ["_aaa_probe.rpy", "_zzz_probe.rpy", "_zzz_shot.rpy"])
        print("阳性3（manifest 缺失 ⇒ 期望全未登记）: %s  has=%s  unreg=%s"
              % ("PASS" if miss_pass else "FAIL", has4, unreg4))
        ok &= miss_pass
    finally:
        # 清理失败不崩整器（审计钩子可能拦截 rmtree）
        try:
            shutil.rmtree(td, ignore_errors=True)
        except Exception:
            pass
    print("\nselftest 总判定: %s" % ("PASS（判据有牙）" if ok else "FAIL（判据失效）"))
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
