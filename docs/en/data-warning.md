# Data warning

(Türkçe: [../veri-uyarisi.md](../veri-uyarisi.md))

The AI Panel provides no model and sends your data to no server of its own; **it has no server**. But the text you
review, the brief and the rubric go, through each CLI you configure, to that CLI's provider:

| CLI | Provider the text goes to |
|---|---|
| Claude Code | Anthropic |
| Codex | OpenAI |
| Antigravity | Google |
| Kimi Code | Moonshot AI |
| fake (`sahte`) | nowhere (never leaves your machine) |

**If the provider address is overridden, the table does not apply.** CLIs see the environment variables of your
shell: when `ANTHROPIC_BASE_URL` (Claude Code) or `OPENAI_BASE_URL` (Codex) is set, the text goes to that address
(e.g. a company gateway or a platform such as EVREN). The panel then says "Text is sent to `<host>`" in `doctor`,
`adapters`, the setup wizard and the web interface, prints a note at the start of every round, and records it in the
round's `round.json` (`conditions.endpoints`). Only the host name is shown; user info, path and keys in the address are
never read or written. Overrides are not detected for Antigravity and Kimi Code.

- Each provider's data retention, training use and automated (headless) usage terms differ and depend on your plan.
  Read them yourself; the panel makes no promises about them.
- For **data that must not be sent** (patient data, customer information, secret project names), define
  `data_guard.patterns` in the config. Text containing one of these patterns is not sent without your confirmation;
  text with lines that look like an identifier table (many long numeric fields) is not sent. This scan is a helper, not a full
  data-loss-prevention system.
- When reporting a bug, do not share raw outputs (reports, prompts, the `raw/` folder): they contain parts of your text.
  Review the paths in `theaipanel doctor --json` before sharing it.
