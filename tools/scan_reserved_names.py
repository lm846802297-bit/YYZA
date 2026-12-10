r"""扫描项目里的 Windows 保留设备名文件/目录（nul/con/prn/aux/com1-9/lpt1-9）。

背景（根因）：
  Git Bash 是 POSIX shell，`2>nul` **不会**丢弃 stderr，而是把错误输出
  重定向到一个**字面名为 `nul` 的文件**（在当前工作目录）。Windows 下 `nul`
  是保留设备名，普通路径访问会撞设备而非磁盘文件 → 读/删都异常，且常规
  `del`/`os.remove` 都删不掉（会被安全删除钩子路由去回收站，回收站用规范化
  名撞设备名报 `0x800704B0 指定的设备名无效`）。

  ✅ 正确写法永远只有一个：`2>/dev/null`（POSIX 黑洞）。
  ✅ 本脚本默认只读（report-only）。加 `--delete` 才清理：对文件先
     `os.rename`（用 `\\?\` 扩展路径前缀绕过名称规范化）改到合法名，再
     `os.remove`；目录只报告、不自动删（删目录风险高，需人工确认）。

用法：
  python tools/scan_reserved_names.py                  # 只读扫描项目根
  python tools/scan_reserved_names.py --root <dir>     # 指定根
  python tools/scan_reserved_names.py --delete         # 清理文件类命中
  python tools/scan_reserved_names.py --json           # 机器可读输出
"""


import argparse
import json
import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Windows 保留设备名（大小写不敏感）
_RESERVED = {"nul", "con", "prn", "aux"}
for _i in range(1, 10):
    _RESERVED.add(f"com{_i}")
    _RESERVED.add(f"lpt{_i}")

# 这些目录与保留名垃圾无关且体量巨大，跳过以加速
_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".workbuddy", ".venv", "venv", ".svn"}


def _is_reserved(name: str) -> bool:
    base = name.lower()
    if base in _RESERVED:
        return True
    # 兼容 `nul.` / `con.` 这类拖尾点的变体
    stripped = base.rstrip(".")
    if stripped in _RESERVED and base != stripped:
        return True
    return False


def _safe_delete(path: str) -> str:
    r"""先改名（\\?\ 前缀绕过规范化）到合法名，再删除。目录不处理。"""
    try:
        parent = os.path.dirname(path)
        tmp = os.path.join(parent, f"_reserved_junk_{os.getpid()}.tmp")
        os.rename("\\\\?\\" + path, tmp)
        os.remove(tmp)
        return "ok"
    except Exception as e:  # noqa: BLE001
        return f"fail:{e!r}"


def scan(root: str, delete: bool = False):
    hits = []
    for dirpath, dirnames, filenames in os.walk(root):
        # 就地裁剪，跳过无关大目录
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
        for name in filenames:
            if _is_reserved(name):
                p = os.path.join(dirpath, name)
                info = {"path": p, "type": "file", "size": None}
                try:
                    info["size"] = os.path.getsize(p)
                except OSError:
                    pass
                if delete:
                    info["deleted"] = _safe_delete(p)
                hits.append(info)
        for name in dirnames:
            if _is_reserved(name):
                p = os.path.join(dirpath, name)
                info = {"path": p, "type": "dir", "size": None}
                if delete:
                    info["deleted"] = "skipped(dir)"
                hits.append(info)
    return hits


def main() -> int:
    ap = argparse.ArgumentParser(description="扫描 Windows 保留设备名垃圾文件")
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--root", default=os.path.dirname(here), help="扫描根目录")
    ap.add_argument("--delete", action="store_true", help="清理命中的文件（目录只报告）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    hits = scan(args.root, delete=args.delete)
    if args.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
    elif not hits:
        print(f"✅ 未发现 Windows 保留名垃圾文件（扫描根：{args.root}）")
    else:
        verb = "已清理" if args.delete else "发现"
        print(f"⚠ {verb} {len(hits)} 个保留名条目：")
        for h in hits:
            tag = h.get("deleted", "")
            print(f"  [{h['type']}] {h['path']}  size={h.get('size')}  {tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
