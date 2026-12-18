# Connecting the panel's MCP server (for the user)

The panel includes a local MCP server: `theaipanel mcp`. It runs on your computer over stdio, has no network
listener and no server elsewhere. When your agent uses it, the panel itself asks you, in a dialog, before it sends the
text to the providers, at every gate and before final acceptance. The agent cannot answer those dialogs for you.

Install the `theaipanel` command first (see `setup.md`). Run these steps yourself, in your own terminal.

## Easiest: let the panel register it

```bash
theaipanel integrate --mcp-only --dry-run   # shows what would be written, changes nothing
theaipanel integrate --mcp-only             # lists the agent tools it finds and asks which to set up
```

Supported tools: Claude Code, Codex, Antigravity, Kimi Code and VS Code (1.151+). Use `--mcp-only`: this skill is
already installed, so you do not need the panel to copy its own copy of the skill as well (otherwise the skill
appears twice). Before changing a tool's settings file, the panel keeps a backup next to it. To undo:
`theaipanel uninstall`.

## By hand

Ready-made entries are in this skill's `templates/` folder.

| Tool | How |
|---|---|
| Claude Code | `claude mcp add --scope user theaipanel -- theaipanel mcp` |
| Codex | `codex mcp add theaipanel -- theaipanel mcp`, then add `tool_timeout_sec = 900` under `[mcp_servers.theaipanel]` in Codex's `config.toml` (see `templates/codex-config.toml`) |
| Antigravity | `agy mcp add theaipanel theaipanel mcp` |
| Kimi Code | merge `templates/mcp-servers.json` into `~/.kimi-code/mcp.json` |
| Other MCP clients that use an `mcpServers` JSON file | merge `templates/mcp-servers.json` into the client's MCP settings (not tested by the panel; `toolTimeoutMs` is Kimi's timeout key, other clients ignore it or have their own) |

The long timeout (900 seconds) gives you time to answer the gate question before the client gives up.

**Desktop apps and PATH:** desktop apps often do not see your shell's PATH. If the client says it cannot find
`theaipanel`, replace `theaipanel` in the entry with the full path that `command -v theaipanel` prints (with pipx it
is usually `~/.local/bin/theaipanel`; write it out in full, without `~`).

## Checking it

Open a new session in your agent tool and ask it to call `panel_status`. It reports which providers each role sends the
text to, whether this client can show the panel's dialogs, and your works. Clients that cannot show dialogs (Kimi Code and
the Kimi desktop app today) get the gate page in your browser instead.

## Removing it

`theaipanel uninstall` lists what `integrate` set up and asks what to remove. Entries you added by hand, remove with
the tool's own command (for example `claude mcp remove --scope user theaipanel`) or by deleting the entry.
