# workspace-security-skill
`workspace-security` 是 Hermes Agent 的安全沙箱插件，为 AI Agent 的所有文件操作提供**强制工作区隔离**。它确保 AI 在运行时不会访问或修改工作区（`~/workspace/`）之外的文件，防止路径穿越（Path Traversal）、敏感文件泄露和未授权写入等安全风险。
