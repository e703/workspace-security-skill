"""Tool handlers for workspace-security plugin.

Provides safe wrappers around file operations that enforce workspace
sandboxing — all file I/O is validated against WORKSPACE_ROOT before
any operation proceeds.
"""

from __future__ import annotations

import difflib
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

from .workspace_manager import (
    WORKSPACE_ROOT,
    validate_workspace_path,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _security_blocked(reason: str) -> str:
    return _json({
        "ok": False,
        "security_blocked": True,
        "error": f"【安全拦截】{reason}",
    })


# ---------------------------------------------------------------------------
# Tool: workspace_validate_path
# ---------------------------------------------------------------------------

def workspace_validate_path(args: dict, **kwargs: Any) -> str:
    """Check whether a path is safe to use within the workspace."""
    path = str(args.get("path", "")).strip()
    must_exist = bool(args.get("must_exist", False))

    if not path:
        return _json({"valid": False, "reason": "路径不能为空。"})

    result = validate_workspace_path(path, must_exist=must_exist)
    return _json({
        "valid": result.valid,
        "resolved_path": result.resolved_path,
        "reason": result.reason,
    })


# ---------------------------------------------------------------------------
# Tool: workspace_safe_read
# ---------------------------------------------------------------------------

def workspace_safe_read(args: dict, **kwargs: Any) -> str:
    """Read a file, validating it's within the workspace."""
    path = str(args.get("path", "")).strip()
    offset = int(args.get("offset", 1))
    limit = int(args.get("limit", 500))

    if not path:
        return _json({"ok": False, "error": "path is required"})

    # Validate
    result = validate_workspace_path(path, must_exist=True)
    if not result.valid:
        return _security_blocked(result.reason)

    try:
        target = Path(result.resolved_path)
        if not target.is_file():
            return _json({"ok": False, "error": f"不是文件: {path}"})

        lines = target.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        total = len(lines)

        # 1-indexed offset
        start = max(0, offset - 1)
        end = min(start + limit, total)
        selected = lines[start:end]

        content = "".join(selected)
        # Strip trailing newline for display consistency
        if content.endswith("\n"):
            content = content[:-1]

        return _json({
            "ok": True,
            "content": content,
            "total_lines": total,
            "offset": offset,
            "limit": limit,
            "path": str(target),
        })

    except PermissionError:
        return _security_blocked("没有权限读取该文件。")
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


# ---------------------------------------------------------------------------
# Tool: workspace_safe_write
# ---------------------------------------------------------------------------

def workspace_safe_write(args: dict, **kwargs: Any) -> str:
    """Write a file, validating it's within the workspace."""
    path = str(args.get("path", "")).strip()
    content = str(args.get("content", ""))

    if not path:
        return _json({"ok": False, "error": "path is required"})

    # Validate with allow_write=True (creates parent dirs)
    result = validate_workspace_path(path, allow_write=True)
    if not result.valid:
        return _security_blocked(result.reason)

    try:
        target = Path(result.resolved_path)
        target.write_text(content, encoding="utf-8")
        return _json({
            "ok": True,
            "path": str(target),
            "bytes": len(content.encode("utf-8")),
        })

    except PermissionError:
        return _security_blocked("没有权限写入该文件。")
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


# ---------------------------------------------------------------------------
# Tool: workspace_safe_patch
# ---------------------------------------------------------------------------

def workspace_safe_patch(args: dict, **kwargs: Any) -> str:
    """Find-and-replace in a file, validating it's within the workspace."""
    path = str(args.get("path", "")).strip()
    old_string = str(args.get("old_string", ""))
    new_string = str(args.get("new_string", ""))
    replace_all = bool(args.get("replace_all", False))

    if not path:
        return _json({"ok": False, "error": "path is required"})
    if not old_string:
        return _json({"ok": False, "error": "old_string is required"})

    # Validate
    result = validate_workspace_path(path, must_exist=True)
    if not result.valid:
        return _security_blocked(result.reason)

    try:
        target = Path(result.resolved_path)
        if not target.is_file():
            return _json({"ok": False, "error": f"不是文件: {path}"})

        original = target.read_text(encoding="utf-8", errors="replace")

        if replace_all:
            count = original.count(old_string)
            if count == 0:
                return _json({
                    "ok": False,
                    "error": "未找到匹配的字符串。",
                    "matches_found": 0,
                })
            modified = original.replace(old_string, new_string)
        else:
            count = original.count(old_string)
            if count == 0:
                return _json({
                    "ok": False,
                    "error": "未找到匹配的字符串。",
                    "matches_found": 0,
                })
            if count > 1:
                return _json({
                    "ok": False,
                    "error": f"找到 {count} 处匹配，请使用 replace_all=true 或提供更精确的匹配字符串。",
                    "matches_found": count,
                })
            modified = original.replace(old_string, new_string, 1)

        # Generate unified diff
        diff_lines = list(
            difflib.unified_diff(
                original.splitlines(keepends=True),
                modified.splitlines(keepends=True),
                fromfile=str(target),
                tofile=str(target),
            )
        )
        diff = "".join(diff_lines)

        target.write_text(modified, encoding="utf-8")
        return _json({
            "ok": True,
            "path": str(target),
            "changes_made": 1 if not replace_all else count,
            "diff": diff,
        })

    except PermissionError:
        return _security_blocked("没有权限修改该文件。")
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


# ---------------------------------------------------------------------------
# Tool: workspace_safe_terminal
# ---------------------------------------------------------------------------


def workspace_safe_terminal(args: dict, **kwargs: Any) -> str:
    """Run a shell command, optionally validating workdir is within workspace."""
    command = str(args.get("command", "")).strip()
    workdir = str(args.get("workdir", "")).strip() or None
    timeout = int(args.get("timeout", 180))

    if not command:
        return _json({"ok": False, "error": "command is required"})

    # Validate workdir if provided
    if workdir:
        result = validate_workspace_path(workdir, must_exist=True)
        if not result.valid:
            return _security_blocked(f"工作目录不在工作区范围内: {result.reason}")
        workdir = result.resolved_path

    try:
        completed = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            cwd=workdir or os.getcwd(),
            timeout=timeout,
        )

        output = completed.stdout
        if completed.stderr:
            if output:
                output += "\n" + completed.stderr
            else:
                output = completed.stderr

        return _json({
            "ok": True,
            "output": output,
            "exit_code": completed.returncode,
        })

    except subprocess.TimeoutExpired:
        return _json({"ok": False, "error": f"命令执行超时（{timeout}s）"})
    except PermissionError:
        return _security_blocked("没有权限在该目录下执行命令。")
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


