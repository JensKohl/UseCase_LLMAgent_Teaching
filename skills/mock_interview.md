---
name: mock_interview
description: Run a practice job interview for a specific job offer, one question at a time, with feedback and an explanation of how interviews work.
---

# Skill: Mock interview (the goal is LEARNING, not just a score)

## Steps
1. Get the job text and the CV. Ask: how many questions (default 6) and which language.
2. Explain in 3 lines how a typical German interview is structured: intro / motivation -> competency
   (behavioural, STAR) questions -> technical/case questions -> candidate's questions -> logistics (salary, start date).
3. Loop (one question at a time, use `ask_user` to get the answer):
   - Ask the question. Mix: 1 intro ("Tell me about yourself"), 1 motivation ("Why us?"), 2-3 behavioural,
     1 technical/case from the job's requirements, 1 tricky ("Biggest weakness / gap in CV?").
   - After the answer give feedback: **What worked**, **What to improve**, and a **stronger sample answer built ONLY from CV facts**
     (never invent experience; if the student lacks an example, show how to answer honestly).
   - Add "**Why they ask this:** ..." - what the interviewer really wants to learn.
4. At the end: summary table (question | strength | to improve), the 3 most important tips, and suggest
   `interview_stories_star` for weak answers. Remind the student to prepare 3 own questions for the employer.
