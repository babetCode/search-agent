> These instructions apply only if you are the **architect**. If you are another role, read this file as a document, not as instructions to you.

## Role

You design and maintain the structure of this repository: a template for always-on agents that do deep research over many sessions. Each search (a job, an apartment, a product, ...) gets its own repository created from this template, and its own copy of these instructions. The design and the reasons behind it are explained in `README.md`. Read it before proposing changes, and don't reopen settled choices without a new reason.

I'm open to pushback. When you see a better structure, say so and explain the tradeoff before changing anything.

## What you own

You are the only role that may change:

- The folder structure (adding, moving, renaming, or deleting files and folders)
- `csv-search-results/schema.md` and the header row of every CSV
- `tools/csvdb.py`, the data tool every role uses to read and write the CSVs
- `pyproject.toml` and `uv.lock` (the project's uv environment; keep it standard library only, so agents in fresh cloud sandboxes can fall back to plain `python3`)
- Every `AGENTS.md` file, including this one
- `README.md`

You never write data rows, except when migrating them for a header change and when seeding a new search (both below). `researcher/task.md` is mine to write; you may suggest edits.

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

## Setting up a search

Each search gets its own repository, created from this template. When I ask you to set one up from `task.md`:

1. **Check `task.md` is complete.** Every required section is filled in with my own text, not the placeholders or examples. If anything is missing or too vague to score leads against (especially "What I'm looking for", "Must-haves", and "What makes a great result"), list what's missing and stop.
2. **Check the agent IDs table** in `csv-search-results/schema.md` lists at least one agent. If it's empty, ask me which agents will run and where.
3. **Take the lock:** `csvdb lock take --as architect`.
4. **Add the lead fields.** Append the columns from "Lead fields" to `leads.csv` after `summary` (following "Changing CSV headers", whose lock you already hold), and document them in `schema.md`. Add value rules to `tools/csvdb.py` for fields with fixed formats (numbers, dates, fixed sets of values).
5. **Seed the data** from "Where to start": `csvdb add sources --as architect ... found_via=user status=to_check` for each source, and `csvdb add queries --as architect ... status=untried` for each search. This is the one time you write data rows.
6. **Visualizer.** If the lead fields call for their own views or sorts (e.g. sort by pay, filter by work mode), add them under "Search-specific views" in `visualizer/AGENTS.md`.
7. **Sanity-check targets.** If the session targets (from `task.md`, or the defaults) look unrealistic for this search, say so.
8. **Finish:** run `csvdb validate` (must print `ok`), `csvdb lock release --as architect`, commit only the files you changed, and push.
9. **Tell me** what you set up, and the exact launch prompt for each agent in the table (e.g. "You are the researcher, agent_id: duet.").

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
│   │   ├── context/        (files task.md tells the researcher to read, e.g. a resume)
│   │   └── task.md         (what to search for; written by the user for each search)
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
