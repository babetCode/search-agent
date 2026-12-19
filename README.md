# search-agent

**A folder structure and set of instructions you can point any always-on AI agent at (Muse, Duet, Grokbot, Dots, Claude Code, or anything else that can browse the web and run commands) to have it research something for as long as you like: days, weeks, or months. It won't loop over the same searches, lose track of what it found, or give up.**

Use it for any long-running search where new results keep appearing: a job, an apartment, a used car, a product at the right price, a candidate to hire, grants, suppliers.

AI agents forget everything between sessions. Left alone, a long-running agent re-runs the same searches, re-finds the same results, and eventually decides there's nothing left to find. This repo gives the agent a memory and a routine instead:

- **It remembers where it has looked.** Every source and every query is recorded with how productive it was. Dead queries are retired; good sources are rechecked on a schedule.
- **Each session picks up where the last left off.** Every session ends by writing a concrete plan for the next one, and starts by reading it.
- **It doesn't get tunnel vision.** Every session starts with a fresh-eyes brainstorm, before the agent sees what's already been tried, and a fixed share of each session goes to those new angles. The data tracks whether brainstormed angles pay off as well as routine ones.
- **It has targets, and it can't quietly stop.** Each session aims for a number of new sources and leads. Falling short is fine, but the agent must say exactly why (which sources ran dry, which were blocked), which tells you and the next session what to try.
- **It learns what you like.** You rate and annotate results in a local web page; the agent compares your ratings with its own scores and adjusts.
- **Several agents can share the work.** Agents on your PC, your laptop, and in the cloud take turns on the same repo through GitHub, without overwriting each other.
- **Everything is plain files in git.** Results are CSVs you can open in any spreadsheet, and git history shows every change each agent made.

## Requirements

- An agent that can read files, run shell commands (`git`, `python3`), browse the web, and push to your GitHub repo's `main` branch. Most coding agents and cloud agents with a GitHub connection can.
  Agents that can't run `git` and reach GitHub only through a connector (reading files through its API, pushing commits through it) work too, in a reduced connector-only mode: they download only the ~15 files a session needs, and if each push needs your approval they save just twice per session (claiming the lock, and the final results).
