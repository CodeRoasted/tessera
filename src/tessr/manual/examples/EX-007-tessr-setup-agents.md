# EX-7 — tessr setup agents

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "First decision"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
git push -q origin main
tessr init > /dev/null
```

## 2. Write the files coding agents read, and print the commit that lands them

In a repository that held neither file, the block goes into a new `AGENTS.md`, and `CLAUDE.md` is created holding the
one line `@AGENTS.md`, Claude Code's import of the file beside it, so that Claude Code loads the block in every session.

```console
$ tessr setup agents
wrote AGENTS.md
wrote CLAUDE.md
wrote llms.txt
wrote .claude/skills/tessera/SKILL.md
wrote .claude/skills/tessera-map/SKILL.md
wrote .claude/plugins/tessera/.claude-plugin/plugin.json
wrote .claude/plugins/tessera/skills/tessera-lookup/SKILL.md
wrote .claude/plugins/tessera/hooks/hooks.json
wrote .claude/plugins/.claude-plugin/marketplace.json
wrote .tessera/registries.toml
load the Claude Code plugin for one session:
  claude --plugin-dir .claude/plugins/tessera
or install it, to keep it:
  claude plugin marketplace add ./.claude/plugins
  claude plugin install tessera@tessera-acme
[mcp] admits claude-code once this commit lands on main
an agent that handles Tessera should draft: the block tells it to, and policy.draft = "all" on main makes every branch draft
next: git add AGENTS.md CLAUDE.md llms.txt .claude/skills/tessera/SKILL.md .claude/skills/tessera-map/SKILL.md .claude/plugins/tessera/.claude-plugin/plugin.json .claude/plugins/tessera/skills/tessera-lookup/SKILL.md .claude/plugins/tessera/hooks/hooks.json .claude/plugins/.claude-plugin/marketplace.json .tessera/registries.toml && git commit -m "Set up Tessera for agents" -- AGENTS.md CLAUDE.md llms.txt .claude/skills/tessera/SKILL.md .claude/skills/tessera-map/SKILL.md .claude/plugins/tessera/.claude-plugin/plugin.json .claude/plugins/tessera/skills/tessera-lookup/SKILL.md .claude/plugins/tessera/hooks/hooks.json .claude/plugins/.claude-plugin/marketplace.json .tessera/registries.toml && git push origin main
```
