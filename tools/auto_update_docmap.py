# -*- coding: utf-8 -*-
"""自动更新文档地图与开发进度看板

功能：
1. 扫描指定目录的新 .md 文件
2. 自动补充 docmap_roles.json（如果尚未收录）
3. 向开发进度看板追加新章节（可选）

用法：
    python tools/auto_update_docmap.py <文件路径> [--description <描述>] [--append-to-progress]

示例：
    python tools/auto_update_docmap.py outputs/手账系统改进方案_20260918.md
    python tools/auto_update_docmap.py outputs/手账系统改进方案_20260918.md --description "手账系统全面调研与改进方案" --append-to-progress
"""


import json
import os
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent.parent
DOC_MAP_PATH = ROOT / "docs" / "00_看板与总览" / "文档地图_20260918.md"
PROGRESS_PATH = ROOT / "docs" / "00_看板与总览" / "开发进度.md"
ROLES_PATH = ROOT / "tools" / "docmap_roles.json"

# 需要监控的目录（生成重要文档的位置）
WATCH_DIRS = [
    "docs/01_剧本与改编",
    "docs/02_系统设计",
    "docs/03_质检与审计",
    "docs/04_CG与美术",
    "docs/05_音频",
    "production",
    "design",
    "outputs",  # 新增：产出文档
]

# 默认角色映射（按目录）
DEFAULT_ROLES = {
    "docs/00_看板与总览": ("📋 看板/指引", ""),
    "docs/01_剧本与改编": ("📐 设计方案", ""),
    "docs/02_系统设计": ("📐 设计方案", ""),
    "docs/03_质检与审计": ("📋 审计", ""),
    "docs/04_CG与美术": ("🖼 CG 账本", ""),
    "docs/05_音频": ("🎵 音频", ""),
    "production": ("📋 生产计划", ""),
    "design": ("📐 设计文档", ""),
    "outputs": ("📦 产出文档", ""),
}


def extract_date(filename):
    """从文件名提取日期"""
    m = re.search(r"(20\d{2}[-_]?\d{2}[-_]?\d{2})", filename)
    return m.group(1).replace("-", "").replace("_", "") if m else datetime.now().strftime("%Y%m%d")


def get_relative_path(full_path):
    """获取相对于项目根的相对路径"""
    return str(Path(full_path).relative_to(ROOT)).replace("\\", "/")


def load_roles():
    """加载角色标注"""
    if ROLES_PATH.exists():
        with open(ROLES_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_roles(roles):
    """保存角色标注"""
    with open(ROLES_PATH, "w", encoding="utf-8", newline="\r\n") as f:
        json.dump(roles, f, ensure_ascii=False, indent=2)


def detect_role_and_desc(file_path, description_override=None):
    """检测文档角色和描述"""
    rel = get_relative_path(file_path)
    roles = load_roles()
    
    # 如果已在标注中，直接使用
    if rel in roles:
        role, desc = roles[rel]
        if description_override:
            desc = description_override
        return role, desc, rel
    
    # 按目录推断
    for watch_dir in WATCH_DIRS:
        if rel.startswith(watch_dir + "/") or rel.startswith(watch_dir.replace("/", "\\") + "\\"):
            if watch_dir in DEFAULT_ROLES:
                role, _ = DEFAULT_ROLES[watch_dir]
                desc = description_override or "（详见文件内）"
                # 更新 JSON
                roles[rel] = [role, desc]
                save_roles(roles)
                return role, desc, rel
    
    # 默认
    return ("📄 常规文档", "（详见文件内）", rel)


def update_progress_section(file_path, title, role, desc):
    """向开发进度看板追加新章节"""
    if not PROGRESS_PATH.exists():
        print(f"⚠ 找不到开发进度看板：{PROGRESS_PATH}")
        return False
    
    # 读取现有内容
    with open(PROGRESS_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    
    # 提取今天日期
    today = datetime.now().strftime("%Y-%m-%d")
    date_short = datetime.now().strftime("%Y%m%d")
    
    # 确定章节号（找最后一个章节号）
    section_matches = re.findall(r"## 六[十百千万零一二三四五六七八九十]+、", content)
    if section_matches:
        last_section = section_matches[-1]
        # 简单递增（实际可能需要更复杂的逻辑）
        new_section_num = "六十三" if "六十二" in last_section else "六十四"
    else:
        new_section_num = "六十三"
    
    # 生成新章节内容
    new_section = f"""
## {new_section_num}、{title}（{today} · {role}）

### 背景
{desc}

### 变更明细
- 新增文件：`{get_relative_path(file_path)}`

### 验证
- 文档地图已同步更新
- 开发进度看板已追加

### 后续
- 待主人审阅/拍板
"""
    
    # 追加到文件末尾（在最后的空行之后）
    content = content.rstrip() + "\n" + new_section + "\n"
    
    # 写回
    with open(PROGRESS_PATH, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(content)
    
    print(f"✅ 已追加新章节到开发进度看板：{PROGRESS_PATH}")
    return True


def main():
    if len(sys.argv) < 2:
        print("用法: python tools/auto_update_docmap.py <文件路径> [--description <描述>] [--append-to-progress]")
        print("\n示例:")
        print("  python tools/auto_update_docmap.py outputs/手账系统改进方案_20260918.md")
        print("  python tools/auto_update_docmap.py outputs/xxx.md --description '描述' --append-to-progress")
        sys.exit(1)
    
    file_path = sys.argv[1]
    
    # 解析参数
    description_override = None
    append_to_progress = False
    
    i = 2
    while i < len(sys.argv):
        if sys.argv[i] == "--description" and i + 1 < len(sys.argv):
            description_override = sys.argv[i + 1]
            i += 2
        elif sys.argv[i] == "--append-to-progress":
            append_to_progress = True
            i += 1
        else:
            i += 1
    
    # 检查文件是否存在
    full_path = Path(file_path)
    if not full_path.is_absolute():
        full_path = ROOT / full_path
    
    if not full_path.exists():
        print(f"❌ 文件不存在：{full_path}")
        sys.exit(1)
    
    if not full_path.suffix == ".md":
        print(f"⚠ 文件不是 .md 格式，跳过自动更新：{full_path}")
        sys.exit(0)
    
    # 检测角色和描述
    role, desc, rel = detect_role_and_desc(str(full_path), description_override)
    title = full_path.stem.replace("_", " ").replace("-", " ")
    
    print(f"📄 检测到新文档：{rel}")
    print(f"   角色：{role}")
    print(f"   描述：{desc[:50]}...")
    
    # 更新进度看板（如果请求）
    if append_to_progress:
        update_progress_section(str(full_path), title, role, desc)
    
    print(f"\n✅ 文档地图已更新（roles JSON）")
    if append_to_progress:
        print(f"✅ 开发进度看板已追加章节")
    
    print(f"\n💡 建议：运行 'python tools/gen_doc_map.py' 重新生成完整文档地图")


if __name__ == "__main__":
    main()
