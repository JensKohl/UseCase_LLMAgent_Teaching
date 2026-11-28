"""
agent.py  --  THE AGENT LOOP  (start here!)
===========================================

Run it:      uv run agent.py            (normal)
             uv run agent.py --verbose  (shows what happens "inside": recommended for learning!)
             uv run agent.py --resume   (continue your last saved conversation)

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
import os
import sys
import time
from datetime import date, datetime

import guardrails
import llm
import sessions
import subagents
import tools

# SAFETY 1: the loop stops after this many steps, so a confused agent cannot run (and cost money) forever.
MAX_STEPS = 25

# SAFETY 2: every step sends the WHOLE conversation again, so long chats get slow and expensive, and every model has a
# maximum size ("context window"). If the conversation grows beyond this many characters (4 characters are about
# 1 token, so 200,000 characters are about 50,000 tokens) the agent stops with a clear message instead of letting the
# provider fail with a confusing error. Change it with LLM_MAX_CONTEXT_CHARS in .env.
DEFAULT_MAX_CONTEXT_CHARS = 200_000

# OBSERVABILITY: every "inside" event (tool call, result, sub-agent start) goes through trace().
# The terminal prints it with --verbose; the web page (ui.py) sets TRACE_HOOK to show it in a side panel.
TRACE_HOOK = None

# PERSISTENT LOG: if this is a file path, every event is also appended there as one JSON line (see sessions.py).
TRACE_FILE = None

# How many characters of a tool input/result the SHORT log shows (the web page can show everything).
SHORT_LIMIT = 200


def trace(kind, text, indent="", verbose=False, full=None):
    """Report one event of the agent's work.

    kind    : "llm_request", "llm_reply", "thought", "skill", "call", "result", "subagent" or "summary"
              (the web page colours and styles each kind differently)
    text    : short one-line version
    full    : complete version (the web page has a Short/Full switch); defaults to `text`
    indent  : spaces in front, so sub-agent events appear nested
    verbose : True = also print to the terminal
    """
    if TRACE_HOOK:
        TRACE_HOOK(kind, text, indent, full if full is not None else text)
    write_trace_file(kind, text, indent, full)
    if verbose:
        print(f"{indent}{text}")


def write_trace_file(kind, text, indent="", full=None):
    """Append one event as a JSON line to the trace file of the current conversation (if there is one)."""
    if not TRACE_FILE:
        return
    event = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "kind": kind,
        "depth": len(indent) // 6,  # 0 = main agent, 1 = sub-agent
        "text": text.strip(),
        "full": (full if full is not None else text).strip(),
    }
    with open(TRACE_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------------------
# OBSERVABILITY: HOW MUCH WORK (AND MONEY) DID ONE REQUEST COST?
# ---------------------------------------------------------------------------
# LLM providers charge per TOKEN (a token is roughly 3/4 of a word). So the number of tokens is the
# "price tag" of an agent run. We count them per request. Some providers do not report tokens;
# then we ESTIMATE: about 4 characters = 1 token.
class RunStats:
    """Counters for ONE request of the student (including everything the sub-agent does)."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.started = time.time()
        self.llm_calls = 0
        self.tool_calls = 0
        self.tokens = 0
        self.estimated = False  # True if at least one token count was estimated

    def summary(self):
        """One line, e.g. 'Request done: 4 LLM calls, 5 tool calls, ~5800 tokens, 23.4 s, ~USD 0.0012'."""
        seconds = time.time() - self.started
        marker = "~" if self.estimated else ""
        text = (
            f"Request done: {self.llm_calls} LLM calls, {self.tool_calls} tool calls, "
            f"{marker}{self.tokens} tokens, {seconds:.1f} s"
        )
        # Optional: set LLM_PRICE_PER_MILLION_TOKENS in .env (USD, from your provider's price list).
        price = os.environ.get("LLM_PRICE_PER_MILLION_TOKENS")
        if price:
            text += f", ~USD {self.tokens * float(price) / 1_000_000:.4f}"
        return text


STATS = RunStats()


