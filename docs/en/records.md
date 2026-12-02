# Decision log and usage summary

(Türkçe: [../kayitlar.md](../kayitlar.md))

## Decision log (`gunluk.jsonl`)

Every work folder keeps an append-only log. It records the work starting, every round starting, gate decisions being
saved (web interface) and applied (accepted/rejected records, the sha256 of `decisions.yaml`), brief updates, the
holdout reviewer being turned on or off, final acceptance being requested and given, finishing, and usage limits being
reached. Each record carries its time, round and **source** (command line or web interface).

- `theaipanel status <work>` shows the last 10 records; the web interface has a **Decision log** tab for each work.
- Each record carries the sha256 of the previous one. If a record is removed or changed, `status` and the interface
  say where the chain breaks. This does not prevent tampering (the file is yours); it makes it visible.
- Settings saved from the web interface are appended to `ayar-gunlugu.jsonl` in the configuration folder (with the
  names of the changed fields).
- The log is never sent to any model.

## Usage summary (`kullanim.jsonl`)

Every model call attempt is appended to `kullanim.jsonl` in the work folder: role, round, CLI, model, duration and the
token counts the CLI reports. `summary.md` (the **Summary** tab in the web interface) shows the total and a per-round
breakdown.

- Tokens = input + output, as the CLI reports them. Cached input is shown separately. Calls from CLIs that report no
  token counts are counted but not added to the total (the summary says so).
- CLIs running on a subscription do not report real cost. The amount Claude Code reports is shown only as "the CLI's
  estimate"; it is not your bill on a subscription.

## Usage limits (`limits`)

You can set per-work limits in the configuration (off by default):

```yaml
limits:
  calls_per_work: 60          # model calls (retries included)
  tokens_per_work: 2000000    # input + output tokens
```

- At 80% of a limit, a warning is printed at the start of every round.
- When a limit is reached, the panel **does not make the next call**: that step counts as failed, the job stops and
  `kota_asildi` is written to the log. To go on, raise the limit or use
  `theaipanel continue <work> --over-limit` for this run only.
- Parallel reviewers are checked at the same time, so a round can exceed a limit by a few calls.

## When sharing

If the provider address is overridden, `gunluk.jsonl`, `kullanim.jsonl` and `round.json` contain that host name
(e.g. an internal company gateway). Keep this in mind before sharing a work folder.
