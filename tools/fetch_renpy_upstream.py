# -*- coding: utf-8 -*-
"""把上游 Ren'Py 引擎源码（Cython 源 + 可选 .py 源）镜像到仓外目录，并生成 SHA256SUMS。

背景（判据 35vx）：SDK 里 `renpy/**/*.py` 是完整源码（165 个），但**编译型模块只有二进制**
（`renpy/audio/filter`、`renpy/gl2/*`、`renpy/text/{ftfont,hbfont,textsupport,texwrap}` 等 52 个）。
它们的源码是上游仓库里的 `.pyx`/`.pxd`/`.pxi`，SDK 不含 ⇒ 想读就得从上游取。

本工具只往**仓外**下载（默认 `C:\\yyza_vendor\\renpy-cython-src`），不碰项目文件；
默认 dry-run，只有 `--apply` 才真正联网下载。

用法：
    python tools/fetch_renpy_upstream.py                      # 打印计划（不联网）
    python tools/fetch_renpy_upstream.py --apply              # 拉 Cython 源到镜像
    python tools/fetch_renpy_upstream.py --apply --with-py    # 同时镜像 .py 源（核对本地是否被改过）
    python tools/fetch_renpy_upstream.py --check              # 只校验已有镜像（等价 verify_renpy_src_mirror）

外网需代理：脚本自动读 Windows 系统代理（`HKCU\\...\\Internet Settings`），也可 `--proxy host:port`。
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request

REF = "8.5.3.26051504"
REPO = "renpy/renpy"
CYTHON_EXT = (".pyx", ".pxd", ".pxi")
DEFAULT_MIRROR = os.environ.get("RENPY_CYTHON_SRC") or r"C:\yyza_vendor\renpy-cython-src"
DEFAULT_PY_MIRROR = os.environ.get("RENPY_PY_SRC") or r"C:\yyza_vendor\renpy-py-8.5.3"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wb_io  # noqa: E402 —— 仓内写盘校验工具（判据 35hz/35ia：写完必须读回核对行尾）


def log(msg):
    print(msg, flush=True)


def registry_proxy():
    """读 Windows 系统代理（ProxyEnable=1 才认；PAC 视为不可用）。"""
    if os.name != "nt":
        return None
    cmd = (
        "$i=Get-ItemProperty 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings';"
        " if($i.ProxyEnable -eq 1){$i.ProxyServer}elseif($i.AutoConfigURL){'PAC'}"
    )
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True, text=True, timeout=30,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    if not out or out == "PAC":
        return None
    host = out.split(";")[0]
    host = host.split("=", 1)[-1] if "=" in host else host
    host = host.split("://")[-1]
    return host or None


def opener(proxy):
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": f"http://{proxy}", "https": f"http://{proxy}"}))
    ctx = None
    try:  # Windows schannel 吊销检查会被墙（CRYPT_E_NO_REVOCATION_CHECK）
        import ssl

        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    except Exception:  # pragma: no cover
        ctx = None
    if ctx is not None:
        handlers.append(urllib.request.HTTPSHandler(context=ctx))
    return urllib.request.build_opener(*handlers)


def _write_verified(path, data):
    """写盘并**读回校验**（⛔ 不是写完就完事，判据 35hz/35ia 的同族要求）。

    上游这些源码一律 LF；写回后读回比对字节数、行数与 CRLF 计数，
    行尾异常只告警不阻断（上游某一版真发了 CRLF 时不该让整次拉取失败）。
    """
    with open(path, "wb") as fh:
        fh.write(data)
    back = open(path, "rb").read()
    if back != data:
        raise RuntimeError(f"[fetch] 读回不一致：{path}（{len(back)} B vs {len(data)} B）")
    crlf, nbytes, nlines = wb_io.counts(back)
    if crlf:
        log(f"  ⚠️ {os.path.basename(path)} 行尾含 CRLF {crlf} 处（上游原样，未改写）")
    return nbytes, nlines


def fetch(url, op, timeout=90):
    req = urllib.request.Request(url, headers={"User-Agent": "yyza-fetch-renpy-src/1.0"})
    with op.open(req, timeout=timeout) as resp:
        return resp.read()


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    ap = argparse.ArgumentParser(description="镜像上游 Ren'Py 源码（仓外）")
    ap.add_argument("--ref", default=REF, help=f"上游 tag/分支（默认 {REF}）")
    ap.add_argument("--mirror", default=DEFAULT_MIRROR, help="Cython 源镜像目录")
    ap.add_argument("--py-mirror", default=DEFAULT_PY_MIRROR, help=".py 源镜像目录（配合 --with-py）")
    ap.add_argument("--with-py", action="store_true", help="同时镜像 renpy/**/*.py")
    ap.add_argument("--apply", action="store_true", help="真正下载（默认只打印计划）")
    ap.add_argument("--check", action="store_true", help="只校验已有镜像")
    ap.add_argument("--proxy", default=None, help="代理 host:port（默认读系统代理）")
    args = ap.parse_args(argv)

    if args.check:
        from verify_renpy_src_mirror import main as verify_main  # 同目录

        return verify_main(["--mirror", args.mirror])

    proxy = args.proxy or registry_proxy()
    log(f"上游：https://github.com/{REPO} @ {args.ref}")
    log(f"代理：{proxy or '（无，直连）'}")
    log(f"Cython 镜像：{args.mirror}")
    if args.with_py:
        log(f".py 镜像：{args.py_mirror}")

    if not args.apply:
        log("")
        log("[dry-run] 未加 --apply ⇒ 不联网。计划：")
        log("  1) 取上游 git/tree（recursive）")
        log(f"  2) 下载 {args.mirror} 下全部 renpy/**/*.pyx|.pxd|.pxi 并生成 SHA256SUMS")
        if args.with_py:
            log(f"  3) 下载 {args.py_mirror} 下全部 renpy/**/*.py（供与本地 SDK 逐文件比对）")
        return 0

    op = opener(proxy)
    tree_url = f"https://api.github.com/repos/{REPO}/git/trees/{args.ref}?recursive=1"
    log(f"取树：{tree_url}")
    tree = json.loads(fetch(tree_url, op).decode("utf-8"))
    if "tree" not in tree:
        log(f"❌ 取树失败：{str(tree)[:300]}")
        return 1
    blobs = [e["path"] for e in tree["tree"] if e["type"] == "blob"]
    cy = sorted(p for p in blobs if p.startswith("renpy/") and p.endswith(CYTHON_EXT))
    py = sorted(p for p in blobs if p.startswith("renpy/") and p.endswith(".py"))
    log(f"上游：Cython 源 {len(cy)} 个｜.py 源 {len(py)} 个")

    def download(paths, dest_root, sums_name="SHA256SUMS"):
        rows, fails = [], []
        for i, rel in enumerate(paths, 1):
            out = os.path.join(dest_root, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            url = f"https://raw.githubusercontent.com/{REPO}/{args.ref}/{rel}"
            data = None
            for attempt in range(1, 4):
                try:
                    data = fetch(url, op)
                    if data:
                        break
                except Exception as exc:  # noqa: BLE001 - 网络异常统一重试
                    log(f"  … {rel} 第 {attempt} 次失败：{type(exc).__name__}")
            if not data:
                fails.append(rel)
                continue
            _write_verified(out, data)
            rows.append((hashlib.sha256(data).hexdigest(), len(data), rel))
            if i % 20 == 0:
                log(f"  … {i}/{len(paths)}")
        sums_text = "".join(f"{digest}  {size:7d}  {rel}\n" for digest, size, rel in rows)
        _write_verified(os.path.join(dest_root, sums_name), sums_text.encode("utf-8"))
        return rows, fails

    rows, fails = download(cy, args.mirror)
    log(f"Cython：成功 {len(rows)}｜失败 {len(fails)}｜{sum(r[1] for r in rows)} 字节")
    if fails:
        log("  失败清单：" + ", ".join(fails))

    if args.with_py:
        rows2, fails2 = download(py, args.py_mirror)
        log(f".py：成功 {len(rows2)}｜失败 {len(fails2)}｜{sum(r[1] for r in rows2)} 字节")
        if fails2:
            log("  失败清单：" + ", ".join(fails2))

    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