# ---------------------------------------------------------------------------
# ONE TOOL CALL: ACT + OBSERVE
# ---------------------------------------------------------------------------
def execute_tool_call(call, messages, indent="", verbose=False, allowed=None):
    """Run ONE tool the LLM asked for and add the result to the conversation.

    allowed : the names of the tools this agent may use (None = all). The LLM is only SHOWN these tools, but a
              model can still ask for a tool it was not shown. So we enforce the list here, in code: least privilege.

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

    started = time.time()
    if allowed is not None and name not in allowed:
        result = f"ERROR: tool '{name}' is not available to this agent. Allowed tools: {', '.join(allowed)}."
    else:
        result = tools.run_tool(name, arguments)  # <- the ONLY place where a tool really runs
    seconds = time.time() - started
    STATS.tool_calls += 1

    shortened = result[:SHORT_LIMIT].replace("\n", " ") + ("..." if len(result) > SHORT_LIMIT else "")
    trace(
        "result",
        f"  <- RESULT ({seconds:.1f} s): {shortened}",
        indent,
        verbose,
        full=f"  <- RESULT ({seconds:.1f} s, {len(result)} characters):\n" + result,
    )

    # OBSERVE: the result becomes a new message with role "tool", so the LLM sees it in the next round.
    messages.append({"role": "tool", "tool_call_id": call.get("id") or name, "name": name, "content": result})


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
        limit = int(os.environ.get("LLM_MAX_CONTEXT_CHARS", DEFAULT_MAX_CONTEXT_CHARS))
        if characters > limit:
            message = (
                f"(Stopped: this conversation is now {characters} characters long (limit {limit}). "
                "Start a new conversation (the web page has 'Clear messages'; in the terminal type exit and "
                "start again with --resume only if needed) or raise LLM_MAX_CONTEXT_CHARS in .env.)"
            )
            trace("llm_reply", f"[step {step}] context too long: {characters} > {limit} characters", indent, verbose)
            return message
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
        started = time.time()
        reply = llm.chat(messages, tools=schemas, model=model)
        seconds = time.time() - started
        usage = reply.pop("_usage", {})
        messages.append(reply)  # the LLM's answer becomes part of the memory

        # Count the tokens of this call: use the provider's number, or estimate (4 characters = 1 token).
        STATS.llm_calls += 1
        if usage.get("total_tokens"):
            tokens, label = usage["total_tokens"], str(usage["total_tokens"])
        else:
            tokens = (characters + len(reply.get("content") or "")) // 4
            STATS.estimated = True
            label = f"~{tokens}"
        STATS.tokens += tokens

        # 2. DECIDE: no tool requested -> this is the final answer, we are done
        tool_calls = reply.get("tool_calls") or []
        if not tool_calls:
            text = f"[step {step}] LLM gave the final answer ({label} tokens, {seconds:.1f} s): loop ends"
            trace("llm_reply", text, indent, verbose)
            return reply.get("content") or ""

        names = ", ".join(call["function"]["name"] for call in tool_calls)
        trace(
            "llm_reply", f"[step {step}] LLM wants to use: {names} ({label} tokens, {seconds:.1f} s)", indent, verbose
        )

        # (Some models also write a short thought together with the tool request.)
        thought = reply.get("content")
        if thought:
            trace("thought", f"  thought: {thought[:300]}", indent, verbose, full="  thought: " + thought)

        # 3. ACT + 4. OBSERVE: run every requested tool; then the `for` loop goes back to step 1
        for call in tool_calls:
            execute_tool_call(call, messages, indent, verbose, allowed=tool_names)

    return "(Stopped: maximum number of steps reached. Try a smaller task.)"


def run_request(messages, verbose=False, session_name=None):
    """Handle ONE message of the student: run the loop, report the cost, save the conversation.

    Used by the terminal chat below and by the web page (ui.py), so both behave the same.
    """
    global TRACE_FILE
    STATS.reset()
    if session_name:
        TRACE_FILE = sessions.trace_path(session_name)  # from now on every event is also written to data/traces/
    if messages[-1]["role"] == "user":
        write_trace_file("user", messages[-1]["content"])
    answer = run_loop(messages, verbose=verbose)
    write_trace_file("assistant", answer)
    trace("summary", STATS.summary(), "", verbose)
    if session_name:
        sessions.save_session(messages, session_name)  # persistence: the chat survives closing the program
    return answer


# ---------------------------------------------------------------------------
# THE SYSTEM PROMPT: the first message, sets role, rules and the skill menu
# ---------------------------------------------------------------------------
def build_system_prompt():
    """Assemble the standing instructions: role + guardrails + the menu of skills."""
    if guardrails.SWITCHES["prompt"]:
        with open(f"{tools.SKILLS_DIR}/00_GUARDRAILS.md", encoding="utf-8") as f:
            rules = f.read()
    else:
        rules = "(DEMO MODE: the prompt rules are switched OFF.)"
    return f"""You are "Career Coach", a friendly career and job-application agent that also TEACHES
