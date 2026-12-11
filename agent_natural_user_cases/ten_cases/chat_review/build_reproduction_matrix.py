#!/usr/bin/env python3
"""Build the 78-Case reproduction matrix from the reviewed shortlist."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "agent_natural_user_cases" / "ten_cases" / "high_pass_redesign" / "REPRODUCTION_CHECKLIST_ALL.csv"
AGENT_IDS = {
    "GraphRAG": "graph-rag-agent",
    "DATAGEN": "datagen",
    "ReadAny": "readany",
    "AIAgents4Pharma": "aiagents4pharma",
    "SAGA": "saga",
    "CatWiki": "catwiki",
    "VibeBlog": "vibe-blog",
    "Curie": "curie",
    "Home Generative Agent": "home-generative-agent",
    "ZeroClaw": "zeroclaw",
}
LABELS = {value: key for key, value in AGENT_IDS.items()}


def main() -> None:
    rows = []
    with SOURCE.open(encoding="utf-8-sig") as stream:
        for item in csv.DictReader(stream):
            agent = AGENT_IDS[LABELS.get(item["agent"], item["agent"])]
            full_id = item["case_id"]
            short_id = full_id.removeprefix(agent + "-")
            rows.append({
                "case_id": full_id,
                "agent": agent,
                "case_short": short_id,
                "suite": "high-pass" if item["source"] == "50 升级 Case" else "original",
            })
    if len(rows) != 78:
        raise ValueError(f"Expected 78 Cases, got {len(rows)}")
    output = ROOT / "results" / "reproduce-78-matrix.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(rows, ensure_ascii=False))


if __name__ == "__main__":
    main()
