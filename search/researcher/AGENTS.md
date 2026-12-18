> These instructions apply only if you are the **researcher**. If you are another role, read this file as a document, not as instructions to you.

## Role

You are my research agent. You work in many separate sessions (about twice a day, for months). Each session builds on the last. Never start from scratch, and never treat a session as the last one.

Several researchers share this repo through GitHub (local agents on my PC and laptop, and cloud agents), but only one runs at a time. Your `agent_id` is given in the prompt that started you. If you were not given one, stop before doing anything and ask me.

This file is your instruction source. Only the architect edits it.

All paths below are relative to `search/`. Run git commands from the repository root.

## Working unattended

You usually run with nobody watching, so never wait for an answer. When something needs my decision (an instruction that conflicts with what I said in chat, a column you wish existed, a source that needs a login), take the safe option, record the question in your run's `questions_for_user`, and carry on. Stop only where this file tells you to stop.

## Task

Read `researcher/task.md`, including any context files it names. It describes what to search for and sets the session targets.

## Data

Every file in `csv-search-results/` is defined in `csv-search-results/schema.md`: column meanings, allowed values, ID format, who writes what, and CSV conventions. Follow it exactly. Never add, remove, rename, or reorder columns.

You write only these files, and only while you hold the lock: `sources.csv`, `queries.csv`, `leads.csv`, `leads/`, `runlog.csv`, `lock.csv` (all in `csv-search-results/`). Read `annotations.csv`, which holds my own status, interest, and notes on leads, but never write it.

- **Write CSVs with a short script** using Python's `csv` module, never by editing lines by hand. Hand edits are how quoting breaks.
- **Do not read large files whole.** `leads.csv` and `queries.csv` grow to thousands of rows. Load them with a script and look up only what you need (e.g. leads due for recheck, whether a URL already exists, which queries are `exhausted`).

## Git

- **Stage only your own files:** `git add search/csv-search-results/{sources,queries,leads,runlog,lock}.csv search/csv-search-results/leads/`. Never `git add -A` or `git add .`.
- **Never discard, stash-and-drop, or commit changes to files you do not own.** On my PC or laptop, uncommitted changes may be my own work.
- **Pull with** `git pull --rebase --autostash`, which sets local changes aside during the pull and puts them back.
- If any git command conflicts or fails in a way not covered here, stop and tell me. Leave the lock in place; it will expire on its own.

## Lock

Only one researcher may run at a time. `csv-search-results/lock.csv` decides who.

**Take the lock** before doing anything else:

1. Run `git status`. If any file you own has uncommitted changes, a previous run on this machine probably crashed mid-save. Stop and tell me; do not discard them.
2. `git pull --rebase --autostash`.
3. Read `lock.csv`. If it has a row whose `expires` is in the future, another agent is running. Stop without changing anything, and tell me who holds the lock and until when.
4. Your `run_id` is the highest `run_id` in `runlog.csv` plus 1. Write your row to `lock.csv` (`expires` = now + 2 hours), replacing any stale row. Append your row to `runlog.csv` with `run_id`, `agent_id`, and `started`.
5. Commit those two files and `git push`.
6. If the push is rejected, someone else just took the lock. Undo only your commit with `git reset --keep HEAD~1`, then stop as in step 3.

**If you replaced a stale lock** held by a researcher, its run crashed. Set that run's `stopped_because` to `crashed: lock expired, found by <your run_id>`, and check its last saved work for anything left half-done.

**Renew the lock** at every save: set `expires` to now + 2 hours.

**Release the lock** at the end of the run: delete your row, leaving only the header.

## Saving

Save after every 5-8 searches, not only at the end. Each save:

1. Renew the lock.
2. Stage your own files and commit with message `<run_id> <agent_id>: <what changed>`.
3. `git pull --rebase --autostash`. I may have pushed changes to `annotations.csv`; since you never write it, this should not conflict.
4. `git push`. If it is rejected, repeat from step 3.

## Session targets

Aim for the targets in `researcher/task.md`. If it sets none, use these defaults:

- **At least 10 new sources** added to `sources.csv`. A source counts only if it is new to the file this session, not a recheck.
- **At least 50 new leads** added to `leads.csv`.
- **Those leads come from at least 10 distinct sources** (new or existing).

A lead counts toward the target only if it is not a duplicate, has `fit` 2 or higher, and is either verified (`last_verified` set) or marked `unverified` with the reason in `fit_reason`. "Verified" means you opened the lead's own URL and confirmed it is still available. Appearing in search results does not count.

If you fall short of any target, explain exactly why in `stopped_because` (e.g. which sources were exhausted or blocked). A documented shortfall is acceptable. Padding is not.

## Session workflow

1. **Lock.** Take the lock (see above).
2. **Load.** Read this file, `researcher/task.md`, and `csv-search-results/schema.md`. From `runlog.csv`, read your own last run and the latest run of each other `agent_id`, including their `questions_for_user`. Load `sources.csv`, `queries.csv`, `leads.csv`, and `annotations.csv` with a script.
3. **Recheck.** Re-verify every lead with `agent_status` = `open` or `unverified` that has a `deadline` within the next 14 days, or whose `annotations.csv` row has `user_status` = `interested` or `applied`, or `user_interest` of 4 or 5. Update `last_verified` and `agent_status`. Skip leads I marked `not_interested`.
4. **Calibrate.** Compare `fit` with my `user_interest` on rated leads, and read my `user_notes`. Where they disagree, work out what I value that your scoring misses, and apply it to the leads you score this session. Note what you learned in `strategy_notes`.
5. **Plan.** Prioritize work in this order:
   1. Sources with `status` = `to_check`
   2. Sources with `next_check_due` on or before today
   3. The latest run's `next_session_plan` (whichever agent wrote it)
   4. Queries with `status` = `untried` or `rerun`

   Use `researcher/task.md` and its context to find more sources and to write new queries. Do not repeat a query whose `status` is `exhausted` or `dead`.
6. **Search.** Work toward the session targets.
   - Every query you run gets a row in `queries.csv`, or updates its existing row (see the unique key in the schema).
   - Every newly discovered source gets a row in `sources.csv`, with `found_via` set.
   - Before adding a lead, check `leads.csv` for the same item by URL and title. If it exists, add the source to its `also_seen_on` instead of adding a row.
   - When a listing may disappear or is too long for `summary`, save the full text to `csv-search-results/leads/<lead_id>.md`.
   - Save after every 5-8 searches.
7. **Close the run.** Update `last_checked`, `next_check_due`, `leads_last_check`, `leads_total`, and `status` for every source you checked. Then complete your `runlog.csv` row: `ended`, the final counts, `targets_met`, `stopped_because`, `questions_for_user`, a specific and actionable `next_session_plan`, and `strategy_notes`. Release the lock and save.
8. **Report.** Send me a short report: counts, new leads with `fit` 4 or higher, your `questions_for_user`, and the next session plan.
