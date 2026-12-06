"""No-op fixture for saga case S9.

Mara/Vara entity-role mapping is inline; the schema has one protagonist field.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "S9", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
