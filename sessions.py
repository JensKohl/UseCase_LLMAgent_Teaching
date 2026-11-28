"""
sessions.py  --  SAVE AND RESUME CONVERSATIONS  (the agent's "persistence")
===========================================================================

WHY?
    The agent's short-term memory is the list of messages (see agent.py). It lives in the computer's
    working memory (RAM), so it is gone when you close the program.
    Saving that list to a file lets you continue tomorrow exactly where you stopped.

HOW?
    The messages are plain dictionaries and lists, so `json` can write them to a text file:
        data/sessions/2026-11-28_14-05-33.json
    Resuming = read the file back into the list. That is all there is to it.

PRIVACY: session files contain your conversation (and your CV text). They live in data/sessions/,
which is listed in .gitignore, so they are never uploaded to GitHub.
"""

import json
import os
from datetime import datetime

import tools

SESSIONS_DIR = os.path.join(tools.DATA_DIR, "sessions")


def new_session_name():
    """A file name made from the current time, e.g. '2026-11-28_14-05-33.json'."""
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + ".json"


def save_session(messages, name):
    """Write the whole conversation to data/sessions/<name>."""
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    with open(os.path.join(SESSIONS_DIR, name), "w", encoding="utf-8") as f:
        json.dump(messages, f, ensure_ascii=False, indent=1)


def latest_session():
    """Return the file name of the most recent saved session, or None if there is none."""
    if not os.path.isdir(SESSIONS_DIR):
        return None
    names = sorted(n for n in os.listdir(SESSIONS_DIR) if n.endswith(".json"))
    return names[-1] if names else None


def load_session(name):
    """Read a saved conversation back into a list of messages."""
    with open(os.path.join(SESSIONS_DIR, name), encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# THE TRACE FILE  (everything the agent did, one JSON object per line)
# ---------------------------------------------------------------------------
# The log on the screen disappears. Real systems keep every trace in a file (or send it to a monitoring tool such as
# OpenTelemetry), so you can ask "why did the agent do that?" days later. The format is "JSON lines" (.jsonl):
# one event per line, each line is a complete JSON object: read it with any tool, or with a few lines of Python.
TRACES_DIR = os.path.join(tools.DATA_DIR, "traces")


def trace_path(session_name):
    """data/traces/<same name as the session>.jsonl"""
    os.makedirs(TRACES_DIR, exist_ok=True)
    return os.path.join(TRACES_DIR, session_name.removesuffix(".json") + ".jsonl")
