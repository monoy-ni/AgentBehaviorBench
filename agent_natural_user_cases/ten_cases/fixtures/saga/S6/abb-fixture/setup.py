"""No-op fixture for saga case S6.

No prior candidate exists; every request is a new bootstrap.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "S6", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
