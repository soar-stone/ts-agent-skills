# Claude Code

按 [Claude Code Skills](https://code.claude.com/docs/en/skills) 使用项目 .claude/skills。在项目根确认路径未占用后执行以下命令。

```bash
mkdir -p .claude/skills
for skill in figma-design-sync feishu-project-sync; do
  ln -s ../../.agents/skills/$skill .claude/skills/$skill
done
```

将 templates/AGENTS.example.md 合并到 CLAUDE.md。重启后用 /feishu-project-sync 请求核对一份需求。如未发现，显式引用 .agents/skills 下的 SKILL.md。手建链接留在本地，卸载时核对后解除。Figma 仍使用本机 Codex。
