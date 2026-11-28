---
name: evaluate_resume
description: Rate/score the current resume or CV against one target job (0-100 % match) and show exactly how to reach 100 %.
---

# Skill: Evaluate a resume against a job

Use when the student wants to rate, score or check their CV for a target job.

## Steps
1. Get the job text (pasted, file in `data/jobs/`, or URL) and the resume (`resume.md`, or the master CV via `read_file("MASTER_CV")`).
2. Score with this rubric (total 100). For each line give points, evidence from the resume, evidence from the job:

| Category | Max | Question |
|---|---|---|
| Must-have skills | 30 | How many required skills are visible in the resume? |
| Relevant experience | 20 | Do stations/projects match the tasks? |
| Evidence of impact | 15 | Achievement bullets with numbers (X/Y/Z)? |
| Education & certificates | 10 | Required degree / field? |
| Keywords & vocabulary | 10 | Would an applicant tracking system (ATS) find the job's words? |
| Languages & logistics | 5 | Language level, location, start date |
| Clarity & format | 10 | One page, scannable, no filler |

3. Show: **Score: NN %**, the table, and a "what the recruiter sees in 10 seconds" sentence.
4. **Path to 100 %** - a numbered list, each item with points gained, sorted by impact, and labelled:
   - `[REWORD]` the fact exists in the master CV, just not visible -> can be fixed now
   - `[ASK]` maybe the student did this -> ask them
   - `[LEARN]` a real gap -> honest suggestion (course, project); never "just add it to the CV"
   Compute the realistic ceiling: "Today 62 %. With REWORD+ASK items: 84 %. 100 % needs: <LEARN items>".
5. Offer to run `adapt_resume` to apply the REWORD items.
6. Teaching note: a scoring rubric makes an LLM judgement repeatable. Same rubric, same job -> comparable scores.
