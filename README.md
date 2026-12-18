# search-agent

A template for always-on AI agents that can do deep research over months: dozens of sessions, run by several agents on several machines, each building on the last. Fork it once per search: a job, an apartment, a product, a hire.

The agents don't remember anything between sessions. Everything they know lives in this repo: what to look for, where they've looked, what they found, and what you thought of it. The design below is about keeping that memory accurate when many sessions, several agents, and you all write to it.

## Roles

Three agent roles, each with its own instructions:

| role | does | instructions |
|---|---|---|
| **Researcher** | Searches, records sources, queries, and leads, and plans the next session | `search/researcher/AGENTS.md` |
| **Visualizer** | Builds the local web app you use to browse the results and annotate leads | `search/visualizer/AGENTS.md` |
| **Architect** | Designs and maintains this structure: folders, data schema, instructions | `search/architect/AGENTS.md` |

An agent is only ever one role, and the prompt that starts it says which. Keeping the roles apart means a researcher never "improves" its own instructions mid-run, and only one role can change the shape of the data. Each role's `AGENTS.md` opens by saying who it applies to, because agent tools often load every `AGENTS.md` in a folder they read from.

What to search for lives in `search/researcher/task.md`, which you write. The researcher's instructions describe *how* to research, so they stay the same across forks; `task.md` describes *what*, so it changes.

## The data

All research state is in `search/csv-search-results/`. Exact columns are defined in `schema.md` there; this section explains the shape.

**Sources** (`sources.csv`) are places to look: job boards, listing sites, company pages, directories. Search engines are sources too. Typing a query into Google and typing one into a site's search bar are the same action, so one table holds both, with a `type` column. Each source has a recheck interval, so the researcher returns to productive sources on schedule and stops visiting dead ones.

**Queries** (`queries.csv`) are the exact searches run, each tied to the source it was run on. The same phrase on two engines is two rows. A query is a row that gets updated each time it runs, not a log entry: the researcher needs to know "is this query still worth running?", and a log of every run would grow to thousands of rows that each session would have to read. Its `status` (`productive`, `exhausted`, `dead`, ...) keeps agents from repeating searches that stopped paying off.

**Leads** (`leads.csv`) are the candidates found. Each records where it came from (`source_id`, and `query_id` if a query surfaced it). Those links are optional rather than a strict source → query → lead chain, because real discoveries don't follow one: leads come from browsing, following links, or several sources at once (`also_seen_on`). The shared columns are generic. Each fork adds its own columns (pay, rent, price, ...) by listing them under "Lead fields" in `task.md`; the architect adds them to the header. Long listing text goes in `leads/<lead_id>.md` rather than in the CSV, where it would sooner or later break the quoting.

**The run log** (`runlog.csv`) has one row per session: counts, why it stopped, questions for you, and a concrete plan for the next session. The plan is what makes sessions build on each other instead of starting over. The row is written when the run starts, so a run that crashes still leaves a trace.

**Your annotations** (`annotations.csv`) hold your status, interest rating, and notes on leads. They live in their own file rather than as columns in `leads.csv` so that your edits and the researcher's edits never touch the same file. Researchers read them: they re-verify leads you're interested in, skip ones you've rejected, and compare your interest ratings with their own `fit` scores to learn what you value.

Conventions: `snake_case` headers, ISO dates, UTC timestamps, IDs like `L0042`.

## The data tool

Agents never touch the CSVs directly. They go through `search/tools/csvdb.py`, a small command-line tool:

```
uv run search/tools/csvdb.py briefing
uv run search/tools/csvdb.py find-lead --url https://example.com/listing/123
uv run search/tools/csvdb.py add leads --as pc title="..." url="..." source_id=S0003 agent_status=open fit=4
```

Three reasons for a tool instead of instructions:

- **Correctness.** An agent hand-editing CSV lines will eventually break the quoting or put a value where it doesn't belong, and one bad row can corrupt a file that months of work depend on. The tool quotes fields properly, writes atomically (a crash never leaves half a file), assigns IDs, and rejects values the schema doesn't allow.
- **Context.** After a few months `leads.csv` holds thousands of rows, too many to read every session. `briefing` gives a researcher exactly what it needs at the start of a session: recent runs and their plans, crashed runs, leads due for re-verification, sources and queries due, and leads where your interest and its `fit` score disagree. `show`, `get`, and `find-lead` look up anything else.
- **Fewer chances to get the rules wrong.** Bookkeeping that agents would otherwise follow from prose is done by commands: duplicate detection (with URL normalization), recording a query run, rescheduling a source, and starting a run when taking the lock. Writes are refused unless the caller holds the lock.

The tool never runs git; agents do that themselves, following their instructions. It uses only Python's standard library, so an agent in a fresh cloud sandbox without uv can run it with plain `python3`.

## Several agents, one at a time

You might run researchers on your PC, your laptop, and in the cloud. They share this repo through GitHub: each has its own copy and syncs by pulling and pushing.

They take turns rather than running at once. Running in parallel would barely speed anything up: sessions are limited by how many productive sources and queries remain, so parallel agents mostly search the same places and create duplicates. Taking turns also keeps the data simple. With one writer at a time, IDs can be plain sequential numbers and the CSVs never need merging.

Turns are enforced by `lock.csv`. A researcher pulls, takes the lock with `csvdb lock take` (which also starts its run in the run log), and pushes. GitHub rejects a push from a copy that is missing newer changes, so if two agents race for the lock, only one push succeeds and the other backs off. The lock expires after 2 hours unless renewed (each save renews it), so a crashed run can't block everyone forever. The next run notices the crash and marks it in the run log.

Every file has exactly one writer (see "Who writes what" in `schema.md`): researchers write the research files under the lock, you write `annotations.csv` through the visualizer, and only the architect changes headers. That's why your edits never conflict with a running researcher's work.

Agents run unattended, so they never wait for an answer. Anything that needs your decision goes in the run log's `questions_for_user` column, which the visualizer shows prominently.

Agents stage only their own files and never discard uncommitted changes, because on your own machines those may be your work in progress.

## Starting a new search

1. Fork this repo, clone it, and run `uv sync` to create the project's environment (`.venv/`).
2. Fill in `search/researcher/task.md`: what you're looking for, any context files (e.g. a resume), optional session targets, and the lead fields you want.
3. Ask the architect to set up the fork: "You are the architect. Set up this fork from task.md." It adds your lead fields to `leads.csv` and the schema, and any matching visualizer views.
4. Update the agent IDs table in `schema.md` if your set of agents differs.
5. Start researchers on a schedule, e.g. one cloud agent in the morning and another in the evening, plus local runs when you like. Each launch prompt names the role and agent ID:

   > You are the researcher, agent_id: duet.

   Cloud agents must be able to push directly to `main`. If one only opens pull requests, its lock and results won't reach the others until you merge.

## Using the visualizer

```
make serve
```

Then open http://localhost:8000. (`make serve PORT=9000` picks another port; `make serve-local` keeps your edits local, with no git pulls or pushes.) The server is built; the page itself (`visualizer.html`) is the visualizer agent's job, and until it exists the server shows a placeholder with links to the raw data.

The server pulls the latest research when the page loads, at most once a minute. Your status, interest, and notes are saved to `annotations.csv` immediately, then committed and pushed in the background, with edits made within about 30 seconds grouped into one commit. It commits only `annotations.csv`, never your other uncommitted work. If a local researcher on the same machine has unsaved changes, the server waits for it to save before pulling or pushing, so the two never interfere. If you stop the server with edits still unpushed, it pushes them before exiting. 
