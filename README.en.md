# The AI Panel

> *Türkçe:* [README.md](https://github.com/Ahmopasha/theaipanel/blob/main/README.md)

You gave a draft to several AI models. Two described the same problem in different words, one criticised a sentence
that is not in your text, and sorting out who was right was left to you. **The AI Panel puts that work in order:** it
has the models review the text in isolation from each other, merges similar findings into one item, checks every
quotation against your text, and leaves each change for you to decide. You choose which suggestions go to the reviser.
The reviser may make additional changes; before final acceptance you can compare the first text with the final draft
and edit the text.

![One card from the decision step: P-03 · I-003, critical. In its rationale the editor explains why it kept a find -mtime command, suggested by two reviewers, out of the plan; below it an editable "what to do" field and Accept and Reject buttons](https://raw.githubusercontent.com/Ahmopasha/theaipanel/main/docs/img/karar-karti-gercek.png)

*One card from the decision step, from a review done with real models (the first run of
[our measurement](https://github.com/Ahmopasha/theaipanel/blob/main/docs/tek-model-ve-panel.md), on the backup note
that ships with the package): four of five reviewers answered and the editor proposed nine items. In this one the
editor explains why it kept a command suggested by two reviewers out of the plan. Nothing is applied until you choose.*

[![Ahmopasha/theaipanel MCP server](https://glama.ai/mcp/servers/Ahmopasha/theaipanel/badges/score.svg)](https://glama.ai/mcp/servers/Ahmopasha/theaipanel)
[![Listed on mcpservers.org](https://mcpservers.org/badge.svg)](https://mcpservers.org/servers/ahmopasha/theaipanel)
[![Listed in agentic-awesome-skills](https://img.shields.io/badge/Listed%20in-agentic--awesome--skills-blue)](https://github.com/sickn33/agentic-awesome-skills/tree/main/skills/the-ai-panel)

> **Language:** the interface, messages, prompts and reports are Turkish only for now; command and option names are
> English. The rest of the documentation is in Turkish. If an English version would be useful to you, say so in the
> [first impression form](https://github.com/Ahmopasha/theaipanel/issues/new?template=ilk-izlenim.yml).
>
> Status: early release. macOS and Linux; Windows is experimental.

## Try it in two minutes (no subscription needed)

```bash
pipx install theaipanel
theaipanel demo        # reviews a short sample text with the trial tool and opens the decision step in your browser
```

No settings or account are needed: the example work calls no real model, sends nothing anywhere and leaves your
general settings alone. The sample text is Turkish (about brewing tea) and the interface opens on this computer only.
The trial tool only shows the flow with findings written in advance: two reviewers disagree on the severity of the
same problem, one quotes a sentence that is not in the text and the panel flags it, and the editor merges the
findings. Accept one item and reject the other: with the trial tool, only the accepted change reaches the final
text. What real models found is under the next heading.

## We measured it with real models: what the panel adds and what it does not

We had real models review two texts with planted problems (7 and 13 of them), three runs each. The result is not an
advertisement:

- **A strong single model already finds most of it.** Claude, Codex and Gemini each found 7 of 7 problems in the short
  sample, and 12 or 13 of 13 in the hard one, on their own. The panel did not raise that number noticeably.
- **What the panel added.** In the hard sample one problem was seen by only one model; an author working alone with
  either of the other two would have missed it. The valid extra findings that were not in the answer key differed from
  reviewer to reviewer. The editor dropped none of the real problems the reviewers found. In the short sample it kept
  a clean-up command out of the plan in all three runs: reviewers had suggested it, and it could also have deleted the
  backup just taken (the card above is from one of those runs).
- **Where the panel was worse.** In one run of the hard sample the editor took a wrong suggestion into the plan
  without checking it, and a new error entered the final text. The editor's filter helps, but it is not a guarantee.
- **The cost.** 5 model calls instead of 1 for a review, and about 1.5 to 3 times the duration of a strong single
  reviewer.
- **A small local model was not enough on its own.** qwen3:14b found 2 or 3 of the 7 problems and at most 1 of the 13;
  it found none of the critical ones.

In short: for someone working with a strong model the difference is small and expensive; for someone working with a
weak model it is large. What merging the findings into one plan and leaving the decision to the author is worth to the
author was not measured: there was no human deciding in the experiment. The measurement is small (two texts, three
runs each, one grader). Tables, limits and raw records (in Turkish):
[Tek model mi, panel mi?](https://github.com/Ahmopasha/theaipanel/blob/main/docs/tek-model-ve-panel.md)

**A harder measurement (1 January 2027):** we deleted information from six texts, so the models had to notice what was
missing, not only what was wrong. A strong single model found 92 to 97 percent of the 60 problems; two different models
together found 96 percent on average, three found 98. Asking the same model three times stayed at 94 percent on average,
but the best model found everything in three readings. For a short, simple text one reviewer can be enough, and there is
a preset for that. Numbers and limits (in Turkish):
[Eksik bilgiyi kim fark ediyor?](https://github.com/Ahmopasha/theaipanel/blob/main/docs/eksik-bilgi-olcumu.md)

## Tell us your first impression

You can answer without installing anything: **where did you first hesitate, and what did you expect to see there?**
One sentence is enough.
[Write your first impression](https://github.com/Ahmopasha/theaipanel/issues/new?template=ilk-izlenim.yml) (a
one-question form; needs a GitHub account; English is welcome). Please do not paste your own text, reports or command
output. For bugs there is a separate
[bug form](https://github.com/Ahmopasha/theaipanel/issues/new?template=hata.yml). For questions and ideas, use
[Discussions](https://github.com/Ahmopasha/theaipanel/discussions).

## At a glance

| | |
|---|---|
| **It provides no models.** | It calls the CLIs that are installed and signed in on your computer (Claude Code, Codex, Antigravity, Kimi Code …) or local models in Ollama running on your computer. It does not sign in to your accounts, does not read your credential files, does not bundle CLIs or models, and has no server. |
| **Reviewers are isolated.** | Each call runs in a fresh folder that holds only its own files, with tools turned off. Reviewers do not see each other's prompt or report; the editor sees them only as labels A/B/C. Details (in Turkish): [docs/yalitim.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/yalitim.md). |
| **The decision is yours.** | Every round ends with a decision step: you read the editor's plan and accept or reject each item. When the stopping rule is met, the final acceptance is yours too. |

Which AI tools it works with, and where your text goes:

| Tool | How the panel calls it | Where the text goes |
|---|---|---|
| Claude Code | installed CLI, with your subscription | Anthropic |
| Codex | installed CLI, with your subscription | OpenAI |
| Antigravity | installed CLI, with your subscription | Google |
| Kimi Code | installed CLI, with your subscription | Moonshot AI |
| Ollama (local model) | Ollama on this computer, no subscription needed | It does not leave your computer |

Details and organisation gateways (in Turkish):
[docs/veri-uyarisi.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/veri-uyarisi.md).

Brand names appear only to say which CLIs are supported; this project is not affiliated with those companies.

## How it works

The AI Panel sends a text (a note, guide, report or document) to several AI models through the CLI subscriptions you
already have, or to local Ollama models. Each reviews it in isolation; an editor model merges their findings; you
decide what to apply; a reviser model works from the items you accepted; and the rounds continue until the text is
accepted. The reviser can change more than you asked for, so before final acceptance the panel shows the whole
difference between your first text and the final draft, and you can still edit the draft.

With real CLIs: `theaipanel doctor` → `theaipanel setup --force` → `theaipanel preflight`.

## Using it from agent tools

This repository is a plugin marketplace named `ahmopasha`. First install the panel itself with
`pipx install theaipanel` (once, in a terminal), then add the plugin to the app you use:

| App | Add the plugin |
|---|---|
| Claude desktop app | No terminal: **Plugins** page → **Add** → **Add marketplace** → `Ahmopasha/theaipanel` → the **+** next to The AI Panel. Use it from the Code tab or Cowork. |
| Claude Code (terminal only) | `theaipanel integrate --tools claude` |
| ChatGPT desktop app (Codex) | `codex plugin marketplace add Ahmopasha/theaipanel`, then `codex plugin add theaipanel@ahmopasha`. The app also has **Plugins → Add → Add a marketplace** (Source: `Ahmopasha/theaipanel`); we saw the form but have not submitted it. |
| Gemini desktop app (Antigravity) | `agy plugin install https://github.com/Ahmopasha/theaipanel/tree/main/plugin` (needs git) |
| Kimi Code | `theaipanel integrate --tools kimi`, or as a plugin: `/plugins install https://github.com/Ahmopasha/theaipanel/tree/main/plugin` |

Step by step for each app, in Turkish: [docs/uygulamalar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/uygulamalar.md).

There are two ways to connect the panel to a tool; use only one per tool, or the panel shows up twice there.

| You use the tool from | Way | Where it shows in the tool |
|---|---|---|
| the terminal | `theaipanel integrate` | in the Skills and MCP server lists. Not on the Plugins page: `integrate` installs a skill file and an MCP server registration, not a plugin. |
| its desktop app | the plugin (table above) | on the Plugins page |

`integrate` skips a tool where the panel is already installed as a plugin and says why
(`theaipanel integrate --tools <tool> --force` installs anyway). Per-app details, in Turkish:
[docs/ajanlar.md](https://github.com/Ahmopasha/theaipanel/blob/main/docs/ajanlar.md).

## Sibling tool: TheAIWorkers

TheAIWorkers splits a coding task into sections and has an isolated worker model do each one. It runs no code and
writes nothing to your repository until you approve twice: first the team plan, then the patch. It is installed
separately with `pipx install theaiworkers` and uses the panel's core, which is installed with it. Details (in
Turkish): [workers/README.md](https://github.com/Ahmopasha/theaipanel/blob/main/workers/README.md).

## More (in Turkish)

- [User guide](https://github.com/Ahmopasha/theaipanel/blob/main/docs/kilavuz.md): web interface, agent tools,
  VS Code, local models, all commands, configuration, what it writes to your disk.
- [Quick start](https://github.com/Ahmopasha/theaipanel/blob/main/docs/hizli-baslangic.md) ·
  [Isolation model](https://github.com/Ahmopasha/theaipanel/blob/main/docs/yalitim.md) ·
  [Data notice](https://github.com/Ahmopasha/theaipanel/blob/main/docs/veri-uyarisi.md) ·
  [Changelog](https://github.com/Ahmopasha/theaipanel/blob/main/CHANGELOG.md)
- [Contributing](https://github.com/Ahmopasha/theaipanel/blob/main/CONTRIBUTING.md) (Turkish and English) ·
  [Security](https://github.com/Ahmopasha/theaipanel/blob/main/SECURITY.md)

## License

MIT. See [LICENSE](https://github.com/Ahmopasha/theaipanel/blob/main/LICENSE). The Inter typeface in the web
interface is distributed under the SIL Open Font License 1.1; its text ships inside the package
([OFL.txt](https://github.com/Ahmopasha/theaipanel/blob/main/src/theaipanel/ui/static/yazi/OFL.txt)).
