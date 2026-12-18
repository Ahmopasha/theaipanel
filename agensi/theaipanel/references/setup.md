# Setting up The AI Panel (for the user)

These steps are for the user to run in their own terminal. The agent never runs them: they install software and
write the panel's configuration.

## 1. Install the command

The panel is a Python program (Python 3.10 or newer). It runs on macOS and Linux; Windows support is experimental.
Install it with pipx, which keeps it in its own environment:

```bash
pipx install theaipanel
theaipanel --version
```

If you do not have pipx, install it with your system's package manager (for example `brew install pipx` on macOS),
then run `pipx ensurepath` and open a new terminal.

Later, to update: `theaipanel update` (it shows what will change and asks once; `--check` only shows).

## 2. Have at least one reviewer ready

The panel provides no model. It calls the AI command-line tools you already use, with your own subscriptions, or a
local model in Ollama:

| Tool | Where the text goes |
|---|---|
| Claude Code | Anthropic |
| Codex | OpenAI |
| Antigravity | Google |
| Kimi Code | Moonshot AI |
| Ollama (local model) | stays on your computer |

Install and sign in to the ones you want in their own way. Check what the panel finds:

```bash
theaipanel adapters    # supported tools and whether each is installed
theaipanel doctor      # checks the setup without calling any model
```

## 3. Choose the roles

```bash
theaipanel setup
```

The setup wizard looks at the tools you have and asks which model plays each role (reviewers, editor, reviser). It
writes `~/.config/theaipanel/config.yaml`. To try the flow without any subscription first:

```bash
theaipanel init --fake
```

`--fake` uses a built-in demo reviewer that calls no model and sends nothing anywhere.

## 4. Optional: try a real round on a sample

```bash
theaipanel preflight                       # tries each tool once: installed, signed in, working (uses a little quota)
theaipanel new sample --showcase           # a sample text with planted mistakes and an answer key
theaipanel review sample --rubric general --gate manual
```

## 5. Optional: connect the MCP server

See `mcp-setup.md`. With it, the panel asks you its own questions (before sending the text out, at every gate and
before final acceptance) in a dialog your agent cannot answer for you.

## Language

The panel's own messages, reports, dialogs and web interface are in Turkish for now; command and option names are
English. Your agent explains everything to you in your own language.

## Web interface

`theaipanel ui` opens a local page in your browser (reachable only from this computer) where you can start works and
take every gate decision with buttons. Start it yourself; the agent never starts it.

## Removing it

```bash
theaipanel uninstall --self    # the panel, its settings and cache; your works stay
pipx uninstall theaipanel      # if anything is left
```
