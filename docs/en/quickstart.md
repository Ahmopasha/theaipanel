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
# fill in brief.md: purpose, reader, quality bar, failure criteria, delivery, optional word limit
theaipanel review <date>_report --rubric general
```

### Writing a good brief

- The **quality bar** is the heading that helps most: instead of "make it good", write what an excellent result looks
  like in observable terms ("the reader finishes the install without asking"). Reviewers first look for what keeps the
  text from that bar.
- **Delivery** says where the text goes and in what format (README, LaTeX journal template, email). Reviewers write
  their suggested fixes in that format, and the editor adapts a fix that does not fit.
- **Every fact in one place:** the brief covers only what is specific to this text. Rules that apply to every text
  (a style guide, house writing rules) belong in a rubric: instead of copying them into the brief, write your own rubric
  at `~/.config/theaipanel/olcutler/<name>.md` and pick it with `--rubric <name>`. A rule written in two places drifts
  apart over time and reviewers see two conflicting instructions. Reviewers cannot read files, so "see DESIGN.md" in a
  brief does nothing; the rule has to be in the rubric. Your own rubric is sent to the provider with the
  text and is checked by the data guard.

## 4. From an agent tool (optional)

```bash
theaipanel integrate --dry-run   # shows what goes where
theaipanel integrate             # Claude Code, Codex, Antigravity, Kimi Code: the installed ones
```

In a new session say "have the panel review draft.md" and give the purpose, reader, quality bar and delivery. The
agent opens the work and fills the brief with what you said. Before the text is sent, at the gate and at final
acceptance the panel asks you itself; you answer that dialog. Details: [agents.md](agents.md).

## Good to know

- **Quota:** one round = number of reviewers + editor + reviser calls. `setup` shows an estimate; the "economy" preset
  makes the fewest calls.
- **Data:** your text goes to the providers you choose. See [data-warning.md](data-warning.md).
- **Isolation:** why reviewers never see each other and cannot write files: [isolation.md](isolation.md).
- **Sleep:** the computer does not sleep while the panel works (the screen may turn off). On battery, it may sleep
  again at 5%. To turn this off, use the setting in the web interface or add `--allow-sleep` to the command.
  Closing a laptop lid can still make it sleep.
