---
name: create_sample_jobs
description: Create 5 realistic fictional job offers in a chosen city (default Munich) as files in data/jobs/ (smoke test / demo data).
---

# Skill: Create sample job offers

## Steps
1. Ask for the city (default **Munich**) and the field (default: matches the CV in `read_file("MASTER_CV")`, so matching has something to find).
2. Create **5** fictional offers: vary seniority (working student, junior, mid), industry and fit
   (2 good fits, 2 partial, 1 poor). Each offer: title (m/w/d), company (fictional), city, tasks (5 bullets),
   requirements (5-7 bullets incl. tools and language level), benefits, contract type.
3. Save as `jobs/sample_1.md` ... `jobs/sample_5.md`, first line `> SAMPLE DATA - fictional job offer`.
4. List them in a table and suggest running `match_jobs` next.
