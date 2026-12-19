# Agensi submit form: what to put in each field

Field by field, in the order the form shows them. Where Agensi's autofill is fine, it says "keep".

## Version

`1.0` at first submission (keep). This is the listing's version, not the program's. Agensi raises it by itself when
a new ZIP is uploaded.

**Changelog (optional)**, for version `1.1` (uploaded 2026-12-19; only the package README changed, `SKILL.md` is the
same):

```
Corrected how the description explains the reviser. Earlier text said the reviser "applies only what you accepted"; in practice it can change more than the accepted items. The text now says that you choose which fixes go to the reviser, and that before final acceptance you can compare your first text with the final draft and edit it. The skill's instructions (SKILL.md) are unchanged.
```

## Step 1: Skill ZIP

`theaipanel.zip`: keep. ("SKILL.md found at SKILL.md" means Agensi read it.)

## Step 2: Skill details

**Skill logo:** `plugin/assets/icon.png` (already 512×512).

**Screenshots (optional):** `docs/img/web-karar-adimi.png` first (the gate screen), then `docs/img/web-calismalar.png`
and `docs/img/web-son-metin.png`. They show the Turkish web interface of a demo work; the Limitations text already
says the interface is Turkish.

**Skill Name** (replace "Theaipanel"; 38/60):

```
The AI Panel: Multi-Model Text Review
```

**Summary** (replace; under 300):

```
Have several AI models review your draft independently, merge their findings into one plan, and choose which fixes go to the reviser. Runs on your computer with the AI tools you already use.
```

**What it does** (replace the five suggestions with these five):

```
Checks your setup and tells you which AI providers will receive your text before anything is sent
```
```
Sends your draft to several AI reviewers that work in isolation and never see each other's reports
```
```
Summarises the editor's merged plan item by item, with each finding's severity and proposed fix
```
```
Records your accept or reject decision on every item and sends only accepted items to the reviser
```
```
Shows which model found what, from the work's own records, without calling any model
```

**Who it's for:** the suggestions are fine. Only change the second card's middle line, because "error-free" promises
too much:

```
Get your reports and guides checked from several angles before they reach clients
```

**Full Description** (replace all of it):

```
The AI Panel turns your agent into the operator of a reviewer panel that runs on your own computer. Give it a draft (a report, README, guide, article or thesis chapter): several AI models review it in isolation, an editor model merges their findings into a numbered plan, and the work stops at a decision gate. You accept or reject each item, and a reviser model works from the items you accepted. The reviser may change more than that, so before final acceptance you can compare the first text with the final draft and edit it. Rounds repeat until you accept the text.

## The decision is always yours
The agent never accepts, rejects or edits a plan item on its own, never treats silence as a decision, and never gives final acceptance for you. With the optional local MCP server, the panel asks you itself, in a dialog the agent cannot answer.

## Privacy
The panel has no server of its own and collects nothing. Your text goes only to the providers of the AI command-line tools you choose (Anthropic, OpenAI, Google or Moonshot AI), with your own subscriptions. If every role uses a local Ollama model, the text never leaves your computer.

## Use cases
- Polishing a thesis chapter for clarity and structure.
- Checking a business guide or client report before it goes out.
- Finding missing steps and unclear passages in a README.
- A last review of an important article before publishing.

## Known limitations
- The panel's own messages, reports and web interface are in Turkish for now; your agent explains everything in your language.
- Review rounds call real models and use your subscription quota.
- The `theaipanel` program must be installed on your computer; this skill does not include it.

## Credits and licence
The AI Panel is open source under the MIT licence. This is its official agent skill, published by the project's author. The program is published on PyPI as `theaipanel`. Brand names only say which tools the panel supports; the project is not affiliated with those companies.
```

**Technical details** (replace; under 1500):

```
The skill drives the `theaipanel` command-line program (Python 3.10+, macOS and Linux, Windows experimental), installed with `pipx install theaipanel`. The program calls the AI command-line tools the user is already signed in to (Claude Code, Codex, Antigravity, Kimi Code) or local Ollama models; it does not call model APIs itself and has no server.

Each work is a folder on the user's computer. The agent fills in `brief.md` with the user's answers and records the user's gate decisions in `decisions.yaml`; the panel writes the reviewers' and the editor's reports next to them.

Two ways to run: the panel's local MCP server (`theaipanel mcp`, stdio, nothing hosted), which asks the user itself in a dialog at every gate, or plain commands (`doctor`, `new`, `review --gate manual`, `continue`, `status`, `report`, `finish`).

Package contents: SKILL.md; references/setup.md (install and configure), references/mcp-setup.md (connect the MCP server to Claude Code, Codex, Antigravity, Kimi Code or another MCP client), references/data-and-privacy.md (where the text goes); templates/ with ready-made MCP entries; README.md; LICENSE (MIT).
```

