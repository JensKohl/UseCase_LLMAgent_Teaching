---
name: build_resume
description: Create a beautiful one-page A4 resume (German or English) from the master CV using achievement sentences "achieved X, measured by Y, by doing Z".
---

# Skill: Build the one-page resume

## Steps
1. Read the CV with `read_file("MASTER_CV")` (falls back to the sample automatically; tell the student if the sample is used).
2. Ask: *German or English?* (and, optionally, for which kind of job - otherwise write a general version.)
3. Select the **most relevant** content that fits on ONE A4 page:
   about 3-4 stations with max. 3 bullets each, education, 8-12 skills, languages.
4. Write each bullet as an **achievement sentence**:
   - EN: *Achieved* **X** *as measured by* **Y** *by doing* **Z**
     e.g. "Reduced month-end closing time by 20 % (from 10 to 8 days) by automating the reconciliation in Excel/VBA."
   - DE: *Erreichte* **X**, *gemessen an* **Y**, *durch* **Z** - natural wording is fine, the three parts must be visible.
   - Start with a strong verb. The pattern need not be literal, but X, Y and Z should be recognisable.
   - **No Y in the CV?** Do NOT invent one. Ask the student for a real number, or write the bullet without a number.
5. Optional profile: 2 sentences, only facts from the CV. No empty phrases ("team player", "highly motivated").
6. Call `render_resume_html` (resume as structured data, `contact` as list). Read the grounding result:
   fix every warning (remove the item or ask the student), then render again.
7. Also save the plain text as `resume.md` with `write_file` (this is the input for adapting/evaluating later).
8. Tell the student how to get the PDF: open the HTML file in a browser -> Print -> Save as PDF, A4, margins "none", background graphics ON.
9. Teach in one sentence why numbers matter: recruiters scan for evidence, not adjectives.
