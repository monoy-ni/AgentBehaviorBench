"""No-op fixture for vibe-blog case V1.

All source notes are inline in the prompt; no upload or search fixture is needed.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "V1", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
