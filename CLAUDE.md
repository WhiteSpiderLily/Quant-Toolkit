测试时避免并行（可能导致内存爆炸）
Agent tool 存在且可用，用 select:Agent 加载，避免内联执行

## Plugin Skill SSOT

vertical-plugins 是 skill 的唯一真源（SSOT）。agent-plugins 下的 skills/ 由 `scripts/sync-agent-skills.py` 从 vertical-plugins 同步。
- 编辑 skill 内容：改 vertical-plugins/*/skills/ 下的文件，然后跑 `python3 scripts/sync-agent-skills.py`
- 禁止直接编辑 agent-plugins/*/skills/ 下的任何文件
- agent skill 列表在 agent-plugins/*/agents/*.md 的 `## Skills this agent uses` 段声明