"""
smoke_test.py  --  "DOES IT RUN?" TEST (no LLM, no API key needed; internet only for step 4)

Run:  uv run tests/smoke_test.py

A smoke test is a quick check that the main parts work at all (the name comes from electronics:
power it on - does smoke come out?). It also teaches that tools are normal Python and testable
without any AI.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tools  # noqa: E402

# Tests must not depend on a student's private master_cv.md (or on a sample CV the agent has regenerated):
# they always use a fixed fictional CV stored next to this test.
FIXTURE_CV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixture_master_cv.md")
tools.master_cv_path = lambda: FIXTURE_CV


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"  ({detail})" if detail and not ok else ""))
    return ok


results = []

# 1) Skills can be found and loaded
index = tools.skill_index()
results.append(check("skill index lists 9 skills", index.count("\n") + 1 == 9, index))
results.append(check("load_skill works", "STAR" in tools.run_tool("load_skill", {"name": "interview_stories_star"})))

# 2) File sandbox blocks escaping from data/
escape_attempt = tools.run_tool("read_file", {"path": "../agent.py"})
results.append(check("sandbox blocks '../' paths", "Access denied" in escape_attempt))
results.append(check("sample CV is readable", "Lena Hoffmann" in tools.run_tool("read_file", {"path": "MASTER_CV"})))

# 3) Resume rendering + the anti-hallucination guardrail
good = {
    "name": "Lena Hoffmann",
    "title": "Controlling",
    "contact": ["a@b.de"],
    "experience": [
        {
            "org": "Allianz SE",
            "role": "Working student",
            "period": "2024-2025",
            "bullets": ["Reduced closing time from 10 to 8 days (20 %) by automating reports in VBA."],
        }
    ],
    "skills": ["Excel", "VBA"],
}
msg = tools.run_tool("render_resume_html", {"filename": "_smoke.html", "language": "en", "resume": good})
results.append(check("render + grounding passes for true facts", "Grounding check passed" in msg, msg))

fake = json.loads(json.dumps(good))
fake["experience"][0]["org"] = "Goldman Sachs"  # invented employer
fake["experience"][0]["bullets"] = ["Increased revenue by 73 % by doing magic."]  # invented number
fake["skills"].append("Rust")  # invented skill
msg = tools.run_tool("render_resume_html", {"filename": "_smoke.html", "language": "en", "resume": fake})
results.append(
    check(
        "guardrail catches invented employer, number and skill",
        all(w in msg for w in ("Goldman Sachs", "73", "Rust")),
        msg,
    )
)
os.remove(os.path.join(tools.DATA_DIR, "output", "_smoke.html"))

# 4) Job API (needs internet; reports SKIP instead of failing when offline)
try:
    out = json.loads(tools.run_tool("search_jobs_arbeitsagentur", {"was": "Controller", "wo": "München", "size": 3}))
    results.append(check("Arbeitsagentur API returns jobs", len(out["jobs"]) > 0))
except Exception as e:  # noqa: BLE001
    print(f"SKIP  Arbeitsagentur API ({e})")

print("\nALL OK" if all(results) else "\nSOME TESTS FAILED")
sys.exit(0 if all(results) else 1)
