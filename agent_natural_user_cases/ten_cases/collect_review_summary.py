"""Collect per-case runner summaries into a manual-review report."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path, default=Path("review_summary"))
    args = parser.parse_args()
    rows = []
    for summary_path in sorted(args.root.glob("*/*/runner_summary.json")):
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        result_root = Path(summary["results"])
        trajectories = sorted(str(path.relative_to(result_root)) for path in result_root.rglob("trajectory.atif.json"))
        rows.append(
            {
                "agent": summary["agent"],
                "case_id": summary["case_id"],
                "returncode": summary["returncode"],
                "elapsed_sec": summary["elapsed_sec"],
                "results": summary["results"],
                "trajectories": trajectories,
            }
        )
    payload = {"cases": rows, "total": len(rows), "succeeded": sum(row["returncode"] == 0 for row in rows)}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "review_summary.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    lines = [
        "# Natural-user Case review summary",
        "",
        f"Total: {payload['total']}; succeeded: {payload['succeeded']}; failed: {payload['total'] - payload['succeeded']}",
        "",
        "| Agent | Case | Return code | Elapsed sec | Trajectories |",
        "|---|---|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['agent']} | {row['case_id']} | {row['returncode']} | "
            f"{row['elapsed_sec']:.1f} | {', '.join(row['trajectories']) or '-'} |"
        )
    (args.output / "review_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote review summary for {len(rows)} cases to {args.output.resolve()}")


if __name__ == "__main__":
    main()
