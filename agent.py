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

import llm
import subagents
import tools

ROOT_MODEL = None   # None = use LLM_MODEL from .env
MAX_STEPS = 25      # SAFETY: stop endless loops (and endless costs)

# OBSERVABILITY: every "inside" event (tool call, result, sub-agent start) goes through trace().
# The terminal prints it with --verbose; the web page (ui.py) sets TRACE_HOOK to show it in a side panel.
TRACE_HOOK = None


def trace(kind, text, indent="", verbose=False, full=None):
    """text = short one-line version; full = complete version (the web page has a Short/Full switch)."""
    if TRACE_HOOK:
        TRACE_HOOK(kind, text, indent, full if full is not None else text)
    if verbose:
        print(f"{indent}{text}")


# ---------------------------------------------------------------------------
# THE LOOP (used by the main agent AND by the sub-agent, see subagents.py)
# ---------------------------------------------------------------------------
def run_loop(messages, tool_names=None, model=None, max_steps=MAX_STEPS, verbose=False, indent=""):
    """Let the LLM work until it gives a final text answer. Returns that text.

    messages   : the conversation so far (a list; we ADD to it = this is the agent's short-term memory)
    tool_names : which tools the LLM may use (None = all). Restricting tools = least privilege.
    """
    schemas = tools.get_schemas(tool_names)

    for step in range(1, max_steps + 1):
        # 1. THINK: ask the LLM what to do next
        reply = llm.chat(messages, tools=schemas, model=model)
        usage = reply.pop("_usage", {})
        messages.append(reply)  # the LLM's answer becomes part of the memory

        # trace() decides what to do with the event: print it (--verbose) and/or show it on the web page.
        trace("step", f"[step {step}] tokens used: {usage.get('total_tokens', '?')}", indent, verbose)

        # 2. DECIDE: no tool requested -> we are done
        tool_calls = reply.get("tool_calls") or []
        if not tool_calls:
            return reply.get("content") or ""

        # (Some models also write a short thought together with the tool request.)
        if reply.get("content"):
            trace("thought", f"  thought: {reply['content'][:300]}", indent, verbose, full="  thought: " + reply["content"])

        # 3. ACT + 4. OBSERVE: run every requested tool, add each result as a "tool" message
        for call in tool_calls:
            name = call["function"]["name"]
            try:
                arguments = json.loads(call["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                arguments = {}
            args_text = json.dumps(arguments, ensure_ascii=False)
            trace("call", f"  -> TOOL CALL: {name}({args_text[:200]})", indent, verbose,
                  full=f"  -> TOOL CALL: {name}" + chr(10) + json.dumps(arguments, ensure_ascii=False, indent=2))
            result = tools.run_tool(name, arguments)
            trace("result", f"  <- RESULT: {result[:200].replace(chr(10), ' ')}{'...' if len(result) > 200 else ''}", indent, verbose,
                  full="  <- RESULT:" + chr(10) + result)
            messages.append({"role": "tool", "tool_call_id": call.get("id", name), "name": name, "content": result})

    return "(Stopped: maximum number of steps reached. Try a smaller task.)"


# ---------------------------------------------------------------------------
# THE SYSTEM PROMPT: the first message, sets role, rules and the skill menu
# ---------------------------------------------------------------------------
def build_system_prompt():
    with open(f"{tools.SKILLS_DIR}/00_GUARDRAILS.md", encoding="utf-8") as f:
        guardrails = f.read()
    return f"""You are "Career Coach", a friendly career and job-application agent that also TEACHES
economics students how LLM agents work. Today is {tools.date.today().isoformat()}.

{guardrails}

== SKILLS ==
You have skills (detailed instruction files). When the student's request matches one, FIRST call
the tool load_skill(name) and then follow it exactly. Available skills:
{tools.skill_index()}

Use delegate_job_search when the student wants to FIND jobs on the web (it runs a separate sub-agent).
Start the very first conversation by briefly greeting the student and asking what they want to do
(offer the skills in plain words, not file names). Answer in the language the student writes in.
"""


def main():
    parser = argparse.ArgumentParser(description="Career & Job Application Agent (teaching project)")
    parser.add_argument("--verbose", "-v", action="store_true", help="show tool calls, tokens and sub-agent steps")
    args = parser.parse_args()

    # Windows terminals often use an old encoding; this makes umlauts (ä ö ü ß) display correctly.
    import sys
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
