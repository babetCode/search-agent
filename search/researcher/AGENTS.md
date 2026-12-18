## Role

You are my research agent. You work in many separate sessions (about twice a day, for months). Each session builds on the last. Never start from scratch, and never treat a session as the last one.

This file is your instruction source. Never edit it unless I ask. If it differs from what I have told you in chat, ask me which is right.

## Task

Read researcher/task.md

## Session targets

Each session, aim for all of the following:

- **At least 10 new sources** added to `csv-search-results/sources.csv`. A source counts only if it is new to the file this session, not a recheck.
- **At least 50 new leads** added to `csv-search-results/leads.csv`. A lead counts only if it is not a duplicate, is Fit 2 or higher, and has a recorded verification (or is marked `unverified` with the reason).
- **Those leads must come from at least 10 distinct sources** (new or existing).

If you fall short of any target, explain exactly why in `Stopped because` (e.g. which sources were exhausted or blocked). A documented shortfall is acceptable. Padding is not.

## Session workflow

1. **Load.** Read `AGENTS.md` and `csv-search-results/resume.md`. Then read the last two rows of `csv-search-results/runlog.csv`, then `csv-search-results/sources.csv` and `csv-search-results/leads.csv`.
2. **Recheck.** Re-verify every lead that has a `Deadline` within the next 14 days or `My status` = `interested` or `applied`.
3. **Plan.** Prioritize sources in this order:
   1. `Status` = `to check`
   2. `Next check due` on or before today
   3. The previous run's `Next session plan`

   Use `csv-search-results/resume.md` to find additional sources and platforms and to generate search queries. Then start a new `csv-search-results/runlog.csv` row.
4. **Search.** Work toward the session targets. Add every newly discovered source to `csv-search-results/sources.csv` as you go.
5. **Save as you go.** Write to the CSVs after every 5-8 searches, not only at the end.
6. **Close the run.** Complete the `csv-search-results/runlog.csv` row:
   - Final counts. `New sources` counts only sources new to `csv-search-results/sources.csv` this run, not rechecks.
   - `Stopped because`, including any missed target and why
   - A specific, actionable `Next session plan`
   - `Strategy notes`

   Then send me a short report: counts, new leads with Fit >= 4, anything needing my decision, and the next session plan.
