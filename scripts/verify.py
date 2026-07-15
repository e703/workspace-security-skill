#!/usr/bin/env python3
"""Verify workspace-security plugin is correctly installed and functional."""

import json
import os
import sys
from pathlib import Path

# Add plugin dir to path
PLUGIN_DIR = Path.home() / ".hermes" / "profiles" / "user001" / "plugins" / "workspace-security"
sys.path.insert(0, str(PLUGIN_DIR))

# Load modules directly
from workspace_manager import WORKSPACE_ROOT, validate_workspace_path

PASS = 0
FAIL = 0

def check(name, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        print(f"  ❌ {name}  {detail}")

print("=" * 60)
print(f"🔒 Workspace Security Plugin Verification")
print(f"   WORKSPACE_ROOT = {WORKSPACE_ROOT}")
print("=" * 60)

# 1. Plugin files exist
print("\n📁 Plugin files:")
check("workspace_manager.py", (PLUGIN_DIR / "workspace_manager.py").exists())
check("tools.py", (PLUGIN_DIR / "tools.py").exists())
check("schemas.py", (PLUGIN_DIR / "schemas.py").exists())
check("__init__.py", (PLUGIN_DIR / "__init__.py").exists())

# 2. Path validation: allowed paths
print("\n✅ Allowed paths:")
r = validate_workspace_path(str(WORKSPACE_ROOT / "my_project" / "file.txt"), allow_write=True)
check(f"Inside workspace: {r.resolved_path}", r.valid)

r = validate_workspace_path(str(WORKSPACE_ROOT / "projects" / "subdir" / "readme.md"), allow_write=True)
check(f"Inner subdirectory: {r.resolved_path}", r.valid)

# 3. Path validation: blocked paths
print("\n🚫 Blocked paths:")
for path in ["/etc/passwd", "/tmp", str(Path.home()), str(Path.home() / ".ssh" / "id_rsa")]:
    r = validate_workspace_path(path)
    check(f"Outside: {path}", not r.valid)

# 4. Config check
print("\n⚙️  Config:")
cfg_path = Path.home() / ".hermes" / "profiles" / "user001" / "config.yaml"
if cfg_path.exists():
    cfg_text = cfg_path.read_text()
    check("plugins.enabled includes workspace-security", "workspace-security" in cfg_text)
else:
    check("Config file exists", False)

# 5. Skill exists
print("\n📘 Skill:")
skill_path = Path.home() / ".hermes" / "profiles" / "user001" / "skills" / "security" / "workspace-security" / "SKILL.md"
check("SKILL.md exists", skill_path.exists())

# Summary
print("\n" + "=" * 60)
print(f"📊 Results: {PASS} passed, {FAIL} failed")
if FAIL == 0:
    print("🎉 All checks passed!")
else:
    print(f"⚠️  {FAIL} check(s) failed — review above.")
print("=" * 60)

sys.exit(0 if FAIL == 0 else 1)