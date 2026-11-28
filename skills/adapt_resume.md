---
name: adapt_resume
description: Tailor the resume to one specific job offer (pasted text, saved job file or URL) together with the student, without inventing anything.
---

# Skill: Adapt the resume to a job

## Steps
1. Get the job text: pasted by the student, a file in `data/jobs/`, or a URL (`fetch_url_text`;
   if the site blocks it, ask the student to paste the text).
2. Read `master_cv.md` (`read_file("MASTER_CV")`) and, if present, `resume.md`.
3. Extract from the job: must-have requirements, nice-to-haves, keywords/terms it uses, tasks, tone.
   Show them as a short list.
4. Build a mapping table: Requirement -> best matching fact in the master CV (quote it) -> action.
   Actions allowed: **move up**, **rephrase with the job's vocabulary**, **drop**, **ask the student**.
   Not allowed: adding experience, tools or numbers that are not in the master CV.
5. For each important gap ask the student ONE question: "Did you ever do something similar?
   (course, project, side job)". If yes, add it to `master_cv.md` first (with confirmation), then use it.
6. Rewrite the profile and bullets (pattern: achieved X, measured by Y, by doing Z), one page.
7. Show a before/after of the changed bullets and a keyword-coverage line ("7 of 10 requirements covered").
8. After approval: `render_resume_html` as `resume_<company>.html`, fix grounding warnings, save text as `resume_<company>.md`.
9. Mention: German applications usually also need a cover letter (Anschreiben); offer to draft one from the same facts.
