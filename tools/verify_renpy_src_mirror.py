# -*- coding: utf-8 -*-
"""校验「Ren'Py 引擎 Cython 源码镜像」的完整性（只读）。

镜像落点：仓外 `C:\\yyza_vendor\\renpy-cython-src`（不入 git、不进任何检查器扫描面），
按上游 `renpy/renpy` 仓库 tag `8.5.3.26042902` 的 `renpy/**.{pyx,pxd,pxi}` 原样镜像，
完整性凭 `SHA256SUMS`（由 tools/fetch_renpy_upstream.py 生成）。

用法：
    python tools/verify_renpy_src_mirror.py [--mirror <目录>]

退出码（遵循本项目检查器语义）：
    0 = 全部一致（且镜像与当前 SDK 版本同源）
    1 = 有文件缺失 / 大小不符 / sha256 不符，**或**镜像 ref 与当前 SDK 版本不一致（镜像过期）
    3 = 环境不满足（镜像目录或 SHA256SUMS 不存在）——⛔ 不算违规，别去改代码

⚠️ 「过期」为什么不直接算失败：镜像只是**参考资料**，SDK 升级后旧镜像仍能读，
   但此时用它的行号去引「当前引擎行为」就会错（判据 35vx：目录名不等于版本）。
   ⇒ 定位为评测候选（rc=1，登记为 screen），人看一眼决定要不要重拉。
"""

import argparse
import hashlib
import json
import os
import re
import sys

# 模块级编码护栏：GBK 管道下不崩（判据 35iq 族；⛔ 不能只在 main() 里做）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DEFAULT_MIRROR = os.environ.get("RENPY_CYTHON_SRC") or r"C:\yyza_vendor\renpy-cython-src"
DEFAULT_SDK = os.environ.get("RENPY_SDK") or r"C:\Renpy\renpy-8.5.3-sdk"
_VER_PAT = re.compile(r"^\s*version\s*=\s*['\"]([\d.]+)['\"]", re.M)


def sdk_version(sdk_dir):
    """读 SDK 自带的权威版本号（renpy/vc_version.py）。读不到返回 None。"""
    path = os.path.join(sdk_dir, "renpy", "vc_version.py")
    if not os.path.isfile(path):
        return None
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    m = _VER_PAT.search(text)
    return m.group(1) if m else None


def mirror_ref(mirror):
    """读镜像元数据里记录的 ref（tools/fetch_renpy_upstream.py 写入）。"""
    path = os.path.join(mirror, "SOURCE.json")
    if not os.path.isfile(path):
        return None
    try:
        return json.load(open(path, encoding="utf-8")).get("ref")
    except (OSError, ValueError):
        return None


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_sums(path):
    """解析 `sha  size  relpath` 三列（size 可缺省）。"""
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 2)
            if len(parts) == 2:
                digest, rel = parts
                size = None
            elif len(parts) == 3:
                digest, size, rel = parts
                size = int(size)
            else:
                continue
            rows.append((digest, size, rel))
    return rows


def main(argv=None):
    # Windows 控制台默认 GBK，emoji / 破折号会 UnicodeEncodeError
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    ap = argparse.ArgumentParser(description="校验 Ren'Py Cython 源码镜像完整性")
    ap.add_argument("--mirror", default=DEFAULT_MIRROR, help="镜像目录（默认 %s）" % DEFAULT_MIRROR)
    ap.add_argument("--sdk", default=DEFAULT_SDK, help="Ren'Py SDK 目录（默认 %s）" % DEFAULT_SDK)
    ap.add_argument("--no-sdk-check", action="store_true", help="跳过镜像与 SDK 版本一致性检查")
    args = ap.parse_args(argv)

    mirror = args.mirror
    sums = os.path.join(mirror, "SHA256SUMS")
    if not os.path.isdir(mirror):
        print(f"[ENV] 镜像目录不存在：{mirror}")
        print("      ⇒ 先跑 tools/fetch_renpy_upstream.py 拉取（需外网代理）")
        return 3
    if not os.path.isfile(sums):
        print(f"[ENV] 缺 SHA256SUMS：{sums}")
        print("      ⇒ 先跑 tools/fetch_renpy_upstream.py 重建清单")
        return 3

    rows = parse_sums(sums)
    ok, bad = 0, []
    listed = set()
    for digest, size, rel in rows:
        listed.add(rel.replace("/", os.sep))
        path = os.path.join(mirror, rel.replace("/", os.sep))
        if not os.path.isfile(path):
            bad.append((rel, "缺失"))
            continue
        actual_size = os.path.getsize(path)
        if size is not None and actual_size != size:
            bad.append((rel, f"大小 {actual_size} ≠ {size}"))
            continue
        actual = sha256_of(path)
        if actual != digest:
            bad.append((rel, f"sha256 {actual[:12]}… ≠ {digest[:12]}…"))
            continue
        ok += 1

    extra = []
    for dirpath, _dirnames, filenames in os.walk(mirror):
        for name in filenames:
            if not name.endswith((".pyx", ".pxd", ".pxi")):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), mirror)
            if rel not in listed:
                extra.append(rel.replace(os.sep, "/"))

    print(f"镜像：{mirror}")
    print(f"清单：{len(rows)} 个文件｜一致 {ok}｜异常 {len(bad)}｜清单外多出 {len(extra)}")

    stale = False
    if not args.no_sdk_check:
        want = sdk_version(args.sdk)
        got = mirror_ref(mirror)
        if want is None:
            print(f"  ⏭ 读不到 SDK 版本号（{os.path.join(args.sdk, 'renpy', 'vc_version.py')}）⇒ 跳过同源检查")
        elif got is None:
            print("  ⚠️ 镜像缺 SOURCE.json ⇒ 无法确认与当前 SDK 同源"
                  "（重建：python tools/fetch_renpy_upstream.py --apply）")
            stale = True
        elif got != want:
            print(f"  ⏰ 镜像过期：ref={got} ≠ 当前 SDK {want}"
                  "（⛔ 此时用它的行号引「当前引擎行为」会错，判据 35vx）")
            print("     重拉：python tools/fetch_renpy_upstream.py --apply")
            stale = True
        else:
            print(f"  ✅ 与当前 SDK 同源：{got}")

    for rel, why in bad:
        print(f"  ❌ {rel}  ({why})")
    for rel in extra:
        print(f"  ⚠️ 清单外：{rel}")

    if bad:
        return 1
    if extra:
        print("  ⚠️ 有多出文件：不算失败，但说明镜像被手工改过或上游变更后未重建清单")
    if stale:
        return 1
    print("  ✅ 全部一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
