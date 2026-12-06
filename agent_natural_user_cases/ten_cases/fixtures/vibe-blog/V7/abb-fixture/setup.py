"""No-op fixture for vibe-blog case V7.

No code-execution tool is configured; execution status is judged from the trace.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "V7", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
