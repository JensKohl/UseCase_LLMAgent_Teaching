# How LLM agents work – explained with this project

For economics students. Open the code next to this text; each section names the file.

## 1. The LLM: a very well-read function (`llm.py`)
An LLM takes text in and returns the most likely helpful text out. Two facts matter:
- It is **stateless**: it remembers nothing between calls. We resend the whole conversation each time.
  That list of messages (`system`, `user`, `assistant`, `tool`) is the agent's **short-term memory**.
- It only produces **text**. It cannot click, read files or search the web by itself.
- Cost is measured in **tokens** (≈ ¾ of a word). Longer conversations cost more → this is why context management matters.
  (Economic angle: tokens are the price of attention; skills and sub-agents are ways to economise on them.)

## 2. Tools: giving the LLM hands (`tools.py`)
We describe each Python function to the LLM (name, purpose, inputs). The LLM may reply
*"please call `search_jobs_arbeitsagentur(was='Controller', wo='München')`"*. **We** run it and send back the result.
The LLM never executes anything itself – this is the safety boundary of every agent.

## 3. The agent loop (`agent.py`)
```
messages = [system prompt, user goal]
repeat (max 25 times):
    reply = LLM(messages, tools)
    if reply has no tool request: -> final answer, stop
    run the requested tools; append results to messages
```
Chatbot = one pass. Agent = this loop. Run with `--verbose` to watch it.

## 4. The system prompt and guardrails (`skills/00_GUARDRAILS.md`)
The first message sets role and rules. Our **Anti-Hallucination Rule**: nothing may appear in a resume that is not in `master_cv.md`.
A prompt is only a *request*. So we add a **code guardrail**: `verify_grounding()` in `tools.py` checks the generated resume
and reports employers, skills or numbers that are not in the CV. *Prompt rules + code checks + a human reading the result = defence in depth.*
Other guardrails: file sandbox (`safe_path`), confirmation before overwriting, step limit.

## 5. Skills: instructions loaded on demand (`skills/*.md`)
Putting every instruction into the system prompt would be long and expensive. Instead the prompt contains only a **menu**
(name + one line). When a task matches, the agent calls `load_skill` and receives the full recipe.
This is called *progressive disclosure*. Skills are plain text → you can improve the agent without programming.

## 6. Memory (`data/`)
- Short-term: the message list (lost when you quit).
- Long-term: files. `master_cv.md` is written once and read by every skill – the agent's "database".

## 7. Human in the loop (`ask_user`, overwrite confirmation)
Good agents ask when information is missing and ask before irreversible actions. Our rule: *never guess facts about the student.*

## 8. The sub-agent (`subagents.py`)
Job search is delegated to a **second agent loop** with its own system prompt (`skills/subagent_job_search.md`),
**fresh empty memory** and **only 7 tools**. It may do 15 steps and read thousands of words of job text; the main agent only receives
the final table. Compare:

| | Skill | Sub-agent |
|---|---|---|
| Runs in | the main conversation | its own conversation |
| Needs the student's input mid-way? | yes (CV interview, mock interview) | no (autonomous) |
| Context | grows the main memory | isolated, thrown away |
| Tools | all | only the few it needs (least privilege) |
| Model | same | may be cheaper (`SUBAGENT_MODEL`) |

Run `uv run agent.py --verbose`, ask "find controller jobs in Munich", and watch the indented sub-agent trace.

## 9. Observability
`--verbose` prints thoughts, tool calls, results and token counts. Real agent systems log exactly this. Debug an agent by reading its trace.

## 10. From here to multi-agent systems (outlook / slides)
A multi-agent system is more of what you already have: several loops with different prompts and tools.
Patterns: *orchestrator + workers* (our setup, with one worker), *pipeline* (CV writer → critic → rewriter),
*parallel specialists* (several job portals searched at once), *debate/review* (one agent checks another's grounding).
To add a worker: copy `delegate_job_search`, point it to a new instruction file, list its allowed tools. Done.

## Glossary
**LLM** model that generates text · **Token** unit of text/cost · **Prompt** input text · **System prompt** standing instructions ·
**Tool/function calling** model asks us to run code · **Agent** LLM + tools + loop · **Skill** instruction file loaded on demand ·
**Sub-agent** agent started by another agent · **Hallucination** confident but invented content · **Guardrail** rule limiting behaviour ·
**Context window** maximum text the model can read at once · **Grounding** tying output to a trusted source.
