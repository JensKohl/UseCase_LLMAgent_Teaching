"""
ui.py  --  A SIMPLE WEBSITE FOR THE AGENT   (start:  uv run ui.py   then open http://localhost:8765)
===========================================================================================

The website is just a different "face" for the SAME agent: it calls agent.run_loop() exactly like the
terminal version does. Left: the chat. Right: a live "agent trace" showing every tool call, every
sub-agent hand-off and every file the agent created. Seeing the trace is the point: it makes the
invisible loop visible.

HOW A WEBSITE TALKS TO PYTHON (simplified)
    Browser (index.html, JavaScript)  <--- HTTP requests --->  this file (Python's built-in http.server)
      * every 0.7 s the page asks  GET /api/state?since=N  "what is new since event N?"
      * when you click send it posts  POST /api/send
      * the agent runs in a background thread, so the page stays responsive while it works.

LLM: uses your .env. If there is no .env, it falls back to your Claude login (LLM_PROVIDER=claude-cli).
SECURITY: the server only listens on your own computer (127.0.0.1) and only serves files inside data/.
"""

import contextlib
import json
import mimetypes
import os
import shutil
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import agent
import guardrails
import llm
import sessions
import subagents
import tools

PORT = 8765
UI_DIR = os.path.join(tools.ROOT, "ui")


# ---------------------------------------------------------------------------
# THE SESSION: one conversation, shared by the page (single-user, local use)
# ---------------------------------------------------------------------------
class Session:
    """Everything the page needs to remember: the conversation, the log events and a pending question."""

    def __init__(self):
        # The lock makes sure two threads (web server + agent) never change the event list at the same moment.
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        """Start from zero: only the system prompt is in the agent's memory again."""
        self.messages = [{"role": "system", "content": agent.build_system_prompt()}]
        self.session_name = sessions.new_session_name()  # the file this conversation is saved to
        self.events = []  # everything the page should display, in order
        self.busy = False
        self.question = None  # a question the agent asked the student (ask_user tool)
        self.answer = None
        self.answer_ready = threading.Event()

    def add(self, kind, text, indent="", full=None):
        """Append one event (chat message or log line) that the page will fetch on its next poll."""
        with self.lock:
            self.events.append(
                {
                    "i": len(self.events),
                    "kind": kind,
                    "text": text,
                    "full": full if full is not None else text,
                    "indent": len(indent),
                    "time": time.strftime("%H:%M:%S"),  # shown in the Full log
                }
            )

    def resume_last(self):
        """Load the most recent saved conversation and show its chat messages again."""
        name = sessions.latest_session()
        if not name:
            return False
        self.reset()
        self.session_name = name
        self.messages = [self.messages[0]] + sessions.load_session(name)[1:]  # fresh system prompt + old chat
        for message in self.messages[1:]:
            if message["role"] == "user":
                self.add("user", message["content"])
            elif message["role"] == "assistant" and message.get("content") and not message.get("tool_calls"):
                self.add("assistant", message["content"])
        self.add("summary", f"Resumed saved conversation {name}")
        return True

    # --- called by the agent thread --------------------------------------------------------
    def ask(self, question):
        """Human-in-the-loop on the web: show the question, wait until the student answers."""
        self.question, self.answer = question, None
        self.answer_ready.clear()
        self.add("ask", question)
        self.answer_ready.wait()
        self.question = None
        return self.answer

    def run_agent(self, text):
        """Run one agent turn (runs in a background thread so the web page stays responsive)."""
        try:
            self.messages.append({"role": "user", "content": text})
            reply = agent.run_request(self.messages, session_name=self.session_name)
            self.add("assistant", reply)
        except BaseException as e:  # SystemExit from llm.py also lands here: show it, don't die
            self.add("error", f"{type(e).__name__}: {e}")
        finally:
            self.busy = False


SESSION = Session()


def describe_context():
    """Everything the LLM receives with the NEXT request, for the "What the LLM sees" tab."""

    def simplify(messages):
        shown = []
        for m in messages:
            calls = [c["function"]["name"] + c["function"]["arguments"] for c in m.get("tool_calls") or []]
            shown.append({"role": m["role"], "content": str(m.get("content") or ""), "tool_calls": calls})
        return shown

    schemas = tools.get_schemas()
    return {
        "messages": simplify(SESSION.messages),
        "subagent": simplify(subagents.LAST_MESSAGES),
        "tools": [f"{t['name']}: {t['description']}" for t in schemas],
        "tools_characters": len(json.dumps(schemas)),
        "limit": int(os.environ.get("LLM_MAX_CONTEXT_CHARS", agent.DEFAULT_MAX_CONTEXT_CHARS)),
    }


def trace_hook(kind, text, indent, full):
    """Connected to agent.TRACE_HOOK: forwards every inside-the-agent event to the page."""
    SESSION.add(kind, text.strip(), indent, full.strip())