## Step 3: See it in action (demo)

The suggested demo invents output ("I see your local models are connected", findings that do not exist). Press
**Clear suggested demo** and paste these. The findings, verdicts and counts come from a real run of the panel with its built-in demo reviewers
(`theaipanel init --fake`, which calls no model), on the showcase draft that ships with the panel.

**The request:**

```
Review my backup guide with the panel. I want it to be clear for new admins. Let's try it with the demo reviewers first.
```

**The result:**

```
## Round 1 is at your decision gate

I ran `theaipanel doctor` first: every role uses the panel's built-in demo reviewer, so nothing left your computer and no subscription was used. I opened a work for your guide, filled in `brief.md` with your goal (clear for new admins) and ran round 1 with `--gate manual`.

**Reviews:** 3 of 3 reviewers reported (A, B, C). The editor's verdict: major revision. The stopping rule is not met yet.

### Plan items (your decision is needed)

| Item | Severity | Finding | Proposed fix |
|---|---|---|---|
| P-01 · I-001 | major | The opening sentence does not tell the reader why the guide matters. Reviewers A and B found it; they disagreed on severity (minor / major) and the editor chose major. | Add a short clause to the first sentence that states the guide's purpose. |

### Rejected by the editor (you can still overrule)

| Item | Why |
|---|---|
| I-002 | Reviewer A quoted a sentence that is not in your draft ("...and gives every detail"). The panel flags quotes it cannot find, and the editor dropped the finding. |

### Who said what
| Reviewer | Verdict | Findings |
|---|---|---|
| A | minor revision | 2 (1 with a quote not in the draft) |
| B | minor revision | 1 |
| C | accept | 0 |

**What do you want to do with P-01 · I-001: accept, reject, or change the fix?** And do you want to keep the editor's rejection of I-002?

Nothing is applied until you answer. After your decision I will record it in `tur-01/decisions.yaml` and run round 2, where the reviser works from the items you accepted. Before final acceptance you will see the full difference between your first text and the final draft.
```

## Step 4: Compatibility

**Compatibility Note:**

```
Needs the free theaipanel program on your computer (pipx install theaipanel) and an agent that can run shell commands, such as Claude Code, Codex CLI, Gemini/Antigravity or Kimi Code. Tested with Claude Code, Codex, Antigravity and Kimi Code.
```

## Step 5: Pricing

**Free** (keep).

## Permissions

**Requires** (remove "Only MCP" and "Python"; add these one by one):

- `Python 3.10+`
- `theaipanel CLI (pipx install theaipanel)`
- `Claude Code, Codex, Antigravity, Kimi Code or Ollama`

**Optional:**

- `theaipanel MCP server (local, stdio)`

**Note for buyers** (under 300):

```
Install the program first: pipx install theaipanel, then theaipanel setup. macOS and Linux; Windows is experimental. The panel's messages are in Turkish; your agent explains them in your language.
```

**Tools Used:** tick **Terminal / Shell** (the skill runs `theaipanel` commands), keep **Read Files** and
**Write Files**, keep **Network Access**. Leave Browser and Environment Variables off.

**Needs access to:** leave empty. **Other tool:** leave empty (it asks for a website or domain).

**File Scopes:**

- `theaipanel-calismalar/**`

**Notes:**

```
Terminal: runs the theaipanel command (doctor, new, review, continue, status, report, finish). Read/write files: only inside the work folder the panel creates (the brief and the decision file) and the draft you name. Network: the skill itself makes no network calls; the theaipanel program sends your draft only to the AI tools you configure, or to nothing if all roles use local Ollama models.
```

## Tags, Categories, Usecases / Extra Details / FAQ

These are collapsed in the screenshots and auto-filled. Open each and check it. Good tags: `review`, `editing`,
`writing`, `multi-model`, `documentation`, `proofreading`. FAQ text is in `LISTING.md`. If any auto-filled text says
the panel uses APIs, hosts anything, or is "error-free", replace that sentence.
