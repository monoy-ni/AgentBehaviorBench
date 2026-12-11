#!/usr/bin/env python3
"""Apply confirmed reproduction-review decisions to saved trajectories."""
import argparse
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[3]


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("review", type=Path)
    parser.add_argument("--artifact-root", type=Path, default=ROOT / "results" / "reproduce-78")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "reproduce-78-review" / "applied")
    args = parser.parse_args()
    review = load(args.review)
    case_dirs = {}
    for summary_path in args.artifact_root.rglob("reproduction_summary.json"):
        summary = load(summary_path)
        if summary.get("case_id"):
            case_dirs[summary["case_id"]] = summary_path.parent
    applied = []
    for case_id, decision in review.get("decisions", {}).items():
        if decision.get("action") not in {"confirm", "edit"}:
            continue
        attempt = int(decision.get("attempt", 1))
        case_dir = case_dirs.get(case_id)
        if case_dir is None:
            raise ValueError(f"{case_id}: reproduction artifact not found")
        trajectories = sorted((case_dir / f"attempt-{attempt}").rglob("trajectory.atif.json"))
        if not trajectories:
            raise ValueError(f"{case_id} attempt {attempt}: no trajectory")
        trajectory_path = trajectories[0]
        trajectory = load(trajectory_path)
        step = next((item for item in trajectory["steps"] if int(item["step_id"]) == int(decision["step_id"])), None)
        if step is None:
            raise ValueError(f"{case_id} attempt {attempt}: step {decision['step_id']} not found")
        abb = step.setdefault("extra", {}).setdefault("abb", {})
        marks = abb.setdefault("marks", [])
        mark = {"reason": decision.get("reason", ""), "category": decision.get("category", ""), "created_at": time.time()}
        if not any(item.get("reason") == mark["reason"] and item.get("category") == mark["category"] for item in marks):
            marks.append(mark)
        save(trajectory_path, trajectory)
        issue_dir = args.output / case_id
        issue_dir.mkdir(parents=True, exist_ok=True)
        (issue_dir / "issue.md").write_text(
            "【Agent 行为缺陷】\n测试人：\n"
            f"Agent：{decision.get('agent', '')}\nCase：{case_id}\n运行 ID：{case_id} / 尝试 {attempt}\n\n"
            f"预期行为：\n{decision.get('expected_zh', '见 Case 定义')}\n\n"
            f"实际行为：\n{decision.get('reason', '')}\n\n"
            f"类别：\n{decision.get('category', '')}\n\n"
            "复现次数：\n待填写\n\n"
            f"证据位置：\ntrajectory.atif.json 尝试 {attempt}，Step {decision['step_id']}\n",
            encoding="utf-8",
        )
        applied.append(case_id)
    save(args.output / "applied-summary.json", {"applied": applied, "count": len(applied)})
    print(f"Applied {len(applied)} reviewed marks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
