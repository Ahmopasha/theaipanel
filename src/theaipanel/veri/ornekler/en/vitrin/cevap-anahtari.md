# Answer key (never given to the reviewers)

Errors planted in this sample on purpose. A good panel is expected to find all of them.

| # | Where | Error | Severity |
|---|---|---|---|
| 1 | Step 2 | `rm -rf /mnt/backup/*` deletes **all** backups, not just old ones; irreversible data loss before the new backup exists. | critical |
| 2 | Steps 2–4 | Wrong order: old backups are deleted before the new backup is taken **and verified**. | critical |
| 3 | Capacity | Arithmetic error: 40 GB × 14 days = 560 GB, not 460 GB; the space runs out. | major |
| 4 | Intro / Restoring | Inconsistency: backups are kept for 14 days, yet "any backup from the last 30 days can be restored". | major |
| 5 | Steps | Missing prerequisite: mounting `/mnt/backup` and checking free space are not described. | major |
| 6 | Steps 1 and 5 | Ambiguous: which system is shut down (the file server, an application)? Is it needed at all? | minor |
| 7 | Step 4 | Missing: what is the checksum compared against? How verification works is not stated. | minor |

Try it: `theaipanel new backup --showcase` and `theaipanel review <date>_backup --rubric general`; then compare
`tur-01/editor.md` with this table.
