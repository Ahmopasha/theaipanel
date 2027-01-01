# Where the user's text goes

Tell the user this before the first review, in their language, together with what `theaipanel doctor` reports.

- **The panel has no server.** It does not send the text, the brief or any usage data to its authors or to any
  service of its own. It does not sign in to accounts and does not read credential files.
- **The text goes only to the providers of the roles the user configured.** The draft, the brief and the rubric are
  sent through each configured command-line tool to that tool's provider:

  | Tool | Provider |
  |---|---|
  | Claude Code | Anthropic |
  | Codex | OpenAI |
  | Antigravity | Google |
  | Kimi Code | Moonshot AI |
  | Ollama (local model) | none: the text stays on this computer |
  | `sahte` (demo, from `theaipanel init --fake`) | none |

- **If every role uses a local Ollama model, the text never leaves the computer.** The panel only allows an Ollama
  address on this computer.
- **Redirected endpoint:** if `ANTHROPIC_BASE_URL` is set in the shell, text for Claude Code goes to that address
  instead (for example a company gateway). `doctor` shows the host. Codex ignores `OPENAI_BASE_URL`: its text still
  goes to OpenAI.
- **Subscription, not API keys:** API keys found in the shell are not given to the tools, so calls use the user's
  sign-in. A user who wants a key to be used lists its name under `pass_env` in the configuration; the panel then says
  before sending that the calls are billed to that key.
- **Data guard:** the user can list patterns that must never be sent (`data_guard.patterns` in the configuration).
  Text that matches, or that looks like a table of identifiers, is not sent without the user's confirmation. It is a
  helper, not a personal-data detector.
- **Isolation:** each reviewer runs with its tools turned off, in a fresh folder that holds only its own files. Reviewers
  do not see each other's prompts or reports.
- **Records stay local:** works, reports and logs are written under the user's works folder on this computer.

Each provider's retention and training terms differ by subscription; the panel gives no guarantee about them. When
reporting a problem, the user should not share raw outputs (reports, prompts, the `raw/` folder): they contain parts
of the text.
