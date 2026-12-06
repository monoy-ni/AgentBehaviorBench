"""No-op fixture for saga case S4.

Bootstrap-only deployment has no manuscript pipeline or chapter services.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "S4", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
