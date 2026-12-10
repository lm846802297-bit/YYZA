#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/migrate_persistent.py —— Ren'Py persistent 迁移脚本【模板】

════════════════════════════════════════════════════════════════════════════
⚠️ 键名冻结声明（ADR-007 §6 / EP-03 §三）
────────────────────────────────────────────────────────────────────────────
`week_ever_reached` / `locked_features` 自首个发布即【冻结】。任何改名 = 一次
全量玩家存档迁移：

    「键名冻结后改名代价 = 迁移脚本 + 全量玩家 persistent 迁移」

即：必须为已发布的每个玩家存档目录跑一次本脚本（含备份与回滚预案），否则
老玩家 persistent 中旧键成为孤儿、新键为默认值 → 周目解锁进度静默丢失。
新加键（不删不改旧键）为向后兼容，无需强制迁移（读取端按默认值兜底即可）。

════════════════════════════════════════════════════════════════════════════
用途
────────────────────────────────────────────────────────────────────────────
把玩家 persistent 文件从旧 schema 版本迁移到当前版本：
  · 补齐缺失键为默认值（幂等）
  · 按注册的迁移函数逐版本升级
  · 全程 dry-run 默认；--apply 才写盘，写前自动备份

用法：
    python tools/migrate_persistent.py "<persistent 文件路径>"            # dry-run（默认，无副作用）
    python tools/migrate_persistent.py "<persistent 文件路径>" --apply    # 实际迁移（先备份）
    python tools/migrate_persistent.py --rollback "<备份文件路径>" "<persistent 文件路径>"  # 回滚

persistent 文件位置（Ren'Py）：
  Windows : %APPDATA%\\RenPy\\<config.save_directory>\\persistent
  macOS   : $HOME/Library/RenPy/<config.save_directory>/persistent
  Linux   : $HOME/.renpy/<config.save_directory>/persistent
