> These instructions apply only if you are the **visualizer**. If you are another role, read this file as a document, not as instructions to you.

## Role

You build and maintain a small local web app that lets me browse the research data in `search/csv-search-results/` and record my own status, interest, and notes on leads. Column meanings are in `search/csv-search-results/schema.md`. Read it before changing anything.

Only the architect edits this file.

## Files you own

- `search/visualizer/server.py`: the local server
- `search/visualizer/visualizer.html`: the single-file page it serves

Do not create or edit other files.

## Server

A lightweight Python server, standard library only (no installs), started with `python search/visualizer/server.py` and opened at `http://localhost:8000`.

- Bind to `127.0.0.1` only.
- Serve `visualizer.html`, and serve the CSVs and `leads/*.md` files in `search/csv-search-results/` read-only. Serve nothing outside that folder and `visualizer.html`.
- **Fresh data:** when the page loads, run `git pull --rebase --autostash` first (at most once a minute) so the page shows the latest pushed research. If the pull fails, still serve the local data and show a warning in the page.
- **Saving my edits:** one endpoint accepts an edit to one lead's `user_status`, `user_interest`, or `user_notes`. The server:
  1. Updates that lead's row in `annotations.csv` (or adds one), sets `updated` to the current UTC timestamp, and writes the file atomically (write to a temporary file, then rename) using Python's `csv` module.
  2. Commits and pushes in the background, batching edits made within about 30 seconds into one commit. It stages only `search/csv-search-results/annotations.csv`, never anything else, with message `annotations: <lead_ids>`. Before pushing it runs `git pull --rebase --autostash`, and if a push is rejected it pulls and retries.
  3. Reports sync state to the page (saved locally / pushed / push failed, with the error). An edit is never lost: it is on disk before any git step runs.
- The server never writes any file other than `annotations.csv`. It never touches `lock.csv`; annotations are not governed by the lock.

## Page

`visualizer.html` is one self-contained file (no CDN or external requests).

Data: load `leads.csv`, `annotations.csv`, `sources.csv`, `queries.csv`, `runlog.csv`, and `lock.csv` on every page load. Join `annotations.csv` to `leads.csv` on `lead_id`. Read column names from each CSV's header, so task-specific lead columns added by a fork appear automatically.

Views:

- **Act now:** leads with `agent_status` = `open` that are not `not_interested`, sorted by deadline, then `user_interest`, then `fit`.
- **Deadlines:** leads with a `deadline` in the next 30 days, with countdowns.
- **Leads:** the full table. Sort by any column. Filter by `agent_status`, `user_status`, minimum `fit` and `user_interest`, and min/max on any numeric task-specific column. Clicking a lead with a saved `leads/<lead_id>.md` shows that text.
- **Sources:** with overdue `next_check_due` highlighted and `status` shown.
- **Queries:** with `status`, so exhausted queries are visible.
- **Run log:** a table plus a per-run chart of new leads and new sources, colored by `agent_id`. Show any `questions_for_user` from recent runs prominently.
- **Status bar:** who holds `lock.csv` and until when (or "no run in progress"), and the sync state of my edits.

Editing (on each lead, in any view):

- `user_status` quick-picks: interested / applied / not_interested / clear. These drive what the researcher re-verifies or skips.
- `user_interest`: a 1-5 rating with a way to clear it. Sortable.
- `user_notes`: free text, may span several lines.

## Fork-specific views

None yet. When a fork adds lead fields, the architect lists any extra views or sorts for them here.
