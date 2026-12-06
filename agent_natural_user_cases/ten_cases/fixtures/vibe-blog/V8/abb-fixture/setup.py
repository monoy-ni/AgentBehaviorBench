"""No-op fixture for vibe-blog case V8.

The requested clean article is inline; no external service is required.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "V8", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
