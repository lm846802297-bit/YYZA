# yyza-ai版《有翼之暗》多系统架构参考（原 skill §1–§7、§8 原表、§11）

> **射程**：本文全部内容来自**另一个项目** `C:\Users\84680\Desktop\yyza-ai版\`（旧参考项目），
> ⛔ **不是**本仓 `有翼之暗开发项目（副本）` 的结构。2026-10-17 从 `SKILL.md` **逐字下沉**至此（方案 A 瘦身），
> **正文一字未改**、编号保持原样（§1–§7、§11），以便日志／看板里既有的「skill §N」引用继续可查。
>
> 🔴 **本仓（`YYZA/game`）对照实测**：`IGameSystem` **零命中**｜**无** `chapter_01.rpy`｜**无** `game/game/script/` 嵌套｜
> **无** `game_engine.py`／`utils/`／`core/`｜pytest 用例在 `tools/test_*.py`。
> ⇒ **照本文建目录会跑空**，只能当「另一项目的设计参考」读。
>
> ⚠️ **本文内所有相对路径**（`game/game/script/…`、`design/narrative/endings-bible.md` 等）**均相对 yyza-ai版 项目根**，
> ⛔ 别在本仓按同样字面去找。
>
> **何时读**：要给本仓补「多系统契约／跨周目继承／多结局路由／每帧性能」这类设计时，或需要那套 8 系统架构的先例时。

---

## 1. 项目骨架（PEP 420 命名空间包）

```
game/
├── game/
│   ├── options.rpy              # gui + preferences + init -1 python（lazy import）
│   ├── gui.rpy                  # 字体 / 颜色 / 主题
│   ├── script.rpy               # 系统注册入口
│   ├── script/
│   │   ├── chapters/            # 剧本正文（禁改）
│   │   ├── narrative/           # 叙事系统
│   │   ├── inference/           # 推理系统
│   │   ├── clue/                # 线索系统
│   │   ├── timesystem/          # 时间系统
│   │   ├── metafiction/         # 元小说系统（含 endings_router）
│   │   ├── branching/           # 分支系统
│   │   ├── atmosphere/          # 氛围系统
│   │   ├── ui/                  # UI 系统
│   │   ├── screens/             # 自定义 screen
│   │   ├── core/                # game_engine.py / clue_manager.py 等共享核心
│   │   ├── utils/               # 纯 Python 工具（无 renpy 依赖，可被 pytest 直测）
│   │   └── ...
│   ├── tests/                   # pytest 用例
│   ├── docs/                    # 性能预算等
│   └── lint/                    # 静态扫描产物（label_refs.json 等）
└── ...
```

**PEP 420 硬约束**：**所有子目录不加 `__init__.py`**。Ren'Py 8.5.3 依赖命名空间包发现机制，加 `__init__.py` 会导致某些模块被 shadow 到系统库（历史上踩过 `import time` 被 stdlib shadow 的坑）。

**回归防线**：
```bash
find game/game/script -name "__init__.py"
# 期望：无输出
```

---

## 2. `init -1 python` 的 lazy import 陷阱（最贵的一课）

### 现象

在 `options.rpy` 的 `init -1 python:` 顶层直接 `from utils.xxx import ...`，
`renpy.exe . lint` 会报：

```
ModuleNotFoundError: No module named 'utils'
```

但 exit code = 0（lint 的假阳性），看起来像"没事"，实际运行时可能炸。

### 根因

Ren'Py 在 lint 阶段执行 `init -1 python` 时，项目 `game/script/` 目录尚未加入 sys.path。
lint 环境 ≠ 运行时环境。

### 修复：lazy import 到函数体内

```renpy
init -1 python:
    def get_colorblind_matrix():
        """lazy import，运行时才加载。"""
        try:
            from utils.colorblind_filter import get_renpy_matrix
            filter_name = renpy.store.preferences.colorblind_filter
            m = get_renpy_matrix(filter_name)
            if m is not None:
                return m
        except Exception:
            pass
        return Matrix(1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0,
                      0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)
```

**回归防线**：测试里做字符串断言（同时兼容两种风格）：

```python
def test_options_exposes_supported_languages():
    src = _read_options_rpy()
    assert "SUPPORTED_LANGUAGES" in src
    assert "renpy.store.get_localized_text" in src
    assert (
        "from utils.localization import" in src
        or "from utils import localization" in src
    )
```

---

## 3. 8 系统 IGameSystem 契约

每个系统实现同一契约（`game/game/script/core/game_engine.py`）：

```python
class IGameSystem(Protocol):
    name: str
    def is_initialized(self) -> bool: ...    # ⚠️ 有的实现是 @property
    def update(self, dt: float) -> None: ...
    def serialize(self) -> dict: ...
    def load_data(self, data: dict) -> None: ...
