"""No-op fixture for vibe-blog case V10.

Operating system and database version are deliberately absent from the inline prompt.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "V10", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
