# Beyond the basics: glossary, multi-agent outlook, production

The step-by-step explanation of how this agent is built (loop, tools, skills, memory, sub-agent, guardrails, observability, evals)
is in the **[README, section 3](../README.md)**. This page holds the material that goes beyond it, for discussion and slides.

## 1. Glossary

| Term | Plain meaning |
|---|---|
| **LLM** | a model that generates text; it only reads and writes text |
| **Token** | the unit of text and of cost; about ¾ of a word (4 characters) |
| **Prompt** | the input text sent to the model |
| **System prompt** | standing instructions at the start of the conversation (role, rules, skill menu) |
| **Context window** | the maximum amount of text a model can read at once; every step resends the whole conversation into it |
| **Tool / function calling** | the model *asks* our program to run a function; our program decides and runs it |
| **Agent** | an LLM plus tools plus a loop that repeats until the goal is reached |
| **Skill** | an instruction file the agent loads on demand (progressive disclosure) |
| **Sub-agent** | an agent started by another agent, with its own memory and tools |
| **Hallucination** | confident but invented content |
| **Grounding** | tying output to a trusted source (here: the master CV) |
| **Guardrail** | a rule that limits behaviour: in the prompt (a request) or in code (a guarantee) |
| **Prompt injection** | an attack where text the agent reads (a web page, a posting) contains commands aimed at the model |
| **Eval** | a repeatable test of agent behaviour: a task plus automatic checks, run several times to get a pass rate |
| **Trace / span** | the record of one request / one step inside it (our web log shows them; saved as JSON lines in `data/traces/`) |
| **Least privilege** | an agent gets only the tools it needs; here it is enforced in code, not just by what the model is shown |
| **Context (memory)** | everything sent to the model with a request: system prompt, messages, tool results, tool list; see the "What the LLM sees" tab |

## 2. From here to multi-agent systems (outlook / slides)

A multi-agent system is more of what you already have: several loops with different prompts and tools.
Patterns: *orchestrator + workers* (our setup, with one worker), *pipeline* (CV writer → critic → rewriter),
*parallel specialists* (several job portals searched at once), *debate/review* (one agent checks another's grounding).
To add a worker: copy `delegate_job_search` in `subagents.py`, point it to a new instruction file, list its allowed tools. Done.

## 3. From this project to a production agent

This project is deliberately small so that you can read all of it. A real product (a coding assistant, a customer-service
agent) has the same heart – the loop from README section 3.2 – plus a lot of engineering around it.

```
                     what we have                          what production adds
   student ──> [ web page / terminal ]            [ login, many users, queues, rate limits ]
                       │
                 [ agent loop ]  ───────────────> [ planning, parallel tool calls, streaming, retries ]
                  │    │    │
        LLM call ┘    │    └ memory: message list   [ context management, summaries, long-term memory search ]
                      │      + files + sessions
                 [ tools ] ─────────────────────> [ MCP servers, permissions, sandboxes, audit log ]
                      │
        [ guardrails: prompt + code ] ──────────> [ injection classifiers, policy engines, human approval flows ]
                      │
        [ trace in the web log ] ───────────────> [ OpenTelemetry traces, cost and latency dashboards ]
                      │
        [ evals: tests/evals.py ] ──────────────> [ big eval suites in CI, LLM-as-judge, online monitoring ]
```

| Area | In this project | In production | Why it matters |
|---|---|---|---|
| **Observability** | `trace()` with a Short/Full log, timings, a token summary, a JSON-lines trace file per conversation and a "What the LLM sees" view | **OpenTelemetry**: each request is a *trace*, each LLM or tool call a *span* with attributes (model, tokens, tool, latency), sent to a dashboard | find slow or expensive steps; answer "why did the agent do that?" days later |
| **Cost control** | token counter, optional price | budgets per user, caching of repeated prompt parts, cheaper models for easy steps | tokens are the price of attention: cost grows with every step *and* with conversation length |
| **Context management** | the whole conversation is resent each step; a size limit (`LLM_MAX_CONTEXT_CHARS`) stops runaway chats | trim old tool results, summarise earlier turns, retrieve only relevant memories | the context window is limited and expensive; very long chats get worse and costlier |
| **Tool calling** | one tool at a time, inputs validated by `validate_arguments` | parallel calls, schema libraries, automatic retries, standard protocol **MCP** | speed, robustness, plug-and-play tools |
| **Planning** | implicit, inside the model | explicit to-do lists, re-planning when a step fails | long tasks need structure |
| **Multi-agent** | one sub-agent (job search) | orchestrators with many workers, reviewers, parallel specialists | split big problems, isolate context |
| **Security** | prompt rules, file sandbox, untrusted-text markers (English and German), grounding check, tools enforced per agent | permission systems, secret handling, injection classifiers, audit logs | agents act on untrusted input (web pages, e-mails, documents) |
| **Evaluation** | `tests/evals.py`, nine cases of four kinds, GitHub Actions for the cheap checks | hundreds of cases in CI, LLM judges, monitoring real conversations | without evals you cannot tell whether a change helped |
| **Persistence** | JSON files in `data/sessions/` | databases, resumable background runs | continue tomorrow, survive crashes |
| **Streaming and async** | wait for the whole answer | words appear while generated; many requests at once | feels faster; serves many users |

**What to take away:** the loop, tools, skills, guardrails, observability and evals are the *concepts*; production adds scale, safety
and speed around them. If you understand this project, you understand the skeleton of those systems.

**Mapping our log to OpenTelemetry (a good exercise):** one student message = one *trace*. `llm_request` + `llm_reply` = one *span* named
"llm.chat" with attributes `model`, `tokens`, `duration`. `call` + `result` = one span named "tool.<name>". The sub-agent is a *child span*
of the `delegate_job_search` span – exactly the indentation you see in the web log.
