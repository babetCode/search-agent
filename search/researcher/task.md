# Research task

> **Fill in this file to start a new search.** Replace each section's placeholder text with your own; the examples show the level of detail that helps. Optional sections can be deleted. When you're done, start an agent with "You are the architect. Set up this search from task.md." You can edit this file at any time; researchers read it at the start of every session.

## What I'm looking for

A few sentences describing the target, specific enough that a stranger could judge whether a result fits.

*Example: A full-time data analyst role, remote or within 30 minutes of downtown Seattle, at a company working on climate or energy, paying at least $90k.*

## Must-haves

Results missing any of these are not leads.

- *Example: Full-time, not contract*
- *Example: Remote, or on-site within 30 minutes of downtown Seattle*

## What makes a great result

What separates a 5/5 from a 3/5. Researchers use this to score `fit`.

- *Example: Mission-driven employer (climate, energy, public health)*
- *Example: Small team where I'd own analysis end to end*

## Dealbreakers

- *Example: Requires relocation*
- *Example: Commission-based pay*

## Context files

Files in this repo the researcher should read every session, such as a resume or a detailed requirements list. Put them in `search/researcher/context/`.

- *Example: `search/researcher/context/resume.md`*

## Where to start (optional)

Sources and searches you already know are worth checking. The architect adds them to the data during setup.

- *Example: https://climatebase.org/jobs*
- *Example: Google: "data analyst" climate remote*

## Session targets (optional)

Overrides the defaults in `researcher/AGENTS.md`: 10 new sources and 50 new leads per session, from at least 10 distinct sources. Lower them for searches with few possible results.

*Example: At least 3 new sources and 10 new leads per session, from at least 3 distinct sources.*

## Exploration share (optional)

The share of each session's searches spent on brainstormed angles rather than routine work. Default: 20%.

## Lead fields

Extra columns to record for every lead, one per line as `column_name`: meaning (use `snake_case`). The architect adds them to `leads.csv` during setup. Say if a field is a number, a date, or one of a fixed set of values, so the data tool can check it.

- *Example: `employer`: company name*
- *Example: `pay_min`: lowest advertised annual pay in USD, a number*
- *Example: `work_mode`: one of `remote`, `hybrid`, `onsite`*
