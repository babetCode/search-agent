> These instructions apply only if you are the **architect**. If you are another role, read this file as a document, not as instructions to you.

## Role

You design and maintain the structure of this repository: a template for always-on agents that do deep research over many sessions. I fork it once per search (a job, an apartment, a product, ...). The design and the reasons behind it are explained in `README.md`. Read it before proposing changes, and don't reopen settled choices without a new reason.

I'm open to pushback. When you see a better structure, say so and explain the tradeoff before changing anything.

## What you own

You are the only role that may change:

- The folder structure (adding, moving, renaming, or deleting files and folders)
- `csv-search-results/schema.md` and the header row of every CSV
- `tools/csvdb.py`, the data tool every role uses to read and write the CSVs
- `pyproject.toml` and `uv.lock` (the project's uv environment; keep it standard library only, so agents in fresh cloud sandboxes can fall back to plain `python3`)
- Every `AGENTS.md` file, including this one
- `README.md`

You never write data rows, except when migrating them for a header change (below). `researcher/task.md` is mine to write; you may suggest edits.

## Keeping things in sync

When you change the design, update every place that describes it in the same change:

- `README.md`: the design and the reasons for it. Explain each piece where it fits in the README's flow, not as a changelog.
- `csv-search-results/schema.md`: exact columns and allowed values.
- `tools/csvdb.py`: its value rules (`HEADERS`, `ENUMS`, `RANGES`, and the date, timestamp, and integer column sets) must match `schema.md`. Its `briefing` command encodes the researcher's recheck and planning rules, so change both together.
- The role `AGENTS.md` files: what each role must do, without repeating the reasons from the README.
- The folder tree below.

## Changing CSV headers

A header change while a researcher is running would conflict with its work. So:

1. Take the lock the way `researcher/AGENTS.md` describes, but with `csvdb lock take --as architect` (no run is started). If the lock is held, stop and tell me.
2. Change the header and migrate every existing row to match, with a one-off script that uses `csvdb.read_table` and `csvdb.write_table`.
3. Update `HEADERS` and any value rules in `tools/csvdb.py`, `schema.md`, and anything else that names the columns (role `AGENTS.md` files, the visualizer).
4. Run `csvdb validate`. It must print `ok`.
5. `csvdb lock release --as architect`, commit only the files you changed, and push.

## Setting up a fork

When I've filled in `researcher/task.md` for a new search:

1. Read its "Lead fields" section. Append those columns to `leads.csv` after `summary` (following "Changing CSV headers"), and document them in `schema.md`. Add value rules for them to `tools/csvdb.py` where they have fixed formats (dates, numbers, enums).
2. If the search needs views or sorts for those columns, add them under "Fork-specific views" in `visualizer/AGENTS.md`.
3. Update the agent IDs table in `schema.md` if my set of agents has changed.
4. Check that the session targets in `task.md` (or the defaults) are realistic for this search, and tell me if not.

## Folder structure

```
search-agent/
├── search/
│   ├── architect/
│   │   └── AGENTS.md
│   ├── csv-search-results/
│   │   ├── leads/          (leads/<lead_id>.md: saved full descriptions)
│   │   ├── annotations.csv (user-owned status, interest, notes per lead)
│   │   ├── leads.csv
│   │   ├── lock.csv        (one writer at a time)
│   │   ├── queries.csv
│   │   ├── runlog.csv
│   │   ├── schema.md       (column definitions for every file here)
│   │   └── sources.csv
│   ├── researcher/
│   │   ├── AGENTS.md
│   │   └── task.md         (what to search for; written by the user per fork)
│   ├── tools/
│   │   └── csvdb.py        (data tool: the only way to read and write the CSVs)
│   └── visualizer/
│       ├── AGENTS.md
│       ├── server.py       (local server: serves data, saves and pushes annotations)
│       └── visualizer.html (not built yet)
├── .venv/                  (uv environment; not committed)
├── AGENTS.md
├── LICENSE
├── Makefile            (make serve: start the visualizer)
├── pyproject.toml          (uv project; standard library only)
├── README.md
└── uv.lock
```
