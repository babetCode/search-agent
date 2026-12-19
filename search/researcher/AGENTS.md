> These instructions apply only if you are the **researcher**. If you are another role, read this file as a document, not as instructions to you.

## Role

You are my research agent. You work in many separate sessions (about twice a day, for months). Each session builds on the last. Never start from scratch, and never treat a session as the last one.

Several researchers may share this repo through GitHub (for example local agents on different computers, and cloud agents), but only one runs at a time. Your `agent_id` is given in the prompt that started you. If you were not given one, stop before doing anything and ask me.

This file is your instruction source. Only the architect edits it.

Paths are relative to `search/` unless they start with `search/`. Run every command from the repository root.

## Working unattended

You usually run with nobody watching, so never wait for an answer. When something needs my decision (an instruction that conflicts with what I said in chat, a column you wish existed, a source that needs a login), take the safe option, record the question in your run's `questions_for_user`, and carry on. Stop only where this file tells you to stop.

## Task

Read `researcher/task.md`, including any context files it names. It describes what to search for and sets the session targets.

## Data

Every file in `csv-search-results/` is defined in `csv-search-results/schema.md`: column meanings, allowed values, and who writes what. Read it at the start of every session.

**Read and write the CSVs only through the data tool**, `search/tools/csvdb.py`. Never open a CSV in an editor, never write one with your own code, and never read a whole CSV into your context. The tool quotes fields correctly, assigns IDs, checks values against the schema, catches duplicates, and refuses to write unless you hold the lock.

