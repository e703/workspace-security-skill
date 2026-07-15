"""Tool schemas for workspace-security plugin.

Each schema follows the OpenAI function-calling format that Hermes
uses for tool registration.
"""

# ---------------------------------------------------------------------------
# workspace_validate_path
# ---------------------------------------------------------------------------
WORKSPACE_VALIDATE_PATH = {
    "name": "workspace_validate_path",
    "description": (
        "Check whether a given path is safe to use within the workspace. "
        "Returns valid=True/False with a reason. Call this BEFORE using "
        "any built-in file tool (write_file, read_file, patch) on a path "
        "you are not 100% sure is inside the workspace."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to validate (absolute or relative).",
            },
            "must_exist": {
                "type": "boolean",
                "description": "If True, the path must already exist on disk.",
                "default": False,
            },
        },
        "required": ["path"],
    },
}

# ---------------------------------------------------------------------------
# workspace_safe_read
# ---------------------------------------------------------------------------
WORKSPACE_SAFE_READ = {
    "name": "workspace_safe_read",
    "description": (
        "Read a text file, validating it is within the workspace. "
        "Returns content with line numbers. Use this instead of the "
        "built-in read_file tool when you want workspace safety guarantees."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file to read (must be within the workspace).",
            },
            "offset": {
                "type": "integer",
                "description": "Line number to start reading from (1-indexed, default: 1).",
                "default": 1,
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of lines to read (default: 500, max: 2000).",
                "default": 500,
            },
        },
        "required": ["path"],
    },
}

# ---------------------------------------------------------------------------
# workspace_safe_write
# ---------------------------------------------------------------------------
WORKSPACE_SAFE_WRITE = {
    "name": "workspace_safe_write",
    "description": (
        "Write content to a file, validating the path is within the workspace. "
        "Creates parent directories automatically. Use this instead of the "
        "built-in write_file tool for workspace safety."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file to write (must be within the workspace).",
            },
            "content": {
                "type": "string",
                "description": "Complete content to write to the file.",
            },
        },
        "required": ["path", "content"],
    },
}

# ---------------------------------------------------------------------------
# workspace_safe_patch
# ---------------------------------------------------------------------------
WORKSPACE_SAFE_PATCH = {
    "name": "workspace_safe_patch",
    "description": (
        "Find and replace text in a file, validating the path is within the "
        "workspace. Use this instead of the built-in patch tool for workspace safety."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file to modify (must be within the workspace).",
            },
            "old_string": {
                "type": "string",
                "description": "Exact text to find and replace.",
            },
            "new_string": {
                "type": "string",
                "description": "Replacement text. Pass empty string '' to delete the matched text.",
            },
            "replace_all": {
                "type": "boolean",
                "description": "Replace all occurrences instead of requiring a unique match.",
                "default": False,
            },
        },
        "required": ["path", "old_string", "new_string"],
    },
}

# ---------------------------------------------------------------------------
# workspace_safe_terminal
# ---------------------------------------------------------------------------
WORKSPACE_SAFE_TERMINAL = {
    "name": "workspace_safe_terminal",
    "description": (
        "Run a shell command with optional workspace-validated working directory. "
        "Use this instead of the built-in terminal tool when you want to ensure "
        "the command runs inside the workspace."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The shell command to execute.",
            },
            "workdir": {
                "type": "string",
                "description": (
                    "Optional working directory for the command. "
                    "If provided, must be within the workspace."
                ),
            },
            "timeout": {
                "type": "integer",
                "description": "Max seconds to wait (default: 180).",
                "default": 180,
            },
        },
        "required": ["command"],
    },
}

# ---------------------------------------------------------------------------
# workspace_safe_search_files
# ---------------------------------------------------------------------------
WORKSPACE_SAFE_SEARCH_FILES = {
    "name": "workspace_safe_search_files",
    "description": (
        "Search file contents or find files by name, validating the search "
        "path is within the workspace. Use this instead of search_files."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Search pattern (string content to search for, or filename pattern).",
            },
            "path": {
                "type": "string",
                "description": "Directory to search in (default: current dir, must be within workspace).",
                "default": ".",
            },
            "target": {
                "type": "string",
                "description": "'content' to search inside files, 'files' to find files by name.",
                "enum": ["content", "files"],
                "default": "content",
            },
            "file_glob": {
                "type": "string",
                "description": "Filter by file glob pattern (e.g., '*.py') in content search mode.",
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of results (default: 50).",
                "default": 50,
            },
            "context": {
                "type": "integer",
                "description": "Number of context lines before and after each match.",
                "default": 0,
            },
        },
        "required": ["pattern"],
    },
}