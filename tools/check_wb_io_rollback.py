# -*- coding: utf-8 -*-
"""
check_wb_io_rollback.py —— wb_io 的「回滚/备份语义」门禁（2026-10-18 立 · 判据 35ms 附带）

为什么存在：2026-10-18 我给记忆文件加一节时把 `expect_delta=3` 写错（实际 +2）⇒ 校验失败，
而当时的回滚**从同名陈旧备份**（`.bak_wb`，停在 3 天前）恢复 ⇒
`.workbuddy/memory/MEMORY_DETAIL.md` 12,576 行 → **10,498 行**。
根因不是「数字写错」，而是**回滚语义退化**：它回到的是「某个历史状态」，不是「上一次状态」；
而失败路径平时不跑，所以**恒绿**。本门禁把四条语义钉成硬闸（⛔ 全程沙箱临时目录，不碰生产文件）。

四条语义判据（每条都能被独立打红 —— 对照件 `ctrl_wb_io_rollback.py` 逐条注入变异体并验证 Δ）：
  P1 回滚 ＝ 写盘前状态：校验失败后文件字节 == 写盘前字节（⛔ 不是「某个备份」）
  P2 `.bak_<tag>` ＝ 最近一次：连续两次写盘后，`.bak_<tag>` == 第一次写盘后的内容
  P3 上一代不丢：被轮转的归档 `.bak_<tag>_<YYYYMMDD>` 存在且 == 第一次写盘**前**的内容
  P4 新建文件失败 ⇒ 文件被删除（⛔ 不留空文件／半成品）

＋两条**异常态**判据（2026-10-18 扩 · 主人点名「备份目录不可写／os.replace 失败」）：
  P5 备份失败 ⇒ 写盘**不继续**：`shutil.copy2` 抛错（Windows 上＝目标被占用/不可写，rc=120 同族）时
     ⛔ 不允许「备份失败还照写」—— 目标内容必须**零改动**、必须**抛错**（⛔ 不静默）
  P6 原子改名失败 ⇒ **无残件**：`os.replace(tmp, path)` 抛错时目标零改动，且 ⛔ 不留 `.tmp_wb`

被测模块：默认 `tools/wb_io.py`；环境变量 `WB_IO_UNDER_TEST=<path>` 可换成别的副本
（对照件靠它把变异体喂进来 —— 这同时证明了本器**红得起来**，判据 35fw）。
"""
import io
import importlib.util
import os
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOOLS = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MOD = os.path.join(TOOLS, "wb_io.py")


