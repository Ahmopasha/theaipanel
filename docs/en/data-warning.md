# Data warning

(Türkçe: [../veri-uyarisi.md](../veri-uyarisi.md))

The AI Panel provides no model and sends your data to no server of its own; **it has no server**. But the text you
review, the brief and the rubric go, through each CLI you configure, to that CLI's provider.

## Where does the text go?

| Option | Where the text goes | Country of the organisation offering it | Note |
|---|---|---|---|
| Claude Code | Anthropic | USA | |
| Codex | OpenAI | USA | |
| Antigravity | Google | USA | |
| Kimi Code | Moonshot AI, or the organisation running the international service | China (Moonshot AI) | See Kimi's privacy terms for which organisation serves you. |
| `evren` adapter (direct API, no CLI in between; see [evren.md](evren.md)) | EVREN (Turkish Secretariat of Defence Industries) | Türkiye | A public-sector platform; sign-in is through e-Devlet. Check EVREN's written terms for where data is processed. |
| Claude Code or Codex pointed at a company gateway | Wherever your organisation decides | | Ask your IT department which provider the gateway forwards the text to. |
| Local model | Never leaves your machine | | Not supported yet; planned. |
| fake (`sahte`) | Nowhere | | For trials and demos only. |

The country where data is processed and stored can differ from the company's headquarters and depends on your plan;
the country column only shows the organisation offering the service, not where the data is. The panel does not verify what providers or EVREN state: read their terms yourself
to learn which model runs behind them and whether the text is passed on to another provider.

**If the text must not leave the country:** the default providers of all four CLIs are abroad (seen from Türkiye).
Candidate routes are the `evren` adapter (for every role except the reviser, which needs a CLI that edits files) or pointing Claude Code at an in-country gateway of your organisation, but the panel
cannot call that a guarantee:

- `theaipanel doctor` only shows the address written in the environment variable or the configuration (`evren.base_url`); it does not observe the connection.
  It cannot see where a gateway forwards the text, or where it is processed and stored.
- An address override carries model requests. The CLI's own side traffic (update checks, error reports, usage
  statistics) may still go to the default provider; turn it off as the CLI's own documentation describes.
- **Every role** (reviewers, editor, reviser, holdout reviewer) must use that route: if a single role uses another CLI,
  the text goes there too.

This section is not legal advice; your organisation's data policy and the provider's written terms decide.

## When the provider address is overridden

CLIs see the environment variables of your
shell: when `ANTHROPIC_BASE_URL` (Claude Code) or `OPENAI_BASE_URL` (Codex) is set, the text goes to that address
(e.g. a company gateway or a platform such as EVREN). The panel then says "Text is sent to `<host>`" in `doctor`,
`adapters`, the setup wizard and the web interface, prints a note at the start of every round, and records it in the
round's `round.json` (`conditions.endpoints`). Only the host name is shown; user info, path and keys in the address are
never read or written. Overrides are not detected for Antigravity and Kimi Code.

## Things to keep in mind

- Each provider's data retention, training use and automated (headless) usage terms differ and depend on your plan.
  Read them yourself; the panel makes no promises about them.
- For **data that must not be sent** (patient data, customer information, secret project names), define
  `data_guard.patterns` in the config. Text containing one of these patterns is not sent without your confirmation;
  text with lines that look like an identifier table (many long numeric fields) is not sent. This scan is a helper, not a full
  data-loss-prevention system.
- When reporting a bug, do not share raw outputs (reports, prompts, the `raw/` folder): they contain parts of your text.
  Review the paths in `theaipanel doctor --json` before sharing it.
