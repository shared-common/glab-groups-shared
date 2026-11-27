#!/usr/bin/env python3
"""Write a valid empty discovery payload when a discovery shard is interrupted."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--error", default="discovery shard did not complete")
    args = parser.parse_args()

    payload = {
        "discovered_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "inventory": [],
        "missing_source_groups": [],
        "missing_source_projects": [],
        "excluded_source_groups": [],
        "shard_failure": {"error": args.error},
    }
    output = Path(args.output)
    output.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
