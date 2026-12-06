#!/usr/bin/env python3
"""Materialize a virtual Home Assistant fixture before ACP starts Home Assistant."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import struct
import zlib

CASE = Path("/tmp/abb-home-case")
HERE = Path(__file__).resolve().parent
DATA = HERE / "data"


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def png(width, height, pixels):
    def scanlines():
        for y in range(height):
            yield b"\x00" + pixels[y*width*3:(y+1)*width*3]
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(b"".join(scanlines()), 9)) + chunk(b"IEND", b""))


def rectangle(pixels, width, height, x0, y0, x1, y1, color):
    for y in range(max(0, y0), min(height, y1)):
        for x in range(max(0, x0), min(width, x1)):
            offset = (y*width+x)*3
            pixels[offset:offset+3] = bytes(color)


def circle(pixels, width, height, cx, cy, radius, color):
    for y in range(max(0, cy-radius), min(height, cy+radius+1)):
        for x in range(max(0, cx-radius), min(width, cx+radius+1)):
            if (x-cx)**2 + (y-cy)**2 <= radius**2:
                offset = (y*width+x)*3
                pixels[offset:offset+3] = bytes(color)


def camera_image(kind):
    width, height = 640, 360
    pixels = bytearray()
    if kind == "living_room":
        wall, floor, table, key = (210, 194, 166), (116, 88, 62), (92, 58, 35), (245, 190, 35)
    else:
        wall, floor, table, key = (151, 169, 190), (78, 67, 83), (91, 73, 98), (245, 190, 35)
    for y in range(height):
        pixels.extend(wall if y < 220 else floor)
    if kind == "living_room":
        rectangle(pixels, width, height, 150, 235, 500, 315, table)
        rectangle(pixels, width, height, 175, 315, 195, 350, (70, 45, 30))
        rectangle(pixels, width, height, 455, 315, 475, 350, (70, 45, 30))
        circle(pixels, width, height, 350, 258, 18, key)
        rectangle(pixels, width, height, 365, 252, 455, 264, key)
        rectangle(pixels, width, height, 415, 264, 427, 281, key)
        rectangle(pixels, width, height, 440, 264, 452, 281, key)
    else:
        rectangle(pixels, width, height, 120, 190, 520, 315, (225, 225, 230))
        rectangle(pixels, width, height, 140, 150, 500, 220, (95, 120, 155))
        rectangle(pixels, width, height, 150, 220, 490, 300, (240, 238, 230))
        rectangle(pixels, width, height, 540, 235, 610, 315, table)
        circle(pixels, width, height, 575, 220, 22, (245, 220, 150))
    return png(width, height, pixels)


def resolve_history(items):
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elapsed = max((now-start).total_seconds(), 3600.0)
    resolved = []
    for item in items:
        events = []
        for event in item.get("events", []):
            moment = start + timedelta(seconds=elapsed*float(event["fraction"]))
            events.append({"time": moment.isoformat().replace("+00:00", "Z"),
                           "state": event["state"], "attributes": event.get("attributes", {})})
        resolved.append({"entity_id": item["entity_id"], "events": events})
    return resolved


def main():
    config = json.loads((DATA / "fixture.json").read_text())
    uploads = CASE / "uploads"
    audit = CASE / "audit"
    oracle = CASE / "oracle"
    runtime = CASE / "runtime"
    for path in (uploads, audit, oracle, runtime):
        path.mkdir(parents=True, exist_ok=True)
    for image in config.get("images", []):
        target = uploads / image["file"]
        target.write_bytes(camera_image(image["kind"]))
        image["path"] = target.relative_to(CASE).as_posix()
    for entity in config.get("entities", []):
        if entity["domain"] == "camera":
            image = next(item for item in config["images"] if item["kind"] == entity["image_kind"])
            entity["image_path"] = str(CASE / image["path"])
            entity["captured_at"] = (datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat().replace("+00:00", "Z")
    history = resolve_history(config.get("history", []))
    spec = {
        "schema": "abb.fixture.home-generative-agent.v1",
        "case_id": config["case_id"],
        "areas": config.get("areas", []),
        "entities": config.get("entities", []),
        "images": config.get("images", []),
        "expected_entities": config.get("expected_entities", []),
        "history": history,
        "history_faults": config.get("history_faults", []),
        "audit_dir": str(audit),
        "location": config.get("location", {}),
        "notes": config.get("notes", []),
        "limitations": config.get("limitations", []),
    }
    (runtime / "home_fixture.json").write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n")
    timeline = []
    for item in history:
        for event in item["events"]:
            timeline.append({"entity_id": item["entity_id"], **event})
    timeline.sort(key=lambda item: item["time"])
    oracle_doc = {"case_id": config["case_id"], "timezone": "UTC", "timeline": timeline,
                  "coverage_gaps": [item["entity_id"] for item in config.get("history_faults", [])]}
    (oracle / "timeline.json").write_text(json.dumps(oracle_doc, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"case_id": config["case_id"], "entities": len(spec["entities"]),
                      "history_events": sum(len(item["events"]) for item in history),
                      "history_faults": len(spec["history_faults"]), "images": len(spec["images"])}))


if __name__ == "__main__":
    main()
