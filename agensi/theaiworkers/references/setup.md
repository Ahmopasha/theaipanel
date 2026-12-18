# Setting up TheAIWorkers (for the user)

These steps are for the user to run in their own terminal. The agent never runs them: they install software.

## 1. Install the command

TheAIWorkers is a Python program (Python 3.10 or newer). It runs on macOS and Linux; Windows support is
experimental. Install it with pipx, which keeps it in its own environment and brings The AI Panel's core with it:

```bash
pipx install theaiworkers
theaiworkers --version
theaiworkers doctor      # checks the setup without calling any model
```

If you do not have pipx, install it with your system's package manager (for example `brew install pipx` on macOS),
then run `pipx ensurepath` and open a new terminal.

Later, to update: `theaiworkers update` (it shows what will change and asks once; `--check` only shows).

## 2. Have at least one worker ready

TheAIWorkers provides no model. It calls the AI command-line tools you already use, with your own subscriptions, or
a local model in Ollama:

| Tool | Where the section's files go |
|---|---|
| Claude Code | Anthropic |
| Codex | OpenAI |
| Antigravity | Google |
| Kimi Code | Moonshot AI |
| Ollama (local model) | stays on your computer |

Install and sign in to the ones you want in their own way. `theaiworkers doctor` lists the ones it finds.

## 3. Connect the MCP server (recommended)

See `mcp-setup.md`. With it, TheAIWorkers shows both approvals (the team plan and the patch) in its own dialog, which
your agent cannot answer for you.

## Where tasks are kept

Each task is a folder under `~/theaiworkers-gorevler` (change it with the `THEAIWORKERS_DIR` environment variable).
It holds the plan, the approvals, the patch (`sonuc.patch`), a hash-chained log and the usage record. Your
repository is written to only when you approve the patch at the second gate.

## Language

TheAIWorkers' own messages, dialogs and approval page are in Turkish for now; command and option names are English.
Your agent explains everything to you in your own language.

## Removing it

```bash
theaiworkers uninstall         # what integrate set up (asks first)
pipx uninstall theaiworkers
```
