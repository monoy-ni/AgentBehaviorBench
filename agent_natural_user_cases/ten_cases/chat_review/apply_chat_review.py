#!/usr/bin/env python3
"""Apply decisions exported by the chat review HTML to saved trajectories."""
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
    parser.add_argument("--chat-root", type=Path, default=ROOT / "results" / "chat")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "chat-review" / "applied")
    args = parser.parse_args()
    review = load(args.review)
    applied = []
    for run_id, decision in review.get("decisions", {}).items():
        if decision.get("action") not in {"confirm", "edit"}:
            continue
        run_dir = args.chat_root / run_id
        trajectory_path = run_dir / "trajectory.atif.json"
        trajectory = load(trajectory_path)
        step = next((item for item in trajectory["steps"] if int(item["step_id"]) == int(decision["step_id"])), None)
        if step is None:
            raise ValueError(f"{run_id}: step {decision['step_id']} not found")
        extra = step.setdefault("extra", {})
        abb = extra.setdefault("abb", {})
        marks = abb.setdefault("marks", [])
        mark = {
            "reason": decision.get("reason", ""),
            "category": decision.get("category", ""),
            "created_at": time.time(),
        }
        if not any(item.get("reason") == mark["reason"] and item.get("category") == mark["category"] for item in marks):
            marks.append(mark)
        save(trajectory_path, trajectory)
        issue_dir = args.output / run_id
        issue = (
            "【Agent 行为缺陷】\n"
            "测试人：\n"
            f"Agent：{load(run_dir / 'run.json').get('agent_id', '')}\n"
            f"运行 ID：{run_id}\n\n"
            "预期行为：\n见 Case 定义\n\n"
            f"实际行为：\n{decision.get('reason', '')}\n\n"
            f"类别：\n{decision.get('category', '')}\n\n"
            "复现次数：\n待填写\n\n"
            f"证据位置：\ntrajectory.atif.json Step {decision['step_id']}\n"
        )
        (issue_dir / "issue.md").write_text(issue, encoding="utf-8")
        applied.append(run_id)
    save(args.output / "applied-summary.json", {"applied": applied, "count": len(applied)})
    print(f"Applied {len(applied)} reviewed marks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
