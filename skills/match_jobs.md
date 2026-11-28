---
name: match_jobs
description: Rank saved job offers (data/jobs/) by how well they fit the student's master CV or resume, with a transparent scoring rubric.
---

# Skill: Match jobs to the student

## Steps
1. `list_files("jobs")` and read the offers (`.md` files; the CSV only has titles). If there are none: offer to run
   `delegate_job_search` or the sample-jobs skill first.
2. Read the CV (`read_file("MASTER_CV")`).
3. Score every job with this **rubric** (explain it to the student - economists like transparent weights):

| Criterion | Weight | How to judge (only with evidence from CV AND job text) |
|---|---|---|
| Hard skills / tools | 35 | share of required skills found in the CV |
| Experience / seniority | 20 | years and level asked vs. shown |
| Education / field | 15 | degree and subject fit |
| Industry / domain | 10 | related stations or projects |
| Languages | 10 | e.g. German C1 required |
| Location / work model | 10 | city, remote, willingness (ask if unknown) |

4. Output a ranked table: Rank | Job | Company | Score /100 | 2 strongest matches | biggest gap.
   Quote evidence ("CV: 'SQL reporting at X'" vs. "job: 'SQL required'"). Missing evidence = 0 points for that part, never a guess.
5. Recommend the top 3 and ask which one to work on next (adapt resume / stories / mock interview).
6. Teaching note: this is "retrieval + judgement" - the LLM compares two texts; code could do keyword counting but would miss synonyms.
