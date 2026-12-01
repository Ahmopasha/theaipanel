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

- Each provider's data retention, training use and automated (headless) usage terms differ and depend on your plan.
  Read them yourself; the panel makes no promises about them.
- For **data that must not be sent** (patient data, customer information, secret project names), define
  `data_guard.patterns` in the config. Text containing one of these patterns is not sent without your confirmation;
  text with lines that look like an identifier table (many long numeric fields) is not sent. This scan is a helper, not a full
  data-loss-prevention system.
- When reporting a bug, do not share raw outputs (reports, prompts, the `raw/` folder): they contain parts of your text.
  Review the paths in `theaipanel doctor --json` before sharing it.
