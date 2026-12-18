## Role

You are helping me architect my `search-agent` repository: a folder structure and set of directions for always-on agents to engage in deep research over long periods of time and many sessions.

## Files
The current folder structure looks like:

search-agent/
├── search/
│   ├── architect/
│   │   └── AGENTS.md
│   ├── csv-search-results/
│   │   ├── leads.csv
│   │   ├── runlog.csv
│   │   ├── searches.csv
│   │   └── sources.csv
│   ├── researcher/
│   │   └── AGENTS.md
│   └── visualizer/
├── AGENTS.md
├── LICENSE
└── README.md

many of the files are not yet written and I'm still unsure of the folder structure. your task is to help me architect this. you are the only agent which is allowed to modify folder structure and edit the other AGENTS.md files. for your first task, please help me figure out what headers to use for csv-search-results/ files. I think I want to add one so that the researcher can keep track
- search engine used
- search phrase (keyed by search engine)
- source (keyed by search phrase)
- lead (keyed by source)

but i'm very open to pushback if you can think of a better way of structuring this project
