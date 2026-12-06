"""No-op fixture for saga case S10.

Single-run case; no rerun or artifact comparison is performed by the fixture.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "S10", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
