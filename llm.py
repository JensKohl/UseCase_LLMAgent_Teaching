"""
llm.py  --  THE "BRAIN" CONNECTOR
=================================

WHAT THIS FILE DOES (in plain words)
    A Large Language Model (LLM) lives on a server of a company (Mistral, Google, OpenAI, ...).
    To talk to it, we send a web request (like your browser does when it opens a page)
    and get an answer back. This file contains the ONE function that does this: `chat()`.

KEY IDEA FOR STUDENTS
    The LLM has NO memory. Every time we call it, we must send the WHOLE conversation again:
        [system prompt, user message, assistant answer, tool result, ...]
    The list of messages IS the "memory" of a chat.  Our program (agent.py) keeps this list.

WHICH PROVIDER?
    Almost all providers copy the same "OpenAI-compatible" format. So the same code works for
    Mistral, Gemini, Groq, OpenRouter, Ollama (local, free) and OpenAI.
    You choose the provider with 3 settings in the file `.env` (see `env.example`).

NO EXTERNAL LIBRARIES: we only use Python's built-in `urllib` and `json`.
"""

import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request


# ---------------------------------------------------------------------------
# 1) SETTINGS: read the provider, model and API key from the file ".env"
# ---------------------------------------------------------------------------
def load_env(path=".env"):
    """Read simple KEY=VALUE lines from a file and put them into the environment.

    Why? Your API key is like a password. We keep it in `.env` (which is NOT uploaded to
    GitHub, see .gitignore) instead of writing it into the code.
    """
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue  # skip empty lines and comments
            key, value = line.split("=", 1)
            # os.environ.setdefault = do not overwrite a variable you already set in the terminal
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _env_provider():
    """Return "claude-cli" (test mode, see section 3) or "" (normal API mode)."""
    load_env()
    return os.environ.get("LLM_PROVIDER", "").lower()


def get_settings():
    """Return (base_url, model, api_key) and complain clearly if something is missing."""
    load_env()
    if _env_provider() == "claude-cli":
        return "claude-cli", os.environ.get("LLM_MODEL", ""), ""  # no URL/key needed, see below
    base_url = os.environ.get("LLM_BASE_URL", "").rstrip("/")
    model = os.environ.get("LLM_MODEL", "")
    api_key = os.environ.get("LLM_API_KEY", "")
    if not base_url or not model:
        raise SystemExit(
            "Missing settings. Copy `env.example` to `.env` and fill in LLM_BASE_URL, LLM_MODEL and LLM_API_KEY."
        )
    return base_url, model, api_key


# ---------------------------------------------------------------------------
# 2) THE ONE FUNCTION THAT TALKS TO THE LLM
# ---------------------------------------------------------------------------
def _api_messages(messages):
    """Keep only the fields every provider accepts.

    Why? The answers we store in `messages` can contain extra fields that one provider adds
    (for example "refusal" or "annotations"). Some providers reject unknown fields when we send the
    conversation back, so we send only the standard ones.
    """
    cleaned = []
    for m in messages:
        if m["role"] == "assistant":
            message = {"role": "assistant", "content": m.get("content") or ""}
            if m.get("tool_calls"):
                message["tool_calls"] = m["tool_calls"]
        elif m["role"] == "tool":
            message = {"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]}
        else:
            message = {"role": m["role"], "content": m["content"]}
        cleaned.append(message)
    return cleaned


def chat(messages, tools=None, model=None, temperature=0.3):
    """Send the conversation to the LLM and return its answer (one "assistant message").

    messages : list of dicts like {"role": "user", "content": "Hello"}
               roles: "system" (rules), "user" (student), "assistant" (LLM), "tool" (tool result)
    tools    : list of tool descriptions (name + what it does + parameters).
               The LLM can NOT run them itself. It can only ASK us to run one.
    returns  : the assistant message as a dict. If the LLM wants a tool it contains
               "tool_calls", otherwise just "content" (the final text answer).
    """
    if _env_provider() == "claude-cli":
        return _chat_via_claude_cli(messages, tools, model)

    base_url, default_model, api_key = get_settings()

    body = {
        "model": model or default_model,
        "messages": _api_messages(messages),
        "temperature": temperature,  # low = more factual/consistent, high = more creative
    }
    if tools:
        # Tools are sent as "function descriptions" in JSON (see tools.py).
        body["tools"] = [{"type": "function", "function": t} for t in tools]

    request = urllib.request.Request(
        base_url + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,  # this is where your key is used
        },
    )

    # Free tiers often answer "429 = too many requests". Then we simply wait and try again.
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                data = json.loads(response.read().decode("utf-8"))
            # The answer looks like {"choices": [{"message": {...}}], "usage": {...}}
            message = data["choices"][0]["message"]
            message["_usage"] = data.get("usage", {})  # token counts, shown in --verbose
            return message
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:500]
            if e.code in (429, 500, 502, 503) and attempt < 3:
                wait = 5 * (attempt + 1)
                print(f"   (provider busy: HTTP {e.code}; waiting {wait}s and retrying)")
                time.sleep(wait)
                continue
            raise SystemExit(f"LLM request failed: HTTP {e.code}\n{detail}") from None
        except urllib.error.URLError as e:
            raise SystemExit(f"Could not reach the LLM server ({e.reason}). Check LLM_BASE_URL / internet.") from None

    raise SystemExit("LLM request failed after several retries.")  # only reached if every attempt was "busy"


