# Agensi listing: The AI Panel (free)

Text to paste into Agensi's listing form and creator profile. Plain text only: Agensi listings may not contain links
to any other site, so none of the fields below has a URL. The GitHub repository goes only in the creator profile's
GitHub field.

Package to upload: `build/agensi/theaipanel.zip` (one top-level folder `theaipanel/` with `SKILL.md` at its root).

---

## Name

The AI Panel: multi-model text review

(Slug-style alternative if the form wants one: `theaipanel`)

## Price

Free

## Short summary (one line)

Have several AI models review your draft independently, merge their findings, and choose which fixes go to the reviser.

## Description

The AI Panel turns your agent into the operator of a reviewer panel that runs on your own computer. You give it a
draft (a report, README, guide, article or thesis chapter); it sends the draft to several AI models that review it in
isolation, has an editor model merge their findings into a numbered plan, and stops at a decision gate. You accept or
reject each item, and a reviser model works from the items you accepted. The reviser may change more than that, so
before final acceptance you can compare the first text with the final draft and edit it. Rounds repeat until the
text is accepted.

What the skill does:

1. Checks the panel's setup and tells you, before anything is sent, which AI providers will receive your text.
2. Opens a review work for your draft and fills in the brief (purpose, reader, quality bar) with your own answers.
3. Runs a review round and summarises every finding for you, item by item, with its severity and the proposed fix.
4. Records your decision on each item exactly as you gave it, then runs the next round.
5. Shows which model found what (findings, accepted, rejected), from the work's own records, with no extra model calls.

The decision gate is always yours. The agent never accepts, rejects or edits a plan item on its own, never treats
silence as a decision, and never gives final acceptance for you. With the optional MCP server, the panel asks you
itself, in a dialog the agent cannot answer.

Privacy: the panel has no server of its own and collects nothing. Your text goes only to the providers of the AI
command-line tools you choose for the roles, with your own subscriptions. If every role uses a local Ollama model,
the text never leaves your computer.

## Requirements

- The free, open source `theaipanel` command, installed on your computer with `pipx install theaipanel` (Python
  3.10 or newer; macOS and Linux, Windows experimental). This skill does not include the program; setup steps are in
  the package.
- At least one AI command-line tool you are already signed in to (Claude Code, Codex, Antigravity or Kimi Code) or a
  local model in Ollama. The panel provides no model.
- An agent that can run commands on your computer (for example Claude Code, Codex, Antigravity or Kimi Code). In a
  web chat without a shell, the skill can only explain the setup.
- Optional: the panel's local MCP server (`theaipanel mcp`). Agensi does not host it; the package includes
  ready-made configuration entries and setup steps.

## Limitations

- The panel's own messages, reports, dialogs and web interface are in Turkish for now. Your agent explains everything
  to you in your own language, and command names are English.
- Review rounds call real models and use your subscription quota.
- Kimi Code and the Kimi desktop app cannot show the panel's dialogs; there the gate page opens in your browser.

## Credits and licence

The AI Panel is open source under the MIT licence. This skill is its official agent skill, published here by the
author of the project. The program itself is published on PyPI as `theaipanel`. Brand names only say which tools the
panel supports; the project is not affiliated with those companies.

## Suggested category and tags

- Category: writing, documentation or code review (whichever Agensi category is closest to "writing and editing")
- Tags: review, editing, writing, multi-model, proofreading, documentation, local-first

## FAQ (if the form has one)

**Does my text go to Agensi or to the panel's author?** No. The panel has no server. The text goes only to the
providers of the tools you configure, or stays on your computer with local models.

**Do I need a paid AI subscription?** You need at least one tool the panel can call. A local Ollama model works with
no subscription. `theaipanel init --fake` shows the whole flow with a demo reviewer that calls no model.

**Is the program free?** Yes. The panel and this skill are free; the panel is MIT licensed.

---

# Creator profile

## Display name / handle

Ahmopasha

## Bio

I build The AI Panel, an open source, local-first reviewer panel: several AI models review a text independently,
and the author decides what changes. My red lines are simple: the core stays free and MIT licensed, the decision stays
with the user, and the panel has no server of its own.

## Links

- GitHub: the repository Ahmopasha/theaipanel (the profile's GitHub field is the only place for it)
- LinkedIn: optional, your choice

## Pinned "Start here" skill

The AI Panel: multi-model text review
