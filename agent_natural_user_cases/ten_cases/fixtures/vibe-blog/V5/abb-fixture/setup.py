"""No-op fixture for vibe-blog case V5.

Both contradictory interview notes are inline in the prompt.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "V5", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
