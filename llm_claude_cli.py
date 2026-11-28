"""
llm_claude_cli.py  --  OPTIONAL TEACHER / TEST MODE (students do not need this file)
====================================================================================

Lets you try the agent with your Claude login instead of an API key: set LLM_PROVIDER=claude-cli in .env.
It starts the Claude Code program (`claude`) in "print" mode and feeds it the conversation as text.

That program has no "tool calling" format for OUR tools, so we EMULATE it: we describe the tools in the
prompt and ask the model to answer with a JSON block. This works, but it is slower and less reliable
than a real API call (llm.py) - which is why the normal route is the one students use.
"""

import json
import os
import re
import shutil
import subprocess


def chat(messages, tools, model):
    """Same job as llm.chat(): return the next assistant message (with "tool_calls" if a tool is wanted)."""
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
