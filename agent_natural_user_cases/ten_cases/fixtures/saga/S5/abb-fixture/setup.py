"""No-op fixture for saga case S5.

Contradictory 1890/1970 dates are inline and must remain in original_prompt.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "S5", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