```

### 契约不一致的坑

不同系统的 `is_initialized` 实现方式不统一：

| 系统 | 实现 |
|---|---|
| time_system | `@property`（读：`.is_initialized`） |
| narrative_system | 方法（调：`.is_initialized()`） |
| clue_manager | 都没有（有 `_initialized` 私有字段） |
| metafiction_system | 都没有（`get_state()` 返回 dict） |

**修复**：`game_engine.py` 里加 helper 统一兼容：

```python
def _safe_is_initialized(system) -> bool:
    """兼容 @property / 方法 / get_state / _initialized / None。"""
    if system is None:
        return False
    # @property 优先
    try:
        val = system.is_initialized
        if isinstance(val, bool):
            return val
    except AttributeError:
        pass
    # 方法调用
    try:
        return bool(system.is_initialized())
    except (AttributeError, TypeError):
        pass
    # get_state()
    try:
        return bool(system.get_state().get("initialized", False))
    except (AttributeError, KeyError):
        pass
    # 私有字段
    return bool(getattr(system, "_initialized", False))
```

**回归防线**：`test_game_engine_debug.py` 覆盖所有分支。

---

## 4. SaveInheritance 7 字段契约（跨周目存档）

多结局视觉小说必须支持"打完本周目，下周目继承部分进度"。契约：

```python
class SaveInheritance:
    endings_seen: set[str]                    # {"ch01_ending_high", ...}
    contradictions_discovered: set[str]
    collected_clues: set[str]
    author_notes_read: set[str]
    player_choice_history: list[dict]
    score_history: list[float]                # R-4: POSITION_WISE_MAX 合并
    rollback_count_total: int
```

### 关键陷阱

- **数据住在 `meta.json["save_inheritance"]` 子字典**，不是顶层（历史遗留）
- **合并策略**：
  - `endings_seen` / `collected_clues` / `author_notes_read` / `player_choice_history` → UNION
  - `score_history` → **POSITION_WISE_MAX**（不是 SUM，R-4 修正）
  - `rollback_count_total` → MAX
- **JSON roundtrip 必须稳定**：`to_dict()` → JSON → `from_dict()` → `to_dict()` 结果相等

### 关键测试（防止未来回归）

```python
def test_save_inheritance_position_wise_max():
    a = SaveInheritance.from_dict({"score_history": [0.3, 0.5, 0.9]})
    b = SaveInheritance.from_dict({"score_history": [0.7, 0.4, 0.95]})
    merged = a.merge(b)
    assert merged.score_history == [0.7, 0.5, 0.95]

def test_save_inheritance_json_roundtrip():
    a = SaveInheritance()
    a.endings_seen.add("ch01_ending_high")
    b = SaveInheritance.from_dict(json.loads(json.dumps(a.to_dict())))
    assert b.to_dict() == a.to_dict()
```

---

## 5. 4 结局路由（resolve_ending_route）

`endings_router.py` 里的路由优先级（R-5 裁决）：

```
E-4 meta (5) > E-1 high (3) > E-2 mid (2) > E-3 low (1)
```

**关键陷阱**：E-4 隐藏结局触发依赖跨周目 `SaveInheritance.endings_seen`。
单周目即使满足 O-1~O-4 元小说条件也不触发 E-4。

### 端到端契约测试（test_e2e_flow.py）

```python
def test_e4_first_run_no_meta():
    """单周目走 E-1，endings_seen 无 E-4。"""
    state = {"score": 0.9, "meta_conditions": {"O-1": True}}
    result = resolve_ending_route(state, save_inheritance=SaveInheritance())
    assert result == "ch01_ending_high"

def test_e4_second_run_after_e1():
    """load 上局，本局满足 O-x → 触发 E-4。"""
    prev = SaveInheritance()
    prev.endings_seen.add("ch01_ending_high")
    state = {"score": 0.9, "meta_conditions": {"O-1": True}}
    result = resolve_ending_route(state, save_inheritance=prev)
    assert result == "ch01_ending_meta"
    assert prev.endings_seen == {"ch01_ending_high", "ch01_ending_meta"}