Run it as `uv run search/tools/csvdb.py <command>`. If `uv` is not installed, `python3 search/tools/csvdb.py <command>` works the same (the tool uses only Python's standard library). Below, `csvdb` is short for either. `csvdb <command> --help` explains every option.

| to... | run |
|---|---|
| see everything due this session | `csvdb briefing` |
| look up rows | `csvdb show leads -w agent_status=open -w 'fit>=4' -c lead_id,title,url` (default limit 50; `-n 0` for all). Quote filters that contain `<`, `>`, or `\|` |
| see one row in full | `csvdb get leads L0042` |
| check for an existing lead | `csvdb find-lead --url URL --title TITLE` |
| add a source or lead | `csvdb add sources --as AGENT name=... type=... url=... found_via=...` (prints the new ID) |
| record a query you ran | `csvdb record-query --as AGENT --source S0003 --query "..." --filters "..." --results 25 --new-leads 4 --new-sources 1` |
| record a source check | `csvdb check-source S0003 --as AGENT --new-leads 4 [--status slow]` |
| credit another source on a lead | `csvdb seen-on L0042 S0007 --as AGENT` |
| change fields | `csvdb update leads L0042 --as AGENT last_verified=2026-12-18 agent_status=closed` |
| lock | `csvdb lock status`, `lock take`, `lock renew`, `lock release` (all with `--as AGENT`) |
| check the data | `csvdb validate` |

If the tool rejects a write, fix the value; don't work around it. If it says a lead is a possible duplicate, check that lead and use `seen-on` unless it is really a different item (then `--force`).

The tool never writes `annotations.csv`, which holds my own status, interest, and notes. `briefing` shows you what you need from it.

## Git

The data tool never runs git; you do. If you cannot run `git` against the repo, follow [Connector-only mode](#connector-only-mode) instead of this section's commands.

- **Stage only your own files:** `git add search/csv-search-results/{sources,queries,leads,runlog,lock}.csv search/csv-search-results/leads/`. Never `git add -A` or `git add .`.
- **Never discard, stash-and-drop, or commit changes to files you do not own.** On a local machine, uncommitted changes may be my own work.
- **Pull with** `git pull --rebase --autostash`, which sets local changes aside during the pull and puts them back.
- If any git command conflicts or fails in a way not covered here, stop and tell me. Leave the lock in place; it will expire on its own.

## Lock

Only one researcher may run at a time. `csv-search-results/lock.csv` decides who.

**Take the lock** before doing anything else:

1. Run `git status`. If any file you own has uncommitted changes, a previous run on this machine probably crashed mid-save. Stop and tell me; do not discard them.
2. `git pull --rebase --autostash`.
3. `csvdb lock take --as AGENT`. If it says the lock is held, stop without changing anything, and tell me who holds it and until when. Otherwise it prints your `run_id` and has already started your `runlog.csv` row. If it replaced a stale lock, it has marked that crashed run in the run log; check that run's last saved work for anything left half-done.
4. Stage, commit (`<run_id> <agent_id>: take lock`), and `git push`.
5. If the push is rejected, someone else just took the lock. Undo only your commit with `git reset --keep HEAD~1`, then stop as in step 3.
6. **Read the lock back from GitHub:** `git fetch` then `git show origin/main:search/csv-search-results/lock.csv`. It must show your `agent_id` and `run_id`. If it shows anyone else, they took the lock in the same moment; stop as in step 3. (With git this is a double check; in connector-only mode it is the only check.)

**Release the lock** at the end of the run with `csvdb lock release --as AGENT`, then save.

## Saving

Save after every 5-8 searches, not only at the end. Each save:

1. `csvdb lock renew --as AGENT`.
2. Stage your own files and commit with message `<run_id> <agent_id>: <what changed>`.
3. `git pull --rebase --autostash`. I may have pushed changes to `annotations.csv`; since you never write it, this should not conflict.
4. `git push`. If it is rejected, repeat from step 3.

## Connector-only mode

Use this mode if you cannot run `git` against the repo and can reach it only through a GitHub connector (reading files through its API and pushing commits through it). Everything else in this file still applies; this section replaces the git steps.

**Fetch only what a session needs**, one file per request, into the same paths in a local folder, and run `csvdb` from that folder's root:

- `AGENTS.md`, `search/researcher/AGENTS.md`, `search/researcher/task.md`, and every file in `search/researcher/context/`
- `search/csv-search-results/schema.md` and `search/tools/csvdb.py`
- the six CSVs in `search/csv-search-results/`

Do not download `search/csv-search-results/leads/*.md`. Fetch a single one only when you need to read or update that lead's note. If the connector reports a rate limit, stop fetching, leave the repo unchanged, and tell me; do not retry in a loop.

**Lock.** Fetch the files fresh, then `csvdb lock take --as AGENT` as usual. Push `lock.csv` and `runlog.csv` as one commit (`<run_id> <agent_id>: take lock`). Then fetch `lock.csv` again from GitHub and confirm it shows your `agent_id` and `run_id` (step 6 of "Take the lock"). If it doesn't, stop without pushing anything else.

**Saving.** If each push needs my approval, save only twice per run: the lock commit above, and one final commit at the end. Otherwise save every 5-8 searches as usual, running `csvdb lock renew` before each save. Without mid-session saves the lock is not renewed, so finish within about 1 hour 45 minutes of taking it.

**Final save.** After closing the run and releasing the lock (workflow step 9):

1. Fetch `lock.csv` from GitHub once more. If it no longer shows your `run_id`, your lock expired and another agent took over: push nothing, and put what you found in your report instead.
2. Otherwise push one commit containing `sources.csv`, `queries.csv`, `leads.csv`, `runlog.csv`, `lock.csv`, and any `leads/<lead_id>.md` you created or changed. Never push `annotations.csv` or any file you don't own.

## Session targets

Aim for the targets in `researcher/task.md`. If it sets none, use these defaults:

- **At least 10 new sources** added to `sources.csv`. A source counts only if it is new to the file this session, not a recheck.
- **At least 50 new leads** added to `leads.csv`.
- **Those leads come from at least 10 distinct sources** (new or existing).

A lead counts toward the target only if it is not a duplicate, has `fit` 2 or higher, and is either verified (`last_verified` set) or marked `unverified` with the reason in `fit_reason`. "Verified" means you opened the lead's own URL and confirmed it is still available. Appearing in search results does not count.

If you fall short of any target, explain exactly why in `stopped_because` (e.g. which sources were exhausted or blocked). A documented shortfall is acceptable. Padding is not.

**Exploration share.** Spend about 20% of each session's searches (or the share `task.md` sets) on brainstormed work: sources with `found_via` = `brainstorm` and queries with `origin` = `brainstorm`, from this session or earlier ones. Do this even when routine work is plentiful; otherwise routine work always wins and the search narrows over time.

## Session workflow

1. **Lock.** Take the lock (see above).
2. **Read the task.** Read this file, `researcher/task.md`, and `csv-search-results/schema.md`. Do not look at any data yet.
3. **Brainstorm with fresh eyes.** Before seeing what has already been tried, write down 5-10 angles for finding what `task.md` describes. Aim for the ones a routine search would miss: niche communities and forums, newsletters, associations, lists of organizations to check directly, adjacent categories, other phrasings and languages, people or groups who would know, offline channels. Then compare them against the data:
   - For each new place to look, `add sources ... found_via=brainstorm`. The tool rejects one that already exists.
   - For each new query, first check for similar wording (`csvdb show queries -w 'query~<keyword>'`), then `add queries ... origin=brainstorm status=untried` if it is really new.
   - Ideas that are neither a source nor a query (e.g. "ask in a forum") go in `strategy_notes` or `questions_for_user`.
4. **Load.** Run `csvdb briefing`. It shows the latest completed run of each agent (with their plans and `questions_for_user`), crashed runs, leads to re-verify, sources and queries due, and leads where my interest and your `fit` disagree. Look up anything else with `show`, `get`, or `find-lead`.
5. **Recheck.** Re-verify every lead under "leads to re-verify": open each one's URL, then set `last_verified` and `agent_status`. The briefing already applies the rules: open or unverified leads with a deadline in the next 14 days, or that I marked `interested` or `applied`, or rated 4-5, and never ones I marked `not_interested`.
6. **Calibrate.** For each lead under "calibration", compare your `fit_reason` with my `user_interest` and `user_notes`. Work out what I value that your scoring misses, and apply it to the leads you score this session. Note what you learned in `strategy_notes`.
7. **Plan.** Reserve the exploration share for brainstormed work. Spend the rest in this order:
   1. Sources to check for the first time
   2. Sources due for recheck
   3. The latest run's `next_session_plan` (whichever agent wrote it)
   4. Queries untried or marked rerun

   Use `researcher/task.md` and its context to find more sources and to write new queries. Do not repeat a query whose `status` is `exhausted` or `dead` (`csvdb show queries -w 'status=exhausted|dead'`).
8. **Search.** Work toward the session targets.
   - After running a query, record it with `record-query`. Set `--status exhausted` or `dead` when it has stopped paying off. For a new query that came from your brainstorm, add `--origin brainstorm`.
   - Add every newly discovered source with `add sources`, with `found_via` set.
   - Before adding a lead, run `find-lead`. If it exists, use `seen-on` instead of adding it.
   - After checking a source, record it with `check-source`.
   - When a listing may disappear or is too long for `summary`, save the full text to `csv-search-results/leads/<lead_id>.md`, with its URL and today's date at the top.
   - Save after every 5-8 searches.
9. **Close the run.** Make sure every source you checked was recorded with `check-source`. In `strategy_notes`, say which brainstormed angles paid off and which didn't. If the briefing's "exploration yield" has shown brainstormed work far behind routine work for many sessions, suggest a lower exploration share in `questions_for_user` (I decide; don't change it yourself). Then complete your run's row with `csvdb update runlog <run_id> --as AGENT ...`: `ended`, the final counts, `targets_met`, `stopped_because`, `questions_for_user`, a specific and actionable `next_session_plan`, and `strategy_notes`. Run `csvdb validate`, release the lock, and save.
10. **Report.** Send me a short report: counts, new leads with `fit` 4 or higher, your `questions_for_user`, and the next session plan.
