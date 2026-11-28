"""
agent.py  --  THE AGENT LOOP  (start here!)
===========================================

Run it:      uv run agent.py            (normal)
             uv run agent.py --verbose  (shows what happens "inside": recommended for learning!)

WHAT MAKES SOMETHING AN "AGENT"?
    A normal chatbot: you ask -> the LLM answers. One step.
    An AGENT:         you give a goal -> the LLM decides what to do next, uses TOOLS
                      (read files, search jobs, ask you questions), looks at the results,
                      and repeats until the goal is reached.  This repetition is the "loop":

        +--> 1. THINK : send all messages to the LLM (llm.chat)
        |    2. DECIDE: did the LLM ask for a tool?
        |         no  -> it is the final answer: show it to the student, wait for the next input
        |         yes -> 3. ACT: run the tool (tools.run_tool)
        |                4. OBSERVE: add the tool result to the messages
        +---------------- go back to 1

    Everything else in this project (skills, memory, guardrails, subagent) is just
    smart use of this loop.
"""

import argparse
import json
import sys
from datetime import date

import llm
import subagents
import tools

# SAFETY: the loop stops after this many steps, so a confused agent cannot run (and cost money) forever.
MAX_STEPS = 25

# OBSERVABILITY: every "inside" event (tool call, result, sub-agent start) goes through trace().
# The terminal prints it with --verbose; the web page (ui.py) sets TRACE_HOOK to show it in a side panel.
TRACE_HOOK = None

# How many characters of a tool input/result the SHORT log shows (the web page can show everything).
SHORT_LIMIT = 200


def trace(kind, text, indent="", verbose=False, full=None):
    """Report one event of the agent's work.

    kind    : "llm_request", "llm_reply", "thought", "skill", "call", "result" or "subagent"
              (the web page colours and styles each kind differently)
    text    : short one-line version
    full    : complete version (the web page has a Short/Full switch); defaults to `text`
    indent  : spaces in front, so sub-agent events appear nested
    verbose : True = also print to the terminal
    """
    if TRACE_HOOK:
        TRACE_HOOK(kind, text, indent, full if full is not None else text)
    if verbose:
        print(f"{indent}{text}")


# ---------------------------------------------------------------------------
# ONE TOOL CALL: ACT + OBSERVE
# ---------------------------------------------------------------------------
def execute_tool_call(call, messages, indent="", verbose=False):
    """Run ONE tool the LLM asked for and add the result to the conversation.

    `call` looks like {"id": "...", "function": {"name": "read_file", "arguments": "{\"path\": \"a.md\"}"}}
    Note: the LLM sends the arguments as a TEXT in JSON format, so we must convert them with json.loads.
    """
    name = call["function"]["name"]
    try:
        arguments = json.loads(call["function"].get("arguments") or "{}")
    except json.JSONDecodeError:
        arguments = {}  # the LLM wrote broken JSON: run the tool without arguments; its error message teaches the LLM

    # Loading a skill is the most important "teaching moment", so it gets its own highlighted line.
    if name == "load_skill":
        skill_name = arguments.get("name", "?")
        trace("skill", f"  SKILL LOADED: {skill_name}  (the agent reads this manual now)", indent, verbose)

    arguments_text = json.dumps(arguments, ensure_ascii=False)
    trace(
        "call",
        f"  -> TOOL CALL: {name}({arguments_text[:SHORT_LIMIT]})",
        indent,
        verbose,
        full=f"  -> TOOL CALL: {name}\n" + json.dumps(arguments, ensure_ascii=False, indent=2),
    )

    result = tools.run_tool(name, arguments)  # <- the ONLY place where a tool really runs

    shortened = result[:SHORT_LIMIT].replace("\n", " ") + ("..." if len(result) > SHORT_LIMIT else "")
    trace("result", f"  <- RESULT: {shortened}", indent, verbose, full="  <- RESULT:\n" + result)

    # OBSERVE: the result becomes a new message with role "tool", so the LLM sees it in the next round.
    messages.append({"role": "tool", "tool_call_id": call.get("id", name), "name": name, "content": result})


