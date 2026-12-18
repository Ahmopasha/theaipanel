# TheAIWorkers skill

An agent skill for TheAIWorkers (`theaiworkers`): a code task is split into sections, each section is done by an
isolated worker model, and an optional advisor model reads the combined patch for risks. You approve the team plan
before anything runs and the patch before anything is written. No code and no tests are run.

## What is in this folder

| File | What it is |
|---|---|
| `SKILL.md` | Instructions for your agent: the steps, the two approval gates and the rules it follows |
| `references/setup.md` | How to install TheAIWorkers (you run these steps yourself) |
| `references/mcp-setup.md` | How to connect TheAIWorkers' local MCP server to your agent tool |
| `references/data-and-privacy.md` | Where your code goes, and where it does not |
| `templates/mcp-servers.json` | MCP entry for clients that use an `mcpServers` JSON file |
| `templates/codex-config.toml` | MCP entry for Codex |
| `LICENSE` | MIT licence |

## Requirements

- The `theaiworkers` command (Python 3.10+; macOS and Linux, Windows experimental), installed with
  `pipx install theaiworkers`. This skill does not include the program.
- At least one AI command-line tool you are signed in to (Claude Code, Codex, Antigravity, Kimi Code) or a local
  Ollama model.
- An agent that can run commands on your computer, and the repository on disk.

TheAIWorkers' own messages and dialogs are in Turkish for now; your agent talks to you in your language.

## Credits and licence

TheAIWorkers is open source under the MIT licence and is the sister tool of The AI Panel, by the same author. This
skill is its official agent skill. The program is published on PyPI as `theaiworkers`. Brand names appear only to say
which command-line tools it supports; the project is not affiliated with those companies.
