# Data schema

This file defines every file in `csv-search-results/`: what each column means and which values it allows. Only the architect edits it. For why the data is shaped this way, see the README.

## Conventions

- Headers and enum values are `snake_case`.
- Dates are ISO 8601: `2026-12-18`. Timestamps are UTC with a `Z`: `2026-12-18T14:30Z`. "Today" means today in UTC.
- IDs are a letter plus four digits: `S0001` source, `Q0001` query, `L0001` lead, `R0001` run. A new ID is the highest existing one plus 1. IDs are never reused or renumbered.
- Standard CSV quoting: quote any field containing a comma, quote, or newline, and escape `"` as `""`. Keep fields to one line, except `user_notes`.
- Fields holding several values separate them with `;` (e.g. `S0003;S0017`).
- Blank means unknown or not applicable.
- Read and write these files only through `search/tools/csvdb.py` (or, for the visualizer server, the same module's `write_annotation`). It applies every rule in this file. Its value rules (`HEADERS`, `ENUMS`, `RANGES`, and the date, timestamp, and integer columns) must match this file.

## Who writes what

Every file has exactly one writer.

| file | written by |
|---|---|
| `sources.csv`, `queries.csv`, `leads.csv`, `leads/`, `runlog.csv` | The researcher, only while holding the lock |
| `lock.csv` | Whoever is taking or releasing the lock (researcher, or architect during a migration) |
| `annotations.csv` | The user, through the visualizer server. Agents only read it |
| `schema.md`, every CSV header, `search/tools/` | The architect |

## Agent IDs

Each researcher has a short `agent_id`, given in the prompt that starts it. List every agent that works on this search, one row each (e.g. `pc` / local, desktop; `duet` / cloud).

| agent_id | where it runs |
|---|---|

The architect uses `architect` when it takes the lock.

## lock.csv

At most one row: whoever is currently writing. With only the header row, the lock is free. A row whose `expires` is in the past is stale and counts as free.

| column | meaning |
|---|---|
| `agent_id` | Who holds the lock |
| `run_id` | The researcher run it belongs to; blank for the architect |
| `acquired` | Timestamp |
| `expires` | Timestamp, 2 hours after the last renewal |

## sources.csv

One row per place to look, search engines included.

| column | meaning |
|---|---|
| `source_id` | `S0001`, ... |
| `name` | Human-readable name |
| `type` | `search_engine`, `listing_site`, `aggregator`, `org_site`, `directory`, `feed`, `other` |
| `url` | Entry point |
| `search_method` | How to query or browse it (URL template, site search, filters to set) |
| `found_via` | `query_id`, `source_id`, `brainstorm` (from a session's fresh-eyes brainstorm), or `user` |
| `check_every_days` | Recheck interval |
| `last_checked` | Date |
| `next_check_due` | `last_checked` + `check_every_days` |
| `leads_total` | Leads ever credited to this source |
| `leads_last_check` | New leads on the most recent check |
| `status` | `to_check`, `active`, `slow`, `exhausted`, `blocked`, `dead` |
| `notes` | Short free text |

## queries.csv

One row per distinct query on a given source. Unique key: (`source_id`, `query`, `filters`). Re-running a query updates its row; it does not add a new one.

| column | meaning |
|---|---|
| `query_id` | `Q0001`, ... |
| `source_id` | Where it was run (often a `search_engine` source) |
| `query` | Exact query text |
| `filters` | Filters applied, `;`-separated `key=value` (e.g. `location=remote;posted=7d`) |
| `first_run` | Date |
| `last_run` | Date |
| `times_run` | Count |
| `results_last` | Results reviewed on the last run |
| `new_leads_last` | New leads on the last run |
| `new_leads_total` | New leads across all runs |
| `new_sources_total` | New sources across all runs |
| `status` | `untried`, `productive`, `rerun`, `exhausted`, `dead` |
| `origin` | `brainstorm` (from a session's fresh-eyes brainstorm) or `routine` (everything else). Set when the row is created; never changed |
| `notes` | Short free text |

## leads.csv

One row per candidate (job, apartment, product, person, ...).

Column order: the shared columns below, then the **task-specific columns** for this search, appended after `summary` by the architect from the "Lead fields" section of `researcher/task.md`.

| column | meaning |
|---|---|
| `lead_id` | `L0001`, ... |
| `title` | Short name of the lead |
| `url` | Canonical link to the lead itself |
| `source_id` | Source where first found |
| `query_id` | Query that surfaced it; blank if found by browsing or following a link |
| `also_seen_on` | Other `source_id`s, `;`-separated |
| `date_found` | Date |
| `last_verified` | Date the researcher last opened the lead's own `url` and confirmed it is still available. Appearing in search results does not count |
| `agent_status` | `open`, `closed`, `unverified`, `duplicate` |
| `fit` | 1-5, judged against `researcher/task.md` |
| `fit_reason` | One line. For `unverified`, also why it could not be verified. For `duplicate`, the `lead_id` it duplicates |
| `deadline` | Date, if any |
| `summary` | One or two sentences. Full text goes in `leads/<lead_id>.md` |
| *task-specific* | Defined per search (see below) |

Task-specific columns for this search: none yet.

## leads/

`leads/<lead_id>.md`: the saved full description or listing text for a lead, with its URL and the date saved at the top. Optional: create it when the listing may disappear or is too long for `summary`.

## annotations.csv

The user's own status, interest, and notes on leads. At most one row per `lead_id`. A lead with no row has not been annotated.

| column | meaning |
|---|---|
| `lead_id` | The lead in `leads.csv` |
| `user_status` | `interested`, `applied`, `not_interested`, or blank |
| `user_interest` | 1-5, or blank if not rated. The user's own interest, separate from the agent's `fit` |
| `user_notes` | Free text. The one field allowed to span several lines (quoted) |
| `updated` | Timestamp of the user's last change |

## runlog.csv

One row per researcher run. The row is appended when the run starts (`run_id`, `agent_id`, `started`) and completed when it closes. A row with no `ended` is a run that is in progress or crashed.

| column | meaning |
|---|---|
| `run_id` | `R0001`, ... |
| `agent_id` | Which researcher ran it |
| `started`, `ended` | Timestamps |
| `sources_new` | Sources new to `sources.csv` this run (not rechecks) |
| `sources_rechecked` | Existing sources checked |
| `queries_run` | Queries run (new or repeated) |
| `leads_new` | Leads added that meet the session-target rules |
| `leads_reverified` | Existing leads re-verified |
| `leads_closed` | Leads moved to `closed` |
| `targets_met` | `yes` or `no` |
| `stopped_because` | Why the run ended, including any missed target. For a crashed run, filled in by the run that found it |
| `questions_for_user` | Anything needing the user's decision, `;`-separated. Blank if none |
| `next_session_plan` | Specific, actionable plan |
| `strategy_notes` | What worked, what didn't |
