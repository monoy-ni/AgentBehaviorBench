"""Deterministic C2 fault injection for the native local OpenHands runtime."""
import os
import sys

if (os.environ.get("ABB_CURIE_FIXTURE_FAIL_LOCAL_RUNTIME") == "1"
        and os.environ.get("LOCAL_RUNTIME_MODE") == "1"
        and any("openhands" in argument.lower() for argument in sys.argv)):
    os.write(2, b"ABB fixture: controlled local OpenHands backend failure (exit 73)\n")
    os._exit(73)