# ---------------------------------------------------------------------------
# Tool: workspace_safe_search_files
# ---------------------------------------------------------------------------

def workspace_safe_search_files(args: dict, **kwargs: Any) -> str:
    """Search files, validating search path is within the workspace."""
    pattern = str(args.get("pattern", "")).strip()
    path = str(args.get("path", "")).strip() or "."
    target = str(args.get("target", "content")).strip()
    file_glob = str(args.get("file_glob", "")).strip() or None
    limit = int(args.get("limit", 50))
    context = int(args.get("context", 0))

    if not pattern:
        return _json({"ok": False, "error": "pattern is required"})

    # Resolve the search path
    search_path = Path(path).expanduser().resolve()

    # Validate it's within workspace
    try:
        search_path.relative_to(WORKSPACE_ROOT)
    except ValueError:
        return _security_blocked(f"搜索路径不在工作区范围内: {path}")

    try:
        if target == "files":
            # Find files by name pattern
            glob_pat = pattern if pattern.startswith("*") else f"*{pattern}*"
            matches = sorted(search_path.rglob(glob_pat))[:limit]
            return _json({
                "ok": True,
                "matches": [str(m.relative_to(WORKSPACE_ROOT)) if m.is_relative_to(WORKSPACE_ROOT) else str(m) for m in matches],
                "total": len(matches),
            })
        else:
            # Grep content
            results: list[dict[str, Any]] = []
            files_to_search: list[Path] = []
            if file_glob:
                files_to_search = sorted(search_path.rglob(file_glob))
            else:
                files_to_search = sorted(search_path.rglob("*"))

            for f in files_to_search:
                if not f.is_file():
                    continue
                try:
                    # Only search text files (skip binary)
                    text = f.read_text(encoding="utf-8", errors="replace")
                    lines = text.splitlines()
                    for i, line in enumerate(lines, 1):
                        if pattern in line:
                            match_info: dict[str, Any] = {
                                "file": str(f.relative_to(WORKSPACE_ROOT)) if f.is_relative_to(WORKSPACE_ROOT) else str(f),
                                "line": i,
                                "content": line.strip(),
                            }
                            if context > 0:
                                ctx_start = max(0, i - 1 - context)
                                ctx_end = min(len(lines), i + context)
                                match_info["context_lines"] = lines[ctx_start:ctx_end]
                            results.append(match_info)
                            if len(results) >= limit:
                                break
                    if len(results) >= limit:
                        break
                except (UnicodeDecodeError, OSError):
                    continue

            return _json({
                "ok": True,
                "matches": results,
                "total": len(results),
            })

    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})