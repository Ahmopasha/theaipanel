# Where the user's code goes

Tell the user this before the first run, in their language.

- **TheAIWorkers has no server.** It does not send code, plans or usage data to its authors or to any service of its
  own. It does not sign in to accounts and does not read credential files.
- **Each section's files go only to the provider of the worker that does that section.** The combined patch goes to
  the advisor's provider, and, if the user asks the manager to split the work, the task's files go to the manager's
  provider (the server asks the user first).

  | Tool | Provider |
  |---|---|
  | Claude Code | Anthropic |
  | Codex | OpenAI |
  | Antigravity | Google |
  | Kimi Code | Moonshot AI |
  | Ollama (local model) | none: the code stays on this computer |

- **Files that may hold secrets are never sent to any model:** `.env` and `.env.*`, key and certificate files
  (`*.pem`, `*.key`, `*.p12`, `*.pfx`, `id_rsa*` and similar), `.netrc`, `.npmrc`, `.pypirc`, `credentials*`,
  `secrets.*`, `.git-credentials`, keystores. Nothing inside `.git` is read except the current commit.
- **Workers are isolated:** they cannot run commands or touch the disk. They receive only their section's files in the
  prompt and answer with the full new file contents.
- **No code and no tests are run.** The user (or the agent in its own sandbox, if the user asks) runs the suggested
  test before applying.
- **The repository is written only at the second gate,** and only with the exact patch the user approved. If a
  planned file changed after the plan was approved, nothing is written.
- **Records stay local:** tasks are kept under `~/theaiworkers-gorevler` on this computer.

Each provider's retention and training terms differ by subscription; TheAIWorkers gives no guarantee about them.
