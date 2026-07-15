---
name: workspace-security
description: "Workspace sandboxing rules and safe tool usage for all file operations. Enforces path traversal protection, ASCII-only naming, and WORKSPACE_ROOT boundary."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [security, workspace, sandbox, path-validation, file-safety]
    category: security
---

# Workspace Security

## Overview

This skill enforces workspace sandboxing for all file operations. The **plugin** (`workspace-security`) provides code-level tools (`workspace_safe_write`, `workspace_safe_read`, `workspace_safe_patch`, `workspace_safe_terminal`, `workspace_validate_path`) that perform actual path validation. This **skill** provides the behavioral rules you must follow.

## Core Rules

### 1. WORKSPACE_ROOT Boundary

All file operations **MUST** be confined to the workspace root directory:

```
WORKSPACE_ROOT = ~/workspace          (or $WORKSPACE_ROOT / $AGNES_WORKSPACE_ROOT if set)
```

- **NEVER** write files outside `~/workspace/`
- **NEVER** read files outside `~/workspace/` (unless the user explicitly asks)
- **NEVER** use `..` in file paths
- **NEVER** use absolute paths outside `~/workspace/`
- **NEVER** use non-ASCII characters in file or project names

### 2. Tool Usage Priority

When this skill is loaded, prefer these tools in order:

| Priority | Tool | When to use |
|----------|------|-------------|
| 🥇 | `workspace_safe_write` | Writing new files or overwriting existing ones |
| 🥇 | `workspace_safe_read` | Reading file contents |
| 🥇 | `workspace_safe_patch` | Find-and-replace edits in files |
| 🥇 | `workspace_safe_search_files` | Searching file contents or finding files by name |
| 🥇 | `workspace_safe_terminal` | Running commands with a workspace working directory |
| 🥈 | `workspace_validate_path` | Checking a path before using built-in tools |
| 🥉 | Built-in tools (`write_file`, `read_file`, `patch`, etc.) | Only when workspace-safe tools are unavailable |

### 3. Path Validation Rules

When writing or reading files:

- **Strip directory components** from filenames — only the leaf name is used
- **Reject non-ASCII** — Chinese characters, emoji, and other non-ASCII in filenames or project names will be blocked
- **Reject path separators** — no `/`, `\`, or `..` in project names
- **Reject special characters** — no `\x00`, no names ending with `/` or `\`
- **Resolve then verify** — the path is resolved to an absolute path, then checked against WORKSPACE_ROOT

### 4. Security Block Messages

If a path violation is detected, the tool will return:

```json
{
  "ok": false,
  "security_blocked": true,
  "error": "【安全拦截】检测到越界文件访问请求，已被系统拦截！"
}
```

When you see this:
- **STOP** — do not retry the same operation
- **REVIEW** — check the path for path traversal characters
- **CORRECT** — use a path within `~/workspace/`

### 5. Project Directory Convention

Use the standard project structure:

```
~/workspace/<project_name>/
  sources/
    images/     # Reference/source images
    videos/     # Source video files
    scripts/    # Generation scripts
    others/     # Other source files
  target/
    images/     # Generated output images
    videos/     # Generated output videos
    scripts/    # Output scripts
    others/     # Other output files
```

### 6. Critical DO NOTs

- ❌ Do NOT use `write_file` with a path outside `~/workspace/`
- ❌ Do NOT use `patch` with a path containing `../` or absolute paths
- ❌ Do NOT use `terminal` to `cd` out of the workspace and then write files
- ❌ Do NOT construct paths by string concatenation — use `Path()` from pathlib
- ❌ Do NOT use non-ASCII characters in filenames or project names
- ❌ Do NOT attempt to bypass the security plugin by calling tools directly
- ❌ Do NOT read sensitive system files (`/etc/passwd`, `~/.ssh/`, etc.)

## Workflow

### Safe File Write

```
1. Determine the intended path within ~/workspace/
2. Use workspace_safe_write(path, content)
3. If security_blocked → review and correct the path
4. If ok → proceed
```

### Safe File Read

```
1. Determine the intended path within ~/workspace/
2. Use workspace_safe_read(path, offset, limit)
3. If security_blocked → review the path
4. If ok → read and process the content
```

### Safe Path Validation

```
Before using ANY built-in tool on a path you're unsure about:
1. Call workspace_validate_path(path="...", must_exist=True/False)
2. If valid → proceed with built-in tool
3. If not valid → do NOT proceed
```

## Verification

To verify the security plugin is loaded:

```bash
# Check if the plugin is registered
hermes plugins list | grep workspace-security
```

Or in-session, check that tools like `workspace_safe_write` are available.