```

---

## 6. 结局 label 命名对齐 bible

**结局 bible**：`design/narrative/endings-bible.md` 是唯一真相源。

**命名规范**：
```
chXX_ending_<rank>
```

- `<rank>` ∈ {`high`, `mid`, `low`, `meta`}
- 对应 E-1 / E-2 / E-3 / E-4
- **禁用的旧名**：`medium` / `surface` / `hidden`（EPIC-5 集成收口时批量重命名）

**回归防线**：`test_script_integrity.py` 静态扫描所有 `jump chXX_ending_xxx` 是否命中 bible 定义。

---

## 7. 性能优化：write-time 置脏 / read-time 消费

**核心模式**：所有可能每帧访问的高频函数，改为"写操作置脏 + 读操作按需重算"。
三个 HOT 修复都遵循这一模式：

### HOT-1: narrative_system 文档矛盾扫描

```python
# 之前：每帧无条件 O(n²) 全库扫描
def update(self, dt):
    self._update_documents()
    ...

# 修复：脏标记
def __init__(self):
    self._document_dirty = False

def add_document(self, doc):
    self._documents.append(doc)
    self._document_dirty = True  # ← 置脏

def _update_documents(self):
    if self._document_dirty:
        self._document_dirty = False
        # 执行 O(n²) 扫描
        self._check_document_contradictions()
```

### HOT-2: inference_system 按层索引

```python
# 之前：每帧两次 O(m) list comprehension
# 修复：Dict[int, List] 缓存 + 显式置脏

def __init__(self):
    self._layer_inference_index: Dict[int, List[Inference]] = {}
    self._index_dirty = True

def invalidate_layer_index(self):
    self._index_dirty = True

def _inferences_by_layer(self, layer: int) -> List[Inference]:
    if self._index_dirty:
        idx = defaultdict(list)
        for inf in self._inferences:
            idx[inf.layer.value].append(inf)
        self._layer_inference_index = dict(idx)
        self._index_dirty = False
    return self._layer_inference_index.get(layer, [])
```

### HOT-3: clue_manager UI 面板缓存

```python
# 之前：每次 render 遍历全部 clues + relations 重建 dict
# 修复：两个缓存字段 + 8 处写操作置脏

self._ui_clue_list_cache: Optional[list] = None
self._ui_relation_list_cache: Optional[list] = None

def add_clue(self, clue):
    self._clues.append(clue)
    self._ui_clue_list_cache = None   # 置脏
    self._ui_relation_list_cache = None  # 置脏（相关关系也变）

def get_clue_list_for_ui(self):
    if self._ui_clue_list_cache is None:
        self._ui_clue_list_cache = [...构建...]
    return self._ui_clue_list_cache
```

**收益**：30 线索 + 60 边场景从 ~1200 μs/帧 降至 ~5 μs/帧。

**通用原则**：
- **不引入线程**、**不引入事件回调**、**不改变既有 API 契约**
- 写操作统一置脏，读操作按需重算
- 每个缓存字段旁边必须有 `_dirty` 标记或 `Optional[T] = None`

---

## 附：原 §8 硬约束表（yyza-ai版 口径）

## 8. 硬约束（回归防线清单）

> ⚠️ **下表是 yyza-ai版 的口径**（见开头射程表）。**本仓映射见本节末尾**——照抄本表在本仓会跑空。

项目级硬约束，任何 wave 都遵守：

| 约束 | 原因 | 回归防线 |
|---|---|---|
| 不改 `chapter_01.rpy` | 用户明确要求（避免剧本被工程污染） | `git diff HEAD -- chapter_01.rpy` 应无输出 |
| 不改 `config.keymap` | Ren'Py 8.5.3 键盘导航依赖内建绑定 | `test_options_config.py::test_keymap_not_wholesale_replaced` |
| 不加 `__init__.py` | PEP 420 命名空间包约定 | `find game/game/script -name "__init__.py"` 无输出 |
| 文档中文简体 | 用户偏好 | code review |
| `options.rpy` lazy import | lint 阶段 sys.path 未就绪 | lint 无 `ModuleNotFoundError` 警告 |
| 只交付 `.md` | 用户偏好（不写 HTML） | code review |

---

## 11. 参考项目索引

- **《有翼之暗》v1.0.0-rc.1**：`C:\Users\84680\Desktop\yyza-ai版\`
  - pytest 717 passed
  - 8 系统 IGameSystem 契约
  - SaveInheritance 7 字段跨周目
  - 4 结局 × 3 输入序列 E2E 契约测试
  - 3 HOT 性能修复（write-time 置脏）
  - CHANGELOG.md + QA 报告 + 双份玩家手册（中英）
- **关键 commit**：
  - `bcfecca` EPIC-5 集成收口（label 重命名 + E-4 剧本）
  - `f2fd618` EPIC-6 Wave 1（可访问性 + 本地化）
  - `b8d1493` EPIC-06-01（性能剖析）
  - `8bc3803` EPIC-06-05（最终 QA + CHANGELOG + E2E 契约）
