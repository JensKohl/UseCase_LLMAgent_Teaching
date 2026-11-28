# Career Coach – a teaching agent for economics students

A small but *real* LLM agent that helps you with your job applications **and** shows you, step by step,
how LLM-based agents work. No programming background needed: every file is commented in plain language.

**What it can do** (each ability is a *skill* = a Markdown file in `skills/`):

| You say… | Skill |
|---|---|
| "Build my master CV" | `build_master_cv` – everything you ever did, any length |
| "Make me a one-page resume" | `build_resume` – German/English, "achieved X, measured by Y, by doing Z", beautiful A4 HTML → PDF |
| "Find jobs for me in Frankfurt" | **sub-agent** `subagent_job_search` – official Arbeitsagentur API (+ Arbeitnow) |
| "Which job fits me best?" | `match_jobs` – transparent scoring rubric |
| "Adapt my resume to this job" | `adapt_resume` – only with facts from your master CV |
| "Score my CV for this job" | `evaluate_resume` – 0–100 % and the path to 100 % |
| "Prepare interview stories" | `interview_stories_star` |
| "Practise an interview" | `mock_interview` |
| "Create a sample CV / 5 sample jobs in Munich" | `create_sample_resume`, `create_sample_jobs` (demo data / smoke test) |

## Quick start (5 minutes)

1. **Install uv** (one tool that also installs Python for you): <https://docs.astral.sh/uv/getting-started/installation/>
2. **Download this repo** (green "Code" button → *Download ZIP*, or `git clone`).
3. **Get a free API key** (your own "password" for an LLM) – e.g. Mistral <https://console.mistral.ai>
   or Google Gemini <https://aistudio.google.com/apikey>. No Claude/ChatGPT subscription needed.
4. **Copy `env.example` to `.env`** and fill in the three lines of your provider (instructions inside the file).
5. **Run** in a terminal inside the folder:
   ```
   uv run agent.py --verbose
   ```
   `--verbose` shows what happens inside the agent (tool calls, sub-agent). Leave it out for a quiet chat.
6. **Test without any key:** `uv run tests/smoke_test.py`  (or, with Claude Code installed and logged in, set `LLM_PROVIDER=claude-cli` in `.env` to chat with your Claude account instead of an API key)

No `pip install` is ever needed: the project uses only Python's built-in libraries.
Without a CV of your own, the agent uses the fictional `data/sample_master_cv.md`.

## Prefer a website? (chat + live view of the agent)

```
uv run ui.py
```
Open <http://localhost:8765>. Left: the chat with one button per skill. Right: the **agent trace** (every tool call and the
sub-agent hand-off) and the files the agent created (click to open the resume). It only runs on your own computer.
Without a `.env` it uses your Claude login (`LLM_PROVIDER=claude-cli`).

## Where is my stuff?

- `data/master_cv.md` – your master CV (created with you; private, never uploaded to GitHub)
- `data/jobs/` – saved job offers and CSV lists
- `data/output/` – finished resumes as `.html`. Open in a browser → Print → *Save as PDF* (A4, margins "None", background graphics on).

## How the project is built (read the code in this order)

| File | Role | Analogy |
|---|---|---|
| `agent.py` | the **loop**: think → use tool → observe → repeat | the employee's work routine |
| `llm.py` | one function that talks to the LLM | the phone line to the expert |
| `tools.py` | Python functions the LLM can ask us to run | the employee's hands |
| `skills/*.md` | instructions per task, loaded only when needed | procedure manuals |
| `skills/00_GUARDRAILS.md` | global rules (anti-hallucination!) | the code of conduct |
| `subagents.py` | a second agent with fresh memory for job search | the research assistant |
| `data/` | files = the agent's long-term memory | the filing cabinet |

Full explanation with diagrams in words: **[docs/HOW_AGENTS_WORK.md](docs/HOW_AGENTS_WORK.md)**.

## Choose your LLM provider

Any "OpenAI-compatible" provider works – you only change 3 lines in `.env`:
Mistral (EU/GDPR), Google Gemini, Groq, OpenRouter, OpenAI, or **Ollama** (runs on your own laptop, offline).
Free tiers and model names change often; check the provider's page if you see "model not found" or "429 too many requests".
The model must support **tool calling** (function calling).

> **Privacy:** everything you type and your CV text is sent to the provider you chose. Do not include data
> you would not want a company server to process. Job data comes from the public Arbeitsagentur API.

## Make it yours (ideas for exercises)

1. Edit a skill (e.g. change the scoring weights in `match_jobs.md`) and see how the behaviour changes – no code needed.
2. Change colours in `templates/resume.html`.
3. Add a tool in `tools.py` (3 steps, see the header of the file), e.g. a salary lookup.
4. Turn another skill into a sub-agent: copy `delegate_job_search` in `subagents.py`.
5. Add a guardrail check to `verify_grounding` (e.g. flag dates not present in the master CV).

## Known limits

- LinkedIn, Indeed, Stepstone, Xing block automated access (and forbid it in their terms). Paste the job text instead.
- LLMs make mistakes. The guardrails reduce, but do not remove, the risk of invented facts: **always read the final resume yourself.**
- Windows terminal: if umlauts look strange, run `chcp 65001` first.
