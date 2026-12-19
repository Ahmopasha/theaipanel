# The AI Panel skill

An agent skill for The AI Panel (`theaipanel`): a multi-model reviewer panel that runs on your own computer. Several
AI models review a draft independently, an editor model merges their findings into a plan, you decide item by item
what to apply, and a reviser model works from the items you accepted. The reviser may change more than that, so
before final acceptance you can compare the first text with the final draft and edit it. Rounds repeat until the
text is accepted.

## What is in this folder

| File | What it is |
|---|---|
| `SKILL.md` | Instructions for your agent: how to run the panel and the rules it follows (the decision gate is always yours) |
| `references/setup.md` | How to install and configure the `theaipanel` command (you run these steps yourself) |
| `references/mcp-setup.md` | How to connect the panel's local MCP server to your agent tool |
| `references/data-and-privacy.md` | Where your text goes, and where it does not |
| `templates/mcp-servers.json` | MCP entry for clients that use an `mcpServers` JSON file |
| `templates/codex-config.toml` | MCP entry for Codex |
| `LICENSE` | MIT licence of The AI Panel |

## Requirements

- The `theaipanel` command (Python 3.10+; macOS and Linux, Windows experimental), installed with
  `pipx install theaipanel`. This skill does not include the program.
- At least one AI command-line tool you are signed in to (Claude Code, Codex, Antigravity, Kimi Code) or a local
  Ollama model.
- An agent that can run commands on your computer.

The panel's own messages, reports and web interface are in Turkish for now; your agent talks to you in your language.

## Credits and licence

The AI Panel is open source under the MIT licence; this skill is its official agent skill, written by the same author.
The program itself is published on PyPI as `theaipanel`. Brand names appear only to say which command-line tools the
panel supports; the project is not affiliated with those companies.
