"""Workspace security plugin registration for Hermes Agent.

Registers workspace-safe file operation tools that enforce path validation
against WORKSPACE_ROOT before any I/O. Every tool returns a clear
【安全拦截】message when a path violation is detected.
"""

from . import schemas, tools


def register(ctx):
    """Register all workspace-security tools with the Hermes agent context."""
    ctx.register_tool(
        name="workspace_validate_path",
        toolset="workspace_security",
        schema=schemas.WORKSPACE_VALIDATE_PATH,
        handler=tools.workspace_validate_path,
    )
    ctx.register_tool(
        name="workspace_safe_read",
        toolset="workspace_security",
        schema=schemas.WORKSPACE_SAFE_READ,
        handler=tools.workspace_safe_read,
    )
    ctx.register_tool(
        name="workspace_safe_write",
        toolset="workspace_security",
        schema=schemas.WORKSPACE_SAFE_WRITE,
        handler=tools.workspace_safe_write,
    )
    ctx.register_tool(
        name="workspace_safe_patch",
        toolset="workspace_security",
        schema=schemas.WORKSPACE_SAFE_PATCH,
        handler=tools.workspace_safe_patch,
    )
    ctx.register_tool(
        name="workspace_safe_terminal",
        toolset="workspace_security",
        schema=schemas.WORKSPACE_SAFE_TERMINAL,
        handler=tools.workspace_safe_terminal,
    )
    ctx.register_tool(
        name="workspace_safe_search_files",
        toolset="workspace_security",
        schema=schemas.WORKSPACE_SAFE_SEARCH_FILES,
        handler=tools.workspace_safe_search_files,
    )