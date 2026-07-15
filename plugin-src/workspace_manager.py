"""Safe workspace path management — reusable across all Hermes tools.

Provides workspace sandboxing for file operations, preventing path traversal
and enforcing strict ASCII-only naming conventions.
"""

from __future__ import annotations

import os
import re
from pathlib import Path


# ---------------------------------------------------------------------------
# Configuration — override via environment variables
# ---------------------------------------------------------------------------
_DEFAULT_ROOT = Path.home() / "workspace"
WORKSPACE_ROOT = Path(
    os.getenv("WORKSPACE_ROOT", os.getenv("AGNES_WORKSPACE_ROOT", str(_DEFAULT_ROOT)))
).expanduser().resolve()

# Allowed subdirectories for categorized operations
ALLOWED_SUBDIRS: set[str] = {
    "sources/images", "sources/videos", "sources/scripts", "sources/others",
    "target/images", "target/videos", "target/scripts", "target/others",
}

# Project skeleton dirs (created on first use)
PROJECT_SKELETON: list[str] = [
    "sources/images", "sources/videos", "sources/scripts", "sources/others",
    "target/images", "target/videos", "target/scripts", "target/others",
]

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def ensure_project_skeleton(project_name: str) -> None:
    """Create the full project directory skeleton if the project root doesn't exist."""
    project_root = WORKSPACE_ROOT / project_name
    if project_root.exists():
        return
    for subdir in PROJECT_SKELETON:
        (project_root / subdir).mkdir(parents=True, exist_ok=True)


def validate_project_name(project_name: str) -> str:
    """Validate and return a safe project directory slug.

    Raises
    ------
    ValueError
        If the name contains path separators, non-ASCII characters, or is
        otherwise unsafe.
    """
    if not isinstance(project_name, str):
        raise ValueError("project_name must be a string")
    name = project_name.strip()
    if not name or name in {".", ".."}:
        raise ValueError("不合法的项目名称。")
    if any(c in name for c in ("/", "\\", "..")):
        raise ValueError("不合法的项目名称，禁止包含路径穿越或路径分隔符。")
    if not name.isascii():
        raise ValueError("项目名称必须仅包含 ASCII 字符。")
    # Reject names that look like absolute paths or have special chars
    if name.startswith("/") or name.startswith("~"):
        raise ValueError("项目名称不能以 / 或 ~ 开头。")
    return name


def validate_sub_dir(sub_dir: str) -> str:
    """Validate that sub_dir is in the allowed set.

    Raises ValueError if not.
    """
    sd = sub_dir.strip()
    if sd not in ALLOWED_SUBDIRS:
        raise ValueError(f"不合法的媒体目录: {sd}（允许的目录: {', '.join(sorted(ALLOWED_SUBDIRS))}）")
    return sd


def get_and_validate_project_path(project_name: str, sub_dir: str = "") -> Path:
    """Return a safe project/subdirectory path inside WORKSPACE_ROOT.

    Parameters
    ----------
    project_name : str
        A single-directory slug. Must not contain path separators, "..",
        absolute paths, or non-ASCII characters.
    sub_dir : str
        Allowed subdirectory (e.g. "target/images", "sources/scripts").

    Returns
    -------
    pathlib.Path
        Resolved absolute path, guaranteed to be under WORKSPACE_ROOT.

    Raises
    ------
    ValueError
        If project_name or sub_dir is invalid.
    PermissionError
        If the resolved path escapes WORKSPACE_ROOT.
    """
    name = validate_project_name(project_name)
    if sub_dir:
        validate_sub_dir(sub_dir)

    target = WORKSPACE_ROOT / name
    if sub_dir:
        target = target / sub_dir

    ensure_project_skeleton(name)
    target.mkdir(parents=True, exist_ok=True)

    real_target = target.resolve()
    try:
        real_target.relative_to(WORKSPACE_ROOT)
    except ValueError:
        raise PermissionError(
            "【安全拦截】检测到越界文件访问请求，已被系统拦截！"
        ) from None
    return real_target


def safe_leaf_filename(file_name: str, default_suffix: str = "") -> str:
    """Return a path-stripped filename with a safe default suffix.

    Strips directory components, validates the name, and appends a default
    extension if the filename has none.
    """
    if not isinstance(file_name, str):
        raise ValueError("file_name must be a string")

    leaf = Path(file_name.strip()).name
    if not leaf or leaf in {".", ".."}:
        raise ValueError("不合法的文件名。")
    if leaf.endswith(("/", "\\")) or "\x00" in leaf:
        raise ValueError("不合法的文件名。")
    if not leaf.isascii():
        raise ValueError("文件名必须仅包含 ASCII 字符。")
    if "." not in leaf and default_suffix:
        leaf = f"{leaf}{default_suffix}"
    return leaf


# ---------------------------------------------------------------------------
# Generic workspace path validation (for arbitrary file operations)
# ---------------------------------------------------------------------------


class ValidationResult:
    """Result of a workspace path validation."""

    def __init__(self, valid: bool, resolved_path: str = "", reason: str = "") -> None:
        self.valid = valid
        self.resolved_path = resolved_path
        self.reason = reason


def validate_workspace_path(
    path: str,
    allow_write: bool = False,
    must_exist: bool = False,
) -> ValidationResult:
    """Validate an arbitrary path is within WORKSPACE_ROOT.

    This is the generic validator used by safe_write_file, safe_read_file,
    safe_patch, and safe_terminal.

    Parameters
    ----------
    path : str
        The path to validate (absolute or relative).
    allow_write : bool
        If True, the parent directory must exist (or be creatable) inside
        the workspace.
    must_exist : bool
        If True, the path must already exist.

    Returns
    -------
    ValidationResult
        With valid=True/False, resolved_path, and reason.
    """
    try:
        if not isinstance(path, str) or not path.strip():
            return ValidationResult(False, "", "路径不能为空。")

        p = Path(path.strip()).expanduser().resolve()

        # Check if path is within WORKSPACE_ROOT
        try:
            p.relative_to(WORKSPACE_ROOT)
        except ValueError:
            return ValidationResult(
                False, str(p),
                "【安全拦截】路径不在允许的工作区范围内。"
                f" 所有文件操作必须限制在 {WORKSPACE_ROOT} 内。",
            )

        # Check for non-ASCII components
        for part in p.parts:
            if not part.isascii():
                return ValidationResult(
                    False, str(p),
                    f"路径包含非 ASCII 字符: {part}",
                )

        if must_exist and not p.exists():
            return ValidationResult(False, str(p), f"路径不存在: {p}")

        if allow_write:
            parent = p.parent
            parent.mkdir(parents=True, exist_ok=True)

        return ValidationResult(True, str(p))

    except PermissionError:
        return ValidationResult(
            False, "", "【安全拦截】检测到越界文件访问请求，已被系统拦截！",
        )
    except Exception as exc:
        return ValidationResult(False, "", f"路径验证失败: {exc}")