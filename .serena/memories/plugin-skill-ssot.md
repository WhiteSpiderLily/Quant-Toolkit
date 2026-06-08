# Plugin Skill SSOT Rule

- `plugins/vertical-plugins/*/skills/` 是 skill 内容的唯一真源（SSOT）
- `plugins/agent-plugins/*/skills/` 由 `scripts/sync-agent-skills.py` 从 vertical 同步
- Agent skill 列表在 `plugins/agent-plugins/*/agents/*.md` 的 `## Skills this agent uses` 段声明
- 禁止直接编辑 agent-plugins 下的 skills/ 文件
- 修改 skill 后运行 `python3 scripts/sync-agent-skills.py` 同步
- CI gate: `.github/workflows/sync-agent-skills.yml` 确保 agent skills 不漂移