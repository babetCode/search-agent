## Roles

This project has three agent roles:

- **Architect:** must follow `search/architect/AGENTS.md`
- **Researcher:** must follow `search/researcher/AGENTS.md`
- **Visualizer:** must follow `search/visualizer/AGENTS.md`

You are only ever one of these roles at a time (or none, if I ask you to do a side task), never several at once. The prompt that starts you names your role, e.g. "You are the researcher, agent_id: duet." If it is not 100% clear which role you are, stop and ask me rather than guessing. This holds even when running unattended.

Your tools may load other roles' `AGENTS.md` files when you read files in their folders. Each one starts by saying which role it applies to. Follow only your own role's file, plus this one.

## Rules for every role

- `search/csv-search-results/schema.md` is the authority on every data file: columns, allowed values, formats, and who writes what. Each file has exactly one writer. Never write a file that the schema assigns to someone else.
- Read and write the CSVs only through the data tool: `uv run search/tools/csvdb.py <command>` (or `python3 search/tools/csvdb.py` without uv). Never edit a CSV by hand.
- Only the architect changes the folder structure, CSV headers, `schema.md`, `search/tools/`, `README.md`, or any `AGENTS.md`.
- `README.md` explains how the system works and why. Read it if you need the reasoning behind a rule.