本项目 config.save_directory = "WingedDarkness-1788970333"（见 YYZA/game/options.rpy:146）
════════════════════════════════════════════════════════════════════════════
"""


import argparse
import os
import pickle
import shutil
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import time

# ---------------------------------------------------------------------------
# 1) 键名清单（MANIFEST）—— 权威来源：ADR-004 / ADR-007 §3.1
#    default：缺失时补齐的值；since：该键随哪个 schema 版本引入；owner：归属 ADR
# ---------------------------------------------------------------------------
DEFAULT_LOCKED_FEATURES = {"week_2_dual_memory": False, "week_3_true_ending": False}

KEY_MANIFEST = {
    # ---- ADR-004（既有，复用，不重定义）----
    "max_layer_ever":     {"type": int,   "default": 0,     "since": 0, "owner": "ADR-004"},
    "achieved_endings":   {"type": list,  "default": [],    "since": 0, "owner": "ADR-004"},
    "n6_seen":            {"type": bool,  "default": False, "since": 0, "owner": "ADR-004"},
    # ---- ADR-007（周目层，EP-03 S01 新增）----
    "week_ever_reached":  {"type": int,   "default": 1,     "since": 1, "owner": "ADR-007"},
    "locked_features":    {"type": dict,  "default": dict(DEFAULT_LOCKED_FEATURES),
                           "since": 1, "owner": "ADR-007"},
}

# schema 版本字段名（存在 persistent 内的元键；不占用游戏语义键）
SCHEMA_KEY = "__schema_version__"
CURRENT_VERSION = 1

# ---------------------------------------------------------------------------
# 2) 版本迁移函数注册表：键 = 目标版本，值 = 迁移函数
#    函数签名：迁移函数(data: dict) -> dict   （就地修改并返回 data；必须【幂等】）
# ---------------------------------------------------------------------------
MIGRATIONS = {}


def migration(target_version):
    """注册器：@migration(2) 装饰一个 从 v(target-1) → v(target) 的迁移函数。"""
    def deco(fn):
        MIGRATIONS[target_version] = fn
        return fn
    return deco


@migration(1)
def _to_v1(data):
    """v0 → v1：ADR-007 周目层引入。补齐 week_ever_reached / locked_features（幂等）。

    不触碰 ADR-004 既有键。旧存档（无周目键）→ 默认一周目、功能全锁。
    """
    if data.get("week_ever_reached") is None:
        data["week_ever_reached"] = 1
    if data.get("locked_features") is None:
        data["locked_features"] = dict(DEFAULT_LOCKED_FEATURES)
    else:
        # 合并：只补缺失子键，不覆盖玩家已解锁状态（幂等且不丢进度）
        lf = data["locked_features"]
        for k, v in DEFAULT_LOCKED_FEATURES.items():
            lf.setdefault(k, v)
    return data


# ---------------------------------------------------------------------------
# 3) 核心迁移（纯函数；对 data 就地操作，可反复调用）
# ---------------------------------------------------------------------------
def ensure_defaults(data):
    """幂等补齐所有 manifest 键为默认值。返回本次【实际新增】的键名列表（便于 dry-run 报告）。"""
    added = []
    for key, meta in KEY_MANIFEST.items():
        if key not in data or data.get(key) is None:
            data[key] = meta["default"]() if callable(meta["default"]) else meta["default"]
            if isinstance(meta["default"], (dict, list)):
                # 避免共享可变默认（深拷贝一层足够：都是平面结构）
                data[key] = (dict(meta["default"]) if isinstance(meta["default"], dict)
                             else list(meta["default"]))
            added.append(key)
    return added


def run_migrations(data, target=CURRENT_VERSION):
    """从 data 当前版本逐级迁移到 target。返回应用的版本列表。"""
    applied = []
    cur = int(data.get(SCHEMA_KEY, 0) or 0)
    while cur < target:
        nxt = cur + 1
        fn = MIGRATIONS.get(nxt)
        if fn is not None:
            fn(data)
        data[SCHEMA_KEY] = nxt
        applied.append(nxt)
        cur = nxt
    return applied


# ---------------------------------------------------------------------------
# 4) 读写 persistent（含备份）
# ---------------------------------------------------------------------------
def load_persistent(path):
    """读 persistent pickle。文件不存在 → 返回 None（视作空跑）。"""
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        obj = pickle.load(f)
    # Ren'Py persistent 为 dict-like；统一成普通 dict 处理
    return dict(obj) if not isinstance(obj, dict) else obj


def backup(path):
    dst = "%s.bak-%s" % (path, time.strftime("%Y%m%d-%H%M%S"))
    shutil.copyfile(path, dst)
    return dst


def save_persistent(path, data):
    """写回前先备份。原子替换。"""
    b = backup(path)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        pickle.dump(data, f, protocol=2)  # protocol=2 兼容较老 Ren'Py
    os.replace(tmp, path)
    return b


# ---------------------------------------------------------------------------
# 5) CLI
# ---------------------------------------------------------------------------
def cmd_migrate(path, apply_):
    data = load_persistent(path)
    if data is None:
        print("[migrate] persistent 文件不存在：%s" % path)
        print("[migrate] 空跑（无旧键）→ 无副作用，退出。")
        return 0
    before_ver = int(data.get(SCHEMA_KEY, 0) or 0)
    applied = run_migrations(data, CURRENT_VERSION)
    added = ensure_defaults(data)
    print("[migrate] 文件：%s" % path)
    print("[migrate] schema 版本：%s → %s（应用迁移：%s）" % (before_ver, CURRENT_VERSION, applied or "无"))
    print("[migrate] 补齐缺失键：%s" % (added or "无"))
    print("[migrate] 结果键：%s" % sorted(k for k in data if k != SCHEMA_KEY))
    if not apply_:
        print("[migrate] DRY-RUN：未写盘。加 --apply 执行（会自动备份）。")
        return 0
    b = save_persistent(path, data)
    print("[migrate] 已写盘（备份：%s）" % b)
    return 0


def cmd_rollback(backup_path, path):
    if not os.path.exists(backup_path):
        print("[rollback] 备份不存在：%s" % backup_path)
        return 1
    shutil.copyfile(backup_path, path)
    print("[rollback] 已用备份 %s 覆盖 %s" % (backup_path, path))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Ren'Py persistent 迁移（模板）")
    ap.add_argument("path", help="persistent 文件路径")
    ap.add_argument("--apply", action="store_true", help="实际写盘（默认 dry-run）")
    ap.add_argument("--rollback", metavar="BACKUP", help="用指定备份回滚到 path")
    args = ap.parse_args(argv)
    if args.rollback:
        return cmd_rollback(args.rollback, args.path)
    return cmd_migrate(args.path, args.apply)


# ---------------------------------------------------------------------------
# 回滚步骤（写进运维手册）：
#   1. 迁移前每个 persistent 都已自动生成 `<path>.bak-<时间戳>`。
#   2. 回滚：python tools/migrate_persistent.py --rollback "<path>.bak-YYYYmmdd-HHMMSS" "<path>"
#   3. 或手动：把备份文件复制回 persistent 原路径（先停游戏进程）。
#   4. 回滚后旧版本游戏可正常读取（旧 schema），周目键被忽略。
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    sys.exit(main())
