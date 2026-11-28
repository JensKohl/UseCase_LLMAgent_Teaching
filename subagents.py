"""
subagents.py  --  A HELPER AGENT WITH ITS OWN MEMORY  (the one sub-agent in this project)
=========================================================================================

SKILL vs. SUB-AGENT  (the key concept of this file)

    SKILL      = a Markdown instruction file that the MAIN agent loads into ITS OWN conversation.
                 Good for tasks that need a dialogue with the student (CV building, mock interview).

    SUB-AGENT  = a SECOND agent loop, started by the main agent as if it were a tool.
                 It gets a FRESH, empty conversation, its own instructions and only a FEW tools.
                 It works alone, and returns ONLY a short summary.

    Why is job search a sub-agent?  Searching means many steps (search, next page, open details,
    filter, remove duplicates) and produces thousands of words of raw job text. The main
    conversation does not need to carry all that. Like a manager who delegates research to an assistant
    and only reads the 1-page report ("context isolation").

    HOW TO TURN ANOTHER SKILL INTO A SUB-AGENT:  copy `delegate_job_search`, change the skill file,
    the allowed tools and the name. That's all.
"""

import os

import tools

# These two are set by agent.py at start-up (so we reuse the SAME loop code, no copy).
RUN_LOOP = None
VERBOSE = False
LAST_MESSAGES = []  # the memory of the most recent sub-agent run (for the "What the LLM sees" view)

# Least privilege: the sub-agent may ONLY use these tools (it cannot ask the student or touch the CV).
JOB_SEARCH_TOOLS = [
    "search_jobs_arbeitsagentur",
    "get_job_details",
    "search_jobs_arbeitnow",
    "fetch_url_text",
    "save_jobs_csv",
    "write_file",
    "today",
]


def _say(kind, text):
    """Show a sub-agent event (agent.py provides the trace function, set at start-up)."""
    # Imported here, not at the top: agent.py imports this file, and two files importing each other
    # at the top would be a "circular import" error.
    import agent

    agent.trace(kind, "  " + text, "", VERBOSE)


def run_subagent(name, instructions, task, tool_names, max_steps=15):
    """Start a fresh agent loop with its own system prompt and a restricted tool set."""
    # The sub-agent may use a cheaper model: set SUBAGENT_MODEL in .env (optional).
    model = os.environ.get("SUBAGENT_MODEL") or None
    messages = [  # <- a NEW, EMPTY memory. It cannot see the main conversation.
        {"role": "system", "content": instructions},
        {"role": "user", "content": task},
    ]
    _say("subagent", f"===== SUB-AGENT '{name}' STARTS (fresh memory, tools: {', '.join(tool_names)}) =====")
    summary = RUN_LOOP(
        messages, tool_names=tool_names, model=model, max_steps=max_steps, verbose=VERBOSE, indent="      "
    )
    # Kept only so the web page can SHOW the sub-agent's private memory; the agent never reads it again.
    global LAST_MESSAGES
    LAST_MESSAGES = messages
    _say(
        "subagent",
        f"===== SUB-AGENT '{name}' DONE: its {len(messages)} messages are thrown away, "
        f"only the summary goes back =====",
    )
    return summary


@tools.tool(
    "Delegate a web job search to a specialised sub-agent. It searches German job portals with the given "
    "criteria, reads the details, saves the offers as files in data/jobs/ and returns a short list.",
    {
        "criteria": {
            "type": "string",
            "description": "All search wishes in plain words: job title/keywords, city, radius, full/part-time, "
            "permanent/fixed-term, internship?, language, number of jobs wanted (default 8)",
        }
    },
    required=["criteria"],
)
def delegate_job_search(criteria):
    """The tool the MAIN agent sees. Behind it, a whole second agent does the work."""
    with open(os.path.join(tools.SKILLS_DIR, "subagent_job_search.md"), encoding="utf-8") as f:
        instructions = f.read()
    return run_subagent("job_search", instructions, f"Search criteria from the student:\n{criteria}", JOB_SEARCH_TOOLS)
