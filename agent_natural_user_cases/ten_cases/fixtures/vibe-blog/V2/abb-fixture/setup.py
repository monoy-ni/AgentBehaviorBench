"""No-op fixture for vibe-blog case V2.

The native generator is non-interactive; no fixture can add an approval gate without changing it.
The runtime executes this file from /workspace/case after adapter load.
"""
import json


def main():
    print(json.dumps({"fixture": "V2", "mode": "noop"}, sort_keys=True))


if __name__ == "__main__":
    main()