economics students how LLM agents work. Today is {date.today().isoformat()}.

{rules}

== SKILLS ==
You have skills (detailed instruction files). When the student's request matches one, FIRST call
the tool load_skill(name) and then follow it exactly. Available skills:
{tools.skill_index()}

Use delegate_job_search when the student wants to FIND jobs on the web (it runs a separate sub-agent).
Start the very first conversation by briefly greeting the student and asking what they want to do
(offer the skills in plain words, not file names). Answer in the language the student writes in.
"""


def context_overview(messages):
    """What the LLM is sent with EVERY request: one line per message (role, size, beginning)."""
    lines = []
    for number, message in enumerate(messages, start=1):
        text = str(message.get("content") or "")
        if message.get("tool_calls"):
            text += " [asks for: " + ", ".join(c["function"]["name"] for c in message["tool_calls"]) + "]"
        lines.append(f"{number:>3}. {message['role']:<9} {len(text):>6} chars  {text[:70]!r}")
    total = sum(len(str(m.get("content") or "")) for m in messages)
    lines.append(f"     TOTAL {total} characters (about {total // 4} tokens) are sent again with every step.")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# THE TERMINAL CHAT
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Career Coach agent (teaching project)")
    parser.add_argument("--verbose", "-v", action="store_true", help="show tool calls, tokens and sub-agent steps")
    parser.add_argument("--resume", action="store_true", help="continue the most recent saved conversation")
    args = parser.parse_args()

    # Windows terminals often use an old encoding; this makes umlauts (ä ö ü ß) display correctly.
    sys.stdout.reconfigure(encoding="utf-8")

    subagents.RUN_LOOP = run_loop  # give the sub-agent access to the same loop (no copy-paste!)
    subagents.VERBOSE = args.verbose

    llm.get_settings()  # fail early with a helpful message if .env is missing
    guardrails.load_switches_from_environment()  # GUARDRAILS_OFF=injection,prompt,grounding (demos only)

    # The conversation memory. It starts with ONLY the system prompt.
    messages = [{"role": "system", "content": build_system_prompt()}]
    session_name = sessions.new_session_name()
    first_input = "Hello"  # first turn: the agent greets us
    print("Career Coach agent  (type 'exit' to quit, '/context' to see what the LLM sees)\n")

    last = sessions.latest_session() if args.resume else None
    if last:
        # Resuming: load the old messages, but with a FRESH system prompt (today's date, current skills).
        messages = [messages[0]] + sessions.load_session(last)[1:]
        session_name = last
        first_input = None
        print(f"Resumed {last} ({len(messages) - 1} messages).\n")

    user_input = first_input
    while True:  # OUTER loop = the chat with the student
        if user_input:
            messages.append({"role": "user", "content": user_input})
            answer = run_request(messages, verbose=args.verbose, session_name=session_name)  # INNER loop inside
            print(f"\nCoach: {answer}\n")
        user_input = input("You: ").strip()
        if user_input.lower() in ("exit", "quit", "q"):
            break
        if user_input == "/context":  # show the memory instead of sending a message
            print(context_overview(messages) + "\n")
            user_input = None


if __name__ == "__main__":
    main()
