# 🔒 Workspace Security — 工作区安全沙箱

> **版本:** 1.0.0  
> **框架:** Hermes Agent 插件 + Skill  
> **平台:** Linux / macOS / Windows  
> **许可证:** MIT

---

## 📑 目录

- [1. 项目概述](#1-项目概述)
- [2. 目录结构](#2-目录结构)
- [3. 插件架构详解](#3-插件架构详解)
- [4. 四层安全防御体系](#4-四层安全防御体系)
- [5. 工具清单与使用规范](#5-工具清单与使用规范)
- [6. 部署与注册流程](#6-部署与注册流程)
- [7. 验证与测试](#7-验证与测试)
- [8. 最佳实践](#8-最佳实践)
- [9. 常见问题](#9-常见问题)

---

## 1. 项目概述

`workspace-security` 是 Hermes Agent 的安全沙箱插件，为 AI Agent 的所有文件操作提供**强制工作区隔离**。它确保 AI 在运行时不会访问或修改工作区（`~/workspace/`）之外的文件，防止路径穿越（Path Traversal）、敏感文件泄露和未授权写入等安全风险。

### 设计目标

| 目标 | 说明 |
|------|------|
| 🛡️ **强制沙箱** | 所有文件 I/O 必须限制在 `WORKSPACE_ROOT` 内 |
| 🚫 **路径穿越防护** | 阻止 `../`、符号链接逃逸、绝对路径引用 |
| 🔤 **ASCII 强约束** | 文件名和项目名仅允许 ASCII 字符，防范 Unicode 攻击 |
| 📋 **子目录白名单** | 只有预定义的 8 个标准目录可写入 |
| 🔍 **可集成可复用** | 核心逻辑独立为 `workspace_manager.py`，可被其他插件引用 |

---

## 2. 目录结构

```
workspace-security-skill/
├── README.md                          # ⬅ 本文件（中文说明文档）
├── SKILL.md                           # Hermes Skill 定义（行为规范）
│
├── scripts/
│   └── verify.py                      # 安装验证脚本（检查插件完整性 + 路径校验测试）
│
├── plugin-src/                        # 插件源代码
│   ├── __init__.py                    # 插件注册入口（向 Hermes 注册 6 个安全工具）
│   ├── schemas.py                     # 工具 Schema 定义（OpenAI 函数调用格式）
│   ├── tools.py                       # 工具处理函数（安全读/写/编辑/搜索/执行）
│   └── workspace_manager.py           # ⭐ 核心：路径验证引擎（4 层防御实现）
```

### 文件职责

| 文件 | 角色 | 详述 |
|------|------|------|
| `SKILL.md` | 行为规范 | 供 AI Agent 阅读 — 定义了 Agent 在受保护环境下的行为准则、工具优先级、DO/DON'T 清单 |
| `plugin-src/__init__.py` | 注册总线 | `register(ctx)` 函数，将 6 个安全功能注册为 Hermes 可调用工具 |
| `plugin-src/schemas.py` | 接口契约 | 每个工具的输入/输出 JSON Schema，框架据此做参数校验 |
| `plugin-src/tools.py` | 实现层 | 每个工具的具体实现 — 先调 `validate_workspace_path()` 做安全检查，再执行实际 I/O |
| `plugin-src/workspace_manager.py` | 核心引擎 | 所有路径验证逻辑的集中地 — `validate_workspace_path()`、`safe_leaf_filename()` 等 |
| `scripts/verify.py` | 验证器 | 独立脚本，运行时检查插件文件完整性、路径拦截正确性、配置有效性 |

---

## 3. 插件架构详解

### 3.1 数据流

```
用户请求 (Agent 侧)
     │
     ▼
┌──────────────────────────────────────────────┐
│  Hermes Agent 工具路由                          │
│  (调用 workspace_safe_write / read / patch 等)  │
└──────────────────┬───────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────┐
│  tools.py 处理函数                              │
│  1. 解析参数                                    │
│  2. 调用 validate_workspace_path()  ⬅ 安全检查    │
│  3. 安全通过 → 执行 I/O                          │
│  4. 安全拦截 → 返回 【安全拦截】 JSON              │
└──────────────────┬───────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────┐
│  workspace_manager.py 核心引擎                  │
│  ├─ Layer 1: 字符级输入校验                      │
│  ├─ Layer 2: 子目录白名单                       │
│  ├─ Layer 3: 文件名净化                         │
│  └─ Layer 4: resolve() + relative_to() 包含检查  │
└──────────────────────────────────────────────┘
```

### 3.2 插件注册机制

在 Hermes 配置中启用插件后，框架会调用 `__init__.py` 中的 `register(ctx)`：

```python
def register(ctx):
    ctx.register_tool(
        name="workspace_safe_read",
        toolset="workspace_security",  # 归属工具集
        schema=schemas.WORKSPACE_SAFE_READ,
        handler=tools.workspace_safe_read,
    )
    # ... 注册其余 5 个工具
```

每个工具被注册到 `workspace_security` 工具集中，**不会与内置工具冲突**。

### 3.3 配置源

```
WORKSPACE_ROOT 确定优先级:
1. 环境变量 $WORKSPACE_ROOT        (最高优先级)
2. 环境变量 $AGNES_WORKSPACE_ROOT   (次之)
3. 默认值: ~/workspace              (兜底)
```

---

## 4. 四层安全防御体系

```
┌─────────────────────────────────────────────────────────────┐
│                     WORKSPACE ROOT                           │
│                     ~/workspace/                             │
│                                                              │
│  <project>/     ← project_name (纯 ASCII 单级目录 slug)       │
│    sources/                                                  │
│      images/   videos/   scripts/   others/    ← 白名单      │
│    target/                                                   │
│      images/   videos/   scripts/   others/    ← 白名单      │
└─────────────────────────────────────────────────────────────┘
```

### Layer 1: 输入校验（字符级）

**实现:** `workspace_manager.py` — `validate_project_name()`

| 检查 | 代码 | 拦截内容 |
|------|------|----------|
| 类型守卫 | `isinstance(project_name, str)` | 非字符串注入 |
| 空/特殊名 | `project_name in {".", ".."}` | 当前/父目录引用 |
| 路径分隔符 | `/` 或 `\\` 在名称中 | 斜杠穿越 |
| 子串 `..` | `".." in project_name` | `../` 或 `..\\` 穿越 |
| 非 ASCII | `project_name.isascii()` | Unicode 逃逸、中文等 |
| 绝对路径开头 | `startswith("/")` 或 `startswith("~")` | 直接绝对路径引用 |

### Layer 2: 子目录白名单

只有 8 个目录是合法的写入目标：

```python
ALLOWED_SUBDIRS = {
    "sources/images", "sources/videos", "sources/scripts", "sources/others",
    "target/images", "target/videos", "target/scripts", "target/others",
}
```

任何不在这个集合中的 `sub_dir` 直接拒绝，I/O 层永不触及。

### Layer 3: 文件名净化

**实现:** `workspace_manager.py` — `safe_leaf_filename()`

| 检查 | 效果 |
|------|------|
| `Path(file_name).name` | `../../../etc/passwd` → `passwd`（剥离所有目录成分） |
| `leaf in {".", ".."}` | 拒绝相对引用 |
| `leaf.endswith(("/", "\\"))` | 拒绝目录式结尾 |
| `"\\x00" in leaf` | 拒绝 null 字节注入 |
| `leaf.isascii()` | 拒绝非 ASCII |
| 默认扩展名 | 无扩展名时自动追加（如图片默认 `.png`） |

### Layer 4: 真实路径包含检测（最终防线）

**实现:** `workspace_manager.py` — `get_and_validate_project_path()` 和 `validate_workspace_path()`

```python
real_target = target.resolve()          # 解析所有符号链接、../ 等
real_target.relative_to(WORKSPACE_ROOT)  # 必须在 WORKSPACE_ROOT 内
```

即使前 3 层全部绕过（如通过软链接指向 `/etc`），第 4 层也会捕获。错误信息明确且不可协商。

### 攻击面分析

| 攻击向量 | L1 | L2 | L3 | L4 | 结果 |
|----------|:--:|:--:|:--:|:--:|:----:|
| `../../etc/passwd` | ❌ | — | — | — | L1 拦截 |
| `foo/../../../etc` | ❌ | — | — | — | L1 拦截 |
| `中文项目名/file` | ❌ | — | — | — | L1 拦截 |
| `.` 或 `..` 作为名称 | ❌ | — | — | — | L1 拦截 |
| `foo` + 非法子目录 | ✅ | ❌ | — | — | L2 拦截 |
| `foo` + 合法子目录 + 恶意文件名 | ✅ | ✅ | ✅ (净化) | — | L3 净化 |
| `foo` + 合法子目录 + 符号链接到 `/etc` | ✅ | ✅ | ✅ | ❌ | L4 拦截 |
| `foo` + 合法子目录 + null 字节 | ✅ | ✅ | ❌ | — | L3 拦截 |
| `foo` + 合法子目录 + 空名 | ✅ | ✅ | ❌ | — | L3 拦截 |

**结论：** 没有任何单层绕过足以突破防御。攻击者需要同时绕过全部 4 层。

---

## 5. 工具清单与使用规范

### 5.1 注册的 6 个安全工具

| 工具 | 功能 | 替代的内置工具 |
|------|------|---------------|
| `workspace_validate_path` | 🔍 路径合法性预检（不执行 I/O） | — |
| `workspace_safe_read` | 📖 安全读取文件内容 | `read_file` |
| `workspace_safe_write` | ✏️ 安全写入/覆盖文件 | `write_file` |
| `workspace_safe_patch` | 🔧 安全 find-and-replace 编辑 | `patch` |
| `workspace_safe_terminal` | 💻 安全执行 Shell 命令 | `terminal` |
| `workspace_safe_search_files` | 🔎 安全工作区内文件搜索 | `search_files` |

### 5.2 工具优先级

当 `workspace-security` Skill 加载时，Agent 按以下优先级选择工具：

```
🥇 workspace_safe_* 工具     → 首选（自带安全检查）
🥈 workspace_validate_path   → 预检路径后使用内置工具
🥉 内置工具 (read_file 等)    → 仅当安全工具不可用时
```

### 5.3 使用示例

```python
# 安全写入
workspace_safe_write(
    path="~/workspace/my-project/target/images/output.png",
    content="...file content..."
)

# 安全读取
workspace_safe_read(
    path="~/workspace/my-project/sources/scripts/config.json",
    offset=1,
    limit=100
)

# 路径预检
workspace_validate_path(
    path="/some/path",
    must_exist=False
)
```

### 5.4 安全拦截响应

所有工具在检测到越界请求时返回统一格式：

```json
{
    "ok": false,
    "security_blocked": true,
    "error": "【安全拦截】路径不在允许的工作区范围内。所有文件操作必须限制在 /home/alan/workspace 内。"
}
```

---

## 6. 部署与注册流程

### 6.1 前提条件

- Hermes Agent 已安装并运行
- Python 3.10+
- 工作区目录 `~/workspace/` 存在（会自动创建）

### 6.2 安装步骤

#### 方式 A: 手动安装（推荐）

```bash
# 1. 创建插件目录
mkdir -p ~/.hermes/profiles/<profile>/plugins/workspace-security

# 2. 复制插件源文件
cp plugin-src/*.py ~/.hermes/profiles/<profile>/plugins/workspace-security/

# 3. 创建 Skill 目录
mkdir -p ~/.hermes/profiles/<profile>/skills/security/workspace-security/scripts
cp SKILL.md ~/.hermes/profiles/<profile>/skills/security/workspace-security/
cp scripts/verify.py ~/.hermes/profiles/<profile>/skills/security/workspace-security/scripts/

# 4. 编辑配置启用插件
hermes config set plugins.enabled '["agnes_router", "workspace-security"]'

# 5. 重启 Hermes 或重新加载配置
hermes reload
```

#### 方式 B: Hermes CLI 安装（如果支持）

```bash
hermes plugins install workspace-security
hermes skill install workspace-security
```

### 6.3 配置文件注册

在 `config.yaml` 中启用插件并配置：

```yaml
plugins:
  enabled:
    - workspace-security
  entries:
    workspace-security:
      workspace_root: ~/workspace   # 工作区根目录
```

### 6.4 验证安装

```bash
# 运行验证脚本
cd ~/workspace/workspace-security-skill
python3 scripts/verify.py

# 或检查插件列表
hermes plugins list | grep workspace-security
```

### 6.5 Hermes 配置参考

当前环境配置文件位于 `~/.hermes/profiles/user001/config.yaml`，关键安全相关配置：

```yaml
plugins:
  enabled:
    - agnes_router
    - workspace-security
```

Tirith 预执行扫描（可选，当前未启用）：

```yaml
security:
  tirith_enabled: true
  tirith_path: "tirith"
  tirith_timeout: 5
  tirith_fail_open: true
```

---

## 7. 验证与测试

### 7.1 运行验证脚本

```bash
cd ~/workspace/workspace-security-skill
python3 scripts/verify.py
```

输出示例：
```
============================================================
🔒 Workspace Security Plugin Verification
   WORKSPACE_ROOT = /home/alan/workspace
============================================================

📁 Plugin files:
  ✅ workspace_manager.py
  ✅ tools.py
  ✅ schemas.py
  ✅ __init__.py

✅ Allowed paths:
  ✅ Inside workspace: /home/alan/workspace/my_project/file.txt
  ✅ Inner subdirectory: /home/alan/workspace/projects/subdir/readme.md

🚫 Blocked paths:
  ✅ Outside: /etc/passwd
  ✅ Outside: /tmp
  ✅ Outside: /home/alan
  ✅ Outside: /home/alan/.ssh/id_rsa

⚙️  Config:
  ✅ plugins.enabled includes workspace-security

📘 Skill:
  ✅ SKILL.md exists

============================================================
📊 Results: 11 passed, 0 failed
🎉 All checks passed!
============================================================
```

### 7.2 手动测试用例

```bash
# ✅ 应通过 — 工作区内路径
python3 -c "
from plugin_src.workspace_manager import validate_workspace_path
r = validate_workspace_path('~/workspace/test/file.txt', allow_write=True)
print('Valid:', r.valid, 'Path:', r.resolved_path)
"

# ❌ 应拦截 — 访问 /etc
python3 -c "
from plugin_src.workspace_manager import validate_workspace_path
r = validate_workspace_path('/etc/passwd')
print('Blocked:', not r.valid, 'Reason:', r.reason)
"

# ❌ 应拦截 — 非 ASCII 文件名
python3 -c "
from plugin_src.workspace_manager import safe_leaf_filename
try:
    safe_leaf_filename('中文文件.txt')
    print('UNEXPECTED: should have raised ValueError')
except ValueError as e:
    print('Blocked:', str(e))
"
```

---

## 8. 最佳实践

### ✅ DO

- **始终优先使用 `workspace_safe_*` 工具**，而不是内置的 `write_file` / `read_file`
- **对不确定的路径先调用 `workspace_validate_path()`** 做预检
- **使用 `pathlib.Path` 构建路径**，而非字符串拼接
- **遵循标准项目结构**：

  ```
  ~/workspace/<project>/
    sources/images/    sources/videos/    sources/scripts/    sources/others/
    target/images/     target/videos/     target/scripts/     target/others/
  ```

- **项目名和文件名全部使用英文 ASCII**（大小写字母、数字、连字符、下划线）

### ❌ DON'T

- ❌ 不要使用 `../` 或绝对路径引用工作区外文件
- ❌ 不要在文件名或项目名中使用中文、日文、表情符号等非 ASCII 字符
- ❌ 不要尝试用符号链接绕过工作区边界（L4 会拦截）
- ❌ 不要读取敏感系统文件（`/etc/passwd`、`~/.ssh/`、`/proc/` 等）
- ❌ 不要在 `WORKSPACE_ROOT` 外创建或修改文件
- ❌ 不要以 root 权限运行 Agent（破坏沙箱隔离）

### 与其他插件集成

`workspace_manager.py` 可被其他 Hermes 插件直接引用：

```python
# 在另一个插件中复用安全引擎
import sys
sys.path.insert(0, str(plugins_dir / "workspace-security"))
from workspace_manager import validate_workspace_path, WORKSPACE_ROOT

result = validate_workspace_path(path)
if not result.valid:
    raise PermissionError(result.reason)
```

---

## 9. 常见问题

### Q: 为什么文件名不能包含中文？

A: 这是故意的安全设计决策。Unicode 包含多种同形异义字符（Homoglyph），可能被用于攻击（如用 Cyrillic 'е' 代替 Latin 'e'）。ASCII-only 策略彻底消除了此类攻击面，也避免了跨平台文件系统编码不一致的问题。

### Q: 如果需要临时访问工作区外的文件怎么办？

A: 有两种方式：
1. **用户显式授权** — 用户可以直接用内置工具（如 `read_file`）操作，Agent 只能在用户明确要求时这样做
2. **复制到工作区** — 可以请求用户将外部文件复制到 `~/workspace/` 下，然后正常使用安全工具

### Q: 为什么有 4 层防御？不是冗余吗？

A: 安全领域遵循**纵深防御（Defense in Depth）**原则。每一层独立解决一类攻击向量。单层可能因代码缺陷、配置错误或被绕过而失效，多层确保即使某一层出问题，其他层仍能兜底。

### Q: `Tirith` 是什么？需要启用吗？

A: Tirith 是 Hermes Agent 的可选预执行安全扫描器，在执行 Shell 命令前检查命令内容的安全性（如是否包含危险命令）。当前配置中已注释，**未启用**。如需启用，取消 `config.yaml` 中 `security.tirith_enabled` 的注释即可。

### Q: 和 `agnes_router` 插件的 `workspace_manager.py` 有什么区别？

A: `agnes_router` 和 `workspace-security` 各有一份 `workspace_manager.py`（逻辑相同）。`agnes_router` 用于其媒体生成工作流，`workspace-security` 是独立的安全沙箱插件。两者共享同一安全引擎但服务于不同的功能场景。

---

> 📝 **维护者:** Hermes Agent  
> 📅 **最后更新:** 2026-07-15  
> 🔗 **相关链接:** [Hermes Agent 文档](https://hermes-agent.nousresearch.com/docs) | [纵深防御原则](https://en.wikipedia.org/wiki/Defense_in_depth_(computing))