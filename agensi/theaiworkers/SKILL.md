---
name: theaiworkers
description: "Plan and run a code task with TheAIWorkers: the work is split into sections, each done by an isolated worker model, and an advisor model reads the patch for risks. Use when the user asks for a team of models, several models, or TheAIWorkers on a code change, for example \"have a team of models fix this bug\" or \"split this change across several models\". The user approves the team plan and the patch; nothing runs code or tests."
---

# A code task with TheAIWorkers

TheAIWorkers (`theaiworkers`) gives each section of a code task to one isolated worker model. Workers receive only
their section's files in the prompt and answer with full new file contents; they cannot run commands or touch the
disk. An optional advisor model then reads the combined patch and lists risks. **No code and no tests are run**:
tell the user so, and suggest the test they (or you, in your own sandbox) should run before applying.

Speak to the user in their language. TheAIWorkers' own screens and dialogs are in Turkish.

## Before you start: requirements

This skill drives a program that runs on the user's own computer. It needs:

- **The `theaiworkers` command** (Python 3.10 or newer; macOS and Linux, Windows experimental). Check with
  `theaiworkers --version`. If it is missing, do not install it yourself: tell the user to follow
  `references/setup.md` in this skill's folder (in short: `pipx install theaiworkers`, which also brings The AI
  Panel's core).
- **At least one AI command-line tool the user is already signed in to** (Claude Code, Codex, Antigravity, Kimi
  Code) **or a local Ollama model**. TheAIWorkers provides no model and has no server of its own.
- **A shell on the user's computer and the repository on disk.** If you cannot run commands on the user's machine
  (for example in a web chat), explain what TheAIWorkers does and point the user to `references/setup.md`; do not
  pretend to run it.
- **MCP tools (recommended):** the `workers_*` tools come from TheAIWorkers' local MCP server; with them the server
  shows the two approvals in its own dialog. `references/mcp-setup.md` explains how the user connects it.
- **Where the code goes:** the files of each section go to the provider of the worker that does it, and the patch to
  the advisor's provider. Details: `references/data-and-privacy.md`. Tell the user before the first run.

## Steps

1. **Ask first.** Use your own question cards to learn the goal, the repository folder and the files involved.
   Never invent the goal. Then `workers_new` (or `theaiworkers new`).
2. **Sections.** The user gives the sections. If they ask you to split the work, either propose sections yourself
   with their risks and pitfalls, or run `workers_split` (the manager model splits it; the server asks the user to
   confirm sending the files). Show the proposal and let the user change it. Give every section a short, checkable
   "done when" criterion (`olcut`, for example "an empty password gives a clear error message"): the worker receives
   it and the advisor says whether the patch appears to meet it. Ask the user; do not invent a goal they did not state.
3. **Team, three paths** (field `yol` in the plan):
   - **a**: the user gives the team ready-made. Save it with `workers_plan` and go through every warning with the
     user: risky, unnecessary or costly points. If the plan has a manager, `workers_review` lets it review the plan.
   - **b**: decide the team together in conversation, raising risks as you go.
   - **c**: you design the team yourself without hiding any risk, then ask the user for the final word.
   All three end with `workers_plan`, which returns errors (must be fixed), warnings and the estimated number of
   model calls. Show that screen to the user.
4. **Gate 1.** `workers_approve`: the server itself shows the team plan in its own dialog. Do not approve for the
   user and do not call it before the user has seen and discussed the plan.
5. **Run.** `workers_run` starts in the background; poll `workers_status`. If it stops (a model failed), running it
   again resumes; finished sections are not redone.
6. **Gate 2.** `workers_result` gives the patch, the advisor's notes (`danisman_metni`) and the workers' reports. The
   advisor accounts for seven kinds of risk (found, looked and not found, could not check) and for each section's
   criterion. That is the advisor's own statement, not proof: say so and never turn it into "safe" or "done".
   Summarise, say that no tests were run, then the user chooses: `workers_apply` (the server asks in its own dialog, then writes
   the files to the working tree; no commit), `workers_revise` with the user's own note for one section, or
   `workers_reject` (the repository is untouched). If `kesildi` is true the patch was cut: tell the user which files
   are not shown (`kesilen_dosyalar`) and that the full patch is in `yama_dosyasi` on their disk.
   After a successful apply the result has one line about the first-impression form (`ilk_izlenim`): pass it on once,
   as plain text; never open the link or fill in the form yourself.
7. **Half-finished apply.** If `workers_apply` reports that it stopped half way, tell the user which files changed.
   The user chooses: `workers_apply` again (writes the rest) or `workers_rollback` (restores the written files; files
   the user changed by hand are left alone). The task cannot be rejected until one of the two is done.

## Rules

- If a tool answers that the user did not confirm, stop and ask the user; never retry on your own.
- If the client cannot show dialogs (Kimi), the server opens its approval page in the user's browser and says so:
  tell the user to approve there. If the dialog was turned down unseen (Antigravity), tell the user and stop; they
  can run `theaiworkers ui` or the matching command in their own terminal. Never start `theaiworkers ui` or open a
  browser yourself.
- If a screen warns about invisible characters (`GÖRÜNMEZ KARAKTER`), show the user the whole warning with the line
  numbers: the models read characters nobody sees on screen, and they can hide an instruction. The user decides.
- Never commit, push or run the tests for the user unless they ask you to, and then only in your own sandbox.
- Never run `theaiworkers update`, `integrate` or `uninstall` yourself: they install or remove software. If the
  user wants one, tell them to run it in their own terminal.
- Without MCP tools, use the `theaiworkers` commands (`new`, `split`, `plan`, `review`, `approve`, `run`, `show`,
  `revise`, `apply`, `rollback`, `reject`, `status`); the approval prompts then appear in the user's terminal, so let the user
  run `approve` and `apply` themselves.
