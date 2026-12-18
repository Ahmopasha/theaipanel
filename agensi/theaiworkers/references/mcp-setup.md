# Connecting TheAIWorkers' MCP server (for the user)

TheAIWorkers includes a local MCP server: `theaiworkers mcp`. It runs on your computer over stdio, has no network
listener and no server elsewhere. It gives your agent the `workers_*` tools and shows the two approvals (the team
plan and the patch) in its own dialog, which the agent cannot answer for you.

Install the `theaiworkers` command first (see `setup.md`). Run these steps yourself, in your own terminal.

## Easiest: let TheAIWorkers register it

```bash
theaiworkers integrate --mcp-only --dry-run   # shows what would be written, changes nothing
theaiworkers integrate --mcp-only             # lists the agent tools it finds and asks which to set up
```

Supported tools: Claude Code, Codex, Antigravity, Kimi Code and VS Code (1.151+). Use `--mcp-only`: this skill is
already installed, so you do not need a second copy of it. Before changing a tool's settings file, a backup is kept
next to it. To undo: `theaiworkers uninstall`.

## By hand

Ready-made entries are in this skill's `templates/` folder.

| Tool | How |
|---|---|
| Claude Code | `claude mcp add --scope user theaiworkers -- theaiworkers mcp` |
| Codex | `codex mcp add theaiworkers -- theaiworkers mcp`, then add `tool_timeout_sec = 900` under `[mcp_servers.theaiworkers]` in Codex's `config.toml` (see `templates/codex-config.toml`) |
| Antigravity | `agy mcp add theaiworkers theaiworkers mcp` |
| Kimi Code | merge `templates/mcp-servers.json` into `~/.kimi-code/mcp.json` |
| Other MCP clients that use an `mcpServers` JSON file | merge `templates/mcp-servers.json` into the client's MCP settings (not tested; `toolTimeoutMs` is Kimi's timeout key, other clients ignore it or have their own) |

The long timeout (900 seconds) gives you time to answer an approval before the client gives up.

**Desktop apps and PATH:** desktop apps often do not see your shell's PATH. If the client says it cannot find
`theaiworkers`, replace `theaiworkers` in the entry with the full path that `command -v theaiworkers` prints (with
pipx it is usually `~/.local/bin/theaiworkers`; write it out in full, without `~`).

## Clients without dialogs

Kimi Code and the Kimi desktop app cannot show the approval dialog: the server opens its approval page in your
browser instead. If Antigravity's desktop app turns the dialog down unseen, run `theaiworkers ui` in your own
terminal and approve there.

## Removing it

`theaiworkers uninstall` lists what `integrate` set up and asks what to remove. Entries you added by hand, remove
with the tool's own command (for example `claude mcp remove --scope user theaiworkers`) or by deleting the entry.
