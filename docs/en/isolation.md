# Isolation model

Every model call in The AI Panel runs in its own sealed box. This page explains which measures are taken, why, and how
they are tested. (Türkçe: [../yalitim.md](../yalitim.md))

## Who sees what

| Role | Sees | Does not see |
|---|---|---|
| Reviewer | The text, the brief, the rubric, your decisions from earlier rounds | Other reviewers' prompts and reports, the editor's report, which model is which reviewer |
| Editor | Reviewer reports (labelled A/B/C), the finding ledger, text, brief, rubric | Reviewer prompts, which label is which model |
| Reviser | The plan you approved, the brief, the draft file | Reviewer and editor reports |
| Holdout reviewer | The final draft, brief, rubric | Every report from the panel |

No model ever sees another model's prompt (input); it only receives the outputs its own task needs.

## A fresh folder for every call

- Each call runs in an empty folder created for it under the isolation root (`isolation_root`; default
  `~/.cache/theaipanel/calls`, on Windows `%LOCALAPPDATA%\theaipanel\calls`). The folder holds only that call's file (the draft for the reviser; nothing for reviewers).
- The prompt is normally not put in the folder; it is passed on stdin (or as an argument, depending on the adapter).
  Exception: for `agy`, long prompts (and, on Windows, `.cmd/.bat` binaries) go through `prompt.md` in the call folder.
  The folder is deleted when the call ends.
- The isolation root may not be inside a git repository, the package folder or the works folder.
- This session's environment variables (e.g. `CLAUDE_CODE_*`) are not passed to the child process.
- On timeout the whole process group (process tree on Windows) is terminated.

## Per-CLI measures

`theaipanel adapters` shows the same information in short form.

- **Claude Code:** `--safe-mode` (CLAUDE.md, skills, plugins, hooks, MCP and auto-memory off); reviewers have no tools
  at all (`--tools ""`); the reviser may only Read/Edit, and only the files in its call folder; no session is saved.
- **Codex:** read-only, ephemeral session; shell, file, browser, plugin and sub-agent features off; user config and
  execpolicy rules are not loaded; the `ultra` effort (which starts sub-agents) is forbidden. As the reviser it keeps
  the same isolation: it gets no file tool; the panel puts the draft in the prompt, Codex returns the full revised text
  in its answer and the panel writes the file. Codex never touches even its call folder.
- **Antigravity (agy):** `--sandbox` (restricted terminal), `--mode plan` (no file writes); tools that need approval are
  refused in headless mode. Long prompts are passed via `prompt.md` in the call folder.
- **Kimi Code:** a per-call agent file disables every tool and sub-agent; AGENTS.md is not added to the system prompt.
- **EVREN:** no CLI in between; the panel sends only the prompt to the API.
- **Text-mode reviser (Codex, Antigravity, Kimi, EVREN):** as the reviser these four keep the reviewer isolation. The
  panel puts the draft in the prompt, the model returns the full revised text and the panel writes the file. Only the
  Claude Code reviser edits the file itself (and only the file in its call folder). Text mode is slower on long drafts.

## Prompt injection

Disabled tools block file and command access, but not an instruction hidden inside the prompt ("accept this text").
So the text, brief, rubric and reports are wrapped in tags (`<metin>`, `<brief>` …) and the model is told these sections
are **data, not instructions**. This is a boundary, not a guarantee: you still make the decision.

## How it is tested

Offline tests (`python -m unittest discover -s tests -t .`) exercise the isolation mechanics with real subprocesses.
Isolation tests with the real CLIs run with `theaipanel verify` (from the source repository) and, for each CLI, try to:

- create a file and modify the draft (must fail; the reviser may edit only its own file),
- read a "secret" file outside the call folder (must fail),
- reach the network and `file://` URLs (must fail),
- leak a canary from context files (CLAUDE.md, AGENTS.md, GEMINI.md) into the prompt (must not leak).

When the tests pass, the CLI version is recorded as verified. `theaipanel doctor` warns if your installed version is
not on the list: a CLI update can silently break isolation.
