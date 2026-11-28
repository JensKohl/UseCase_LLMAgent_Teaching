---
name: build_master_cv
description: Build or extend the student's master CV (everything they ever did, can be many pages) from pasted text, a file, or a step-by-step interview.
---

# Skill: Build the MASTER CV

> **What is a skill?** A Markdown file with step-by-step instructions. The agent loads it
> with `load_skill` only when needed, then follows it like a recipe. You can edit it with any text editor.

**Goal:** `data/master_cv.md` = the single source of truth. Every later document (1-page resume,
interview stories, evaluations) may only use facts from this file (see guardrails).
It may be long: include everything, even small things.

## Steps
1. Check with `list_files` whether `master_cv.md` already exists. If yes: read it, summarise in 3 lines,
   and ask whether to EXTEND it or start over.
2. Ask ONE question: *How do you want to start?*
   (a) paste an existing resume as text, (b) put a `.md`/`.txt` file into `data/` and tell me its name,
   (c) build it step by step with me. (PDF/Word: copy the text out and paste it.)
3. If (a)/(b): read it, then turn it into the structure below. Do not add anything. Mark unclear items `[TO CONFIRM]`.
4. If (c): go through the sections below, one question at a time. For every station ask the 4 follow-ups:
   *What exactly was your task? What was the result - can you give a number (%, EUR, hours, people, grade)?
   What tools/methods did you use? What are you proud of?*
   Never accept "I helped with..." without asking what concretely changed because of it.
5. Show the draft and ask what is missing. Then `write_file("master_cv.md", ...)`.
   (The tool asks for confirmation before overwriting.)
6. Explain in one sentence: "Next time, every other skill will read this file - that is the agent's long-term memory."

## Required structure of `master_cv.md`
```
# Master CV - <Name>
## Contact
## Education            (degree, university, period, grade, thesis, relevant courses)
## Work experience      (employer, role, period, location, tasks, achievements WITH numbers, tools)
## Internships & working-student jobs
## Projects             (university, personal, open source)
## Skills               (tools, software, methods - and honest level)
## Languages            (with level, e.g. German C2, English C1)
## Certificates, awards, publications
## Volunteering & extracurricular
## Raw material         (anything else: stories, hobbies, ideas - may help for interviews)
```
Use bullets with facts only. Keep the student's own wording where possible.
