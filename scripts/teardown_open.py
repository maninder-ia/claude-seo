#!/usr/bin/env python3
"""Open a teardown run's report in the default browser (Mac, Windows, Linux).

Usage:
    teardown_open.py <run-folder> [--print-only]

Opens ``package/report.html`` when it exists (its file links work there), else
``report.html``. Prints JSON with the path. With --print-only nothing is opened, which is
what to use on a headless machine or when an Artifact tool shows the report instead.
"""
from __future__ import annotations

import argparse
import os
import sys
import webbrowser
from pathlib import Path

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from teardown_common import emit, fail  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--print-only", action="store_true", help="print the path, do not open a browser")
    a = ap.parse_args(argv)
    run = a.run.rstrip("/\\")
    for p in (os.path.join(run, "package", "report.html"), os.path.join(run, "report.html")):
        if os.path.exists(p):
            path = Path(p).resolve()
            opened = False if a.print_only else bool(webbrowser.open(path.as_uri()))
            emit({"report": str(path), "opened": opened})
            return 0
    fail(f"no report.html in {run}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