# ---------------------------------------------------------------------------
# 3) OPTIONAL TEST MODE: use your Claude login (no API key) via the `claude` program
# ---------------------------------------------------------------------------
# Set LLM_PROVIDER=claude-cli in .env. We start the Claude Code program in "print" mode and feed it
# the conversation as text. That program has no "tool calling" format for OUR tools, so we
# EMULATE it: we describe the tools in the prompt and ask the model to answer with a JSON block.
# Great for testing; for students the normal API route above is the real thing.
def _chat_via_claude_cli(messages, tools, model):
    exe = shutil.which("claude")
    if not exe:
        raise SystemExit("LLM_PROVIDER=claude-cli needs the `claude` program (Claude Code) on your PATH.")

    # Turn the message list into one long text (the "transcript").
    parts = []
    for m in messages:
        role = m["role"]
        if role == "system":
            parts.append("### SYSTEM INSTRUCTIONS\n" + m["content"])
        elif role == "user":
            parts.append("### STUDENT\n" + (m["content"] or ""))
        elif role == "assistant":
            text = m.get("content") or ""
            for c in m.get("tool_calls") or []:
                text += "\n[you requested tool " + c["function"]["name"] + " " + c["function"]["arguments"] + "]"
            parts.append("### YOU (assistant)\n" + text)
        elif role == "tool":
            parts.append("### TOOL RESULT (" + m.get("name", "") + ")\n" + m["content"])

    protocol = "### HOW TO ANSWER\nYou are the brain of an agent. You have NO built-in tools; ignore any others."
    if tools:
        protocol += (
            " The ONLY tools are listed below (JSON schemas). To use tools, reply with ONLY a JSON object in a "
            '```json fence: {"tool_calls": [{"name": "...", "arguments": {...}}]}. Otherwise reply with the '
            "final plain-text answer for the student (no JSON).\n\nTOOLS:\n" + json.dumps(tools, ensure_ascii=False)
        )
    prompt = "\n\n".join(parts) + "\n\n" + protocol + "\n\nNow write your next reply."

    cmd = [
        exe,
        "-p",
        "--tools",
        "",
        "--no-session-persistence",
        "--output-format",
        "json",
        "--system-prompt",
        "You are the language model inside a custom agent program. Follow the protocol exactly.",
    ]
    chosen = model or os.environ.get("LLM_MODEL", "")
    if chosen:
        cmd += ["--model", chosen]
    run = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=300)
    if run.returncode != 0:
        raise SystemExit("claude CLI failed: " + (run.stderr or run.stdout)[:500])
    text = (json.loads(run.stdout).get("result") or "").strip()

    message = {"role": "assistant", "content": text, "_usage": {}}
    match = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S) or re.fullmatch(r"\s*(\{.*\})\s*", text, re.S)
    if tools and match:
        try:
            calls = json.loads(match.group(1)).get("tool_calls", [])
            message["tool_calls"] = [
                {
                    "id": f"call_{i}",
                    "type": "function",
                    "function": {
                        "name": c["name"],
                        "arguments": json.dumps(c.get("arguments", {}), ensure_ascii=False),
                    },
                }
                for i, c in enumerate(calls)
            ]
            message["content"] = ""
        except (json.JSONDecodeError, KeyError, TypeError):
            pass  # not valid tool JSON -> treat as normal text
    return message
