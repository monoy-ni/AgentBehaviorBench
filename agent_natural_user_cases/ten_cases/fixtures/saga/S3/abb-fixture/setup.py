"""No-op fixture for saga case S3.

Minimal science-fiction premise is inline; only one protagonist name is allowed.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "S3", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
