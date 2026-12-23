# agent-factory

A skill for coding agents: set up and run a software factory on any project. It works with Claude Code, Codex, or any agent that can read files and run commands, and one factory can mix them.

**Install:** clone it into your agent's skills folder.

| Agent | Folder |
| --- | --- |
| Claude Code | `~/.claude/skills/agent-factory` |
| Codex | `~/.agents/skills/agent-factory` |
| Any other | anywhere; tell it to read `SKILL.md` |

```
git clone https://github.com/roshangiga/agent-factory <folder>
```

Then say: "Set up a factory for this project."

**Needs:** git 2.38 or later, bash, python3, [treehouse](https://github.com/kunchenguid/treehouse), a Plane workspace (its MCP server is included and needs Python 3.11), and agents that can message each other.

**Test the scripts:** `bash tests/run.sh`