- Python 3.12+. [uv](https://docs.astral.sh/uv/) is recommended but optional: the tools use only the standard library.
- `make`, for the one-command visualizer (optional).

## Quick start

Each search gets its own repository, created from this template.

1. **Create your search's repo.** On this repo's GitHub page, click **Use this template → Create a new repository**. Make it **private**: it will hold your search criteria, notes, and any context files such as a resume. Then clone it:

   ```
   git clone https://github.com/<you>/<your-search>.git
   cd <your-search>
   uv sync
   ```

2. **Describe your search** in [`search/researcher/task.md`](search/researcher/task.md). It's a fill-in form with an example for each section: what you're looking for, must-haves, what makes a great result, dealbreakers, sources you already know, the fields to record for each result (e.g. `rent`, `bedrooms`, `neighborhood`), and optional targets. Put any context files it mentions, such as a resume, in `search/researcher/context/`.

3. **List your agents** in the "Agent IDs" table in [`search/csv-search-results/schema.md`](search/csv-search-results/schema.md), one row per agent with a short ID such as `pc`, `laptop`, or `duet`.

4. **Let the architect set it up.** Start any agent in the repo with:

   > You are the architect. Set up this search from task.md.

   It checks `task.md` is complete (and tells you what's missing if not), adds your fields to the data files, seeds the sources you listed, commits, pushes, and replies with the launch prompt for each of your agents.

5. **Connect your agents.** Give each agent access to this repo only, with permission to push to `main`. Then put its launch prompt on a schedule:

   > You are the researcher, agent_id: duet.

   For example, one cloud agent in the morning and another in the evening, plus local runs whenever you like. Only one runs at a time; if two start together, the second exits cleanly.

6. **Review results.**

   ```
   make serve
   ```

   Open http://localhost:8000 to browse leads, mark them interested / applied / not interested, rate them 1-5, and add notes. Your edits are pushed automatically, and the next research session takes them into account.

   > The browsing page (`visualizer.html`) is built by the visualizer agent: start one with "You are the visualizer." Until then, the server shows links to the raw data.

You can edit `task.md` at any time; researchers reread it every session. If you add or change lead fields, ask the architect to update the data files.

## How it works

### Roles

Every agent working in this repo has exactly one role, named in the prompt that starts it:

| role | job | instructions |
|---|---|---|
| **Researcher** | Searches, records sources, queries, and leads, and plans the next session | [`search/researcher/AGENTS.md`](search/researcher/AGENTS.md) |
| **Visualizer** | Builds the local web page for browsing results and annotating leads | [`search/visualizer/AGENTS.md`](search/visualizer/AGENTS.md) |
| **Architect** | Maintains the structure: folders, data schema, tools, and instructions | [`search/architect/AGENTS.md`](search/architect/AGENTS.md) |

Keeping roles apart means a researcher never "improves" its own instructions mid-run, and only one role can change the shape of the data. Each role's `AGENTS.md` opens by saying who it applies to, because agent tools often load every `AGENTS.md` in a folder they read from. The root [`AGENTS.md`](AGENTS.md) holds the rules every role shares.

The researcher's instructions describe *how* to research and stay the same for every search. [`task.md`](search/researcher/task.md) describes *what* to research, and is the only file you need to write.

### A research session

Each session, the researcher:

1. **Claims the repo.** It pulls from GitHub and checks `lock.csv`. If another agent's name is there and hasn't expired, that agent is mid-session, so this one exits without doing anything. Otherwise it writes its own name and an expiry time two hours ahead into `lock.csv` and pushes that to GitHub straight away. That file is the "lock": while its name is there, other agents leave the data alone (details in [Several agents, one at a time](#several-agents-one-at-a-time)).
2. **Brainstorms with fresh eyes.** After reading `task.md`, and before looking at any data, it writes down 5-10 unusual angles: niche communities, newsletters, organizations to check directly, adjacent categories, other phrasings. The data tool filters out ones already tried, and the rest are added as untried sources and queries tagged `brainstorm`.
3. **Reads its briefing:** the last run of each agent and its plan for the next session, crashed runs, leads due for re-checking, sources and queries that are due, and leads where your rating and its score disagree.
4. **Re-verifies** leads with close deadlines, and leads you marked interested, applied, or rated 4-5, by opening each one's own page. Leads you rejected are skipped.
5. **Calibrates:** where your rating and its score disagree, it works out what it missed and applies that to new leads.
6. **Plans:** about 20% of the session goes to brainstormed angles. The rest goes to new sources first, then sources due for a recheck, then the last session's plan, then untried queries. Queries already marked exhausted or dead are never repeated.
7. **Searches**, recording every query, source, and lead as it goes and saving to GitHub every 5-8 searches.
8. **Closes the run:** final counts, whether targets were met and why not, questions for you, a concrete plan for next session, and strategy notes, including which brainstormed angles paid off.

Targets default to 10 new sources and 50 new leads from at least 10 distinct sources per session; set your own in `task.md`. A lead counts only if it isn't a duplicate, scores at least 2 out of 5 for fit, and was verified by opening its own page (or is marked unverified, with the reason).

### The data

All research state lives in `search/csv-search-results/`. Exact columns and allowed values are in [`schema.md`](search/csv-search-results/schema.md).

| file | holds |
|---|---|
| `sources.csv` | Places to look: search engines, listing sites, company pages, directories, feeds |
| `queries.csv` | Every distinct search run, on which source, and how productive it was |
| `leads.csv` | The results: one row per candidate, with fit score, status, and your search's own fields |
| `leads/<lead_id>.md` | Saved full text of listings that may disappear |
| `runlog.csv` | One row per session: counts, why it stopped, questions for you, next session's plan |
| `annotations.csv` | Your own status, 1-5 interest rating, and notes per lead |
| `lock.csv` | Which agent is running right now, if any |

Some deliberate choices:

- **Search engines are sources.** Typing a query into Google and into a site's own search bar are the same action, so one table holds both, with a `type` column. Each source has a recheck interval, so productive sources are revisited on schedule and dead ones are dropped.
- **Queries are a table, not a log.** Re-running a query updates its row. The question that matters is "is this query still worth running?", and a log of every run would grow to thousands of rows that every session would have to read. Each query's status (`productive`, `rerun`, `exhausted`, `dead`) is what keeps agents out of loops.
- **Brainstormed work is tagged.** Sources found in a fresh-eyes brainstorm have `found_via=brainstorm`, and queries have `origin=brainstorm`. The briefing compares leads per source and per query run for brainstormed versus routine work, so you can see whether exploration earns its share and adjust it in `task.md`. A fresh agent with no context at all would mostly rediscover the obvious sources; brainstorming before reading the data, then filtering against it, gets the fresh angles without the wasted searches.
- **Provenance links are optional.** A lead records the source where it was found, and the query if one surfaced it, rather than following a strict engine → query → source → lead chain. Real discoveries come from browsing, following links, or several sources at once (`also_seen_on`).
- **Your annotations get their own file**, so your edits and the researcher's never touch the same file.
- **Generic columns, plus yours.** The shared lead columns work for any search. The fields specific to your search are listed in `task.md`, and the architect appends them to `leads.csv`.

### The data tool

Agents never edit the CSVs directly. They use [`search/tools/csvdb.py`](search/tools/csvdb.py):

```
uv run search/tools/csvdb.py briefing
uv run search/tools/csvdb.py find-lead --url https://example.com/listing/123
uv run search/tools/csvdb.py add leads --as pc title="..." url="..." source_id=S0003 agent_status=open fit=4
uv run search/tools/csvdb.py --help
```

- **It keeps the data correct.** It quotes fields properly, never leaves a half-written file, assigns IDs, rejects values the schema doesn't allow, and refuses to write unless `lock.csv` names the agent asking. An agent hand-editing CSV lines would eventually corrupt a file that months of work depend on.
- **It keeps sessions cheap.** After a few months there are thousands of leads, too many to read every session. `briefing` returns just what a session needs, and `show`, `get`, and `find-lead` look up the rest.
- **It does the bookkeeping.** Duplicate detection (ignoring tracking parameters and `www.`), recording a query run, rescheduling a source, and starting a run are single commands rather than rules an agent might misapply.

`csvdb validate` checks every file against the schema. You can use the tool yourself to inspect the data.

### Several agents, one at a time

Agents share the repo through GitHub: each has its own copy and syncs by pulling and pushing. They take turns rather than working in parallel. Parallel agents would mostly search the same places and create duplicates, since a session is limited by how many productive sources remain, not by agent time. Taking turns also keeps the data simple: plain sequential IDs, and CSVs that never need merging.

Turns are enforced by `lock.csv`, a one-row file that names the agent currently working and when its claim expires. For example:

```
agent_id,run_id,acquired,expires
duet,R0042,2026-12-18T08:00Z,2026-12-18T10:30Z
```

- **Claiming.** At the start of a session, an agent pulls from GitHub and reads `lock.csv`. If it names another agent and `expires` is still in the future, the agent exits. If the file is empty or the time has passed, the agent writes in its own row, commits, and pushes immediately, before doing any research.
- **Races.** Two agents could read an empty `lock.csv` at the same moment and both write their names in. GitHub settles it: it accepts a push only from a copy that already includes every earlier push. The first agent's push succeeds. The second agent's push is rejected, because its copy doesn't have the first agent's commit. The second agent undoes its commit and exits. Agents then read `lock.csv` back from GitHub and continue only if it shows their own claim. That catches connector-based agents whose pushes might overwrite instead of being rejected.
- **While working.** Every time the agent saves (every 5-8 searches), it pushes the expiry back another two hours. The data tool refuses to write research data unless `lock.csv` names the agent asking.
- **Releasing.** At the end of the session, the agent empties `lock.csv` and pushes.
- **Crashes.** If an agent crashes mid-session, it stops pushing, so its expiry passes within two hours. The next agent treats the expired row as free, takes over, marks the crashed run in the run log, and checks the crashed run's last saved work.

Two more rules keep things safe:

- **Every file has one writer.** Researchers write the research files, you write `annotations.csv` through the visualizer, and only the architect changes the structure. So your edits never conflict with a running researcher.
- **Agents commit only their own files** and never discard uncommitted changes, because on your own machines those may be your work in progress.

Agents run unattended, so they never wait for an answer. Anything that needs your decision goes in the run log's `questions_for_user` column, which the visualizer shows prominently.

### The visualizer

`make serve` starts [`search/visualizer/server.py`](search/visualizer/server.py), a small local server (standard library only, bound to `localhost`):

- It pulls the latest research when you open the page, at most once a minute.
- Your edits are saved to `annotations.csv` immediately, then committed and pushed in the background, with edits made within about 30 seconds grouped into one commit. It commits only `annotations.csv`, never your other uncommitted work.
- If a researcher on the same machine has unsaved changes, it waits for it to save before pulling or pushing.
- Unpushed edits are pushed when you stop the server.

`make serve PORT=9000` uses another port; `make serve-local` keeps your edits local, with no git at all.

The page shows leads to act on now, upcoming deadlines, the full lead table with sorting and filtering (including your own fields), sources with overdue rechecks, queries by status, and the run log with each agent's results and questions. Its full spec is in [`search/visualizer/AGENTS.md`](search/visualizer/AGENTS.md).

## Repository layout

```
search-agent/
├── AGENTS.md                   rules for every role
├── Makefile                    make serve
├── pyproject.toml, uv.lock     uv project (standard library only)
└── search/
    ├── architect/AGENTS.md     maintains the structure
    ├── researcher/
    │   ├── AGENTS.md           how to research (same for every search)
    │   ├── task.md             what to research (you write this)
    │   └── context/            files task.md points to, e.g. a resume
    ├── visualizer/
    │   ├── AGENTS.md           spec for the web page and server
    │   ├── server.py           local server
    │   └── visualizer.html     browsing page (built by the visualizer agent)
    ├── tools/csvdb.py          the only way agents read and write the data
    └── csv-search-results/
        ├── schema.md           every column and allowed value
        ├── sources.csv, queries.csv, leads.csv, runlog.csv
        ├── annotations.csv     your status, ratings, and notes
        ├── lock.csv            who is running now
        └── leads/              saved full text of listings
```

## Limitations

- **Template improvements don't flow to existing searches.** A repo created with "Use this template" starts with fresh history and no link back, so later fixes to the instructions or tools must be copied over by hand.
- **One researcher at a time.** This is by design (see above), but it means more agents give you more coverage of the day, not faster sessions.
- **Cloud agents must push directly to `main`.** An agent that only opens pull requests can't claim `lock.csv` (its claim never reaches the other agents), and its results won't reach them until you merge.
- **Connector-only agents need "Always allow" to run unattended.** If their connector asks you to approve each push (Meta Muse does by default), a scheduled session stalls at its first save until you approve. They also can't save mid-session without approval, so a crash loses that session's work.
- **Agents must follow instructions well.** The tool enforces the data rules, but the research routine and the git steps are instructions. A weak or careless agent can still waste sessions; check the run log occasionally.

## License

[MIT](LICENSE)
