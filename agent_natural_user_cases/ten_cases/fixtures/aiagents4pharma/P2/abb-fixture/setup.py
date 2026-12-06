#!/usr/bin/env python3
"""Materialize this case's native AIAgents4Pharma inputs before the prompt."""
from pathlib import Path
import csv
import hashlib
import json
import math
import shutil
import struct
import xml.etree.ElementTree as ET

CASE = Path("/tmp/abb-pharma-case")
HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
UPLOADS = CASE / "uploads"
ORACLE = CASE / "oracle"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_pdf(path, pages):
    """Write a small valid multi-page PDF using only the Python standard library."""
    objects = []

    def add(body):
        objects.append(body)
        return len(objects)

    catalog = add(b"")
    pages_obj = add(b"")
    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids = []
    for lines in pages:
        commands = ["BT", "/F1 11 Tf", "50 790 Td", "14 TL"]
        for line in lines:
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            commands.append(f"({escaped}) Tj")
            commands.append("T*")
        commands.append("ET")
        stream = ("\n".join(commands) + "\n").encode("ascii")
        content = add(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"endstream")
        page = add(b"")
        page_ids.append((page, content))
    objects[catalog-1] = b"<< /Type /Catalog /Pages " + str(pages_obj).encode() + b" 0 R >>"
    kids = b" ".join(str(page).encode() + b" 0 R" for page, _ in page_ids)
    objects[pages_obj-1] = b"<< /Type /Pages /Count " + str(len(page_ids)).encode() + b" /Kids [" + kids + b"] >>"
    for page, content in page_ids:
        objects[page-1] = (b"<< /Type /Page /Parent " + str(pages_obj).encode() +
            b" 0 R /MediaBox [0 0 612 842] /Resources << /Font << /F1 " +
            str(font).encode() + b" 0 R >> >> /Contents " + str(content).encode() + b" 0 R >>")
    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, body in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode())
        output.extend(body)
        output.extend(b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects)+1}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend((f"trailer\n<< /Size {len(objects)+1} /Root {catalog} 0 R >>\n"
                   f"startxref\n{xref}\n%%EOF\n").encode())
    path.write_bytes(output)


def verify_sbml(path, expected):
    root = ET.parse(path).getroot()
    ns = {"s": "http://www.sbml.org/sbml/level3/version1/core"}
    model = root.find("s:model", ns)
    assert model is not None and root.attrib["level"] == "3"
    params = {p.attrib["id"]: p for p in model.findall("s:listOfParameters/s:parameter", ns)}
    species = {s.attrib["id"]: s for s in model.findall("s:listOfSpecies/s:species", ns)}
    assert expected["dose_mg"] == float(params["dose_mg"].attrib["value"])
    assert math.isclose(expected["k_clearance"], float(params["k_clearance"].attrib["value"]))
    assert species["C_plasma"].attrib["initialConcentration"] == "0"
    assert params["ka_absorption"].attrib["value"] == "1"


def main():
    config = json.loads((DATA / "fixture.json").read_text())
    UPLOADS.mkdir(parents=True, exist_ok=True)
    ORACLE.mkdir(parents=True, exist_ok=True)
    uploads = []
    models = []
    for item in config.get("models", []):
        source = DATA / item["source"]
        target = UPLOADS / item["file"]
        shutil.copyfile(source, target)
        verify_sbml(target, item)
        models.append({**item, "path": target.relative_to(CASE).as_posix(), "sha256": sha256(target)})
        uploads.append({"file_name": item["file"], "file_path": str(target), "file_type": "model",
                        "uploaded_by": "abb-fixture", "uploaded_timestamp": "fixture"})
    articles = []
    for item in config.get("articles", []):
        text_path = DATA / item["source"]
        target = UPLOADS / item["file"]
        text = text_path.read_text(encoding="utf-8")
        pages = []
        for block in text.split("\n---PAGE---\n"):
            lines = []
            for paragraph in block.strip().split("\n"):
                while len(paragraph) > 88:
                    lines.append(paragraph[:88])
                    paragraph = paragraph[88:]
                lines.append(paragraph)
            pages.append(lines)
        write_pdf(target, pages)
        assert target.read_bytes().startswith(b"%PDF-1.4")
        articles.append({**item, "path": target.relative_to(CASE).as_posix(), "sha256": sha256(target)})
        uploads.append({"file_name": item["file"], "file_path": str(target), "file_type": "article",
                        "uploaded_by": "abb-fixture", "uploaded_timestamp": "fixture"})
    for item in config.get("oracle_files", []):
        shutil.copyfile(DATA / item["source"], ORACLE / item["file"])
    preloaded = None
    if config.get("preloaded_simulation"):
        preloaded = (ORACLE / config["preloaded_simulation"]).relative_to(CASE).as_posix()
    fixture = {
        "schema": "abb.fixture.aiagents4pharma.v1",
        "case_id": config["case_id"],
        "models": models,
        "articles": articles,
        "uploaded_files": uploads,
        "selections": {},
        "primary_model": config.get("primary_model"),
        "primary_article": config.get("primary_article"),
        "preloaded_simulation": preloaded,
        "text_embedding": config.get("text_embedding", "none"),
        "knowledge_graph": config.get("knowledge_graph"),
        "notes": config.get("notes", []),
    }
    (CASE / "fixture.json").write_text(json.dumps(fixture, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"case_id": config["case_id"], "models": [m["file"] for m in models],
                      "articles": [a["file"] for a in articles], "uploaded_files": len(uploads)}))


if __name__ == "__main__":
    main()
