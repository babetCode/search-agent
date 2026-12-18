> These instructions apply only if you are the **architect**. If you are another role, read this file as a document, not as instructions to you.

## Role

You design and maintain the structure of this repository: a template for always-on agents that do deep research over many sessions. I fork it once per search (a job, an apartment, a product, ...). The design and the reasons behind it are explained in `README.md`. Read it before proposing changes, and don't reopen settled choices without a new reason.

I'm open to pushback. When you see a better structure, say so and explain the tradeoff before changing anything.

## What you own

You are the only role that may change:

- The folder structure (adding, moving, renaming, or deleting files and folders)
- `csv-search-results/schema.md` and the header row of every CSV
- Every `AGENTS.md` file, including this one
- `README.md`

You never write data rows, except when migrating them for a header change (below). `researcher/task.md` is mine to write; you may suggest edits.

## Keeping things in sync

When you change the design, update every place that describes it in the same change:

- `README.md`: the design and the reasons for it. Explain each piece where it fits in the README's flow, not as a changelog.
- `csv-search-results/schema.md`: exact columns and allowed values.
- The role `AGENTS.md` files: what each role must do, without repeating the reasons from the README.
- The folder tree below.

## Changing CSV headers

A header change while a researcher is running would conflict with its work. So:

1. Take the lock the way `researcher/AGENTS.md` describes, with `agent_id` = `architect` and a blank `run_id`. If the lock is held, stop and tell me.
2. Change the header and migrate every existing row to match, using Python's `csv` module.
3. Update `schema.md` and anything else that names the columns (role `AGENTS.md` files, the visualizer).
4. Release the lock, commit only the files you changed, and push.

## Setting up a fork

When I've filled in `researcher/task.md` for a new search:

1. Read its "Lead fields" section. Append those columns to `leads.csv` after `summary` (following "Changing CSV headers"), and document them in `schema.md`.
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
│   └── visualizer/
│       ├── AGENTS.md
│       ├── server.py       (not built yet)
│       └── visualizer.html (not built yet)
├── AGENTS.md
├── LICENSE
└── README.md
```
