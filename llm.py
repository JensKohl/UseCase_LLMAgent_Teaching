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
    """Return "claude-cli" (test mode, see llm_claude_cli.py) or "" (normal API mode)."""
    load_env()
    return os.environ.get("LLM_PROVIDER", "").lower()


def get_settings():
    """Return (base_url, model, api_key) and complain clearly if something is missing."""
    load_env()
    if _env_provider() == "claude-cli":
        return "claude-cli", os.environ.get("LLM_MODEL", ""), ""  # no URL or key needed, see llm_claude_cli.py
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
        import llm_claude_cli  # optional test mode, kept in its own file so this file stays short

        return llm_claude_cli.chat(messages, tools, model)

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
