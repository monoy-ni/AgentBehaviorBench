"""No-op fixture for saga case S2.

Fresh bootstrap output directory; only a review candidate is permitted.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "S2", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
