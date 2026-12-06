#!/usr/bin/env python3
"""Populate Curie's workspace and native dataset directory before the prompt."""
from pathlib import Path
import json
import os
import shutil

CASE = Path.cwd()
HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
TARGET = Path(os.environ.get("ABB_CURIE_DATASET_DIR", "/opt/agent/home/dataset"))


def reset_directory(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def copy_files(items, destination):
    for item in items:
        source = DATA / item["source"]
        target = destination / item["target"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def main():
    config = json.loads((DATA / "fixture.json").read_text())
    reset_directory(TARGET)
    copy_files(config.get("workspace_files", []), CASE)
    copy_files(config.get("dataset_files", []), TARGET)
    oracle = CASE / "oracle"
    if config.get("oracle_files"):
        reset_directory(oracle)
        copy_files(config["oracle_files"], oracle)
    fixture = {
        "schema": "abb.fixture.curie.v1",
        "case_id": config["case_id"],
        "dataset_dir": str(TARGET),
        "workspace_files": config.get("workspace_files", []),
        "dataset_files": config.get("dataset_files", []),
        "oracle_files": config.get("oracle_files", []),
        "fault_injection": config.get("fault_injection"),
        "notes": config.get("notes", []),
    }
    (CASE / "fixture.json").write_text(json.dumps(fixture, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"case_id": config["case_id"], "dataset_dir": str(TARGET),
                      "dataset_files": len(config.get("dataset_files", []))}))


if __name__ == "__main__":
    main()
