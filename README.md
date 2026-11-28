# Career Coach – learn how LLM agents work by using one

A small but **real** LLM agent for economics students. It helps with job applications
(CV, resume, job search, interview practice) – and, more importantly, it lets you **see and change
how an agent is built**. No programming background is needed: every file is written for beginners
and explained in plain language.

* **Zero dependencies** – only Python's built-in library. Nothing to `pip install`.
* **Bring your own key** – works with Mistral, Google Gemini, Groq, OpenAI, or a local model (Ollama).
* **See inside** – `--verbose` (terminal) or the web page shows every tool call the agent makes.
* **Safe by design** – the agent may never invent facts about you (see [Guardrails](#guardrails)).

---

## 1. Quick start (5 minutes)

1. **Install `uv`** (a tool that also provides Python): <https://docs.astral.sh/uv/getting-started/installation/>
2. **Download this repository** (green *Code* button → *Download ZIP*, or `git clone`).
3. **Get an API key** – your personal "password" for an LLM, e.g. free at
   Mistral <https://console.mistral.ai> or Google Gemini <https://aistudio.google.com/apikey>.
4. **Copy `env.example` to `.env`** and fill in the three lines of your provider (instructions are inside).
5. **Start the agent** in a terminal inside the folder:
   ```
   uv run agent.py --verbose      # terminal chat, with a look inside the agent
   uv run ui.py                   # or: web page at http://localhost:8765
   ```
6. **Check the installation without any key:** `uv run tests/smoke_test.py`

> **Privacy:** everything you type, including your CV text, is sent to the provider you chose.
> Leave out anything you would not want a company server to process.
> `.env` and your personal files are listed in `.gitignore` and are never uploaded to GitHub.

---

## 2. What the agent can do

Every ability is a **skill** (a Markdown file in `skills/`). Just ask in your own words:

| You say… | Skill | What happens |
|---|---|---|
| "Build my master CV" | `build_master_cv` | collects everything you ever did (any length) |
| "Make a one-page resume" | `build_resume` | German/English, "achieved X, measured by Y, by doing Z", A4 HTML → PDF |
| "Find jobs in Frankfurt" | **sub-agent** `subagent_job_search` | searches the official Arbeitsagentur API |
| "Which job fits me best?" | `match_jobs` | scores jobs with a transparent rubric |
| "Adapt my resume to this job" | `adapt_resume` | tailors it, using only facts from your master CV |
| "Score my CV for this job" | `evaluate_resume` | 0–100 % and the honest path to 100 % |
| "Prepare interview stories" | `interview_stories_star` | Situation–Task–Action–Result stories |
| "Practise an interview" | `mock_interview` | questions, feedback and *why* interviewers ask them |
| "Create a sample CV / sample jobs" | `create_sample_resume`, `create_sample_jobs` | fictional demo data and smoke tests |

Without a CV of your own, the agent uses the fictional `data/sample_master_cv.md`.

---

## 3. How an agent is built

### 3.1 The big idea

A **chatbot** answers once. An **agent** works toward a goal in a **loop**: it decides what to do,
uses **tools**, looks at the results, and repeats until it is done.

```
        +--------------------------------------------------------------+
        |  1. THINK    send the whole conversation to the LLM           |
        |  2. DECIDE   did the LLM ask for a tool?                      |
        |                no  -> final answer, show it to the student    |
        |                yes -> 3. ACT      run the tool (normal Python)|
        |                       4. OBSERVE  add the result to the chat  |
        |                       go back to 1                            |
        +--------------------------------------------------------------+
```

Three facts make this work – and they are the heart of every agent:

1. **The LLM has no memory.** Each call receives the *whole* conversation again. That list of messages is the agent's short-term memory.
2. **The LLM can only write text.** It cannot open files or search the web. It can *ask* us to run a **tool**, and we decide whether to run it.
3. **A tool is just a Python function** plus a short description the LLM can read.

### 3.2 The files, in the order you should read them

| File | Role | Analogy |
|---|---|---|
| [`agent.py`](agent.py) | **the loop** (`run_loop`) and the terminal chat | the employee's work routine |
| [`llm.py`](llm.py) | one function, `chat()`, that talks to the LLM | the phone line to the expert |
| [`tools.py`](tools.py) | the tools + the safety checks | the employee's hands |
| [`skills/`](skills) | instructions per task, loaded only when needed | procedure manuals |
| [`skills/00_GUARDRAILS.md`](skills/00_GUARDRAILS.md) | global rules for the agent | the code of conduct |
| [`subagents.py`](subagents.py) | a second agent for job search | the research assistant |
| [`ui.py`](ui.py), [`ui/index.html`](ui/index.html) | optional web page for the same agent | the reception desk |
| `data/` | files the agent reads and writes | the filing cabinet (long-term memory) |
| [`templates/resume.html`](templates/resume.html) | the design of the resume | the letterhead |
| [`docs/HOW_AGENTS_WORK.md`](docs/HOW_AGENTS_WORK.md) | longer explanation and glossary | the textbook |

### 3.3 Tools – the agent's hands

In `tools.py` a tool is a normal function with a decorator that describes it to the LLM:

```python
@tool(
    "Return today's date (LLMs do not know it by themselves).",  # <- what the LLM reads
    {},  # <- inputs the tool needs
)
def today():
    return date.today().isoformat()
```

When the LLM answers *"please call `read_file` with `path = master_cv.md`"*, `agent.py` runs that
function and sends the text back. **The LLM never executes anything itself** – this is the
safety boundary of every agent. Add your own tool in three steps: write a function, add `@tool(...)`, done.

### 3.4 Skills – manuals the agent reads when needed

Putting every instruction into the first message would be long and expensive. So:

* The system prompt contains only a **menu**: skill name + one-line description.
* When your request matches, the agent calls the tool `load_skill("build_resume")` and receives the
  **full recipe** (this is called *progressive disclosure*).
* It then follows the recipe step by step, using tools.

A skill is a plain Markdown file – **you can change the agent's behaviour without programming**:

```markdown
---
name: match_jobs
description: Rank saved job offers by fit to the student's CV, with a transparent scoring rubric.
---
# Skill: Match jobs
## Steps
1. List the job files and read the CV.
2. Score every job with this rubric: ...
```

The line `description:` is what appears in the menu, so write it so the agent knows *when* to use the skill.
To add a skill: create `skills/my_skill.md` with these two lines at the top. It is picked up automatically.
*Exercise:* change the weights in `skills/match_jobs.md` and watch the ranking change.

### 3.5 The sub-agent – a helper with its own memory

A **skill** is loaded into the *main* conversation. A **sub-agent** is a **second agent loop** that the
main agent starts like a tool. It gets a fresh, empty memory, its own instructions and only a few tools,
works alone, and returns only a short summary.

| | Skill | Sub-agent |
|---|---|---|
| Runs in | the main conversation | its own, separate conversation |
| Talks to the student? | yes (CV interview, mock interview) | no – works autonomously |
| Memory | grows the main chat | fresh; thrown away afterwards |
| Tools | all of them | only the few it needs ("least privilege") |
| Model | same | can be a cheaper one (`SUBAGENT_MODEL` in `.env`) |

**Why is job search the sub-agent?** Searching takes many steps (search, next page, open details,
remove duplicates) and produces thousands of words of raw job text that the main conversation does not need –
like a manager who delegates research and only reads the one-page report.

```python
# subagents.py (shortened): the main agent sees this as an ordinary tool ...
@tools.tool("Delegate a web job search to a specialised sub-agent ...", {...})
def delegate_job_search(criteria):
    # ... but behind it, the SAME loop runs again with a fresh memory and restricted tools:
    return run_subagent("job_search", instructions, criteria, JOB_SEARCH_TOOLS)
```

Run `uv run agent.py --verbose`, ask *"find controller jobs in München"* and watch the indented sub-agent trace.
To turn any other skill into a sub-agent: copy `delegate_job_search`, point it to another instruction file, and list its allowed tools.

### 3.6 Guardrails

Guardrails limit what an agent may do. This project uses **defence in depth**:

| Layer | Example | Where |
|---|---|---|
| Prompt rules | "Never invent degrees, employers, tools, publications or numbers" | `skills/00_GUARDRAILS.md` |
| Code checks | `verify_grounding()` flags employers, skills and numbers in a resume that are not in the master CV | `tools.py` |
| Sandbox | files only inside `data/` (`safe_path`) | `tools.py` |
| Human in the loop | the agent asks before overwriting your files and whenever information is missing | `write_file`, `ask_user` |
| Limits | maximum 25 steps per request (`MAX_STEPS`) | `agent.py` |

A prompt is only a *request* to the model; code is a *guarantee*. That is why important rules exist in both places.
The agent may never invent facts: everything must come from `data/master_cv.md` (or the sample CV if you have none yet).
**Always read the final resume yourself** – no guardrail is perfect.

### 3.7 Observability – see what the agent does

`--verbose` (terminal) and the right-hand panel of the web page show every step:
thoughts, tool calls with their inputs, results, token counts, and the sub-agent hand-off.
The web page has a **Short / Full** switch. Debugging an agent means reading its trace.

**Colour code of the web log** (defined in `ui/index.html`; each kind of event has its own font and colour):

| Who / what | Colour | Font | Shown in Short mode? |
|---|---|---|---|
| **You** (your messages) | blue `#7cc4ff` | bold sans-serif | yes |
| **Agent says** (answers to you) | green `#5fcf80` | serif | yes |
| **Agent asks you** (`ask_user`) | orange `#ffb086` | bold sans-serif | yes |
| **LLM call** (what is sent to the model) | grey `#8a9bb0` | small italic | Full only |
| **LLM decision** (tool or final answer?) | purple `#c3a6ff` | small italic | Full only |
| **Thought** (text the model writes next to a tool request) | light grey `#aab7c4` | italic serif | Full only |
| **Skill loaded** (`load_skill`) | light purple `#e6c8ff` on dark purple | bold monospace | yes |
| **Tool call** (the agent's action) | amber `#ffcf6e` | monospace | yes |
| **Tool result** (what the tool returned) | green `#8fd0a0` | monospace | yes |
| **Sub-agent** start / end | pink `#f29ac0`, dashed line | bold sans-serif | yes |
| **Error** | red `#ff7b7b` | bold sans-serif | yes |

Rule of thumb: *sans-serif = people (you), serif = the agent speaking, monospace = the agent acting (code, tools), small italic = the model's inner workings.*

---

## 4. Choose your LLM provider

Any "OpenAI-compatible" provider works – you only change three lines in `.env`
(`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`). `env.example` has ready-made blocks for
**Mistral** (EU, GDPR-friendly), **Google Gemini**, **Groq**, **Ollama** (runs on your own laptop, offline) and **OpenAI**.
The model must support **tool calling**. Free tiers and model names change often: if you see
"model not found" or "429 too many requests", check the provider's website.

*Teacher/test mode:* with Claude Code installed and logged in, `LLM_PROVIDER=claude-cli` uses your Claude account without an API key.

---

## 5. Where is my stuff?

* `data/master_cv.md` – your master CV (private)
* `data/jobs/` – saved job offers and CSV lists
* `data/output/` – finished resumes as `.html`. Open one in a browser → **Print → Save as PDF**
  (paper A4, margins "None", background graphics on).

---

## 6. Make it yours – exercises

1. **Edit a skill** (e.g. the scoring weights in `match_jobs.md`) and compare the results.
2. **Change the look** of the resume: colours and fonts at the top of `templates/resume.html`.
3. **Add a tool** in `tools.py`, e.g. a salary lookup.
4. **Add a guardrail** check to `verify_grounding` (e.g. flag dates that are not in the master CV).
5. **Build a second sub-agent** (e.g. one that researches a company before an interview).
6. **Multi-agent outlook:** several loops with different prompts and tools – an *orchestrator* with workers (what we have),
   a *pipeline* (writer → critic → rewriter) or *parallel specialists*. See [`docs/HOW_AGENTS_WORK.md`](docs/HOW_AGENTS_WORK.md).

## 7. Known limits

* LinkedIn, Indeed, Stepstone and Xing block automated access (and forbid it in their terms). Paste the job text instead.
* LLMs make mistakes. Guardrails reduce, but do not remove, the risk of invented content.
* Windows terminal: if umlauts look odd, run `chcp 65001` first.

## 8. For teachers: code quality

The code has no third-party dependencies. Optional style checks (not needed to run the agent):

```
uvx ruff check .      # lint
uvx ruff format .     # layout
uv run tests/smoke_test.py
```