def load_mod(path):
    spec = importlib.util.spec_from_file_location("wb_io_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def wr(path, text):
    """沙箱写 fixture（纯文本，LF）。"""
    with io.open(path, "wb") as f:
        f.write(text.encode("utf-8"))


def rd(path):
    return io.open(path, "rb").read().decode("utf-8")


def sandbox():
    return tempfile.mkdtemp(prefix="wbio_rb_")


def wrap(mod, path, text, **kw):
    """调用被测 write_checked，吞掉预期的 RuntimeError（失败路径就是要它失败）。"""
    try:
        mod.write_checked(path, text, "\n", **kw)
        return None
    except Exception as e:                                    # noqa: BLE001
        return e


# ---------------------------------------------------------------- 四条判据
def p1_rollback_is_prewrite(mod):
    d = sandbox()
    p = os.path.join(d, "t1.md")
    wr(p, "PRE-A\nPRE-B\n")
    wr(p + ".bak_stale", "ANCIENT-2026-10-15\n")              # 古代同名备份（事故现场）
    err = wrap(mod, p, "X\n", expect_delta=99, backup_tag="stale")
    got = rd(p)
    ok = err is not None and got == "PRE-A\nPRE-B\n"
    return ok, "err=%s got=%r" % (type(err).__name__ if err else None, got[:40])


def p2_tag_backup_is_latest(mod):
    d = sandbox()
    p = os.path.join(d, "t2.md")
    wr(p, "GEN0\n")
    wrap(mod, p, "GEN1\n", expect_delta=0, backup_tag="t2")
    wrap(mod, p, "GEN2\n", expect_delta=0, backup_tag="t2")
    bak = p + ".bak_t2"
    got = rd(bak) if os.path.exists(bak) else "(缺失)"
    ok = got == "GEN1\n"
    return ok, ".bak_t2=%r（应＝GEN1）" % got[:40]


def p3_previous_generation_kept(mod):
    import datetime
    d = sandbox()
    p = os.path.join(d, "t3.md")
    wr(p, "GEN0\n")
    wrap(mod, p, "GEN1\n", expect_delta=0, backup_tag="t3")
    wrap(mod, p, "GEN2\n", expect_delta=0, backup_tag="t3")
    day = datetime.date.today().strftime("%Y%m%d")
    arc = "%s.bak_t3_%s" % (p, day)
    pool = [f for f in os.listdir(d) if f.startswith("t3.md.bak_t3_")]
    hit = rd(arc) if os.path.exists(arc) else None
    ok = hit == "GEN0\n"
    return ok, "归档=%s 内容=%r 目录内候选=%s" % (
        os.path.basename(arc), (hit or "(缺失)")[:30], sorted(pool))


def p4_new_file_removed_on_failure(mod):
    d = sandbox()
    p = os.path.join(d, "t4.md")                              # 写盘前不存在
    err = wrap(mod, p, "NEW\n", expect_delta=5, backup_tag="t4")
    ok = err is not None and not os.path.exists(p)
    return ok, "err=%s 文件还在=%s" % (
        type(err).__name__ if err else None, os.path.exists(p))


def p5_backup_failure_blocks_write(mod):
    """备份失败（目标被占用/不可写）⇒ 抛错 ＋ 目标零改动 ＋ 无残件。"""
    d = sandbox()
    p = os.path.join(d, "t5.md")
    wr(p, "SAFE-BEFORE\n")
    real = mod.shutil.copy2

    def boom(*a, **k):
        raise PermissionError(13, "simulated: 备份目标被占用/不可写（Windows rc=120 同族）")

    mod.shutil.copy2 = boom
    try:
        err = wrap(mod, p, "MUTATED\n", expect_delta=0, backup_tag="t5")
    finally:
        mod.shutil.copy2 = real
    got = rd(p)
    residue = os.path.exists(p + ".tmp_wb")
    ok = (err is not None and isinstance(err, OSError)
          and got == "SAFE-BEFORE\n" and not residue)
    return ok, "err=%s 内容=%r 残留.tmp_wb=%s" % (
        type(err).__name__ if err else None, got[:20], residue)


def p6_replace_failure_leaves_no_residue(mod):
    """原子改名失败 ⇒ 抛错 ＋ 目标零改动 ＋ ⛔ 不留 `.tmp_wb`。"""
    d = sandbox()
    p = os.path.join(d, "t6.md")
    wr(p, "SAFE-BEFORE\n")
    real = mod.os.replace

    def boom(src, dst, *a, **k):
        if str(src).endswith(".tmp_wb"):
            raise OSError(13, "simulated: 原子改名被拒（占用/权限）")
        return real(src, dst, *a, **k)

    mod.os.replace = boom
    try:
        err = wrap(mod, p, "MUTATED\n", expect_delta=0, backup_tag="t6")
    finally:
        mod.os.replace = real
    got = rd(p)
    residue = os.path.exists(p + ".tmp_wb")
    ok = (err is not None and got == "SAFE-BEFORE\n" and not residue)
    return ok, "err=%s 内容=%r 残留.tmp_wb=%s" % (
        type(err).__name__ if err else None, got[:20], residue)


PROBES = [
    ("P1 回滚＝写盘前状态", p1_rollback_is_prewrite),
    ("P2 .bak_<tag>＝最近一次", p2_tag_backup_is_latest),
    ("P3 上一代归档不丢", p3_previous_generation_kept),
    ("P4 新建文件失败即删", p4_new_file_removed_on_failure),
    ("P5 备份失败不写(零改动)", p5_backup_failure_blocks_write),
    ("P6 改名失败无残件", p6_replace_failure_leaves_no_residue),
]


def main():
    path = os.environ.get("WB_IO_UNDER_TEST") or DEFAULT_MOD
    if not os.path.exists(path):
        print("❌ 被测模块不存在：%s" % path)
        return 2
    mod = load_mod(path)
    print("被测模块：%s" % path)
    bad = []
    for name, fn in PROBES:
        try:
            ok, detail = fn(mod)
        except Exception as e:                                # noqa: BLE001
            ok, detail = False, "探针异常 %r" % (e,)
        print("  [%s] %-22s %s" % ("PASS" if ok else "FAIL", name, detail))
        if not ok:
            bad.append(name)

    # ---- 自证（判据 35fw：门禁必须证明自己红得起来）——不依赖对照件也能自检一条
    if mod.__dict__.get("_rotate_tag_backup") is None:
        bad.append("自证·无 _rotate_tag_backup（备份轮转缺失 ⇒ P2/P3 语义无从保证）")

    if bad:
        print("❌ FAIL %d/%d：%s" % (len(bad), len(PROBES), "；".join(bad)))
        print("   ⇒ 正解见 tools/wb_io.py 的 backup()/_rotate_tag_backup() 与回滚分支注释。")
        return 1
    print("✅ 全部通过：%d/%d（回滚语义＝写盘前状态；备份孔名＝最近一次）" % (len(PROBES), len(PROBES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
