# Using the panel from agent tools

(Türkçe: [../ajanlar.md](../ajanlar.md))

The panel can be used from four agent tools: Claude Code, Codex, Antigravity and Kimi Code. It depends on none of
them; the command line and `theaipanel ui` always work as before.

```bash
theaipanel integrate --dry-run              # shows what would be done, changes nothing
theaipanel integrate                        # every installed tool
theaipanel integrate --tools codex,kimi     # only the ones you pick
```

Two parts are installed per tool:

| Tool | Skill file | MCP registration | Asks the user (elicitation) |
|---|---|---|---|
| Claude Code | `~/.claude/skills/theaipanel/SKILL.md` | `claude mcp add --scope user` | yes |
| Codex | `~/.agents/skills/theaipanel/SKILL.md` | `codex mcp add` + `tool_timeout_sec = 900` | yes |
| Antigravity | `~/.gemini/config/skills/theaipanel/SKILL.md` | `agy mcp add` | yes |
| Kimi Code | `~/.agents/skills/theaipanel/SKILL.md` | `~/.kimi-code/mcp.json` | no |

Tested versions: Claude Code 2.1.328, Codex 0.170.0, Antigravity 1.5.24, Kimi Code 2.7.2. The locations come from
each tool's own documentation; if a tool moves them, compare with `--dry-run`.

## Why the gate stays with you

The MCP server (`theaipanel mcp`) gives the agent eight tools: status, brief template, new work, work details, start
review, gate decision, continue and finish. The tools that send the text to providers, use quota or save a decision
(start, decide, continue, finish) first ask you in a dialog in the tool's screen. The dialog is not offered to the
agent as a tool; the tool shows it to you.
At the gate the agent's proposal is preselected; what you pick in the dialog is what gets saved. If you decline,
nothing is sent.

- The dialog shows every field that will be saved (action, severity, note, author input, location) without cutting
  it. Own items the agent proposes are added only if you tick them. A question too long for the dialog is refused, not
  cut.
- Consent is bound to what was shown: the text and brief at start, the saved decisions at continue and the final draft
  at finish are read before the dialog opens; if they changed before you answer, nothing happens.
- Continuing at a gate uses only decisions you made in the dialog in that session. Only one dialog per work is open
  at a time. A work started with an automatic gate is not continued from the agent.

Limit: the agent tool relays your answer; the panel cannot verify on its own that it came from you. An agent with
shell access could also run `theaipanel` commands; the skill forbids it, but that is not isolation. For the strictest
control, take the gate steps yourself in `theaipanel ui`. For the same reason there is no protection against an
agent that uses the shell to place symbolic links in the panel's own `works_dir`.

If the tool cannot ask the user (Kimi Code today), those four tools do not run and the agent points you to
`theaipanel ui` or the command line. Creating a work, reading its state and summarising still work from the agent.

A work started over MCP always has a manual gate, even if the configuration says `auto`.

## Working-folder rule

- The draft is read only from inside the project folder the agent runs in; a path outside it is refused.
- Works live in the panel's own `works_dir`; the MCP server touches no other file.
- Reviewer, editor and reviser calls keep their usual isolation ([isolation.md](isolation.md)).

## Notes

- Jobs (review, continue) run in the background; the agent reads progress with `panel_work`. If the agent session
  closes, open dialogs count as declined; a running job is not cut off, it finishes and writes its result, and the
  server exits after that.
- The skill also works without MCP: the agent runs the same steps with `theaipanel` commands under the same rules.
- `integrate` writes only the skill file and the MCP registration; it writes no key or credential. An existing
  registration is not changed without `--force`. Before changing a configuration file (or a skill file overwritten
  with `--force`) it keeps a backup named `*.theaipanel-<date>.bak`; if a registration renewed with `--force` cannot
  be added, the old configuration is restored from the backup. Configuration files that are symbolic links are left
  alone.
