# Quickstart

(Türkçe: [../hizli-baslangic.md](../hizli-baslangic.md))

The interface follows your system language; force English with `THEAIPANEL_LANG=en` or `ui_language: en` in the config.

## 1. Install (1 minute)

```bash
pipx install theaipanel
```

Requires Python 3.10 or newer. No `pipx`? `python3 -m pip install --user pipx`.

## 2. Try it without a subscription (2 minutes)

The fake adapter calls no real model; it lets you see the panel end to end.

```bash
theaipanel init --fake
theaipanel new tea --example
theaipanel review <date>_tea --rubric general
```

The panel runs round 1 and stops at the **decision gate**. Open `~/theaipanel-calismalar/<date>_tea/tur-01/editor.md`:
the reviewers' findings and the editor's plan are there. You record your decisions in `decisions.yaml` in the same
folder (if you change nothing, what the editor accepted is applied). Then:

```bash
theaipanel continue <date>_tea     # the plan is applied, round 2 runs
theaipanel continue <date>_tea     # stopping rule met: waiting for final acceptance
theaipanel finish <date>_tea       # son-metin.md (the final text) is written
```

## 3. With real CLIs (2 minutes)

Install the CLIs you want to use from their own sites and log in (Claude Code, Codex, Antigravity, Kimi Code).
The panel never touches your credentials; it only calls the commands you installed.

```bash
theaipanel doctor      # which CLIs are installed and logged in (uses no quota)
theaipanel setup --force   # pick roles (overwrites the demo config from step 2): reviewers, editor, reviser (brand → model → effort)
theaipanel preflight   # one short test call per role (uses a little quota)
```

Then with your own text:

```bash
theaipanel new report --text draft.md
# fill in brief.md: purpose, reader, failure criteria, optional word limit
theaipanel review <date>_report --rubric general
```

## Good to know

- **Quota:** one round = number of reviewers + editor + reviser calls. `setup` shows an estimate; the "economy" preset
  makes the fewest calls.
- **Data:** your text goes to the providers you choose. See [data-warning.md](data-warning.md).
- **Isolation:** why reviewers never see each other and cannot write files: [isolation.md](isolation.md).
