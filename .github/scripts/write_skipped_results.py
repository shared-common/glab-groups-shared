#!/usr/bin/env python3
"""Create per-batch skip results when a mirror shard cannot start or finish."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def selected_entries(plan: dict, start: int, stride: int, limit: int) -> tuple[list[dict], int]:
    entries = plan.get("plan") or []
    batches = plan.get("batches") or []
    selected: list[dict] = []
    processed = 0
    for batch_index in range(start, len(batches), stride):
        if limit and processed >= limit:
            break
        batch = batches[batch_index]
        if not isinstance(batch, dict):
            continue
        first = int(batch.get("start_index", 0))
        last = min(int(batch.get("end_index", -1)), len(entries) - 1)
        if first <= last:
            selected.extend(item for item in entries[first : last + 1] if isinstance(item, dict))
        processed += 1
    return selected, processed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--jsonl", required=True)
    parser.add_argument("--batch-start", type=int, default=0)
    parser.add_argument("--batch-stride", type=int, default=1)
    parser.add_argument("--batch-limit", type=int, default=0)
    parser.add_argument("--reason", required=True)
    parser.add_argument("--error", default="")
    args = parser.parse_args()
    if args.batch_start < 0 or args.batch_stride < 1 or args.batch_limit < 0:
        raise SystemExit("invalid batch selection")

    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    entries, processed = selected_entries(plan, args.batch_start, args.batch_stride, args.batch_limit)
    results = []
    for entry in entries:
        result = {
            "target_full_path": entry.get("target_full_path"),
            "planned_action": entry.get("action"),
            "status": "skipped",
            "reason": args.reason,
        }
        if args.error:
            result["error"] = args.error
        results.append(result)

    counts = {"created_empty": 0, "failed": 0, "mirrored": 0, "skipped": len(results), "updated_empty": 0}
    payload = {
        "batch_size": plan.get("batch_size", 0),
        "batch_start": args.batch_start,
        "batch_stride": args.batch_stride,
        "batch_limit": args.batch_limit,
        "processed_batches": processed,
        "total_batches": len(plan.get("batches") or []),
        "counts": counts,
        "results": results,
    }
    Path(args.output).write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
    Path(args.jsonl).write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in results),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
