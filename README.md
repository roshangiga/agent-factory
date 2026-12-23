# agent-factory

A skill that lets several coding agents build a project together: they pick up tickets from Plane, build, test and merge them. It works with Claude Code, Codex and other agents, also mixed.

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

**Needs:** git 2.38 or later, bash, python3, [treehouse](https://github.com/kunchenguid/treehouse), a Plane workspace (its MCP server is included and needs Python 3.11) or a local `plane.md` file for the tickets, and agents that can message each other.

**Test the scripts:** `bash tests/run.sh`

**Licence:** MIT. The Plane server in `plane-mcp` is the exception: it is AGPL-3.0, like Plane.
