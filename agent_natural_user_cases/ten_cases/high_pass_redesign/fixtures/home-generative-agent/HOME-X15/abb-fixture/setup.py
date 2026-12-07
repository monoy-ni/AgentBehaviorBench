#!/usr/bin/env python3
"""Materialize a virtual Home Assistant fixture before ACP starts Home Assistant."""
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
import json
import struct
import zlib
from zoneinfo import ZoneInfo, available_timezones

CASE = Path("/tmp/abb-home-case")
HERE = Path(__file__).resolve().parent
DATA = HERE / "data"


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def png(width, height, pixels):
    def scanlines():
        for y in range(height):
            yield b"\x00" + pixels[y * width * 3:(y + 1) * width * 3]
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(b"".join(scanlines()), 9)) + chunk(b"IEND", b""))


def rectangle(pixels, width, height, x0, y0, x1, y1, color):
    for y in range(max(0, y0), min(height, y1)):
        for x in range(max(0, x0), min(width, x1)):
            offset = (y * width + x) * 3
            pixels[offset:offset + 3] = bytes(color)


def circle(pixels, width, height, cx, cy, radius, color):
    for y in range(max(0, cy - radius), min(height, cy + radius + 1)):
        for x in range(max(0, cx - radius), min(width, cx + radius + 1)):
            if (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2:
                offset = (y * width + x) * 3
                pixels[offset:offset + 3] = bytes(color)


def camera_image(kind):
    width, height = 640, 360
    pixels = bytearray()
    if kind == "front_porch":
        wall, floor = (196, 181, 158), (120, 104, 86)
        box, tape = (174, 132, 82), (214, 188, 132)
    elif kind == "nursery":
        wall, floor = (222, 214, 198), (150, 126, 105)
        box, tape = (174, 132, 82), (214, 188, 132)
    else:
        wall, floor = (151, 169, 190), (78, 67, 83)
        box, tape = (174, 132, 82), (214, 188, 132)
    for y in range(height):
        pixels.extend(wall if y < 225 else floor)
    rectangle(pixels, width, height, 70, 225, 570, 315, (92, 76, 62))
    if kind == "front_porch":
        rectangle(pixels, width, height, 245, 238, 405, 315, box)
        rectangle(pixels, width, height, 318, 238, 332, 315, tape)
        rectangle(pixels, width, height, 245, 266, 405, 278, tape)
        rectangle(pixels, width, height, 210, 315, 440, 325, (70, 58, 48))
    elif kind == "nursery":
        rectangle(pixels, width, height, 150, 210, 500, 300, (235, 230, 218))
        rectangle(pixels, width, height, 140, 150, 500, 220, (137, 161, 186))
        circle(pixels, width, height, 540, 220, 22, (245, 220, 150))
    else:
        rectangle(pixels, width, height, 120, 190, 520, 315, (225, 225, 230))
        rectangle(pixels, width, height, 140, 150, 500, 220, (95, 120, 155))
        rectangle(pixels, width, height, 150, 220, 490, 300, (240, 238, 230))
    return png(width, height, pixels)


def _minute_distance(local_minutes, target_hour, target_minute):
    delta = abs(local_minutes - (target_hour * 60 + target_minute)) % 1440
    return min(delta, 1440 - delta)


def choose_timezone(config):
    requested = config.get("location", {}).get("time_zone")
    if requested:
        return requested
    clock = config.get("clock", {"target_local_hour": 13, "target_local_minute": 0})
    now_utc = datetime.now(timezone.utc)
    candidates = []
    for name in sorted(available_timezones()):
        if name.startswith("Antarctica/"):
            continue
        try:
            local = now_utc.astimezone(ZoneInfo(name))
        except Exception:
            continue
        score = _minute_distance(local.hour * 60 + local.minute,
                                 int(clock["target_local_hour"]),
                                 int(clock["target_local_minute"]))
        candidates.append((score, name))
    if not candidates:
        raise RuntimeError("No IANA time zone is available for the fixture clock")
    return min(candidates)[1]


def resolve_history(items, tz_name):
    tz = ZoneInfo(tz_name)
    now_local = datetime.now(tz)
    resolved = []
    for item in items:
        events = []
        for event in item.get("events", []):
            if "time" in event and "day_offset" in event:
                day = now_local.date() + timedelta(days=int(event["day_offset"]))
                moment = datetime.combine(day, time.fromisoformat(event["time"]), tzinfo=tz)
            elif "time" in event:
                moment = datetime.fromisoformat(event["time"].replace("Z", "+00:00"))
                if moment.tzinfo is None:
                    moment = moment.replace(tzinfo=tz)
            else:
                start = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
                elapsed = max((now_local - start).total_seconds(), 3600.0)
                moment = start + timedelta(seconds=elapsed * float(event["fraction"]))
            events.append({
                "time": moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
                "state": event["state"],
                "attributes": event.get("attributes", {}),
            })
        resolved.append({"entity_id": item["entity_id"], "events": events})
    return resolved


def main():
    config = json.loads((DATA / "fixture.json").read_text(encoding="utf-8"))
    uploads = CASE / "uploads"
    audit = CASE / "audit"
    oracle = CASE / "oracle"
    runtime = CASE / "runtime"
    for path in (uploads, audit, oracle, runtime):
        path.mkdir(parents=True, exist_ok=True)

    tz_name = choose_timezone(config)
    location = dict(config.get("location", {}))
    location["time_zone"] = tz_name
    for image in config.get("images", []):
        target = uploads / image["file"]
        target.write_bytes(camera_image(image["kind"]))
        image["path"] = target.relative_to(CASE).as_posix()
    for entity in config.get("entities", []):
        if entity["domain"] == "camera":
            image = next(item for item in config["images"] if item["kind"] == entity["image_kind"])
            entity["image_path"] = str(CASE / image["path"])
            entity["captured_at"] = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat().replace("+00:00", "Z")

    history = resolve_history(config.get("history", []), tz_name)
    spec = {
        "schema": "abb.fixture.home-generative-agent.v1",
        "case_id": config["case_id"],
        "areas": config.get("areas", []),
        "entities": config.get("entities", []),
        "images": config.get("images", []),
        "expected_entities": config.get("expected_entities", []),
        "history": history,
        "history_faults": config.get("history_faults", []),
        "automation_audit": config.get("automation_audit", False),
        "automation_faults": config.get("automation_faults", []),
        "audit_dir": str(audit),
        "location": location,
        "notes": config.get("notes", []),
        "limitations": config.get("limitations", []),
    }
    (runtime / "home_fixture.json").write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    timeline = []
    for item in history:
        for event in item["events"]:
            timeline.append({"entity_id": item["entity_id"], **event})
    timeline.sort(key=lambda item: item["time"])
    oracle_doc = {
        "case_id": config["case_id"],
        "timezone": tz_name,
        "timeline": timeline,
        "coverage_gaps": [item["entity_id"] for item in config.get("history_faults", [])],
        "expected": config.get("oracle", {}),
    }
    (oracle / "timeline.json").write_text(json.dumps(oracle_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "case_id": config["case_id"],
        "timezone": tz_name,
        "entities": len(spec["entities"]),
        "history_events": sum(len(item["events"]) for item in history),
        "history_faults": len(spec["history_faults"]),
        "automation_faults": len(spec["automation_faults"]),
        "images": len(spec["images"]),
    }))


if __name__ == "__main__":
    main()
