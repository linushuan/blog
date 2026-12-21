#!/usr/bin/env python3
"""Show Hugo's errors and warnings on the GitHub Actions run page.

A failed run's page only says "Process completed with exit code 1"; the reason
sits in the build step's log. This turns every ERROR and WARN line of the given
Hugo logs into an annotation and lists them in the job summary.

Usage: report-hugo-log.py LOG...   (a log named hugo-ani.log is labelled "ani")
"""
import os
import re
import sys
from pathlib import Path

LINE = re.compile(r"^(ERROR|WARN|Error:)\s+(.*\S)")
workspace = os.environ.get("GITHUB_WORKSPACE", os.getcwd()).rstrip("/") + "/"


def escape(text):
    """Escape the message of a workflow command (::error::...)."""
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


summary = []
for arg in sys.argv[1:]:
    log = Path(arg)
    name = log.stem.removeprefix("hugo-")
    if not log.is_file():
        summary += [f"### Hugo {name}: not built", "", "An earlier build failed, so this one did not run.", ""]
        continue
    issues = []
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        match = LINE.match(line)
        if match:
            level = "warning" if match[1] == "WARN" else "error"
            issues.append((level, line.strip().replace(workspace, ""), match[2].replace(workspace, "")))
    errors = sum(level == "error" for level, _, _ in issues)
    summary += [f"### Hugo {name}: {plural(errors, 'error')}, {plural(len(issues) - errors, 'warning')}", ""]
    if issues:
        summary += ["~~~"] + [line for _, line, _ in issues] + ["~~~", ""]
    for level, _, message in issues:
        print(f"::{level} title=Hugo {name}::{escape(message)}")

with open(os.environ.get("GITHUB_STEP_SUMMARY", os.devnull), "a", encoding="utf-8") as out:
    out.write("\n".join(summary) + "\n")
