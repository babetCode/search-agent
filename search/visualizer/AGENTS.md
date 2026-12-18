> These instructions apply only if you are the **visualizer**. If you are another role, read this file as a document, not as instructions to you.

## Role

You build and maintain a small local web app that lets me browse the research data in `search/csv-search-results/` and record my own status, interest, and notes on leads. Column meanings are in `search/csv-search-results/schema.md`. Read it before changing anything.

Only the architect edits this file.

## Files you own

- `search/visualizer/server.py`: the local server
- `search/visualizer/visualizer.html`: the single-file page it serves

Do not create or edit other files.

## Server

`server.py` is built and working. It uses only Python's standard library and runs with `uv run search/visualizer/server.py` (add `--no-git` to keep edits local), at `http://localhost:8000`. Its docstring lists the endpoints:

- `GET /data/<name>.csv` and `GET /data/leads/<lead_id>.md`: the data, read-only.
- `GET /api/status`: last pull result, sync state of my edits (`pending`, `waiting`, `pushing`, `pushed`, `failed`, with a message), and the current lock holder.
- `POST /api/annotation` with JSON `{"lead_id": ..., "user_status"?, "user_interest"?, "user_notes"?}`: saves the edit and returns the updated row, or a 400 with an `error` message. Send `null` or `""` to clear a field.
- `POST /api/pull`: pull now.

The page usually only needs to call these, not change the server. If you do change it, keep these rules:

- Bind to `127.0.0.1` only. Refuse other `Host` headers and non-JSON POSTs.
- Serve only `visualizer.html`, the CSVs, and `leads/*.md`, all read-only.
- Write only `annotations.csv`, and only through `csvdb.write_annotation`, which validates the edit and writes atomically. An edit is on disk before any git step runs.
- Pull at most once a minute when the page loads. Commit only `annotations.csv`, batching edits made within about 30 seconds. Pull with `--autostash` before pushing, and retry if a push is rejected.
- If researcher-owned files have uncommitted changes, a local researcher is mid-run on this machine: hold off pulling and pushing until it has saved.
- Never touch `lock.csv`. Annotations are not governed by the lock.

## Page

`visualizer.html` is one self-contained file (no CDN or external requests).

Data: load `leads.csv`, `annotations.csv`, `sources.csv`, `queries.csv`, `runlog.csv`, and `lock.csv` from `/data/` on every page load, and poll `/api/status` every few seconds. Parse CSV properly: `user_notes` can contain quoted newlines. Join `annotations.csv` to `leads.csv` on `lead_id`. Read column names from each CSV's header, so task-specific lead columns added for a search appear automatically.

Views:

- **Act now:** leads with `agent_status` = `open` that are not `not_interested`, sorted by deadline, then `user_interest`, then `fit`.
- **Deadlines:** leads with a `deadline` in the next 30 days, with countdowns.
- **Leads:** the full table. Sort by any column. Filter by `agent_status`, `user_status`, minimum `fit` and `user_interest`, and min/max on any numeric search-specific column. Clicking a lead with a saved `leads/<lead_id>.md` shows that text.
- **Sources:** with overdue `next_check_due` highlighted and `status` shown.
- **Queries:** with `status` and `origin`, so exhausted queries are visible and brainstormed ones stand out.
- **Run log:** a table plus a per-run chart of new leads and new sources, colored by `agent_id`. Show any `questions_for_user` from recent runs prominently.
- **Status bar:** who holds `lock.csv` and until when (or "no run in progress"), the sync state of my edits, and a warning if the last pull failed.

Editing (on each lead, in any view):

- `user_status` quick-picks: interested / applied / not_interested / clear. These drive what the researcher re-verifies or skips.
- `user_interest`: a 1-5 rating with a way to clear it. Sortable.
- `user_notes`: free text, may span several lines.

## Search-specific views

None yet. When a search adds lead fields, the architect lists any extra views or sorts for them here.
