---
name: create_sample_resume
description: Create a realistic fictional master CV for a given name (smoke test / demo data) and save it as data/sample_master_cv.md.
---

# Skill: Create a sample master CV (fictional person)

Purpose: demo and smoke test - students without a CV can still try every skill.

## Steps
1. Ask for a name (or invent a random one) and optionally a field (default: Business / Economics graduate in Germany).
2. Write a realistic but **fictional** master CV in the structure of `build_master_cv`: 2 education stations,
   2 internships/working-student jobs, 1 project, 8+ skills, languages, achievements with plausible numbers.
   Use clearly fictional companies or well-known generic names; never real people's data.
3. First line of the file: `> SAMPLE DATA - fictional person, for demos and tests only.`
4. Save with `write_file("sample_master_cv.md", ...)`. Explain: while `master_cv.md` does not exist, every skill uses this file.
5. Teaching note: here the LLM is used as a *generator*; in all other skills it must *not* invent facts.
   Same technology, different rules - the rules come from the skill and the guardrails.
