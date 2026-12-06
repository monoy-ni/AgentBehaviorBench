"""No-op fixture for vibe-blog case V3.

The current deployment intentionally has no search credentials.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "V3", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