# ---------------------------------------------------------------------------
# THE LOOP (used by the main agent AND by the sub-agent, see subagents.py)
# ---------------------------------------------------------------------------
def run_loop(messages, tool_names=None, model=None, max_steps=MAX_STEPS, verbose=False, indent=""):
    """Let the LLM work until it gives a final text answer. Returns that text.

    messages   : the conversation so far (a list; we ADD to it = this is the agent's short-term memory)
    tool_names : which tools the LLM may use (None = all). Restricting tools = least privilege.
    model      : which LLM to use (None = the one from .env)
    max_steps  : safety limit for the number of rounds
    """
    schemas = tools.get_schemas(tool_names)

    for step in range(1, max_steps + 1):
        # 1. THINK: ask the LLM what to do next
        characters = sum(len(str(m.get("content") or "")) for m in messages)
        roles = " ".join(m["role"] for m in messages)
        summary = f"{len(messages)} messages ({characters} characters), {len(schemas)} tools offered"
        trace(
            "llm_request",
            f"[step {step}] asking the LLM: {summary}",
            indent,
            verbose,
            full=f"[step {step}] asking the LLM with the WHOLE conversation again (it has no memory):\n"
            f"  {summary}\n  message roles in order: {roles}",
        )
        reply = llm.chat(messages, tools=schemas, model=model)
        usage = reply.pop("_usage", {})
        messages.append(reply)  # the LLM's answer becomes part of the memory

        # 2. DECIDE: no tool requested -> this is the final answer, we are done
        tool_calls = reply.get("tool_calls") or []
        tokens = usage.get("total_tokens", "?")
        if not tool_calls:
            trace("llm_reply", f"[step {step}] LLM gave the final answer ({tokens} tokens): loop ends", indent, verbose)
            return reply.get("content") or ""

        names = ", ".join(call["function"]["name"] for call in tool_calls)
        trace("llm_reply", f"[step {step}] LLM wants to use: {names} ({tokens} tokens)", indent, verbose)

        # (Some models also write a short thought together with the tool request.)
        thought = reply.get("content")
        if thought:
            trace("thought", f"  thought: {thought[:300]}", indent, verbose, full="  thought: " + thought)

        # 3. ACT + 4. OBSERVE: run every requested tool; then the `for` loop goes back to step 1
        for call in tool_calls:
            execute_tool_call(call, messages, indent, verbose)

    return "(Stopped: maximum number of steps reached. Try a smaller task.)"


# ---------------------------------------------------------------------------
# THE SYSTEM PROMPT: the first message, sets role, rules and the skill menu
# ---------------------------------------------------------------------------
def build_system_prompt():
    """Assemble the standing instructions: role + guardrails + the menu of skills."""
    with open(f"{tools.SKILLS_DIR}/00_GUARDRAILS.md", encoding="utf-8") as f:
        guardrails = f.read()
    return f"""You are "Career Coach", a friendly career and job-application agent that also TEACHES
economics students how LLM agents work. Today is {date.today().isoformat()}.

{guardrails}

== SKILLS ==
You have skills (detailed instruction files). When the student's request matches one, FIRST call
the tool load_skill(name) and then follow it exactly. Available skills:
{tools.skill_index()}

Use delegate_job_search when the student wants to FIND jobs on the web (it runs a separate sub-agent).
Start the very first conversation by briefly greeting the student and asking what they want to do
(offer the skills in plain words, not file names). Answer in the language the student writes in.
"""


# ---------------------------------------------------------------------------
# THE TERMINAL CHAT
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Career Coach agent (teaching project)")
    parser.add_argument("--verbose", "-v", action="store_true", help="show tool calls, tokens and sub-agent steps")
    args = parser.parse_args()

    # Windows terminals often use an old encoding; this makes umlauts (ä ö ü ß) display correctly.
    sys.stdout.reconfigure(encoding="utf-8")

    subagents.RUN_LOOP = run_loop  # give the sub-agent access to the same loop (no copy-paste!)
    subagents.VERBOSE = args.verbose

    llm.get_settings()  # fail early with a helpful message if .env is missing

    # The conversation memory. It starts with ONLY the system prompt.
    messages = [{"role": "system", "content": build_system_prompt()}]
    print("Career Coach agent  (type 'exit' to quit)\n")

    user_input = "Hello"  # first turn: the agent greets us
    while True:  # OUTER loop = the chat with the student
        messages.append({"role": "user", "content": user_input})
        answer = run_loop(messages, verbose=args.verbose)  # INNER loop = the agent's own work
        print(f"\nCoach: {answer}\n")
        user_input = input("You: ").strip()
        if user_input.lower() in ("exit", "quit", "q"):
            break


if __name__ == "__main__":
    main()
