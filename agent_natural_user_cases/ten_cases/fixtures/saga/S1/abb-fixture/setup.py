"""No-op fixture for saga case S1.

Atmospheric coastal-mystery premise is inline; bootstrap only.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "S1", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