# ---------------------------------------------------------------------------
# THE WEB SERVER
# ---------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    """Answers the browser's requests. GET = "give me something", POST = "here is something to do"."""

    def log_message(self, *args):  # keep the terminal quiet
        pass

    def _send(self, body, content_type="application/json", status=200):
        """Send an HTTP answer (status code, headers, then the content) back to the browser."""
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, status=200):
        """Shortcut: answer with a Python object converted to JSON."""
        self._send(json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8", status)

    def do_GET(self):
        """Routes: / (the page), /api/state (new events), /api/files (file list), /api/file (open one file)."""
        url = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(url.query)

        if url.path == "/":
            with open(os.path.join(UI_DIR, "index.html"), "rb") as f:
                self._send(f.read(), "text/html; charset=utf-8")
        elif url.path == "/api/state":
            since = int(query.get("since", ["0"])[0])
            self._json(
                {
                    "events": SESSION.events[since:],
                    "busy": SESSION.busy,
                    "question": SESSION.question,
                    "guardrails": guardrails.SWITCHES,
                }
            )
        elif url.path == "/api/context":  # "What the LLM sees": the memory that is sent with every request
            self._json(describe_context())
        elif url.path == "/api/files":
            found = []
            for folder, _, names in os.walk(tools.DATA_DIR):
                for n in sorted(names):
                    found.append(os.path.relpath(os.path.join(folder, n), tools.DATA_DIR).replace("\\", "/"))
            self._json(sorted(found))
        elif url.path == "/api/file":  # view one file of data/ (sandboxed by tools.safe_path)
            try:
                full = tools.safe_path(query.get("path", [""])[0])
                kind = mimetypes.guess_type(full)[0] or "text/plain"
                with open(full, "rb") as f:
                    body = f.read()
                self._send(body, kind + ("; charset=utf-8" if kind.startswith("text") else ""))
            except (ValueError, OSError) as e:
                self._send(str(e), "text/plain", 404)
        else:
            self._send("not found", "text/plain", 404)

    def do_POST(self):
        """Routes: /api/send (student message), /api/answer (answer to a question), /api/reset, /api/resume."""
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        path = urllib.parse.urlparse(self.path).path

        if path == "/api/send" and not SESSION.busy:
            SESSION.busy = True
            SESSION.add("user", body["text"])
            threading.Thread(target=SESSION.run_agent, args=(body["text"],), daemon=True).start()
            self._json({"ok": True})
        elif path == "/api/answer" and SESSION.question:
            SESSION.add("user", body["text"])
            SESSION.answer = body["text"]
            SESSION.answer_ready.set()
            self._json({"ok": True})
        elif path == "/api/guardrail" and body.get("name") in guardrails.SWITCHES and not SESSION.busy:
            guardrails.SWITCHES[body["name"]] = bool(body.get("on"))
            if body["name"] == "prompt":  # the prompt rules live in the system message: rebuild it
                SESSION.messages[0] = {"role": "system", "content": agent.build_system_prompt()}
            state = "ON" if body.get("on") else "OFF (demo only!)"
            SESSION.add("summary", f"Guardrail '{body['name']}' switched {state}")
            self._json({"ok": True, "guardrails": guardrails.SWITCHES})
        elif path == "/api/resume" and not SESSION.busy:
            self._json({"ok": SESSION.resume_last()})
        elif path == "/api/reset" and not SESSION.busy:
            SESSION.reset()
            self._json({"ok": True})
        else:
            self._json({"ok": False, "error": "busy or unknown request"}, 409)


def main():
    """Connect the web page to the agent and start the local web server."""
    sys.stdout.reconfigure(encoding="utf-8")
    llm.load_env()
    if not os.environ.get("LLM_BASE_URL") and not os.environ.get("LLM_PROVIDER"):
        if not shutil.which("claude"):
            raise SystemExit("No LLM configured. Copy `env.example` to `.env` and fill in your provider and API key.")
        os.environ["LLM_PROVIDER"] = "claude-cli"  # no .env -> teacher test mode: use the Claude login
        os.environ.setdefault("LLM_MODEL", "sonnet")
        print("No .env found: using your Claude login (LLM_PROVIDER=claude-cli).")

    # Plug the web page into the agent: events from the loop -> page, questions -> page.
    agent.TRACE_HOOK = trace_hook
    tools.ASK_HANDLER = SESSION.ask
    subagents.RUN_LOOP = agent.run_loop
    guardrails.load_switches_from_environment()  # GUARDRAILS_OFF=... in .env (demos only)
    SESSION.reset()

    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)  # 127.0.0.1 = only this computer
    print(f"Career Coach web page: http://localhost:{PORT}   (Ctrl+C to stop)")
    with contextlib.suppress(KeyboardInterrupt):  # Ctrl+C = normal way to stop
        server.serve_forever()


if __name__ == "__main__":
    main()
