# The AI Panel plugin

Have a draft (report, README, guide, article, thesis chapter) reviewed by **The AI Panel**: several isolated reviewer
models read your text, an editor model merges their findings into a plan, and a reviser applies the plan only after
**you** decide at the decision gate. Rounds repeat until a stopping rule is met. The agent runs the steps and explains
the results; it never makes a gate decision for you.

This plugin works in Claude Code, Codex, Antigravity and Kimi Code (`kimi.plugin.json`). The Kimi app with the Work
and Chat tabs can convert this folder into its own plugin format and install it from there. The plugin contains a skill and the registration of a local MCP server; the
panel itself is a separate program.

## Requirements

The plugin needs the `theaipanel` command, which is installed separately (Python 3.10 or newer, macOS or Linux):

```bash
pipx install theaipanel
theaipanel setup
```

`theaipanel setup` finds the AI command-line tools you already have and are signed in to (Claude Code, Codex,
Antigravity, Kimi Code) and lets you pick which of them act as reviewers, editor and reviser. The panel uses your own
subscriptions of those tools; it has no API keys of its own.

## Install

This repository is a plugin marketplace named `ahmopasha`. After `pipx install theaipanel`:

| Tool | Install |
|---|---|
| Claude Code | `/plugin marketplace add Ahmopasha/theaipanel`, then `/plugin install theaipanel@ahmopasha` |
| Codex | `codex plugin marketplace add Ahmopasha/theaipanel`, then `codex plugin add theaipanel@ahmopasha` |
| Claude desktop app | no terminal: **Plugins** page → **Add** → **Add marketplace** → `Ahmopasha/theaipanel` → the **+** next to The AI Panel |
| Antigravity (inside the Gemini desktop app) | `agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin` (needs git) |
| Kimi Code (terminal `kimi` and the `kimi app` desktop) | in a session: `/plugins install https://github.com/Ahmopasha/theaipanel/tree/main/plugin` |

Start a new session afterwards. If you installed the plugin earlier as `theaipanel@theaipanel`, it keeps working in
Claude Code; in Codex, remove it and add `theaipanel@ahmopasha`.

## What the plugin runs

- **A local MCP server.** The plugin starts `theaipanel mcp` over stdio through `scripts/theaipanel-mcp.sh`. The script
  only looks for the `theaipanel` command (in `~/.local/bin`, `/opt/homebrew/bin`, `/usr/local/bin`, then `PATH`) and
  runs it. If the command is missing it prints an install hint and exits. The MCP server talks to the agent over
  stdio only. In a client that cannot show the panel's dialogs, the panel opens its own web page for that step; that
  page is served on `127.0.0.1` and is reachable only from your computer.
- **A skill** (`skills/theaipanel/SKILL.md`) that tells the agent how to use the panel's tools: `panel_status`,
  `panel_brief_template`, `panel_new_work`, `panel_work`, `panel_start_review`, `panel_decide`, `panel_continue`,
  `panel_finish` and `panel_report`.

There are no hooks and no background services.

## Where your data goes

- Your draft is sent **only** to the command-line tools you chose in the panel's settings, and through them to those
  tools' providers. Before a text is sent for the first time, the panel shows you which providers will receive it and
  asks for your confirmation.
- There is no server of ours. Nothing is sent to the authors of this plugin.
- There is no telemetry and no analytics.
- Works, reports and settings stay on your computer (by default under `~/theaipanel-calismalar` and
  `~/.config/theaipanel`).
- Every model call runs in its own fresh, empty call folder, and no model sees another model's prompt.

## Language

The agent talks to you in your own language. The panel's own output is Turkish: the confirmation and decision dialogs
it opens, its reports and its terminal messages. Tool results returned to the agent are in English.

## Links and license

- Source, documentation and issues: <https://github.com/Ahmopasha/theaipanel>
- Security reports: see `SECURITY.md` in the repository.
- License: MIT, see [LICENSE](LICENSE).
