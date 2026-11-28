---
name: interview_stories_star
description: Create short STAR stories (Situation, Task, Action, Result) from the CV for the competencies a specific job asks for.
---

# Skill: STAR interview stories

**STAR** = a structure for behavioural questions ("Tell me about a time when..."):
**S**ituation (context, 1-2 sentences), **T**ask (your responsibility), **A**ction (what *you* did - "I", not "we"),
**R**esult (outcome, ideally with a number, and what you learned).

## Steps
1. Get the job text and the CV (`read_file("MASTER_CV")`).
2. Derive 4-5 competencies the job asks for (e.g. analytical thinking, stakeholder communication, ownership, teamwork under pressure).
3. For each competency pick the best CV station. If nothing fits, ask the student for an example - do not invent one.
4. Write each story in ~120 words, in S / T / A / R blocks, using ONLY facts from the CV and the student's answers.
   Missing detail (e.g. result) -> `[TO CONFIRM]` and ask.
5. Add per story: the question types it answers, and one follow-up question an interviewer could ask.
6. Save as `output/stories_<company>.md` and offer `mock_interview` to practise telling them.
7. Teaching note: interviewers use structured questions to compare candidates fairly (reduces bias); STAR makes your evidence comparable.
