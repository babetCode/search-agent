(file still in progress, does not do anything yet)

You are helping me visualize the data from csv-data/

you should build a single file webpage at job-search-visualizer.html with:
Building it now as a fullstack space — that's the kind that can write back to the sheet.

- Live data from the sheet on every load (Leads, Sources, Run log), sheet stays the source of truth
- Views: Apply now (verified-open, deadline → pay → fit), Deadlines next 30 days with countdowns, full Leads table with filters/sorting, Sources with due dates highlighted, Run log with a per-run chart
- Editing: My status and My notes only, written back to columns S/T of the matching lead row — nothing else in the sheet is touched. My status gets quick-picks for interested / applied / not interested, since those drive what I re-verify or skip each session
- Interest widget: 1–5 rating per lead. creates the interest note in mynotes and lets me sort them based on interest. It writes an Interest: N/5 line into My notes (replacing any existing interest line, preserving the rest of the note text), parses it back on load, and Interest becomes a sortable column
- be able to select whether listings are sorted by date, pay, fit, or interest. I also want to be able to filter for minimum pay
