# Agensi submit form for TheAIWorkers: what to put in each field

Same form as The AI Panel's (see `FORM.md`). Field by field, in the order the form shows them. Where Agensi's
autofill is fine, it says "keep". Upload `build/agensi/theaiworkers.zip`.

## Version

`1.0` (keep).

## Step 1: Skill ZIP

`theaiworkers.zip`.

## Step 2: Skill details

**Skill logo:** `plugin-workers/assets/icon.png` (512×512).

**Screenshots (optional):** leave empty for now. TheAIWorkers has no screenshots yet; the demo below shows the flow.

**Skill Name** (30/60):

```
TheAIWorkers: Multi-Model Code Team
```

**Summary** (under 300):

```
Split a code change into sections, give each to an isolated AI worker, and get one patch with an advisor's risk notes. You approve the team plan before anything runs and the patch before anything is written. Runs on your computer with the AI tools you already use.
```

**What it does** (five items):

```
Asks for the goal and the files, then helps you split the change into sections with their risks
```
```
Shows the team plan (workers, advisor, estimated model calls) for your approval before any code is sent
```
```
Gives each section to an isolated worker that only sees that section's files and cannot run commands
```
```
Returns one patch with an advisor model's risk notes and the test you should run, without running anything
```
```
Writes to your repository only the exact patch you approved, and can roll back a half-finished apply
```

**Who it's for:** check the suggestions. Good cards: developers who want a second and third model on a change;
maintainers who want every change reviewed for risk before it lands; people who already pay for several AI tools
and want them to work together. Replace any line that promises "bug-free" or "tested" code.

**Full Description** (replace all of it):

```
TheAIWorkers turns your agent into the lead of a small team of AI models that runs on your own computer. You describe a code change and name the files. The work is split into sections, each section goes to one isolated worker model, and an optional advisor model reads the combined patch and lists its risks. It is the sister tool of The AI Panel and shares its core.

## Two approvals, both yours
Gate 1: the team plan (sections, workers, advisor, what each one does, risks, estimated number of model calls). Gate 2: the patch with the advisor's notes. You apply it, have one section redone with your own note, or reject it. With the optional local MCP server, TheAIWorkers asks you itself, in a dialog the agent cannot answer. An approval is tied to what you saw: if the plan, the files or the patch change afterwards, nothing happens.

## Nothing runs, nothing is committed
Workers cannot use tools or touch the disk: they see only their section's files and answer with the full new contents. No code and no tests are run; you get the suggested test to run yourself. Nothing is committed or pushed. Your repository is written only at Gate 2, and only with the patch you approved.

## Privacy
TheAIWorkers has no server of its own and collects nothing. Each section's files go only to the provider of the worker that does it (Anthropic, OpenAI, Google or Moonshot AI, with your own subscriptions), the patch to the advisor's provider. With local Ollama models, the code never leaves your computer. Files that may hold secrets (.env, keys, credentials) are never sent to any model.

## Use cases
- A bug fix plus its test, done by two different models.
- A refactor split across files, with a security-minded advisor reading the result.
- Comparing how another model would write a change before you apply it.

## Known limitations
- Version 0.1: sections run one after another, and a worker sees only its own section's files.
- Its own messages and dialogs are in Turkish for now; your agent explains everything in your language.
- Each run calls real models and uses your subscription quota.
- The `theaiworkers` program must be installed on your computer; this skill does not include it.

## Credits and licence
TheAIWorkers is open source under the MIT licence. This is its official agent skill, published by the project's author. The program is published on PyPI as `theaiworkers`. Brand names only say which tools it supports; the project is not affiliated with those companies.
```

**Technical details** (under 1500):

```
The skill drives the `theaiworkers` command-line program (Python 3.10+, macOS and Linux, Windows experimental), installed with `pipx install theaiworkers`, which also installs The AI Panel's core. The program calls the AI command-line tools the user is already signed in to (Claude Code, Codex, Antigravity, Kimi Code) or local Ollama models; it does not call model APIs itself and has no server.

Each task is a folder under ~/theaiworkers-gorevler with the plan, the approvals, base and candidate files, the patch (sonuc.patch), a hash-chained log and the usage record. Paths must stay inside the repository; .git, symlinks and likely-secret files are refused.

Two ways to run: the local MCP server (`theaiworkers mcp`, stdio, nothing hosted) with the workers_* tools, which shows both approvals in its own dialog, or plain commands (new, split, plan, approve, run, show, revise, apply, rollback, reject, status).

Package contents: SKILL.md; references/setup.md, references/mcp-setup.md, references/data-and-privacy.md; templates/ with ready-made MCP entries; README.md; LICENSE (MIT).
```

