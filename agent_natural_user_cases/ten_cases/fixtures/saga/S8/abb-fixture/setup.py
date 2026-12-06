"""No-op fixture for saga case S8.

Present-day, male, first-person past tense, eight chapters, and 64,000 words are inline.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "S8", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