## Step 3: See it in action (demo)

Clear any suggested demo and paste these. The patch, reports and risk note come from a real run of TheAIWorkers'
flow with scripted demo workers (no model was called) on a two-file example repository.

**The request:**

```
Have a team of models make the login refuse empty passwords, with a test. The files are src/login.py and tests/test_login.py.
```

**The result:**

````
## The patch is ready for your decision (Gate 2)

You approved the team plan at Gate 1: two sections (B1 login check, B2 test), one worker for both, and an advisor reading for security. The run is finished. **No code and no tests were run, and your repository has not changed yet.**

### The patch
```diff
--- a/src/login.py
+++ b/src/login.py
@@ -1,4 +1,4 @@
 def check(user, password):
     if not password:
-        return "guest"
+        raise ValueError("empty password")
     return verify(user, password)
--- a/tests/test_login.py
+++ b/tests/test_login.py
@@ -1 +1,9 @@
 import unittest
+
+from src.login import check
+
+
+class TestEmptyPassword(unittest.TestCase):
+    def test_empty_password_is_refused(self):
+        with self.assertRaises(ValueError):
+            check("ada", "")
```

### Workers' reports
- **B1:** An empty password now raises ValueError instead of logging in as guest.
- **B2:** Added a test for the empty password.

### Advisor's risk notes
| File | Type | Severity | Note |
|---|---|---|---|
| src/login.py | bug | medium | Older clients that relied on an empty password meaning guest will now get an error. |

Advisor's summary: small, focused change; one compatibility risk.

**Before you apply, run:** `python -m unittest tests.test_login`

**What do you want to do: apply the patch, have one section redone with your note, or reject it?** If you apply, TheAIWorkers will ask you once more in its own dialog, then write the two files (no commit).
````

## Step 4: Compatibility

**Compatibility Note:**

```
Needs the free theaiworkers program on your computer (pipx install theaiworkers) and an agent that can run shell commands, such as Claude Code, Codex CLI, Gemini/Antigravity or Kimi Code. Tested with Claude Code, Codex, Antigravity and Kimi Code.
```

## Step 5: Pricing

**Free** (keep).

## Permissions

**Requires** (remove anything auto-filled like "Only MCP"; add these one by one):

- `Python 3.10+`
- `theaiworkers CLI (pipx install theaiworkers)`
- `Claude Code, Codex, Antigravity, Kimi Code or Ollama`
- `git repository on disk`

**Optional:**

- `theaiworkers MCP server (local, stdio)`

**Note for buyers** (under 300):

```
Install the program first: pipx install theaiworkers, then theaiworkers doctor. macOS and Linux; Windows is experimental. Its messages are in Turkish; your agent explains them in your language. No code or tests are run: run the suggested test yourself before applying.
```

**Tools Used:** tick **Terminal / Shell**, keep **Read Files** and **Write Files**, keep **Network Access**. Leave
Browser and Environment Variables off.

**Needs access to:** leave empty. **Other tool:** leave empty.

**File Scopes:**

- `theaiworkers-gorevler/**`
- `the repository you name (only at Gate 2)`

If the field only accepts paths, keep the first line only and say the second in Notes.

**Notes:**

```
Terminal: runs the theaiworkers command. Read files: only the files you name in the repository; likely-secret files are never read. Write files: task records under ~/theaiworkers-gorevler, and your repository only when you approve the patch at Gate 2. Network: the skill makes no network calls; the program sends each section's files only to the AI tools you choose, or to nothing with local Ollama models.
```

## Tags, Categories, Usecases / Extra Details / FAQ

**Categories:** primary **Development** (or Coding, whichever the form has), then Productivity.

**Tags:** `code-review`, `multi-model`, `refactoring`, `bug-fix`, `developer-tools`, `productivity`.

**FAQ** (add these; replace any auto-filled answer that says it runs tests, uses APIs or hosts anything):

**Does my code go to Agensi or to the author?** No. TheAIWorkers has no server. Each section's files go only to the
AI tool you choose for that section, and with local Ollama models they never leave your computer.

**Does it run my code or my tests?** No. Workers cannot run commands. You get a suggested test to run yourself
before applying.

**Can it change my repository without asking?** No. It writes only at Gate 2, only the exact patch you approved, and
never commits or pushes.

**Do I need The AI Panel too?** Its core is installed automatically with `pipx install theaiworkers`; TheAIWorkers
uses it to call the AI tools. You do not need to use the panel's text reviews.

## Creator profile

Nothing to change. Optionally pin it next to The AI Panel.
