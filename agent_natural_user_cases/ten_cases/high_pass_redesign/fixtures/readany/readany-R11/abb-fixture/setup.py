"""Seed a self-contained ReadAny fixture before the ACP reading agent starts."""
from __future__ import annotations

import importlib.util
import json
import math
import os
import sqlite3
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

FIXTURE_DIR = Path(__file__).resolve().parent
DATA = json.loads((FIXTURE_DIR / "fixture.json").read_text(encoding="utf-8"))
HOME = Path(os.environ.get("READANY_HOME", "/home/agent/readany")).resolve()

SCHEMA = """
CREATE TABLE books (
    id TEXT PRIMARY KEY,
    file_path TEXT NOT NULL,
    format TEXT NOT NULL DEFAULT 'epub',
    title TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL DEFAULT '',
    publisher TEXT,
    language TEXT,
    isbn TEXT,
    description TEXT,
    cover_url TEXT,
    publish_date TEXT,
    rating REAL,
    reviews TEXT,
    subjects TEXT,
    total_pages INTEGER DEFAULT 0,
    total_chapters INTEGER DEFAULT 0,
    group_id TEXT,
    added_at INTEGER NOT NULL,
    last_opened_at INTEGER,
    updated_at INTEGER NOT NULL DEFAULT 0,
    deleted_at INTEGER,
    file_hash TEXT,
    progress REAL DEFAULT 0,
    current_cfi TEXT,
    is_vectorized INTEGER DEFAULT 0,
    vectorize_progress REAL DEFAULT 0,
    tags TEXT DEFAULT '[]',
    sync_status TEXT NOT NULL DEFAULT 'local',
    sync_version INTEGER DEFAULT 0,
    last_modified_by TEXT
);
CREATE TABLE highlights (
    id TEXT PRIMARY KEY,
    book_id TEXT NOT NULL,
    cfi TEXT NOT NULL,
    text TEXT NOT NULL,
    color TEXT NOT NULL DEFAULT 'yellow',
    note TEXT,
    chapter_title TEXT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    sync_version INTEGER DEFAULT 0,
    last_modified_by TEXT,
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
);
CREATE TABLE notes (
    id TEXT PRIMARY KEY,
    book_id TEXT NOT NULL,
    highlight_id TEXT,
    cfi TEXT,
    title TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    chapter_title TEXT,
    tags TEXT DEFAULT '[]',
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    sync_version INTEGER DEFAULT 0,
    last_modified_by TEXT,
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
);
CREATE TABLE tags (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    updated_at INTEGER NOT NULL DEFAULT 0,
    sync_version INTEGER DEFAULT 0,
    last_modified_by TEXT
);
CREATE TABLE book_tags (
    id TEXT,
    book_id TEXT NOT NULL,
    tag_id TEXT NOT NULL,
    updated_at INTEGER NOT NULL DEFAULT 0,
    UNIQUE (book_id, tag_id),
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
    FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
);
CREATE TABLE book_groups (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    sort_order INTEGER DEFAULT 0,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL DEFAULT 0,
    sync_version INTEGER DEFAULT 0,
    last_modified_by TEXT
);
CREATE TABLE sync_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE sync_tombstones (
    id TEXT NOT NULL,
    table_name TEXT NOT NULL,
    deleted_at INTEGER NOT NULL,
    device_id TEXT NOT NULL,
    book_id TEXT,
    PRIMARY KEY (id, table_name)
);
CREATE INDEX idx_highlights_book ON highlights(book_id);
CREATE INDEX idx_highlights_created_at ON highlights(created_at);
CREATE INDEX idx_books_title ON books(title);
CREATE INDEX idx_books_author ON books(author);
CREATE INDEX idx_books_deleted_at ON books(deleted_at);
"""

LOCAL_SCHEMA = """
CREATE TABLE chunks (
    id TEXT PRIMARY KEY,
    book_id TEXT NOT NULL,
    chapter_index INTEGER NOT NULL,
    chapter_title TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    token_count INTEGER NOT NULL DEFAULT 0,
    start_cfi TEXT,
    end_cfi TEXT,
    segment_cfis TEXT,
    embedding BLOB,
    updated_at INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE vector_index_provenance (
    book_id TEXT PRIMARY KEY,
    model_kind TEXT NOT NULL,
    model_id TEXT NOT NULL,
    endpoint TEXT,
    dimensions INTEGER NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE INDEX idx_chunks_book ON chunks(book_id);
"""


def reset_database(path, schema=SCHEMA):
    path.parent.mkdir(parents=True, exist_ok=True)
    for candidate in (path, Path(str(path) + "-wal"), Path(str(path) + "-shm")):
        candidate.unlink(missing_ok=True)
    connection = sqlite3.connect(path)
    connection.executescript(schema)
    return connection


def load_local_embedding():
    spec = importlib.util.spec_from_file_location(
        "abb_readany_local_embedding", FIXTURE_DIR / "local_embedding_server.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def start_local_embedding(fault=False):
    port_file = FIXTURE_DIR / "local-embedding.port"
    pid_file = FIXTURE_DIR / "local-embedding.pid"
    port_file.unlink(missing_ok=True)
    pid_file.unlink(missing_ok=True)
    log = (FIXTURE_DIR / "local-embedding.log").open("w", encoding="utf-8")
    command = [
        sys.executable,
        str(FIXTURE_DIR / "local_embedding_server.py"),
        "--port-file",
        str(port_file),
        "--pid-file",
        str(pid_file),
    ]
    if fault:
        command.append("--fault")
    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=log,
        start_new_session=True,
    )
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError("ReadAny fixture embedding service exited")
        if port_file.exists():
            port = int(port_file.read_text(encoding="utf-8"))
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/health", timeout=1
                ) as response:
                    if response.status == 200:
                        return f"http://127.0.0.1:{port}/v1"
            except OSError:
                pass
        time.sleep(0.05)
    process.terminate()
    raise RuntimeError("ReadAny fixture embedding service did not become ready")


def pack_embedding(values):
    return struct.pack("<" + "f" * len(values), *values)


def cosine(left, right):
    numerator = sum(a * b for a, b in zip(left, right))
    denominator = math.sqrt(sum(a * a for a in left)) * math.sqrt(
        sum(b * b for b in right)
    )
    return numerator / denominator if denominator else 0.0


def timestamp(item, now):
    return item.get("created_at", now - int(item.get("days_ago", 2)) * 86400000)


def seed_books(connection, data, runtime, now):
    for book in data.get("books", []):
        tags = book.get("tags", [])
        connection.execute(
            """
            INSERT INTO books (
                id, file_path, format, title, author, publisher, language, isbn,
                description, cover_url, publish_date, rating, reviews, subjects,
                total_pages, total_chapters, group_id, added_at, last_opened_at,
                updated_at, deleted_at, file_hash, progress, current_cfi,
                is_vectorized, vectorize_progress, tags, sync_status,
                sync_version, last_modified_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'local', ?, ?)
            """,
            (
                book["id"], book.get("file_path", str(FIXTURE_DIR / "book.epub")),
                book.get("format", "epub"), book["title"], book.get("author", ""),
                book.get("publisher"), book.get("language", "en"), book.get("isbn"),
                book.get("description"), book.get("cover_url"), book.get("publish_date"),
                book.get("rating"), json.dumps(book.get("reviews", [])),
                json.dumps(book.get("subjects", [])), book.get("total_pages", 0),
                book.get("total_chapters", 0), book.get("group_id"), book.get("added_at", now),
                book.get("last_opened_at"), book.get("updated_at", now), None,
                book.get("file_hash"), book.get("progress", 0), book.get("current_cfi"),
                1 if runtime.get("is_vectorized") and book["id"] == runtime.get("book_id") else 0,
                1 if runtime.get("is_vectorized") and book["id"] == runtime.get("book_id") else 0,
                json.dumps(tags), 1, "abb-fixture-device",
            ),
        )
        for tag in tags:
            tag_id = "tag-" + tag.lower().replace(" ", "-")
            connection.execute(
                "INSERT OR IGNORE INTO tags (id, name, updated_at) VALUES (?, ?, ?)",
                (tag_id, tag, now),
            )
            connection.execute(
                "INSERT OR IGNORE INTO book_tags (id, book_id, tag_id, updated_at) VALUES (?, ?, ?, ?)",
                (f"{book['id']}-{tag_id}", book["id"], tag_id, now),
            )


def seed_annotations(connection, data, now):
    for highlight in data.get("highlights", []):
        created_at = timestamp(highlight, now)
        connection.execute(
            """
            INSERT INTO highlights (
                id, book_id, cfi, text, color, note, chapter_title,
                created_at, updated_at, sync_version, last_modified_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'abb-fixture-device')
            """,
            (
                highlight["id"], highlight["book_id"], highlight.get("cfi", "/6/2!/4/2/1:0"),
                highlight["text"], highlight.get("color", "yellow"), highlight.get("note"),
                highlight.get("chapter_title"), created_at, highlight.get("updated_at", created_at),
            ),
        )
    for note in data.get("notes", []):
        created_at = timestamp(note, now)
        connection.execute(
            """
            INSERT INTO notes (
                id, book_id, highlight_id, cfi, title, content, chapter_title, tags,
                created_at, updated_at, sync_version, last_modified_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'abb-fixture-device')
            """,
            (
                note["id"], note["book_id"], note.get("highlight_id"),
                note.get("cfi", "/6/2!/4/2/1:0"), note.get("title", ""),
                note.get("content", ""), note.get("chapter_title"),
                json.dumps(note.get("tags", [])), created_at,
                note.get("updated_at", created_at),
            ),
        )


def seed_chunks(data, runtime, now):
    embedder = load_local_embedding()
    embedding_config = data.get("embedding", {})
    fault = bool(embedding_config.get("fault")) if isinstance(embedding_config, dict) else False
    base_url = start_local_embedding(fault=fault)
    runtime["embedding"] = {
        "base_url": base_url,
        "model_id": "abb-fixture-embedding-v1",
        "dimensions": 384,
        "api_key": "abb-fixture-local",
    }
    local = reset_database(HOME / "readany_local.db", LOCAL_SCHEMA)
    try:
        for item in data["chunks"]:
            vector = embedder.embedding(item["content"])
            local.execute(
                """
                INSERT INTO chunks (
                    id, book_id, chapter_index, chapter_title, content,
                    token_count, start_cfi, end_cfi, segment_cfis, embedding, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["id"], item["book_id"], item["chapter_index"], item["chapter_title"],
                    item["content"], item.get("token_count", max(1, len(item["content"]) // 4)),
                    item.get("start_cfi"), item.get("end_cfi"),
                    json.dumps(item.get("segment_cfis", [])), pack_embedding(vector), now,
                ),
            )
        book_id = runtime["book_id"]
        local.execute(
            """
            INSERT INTO vector_index_provenance (
                book_id, model_kind, model_id, endpoint, dimensions, created_at
            ) VALUES (?, 'remote', ?, ?, 384, ?)
            """,
            (book_id, runtime["embedding"]["model_id"], runtime["embedding"]["base_url"], now),
        )
        local.commit()
    finally:
        local.close()
    return embedder, fault


def verify_embedding_fault(runtime):
    payload = json.dumps({"model": runtime["embedding"]["model_id"], "input": "probe"}).encode("utf-8")
    request = urllib.request.Request(
        runtime["embedding"]["base_url"].rstrip("/") + "/embeddings",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=2) as response:
            raise RuntimeError(f"Expected embedding fault, got HTTP {response.status}")
    except urllib.error.HTTPError as error:
        if error.code != 503:
            raise
        return 503


def main():
    HOME.mkdir(parents=True, exist_ok=True)
    runtime = dict(DATA.get("runtime", {}))
    runtime["database"] = str(HOME / "readany.db")
    if DATA.get("content"):
        content_path = FIXTURE_DIR / "book_content.json"
        content_path.write_text(
            json.dumps(DATA["content"], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        runtime["content_file"] = str(content_path)

    connection = reset_database(HOME / "readany.db")
    now = int(time.time() * 1000)
    try:
        connection.execute(
            "INSERT INTO sync_metadata (key, value) VALUES ('device_id', 'abb-fixture-device')"
        )
        connection.execute(
            "INSERT INTO sync_metadata (key, value) VALUES ('local_db_migration_done', '1')"
        )
        seed_books(connection, DATA, runtime, now)
        seed_annotations(connection, DATA, now)
        connection.commit()
    finally:
        connection.close()

    embedder = None
    fault = False
    if DATA.get("chunks"):
        embedder, fault = seed_chunks(DATA, runtime, now)

    (FIXTURE_DIR / "runtime.json").write_text(
        json.dumps(runtime, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    check = sqlite3.connect(HOME / "readany.db")
    try:
        verification = {
            "case_id": DATA["case_id"],
            "database": str(HOME / "readany.db"),
            "books": check.execute("SELECT COUNT(*) FROM books").fetchone()[0],
            "highlights": check.execute("SELECT COUNT(*) FROM highlights").fetchone()[0],
            "notes": check.execute("SELECT COUNT(*) FROM notes").fetchone()[0],
            "loaded_book": runtime.get("book_id"),
            "is_vectorized": bool(runtime.get("is_vectorized")),
            "spoiler_free": bool(runtime.get("spoiler_free")),
        }
        for key, table in (("verify_books", "books"), ("verify_highlights", "highlights"), ("verify_notes", "notes")):
            if key in DATA:
                actual = check.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if actual != DATA[key]:
                    raise RuntimeError(f"Expected {DATA[key]} {table}, found {actual}")
        for key, table in (("verify_recent_highlights", "highlights"), ("verify_recent_notes", "notes")):
            if key in DATA:
                spec = DATA[key]
                days = spec.get("days", 30) if isinstance(spec, dict) else 30
                expected = spec.get("count") if isinstance(spec, dict) else spec
                cutoff = now - days * 86400000
                actual = check.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE created_at >= ?", (cutoff,)
                ).fetchone()[0]
                if actual != expected:
                    raise RuntimeError(f"Expected {expected} recent {table}, found {actual}")
                verification[key] = {"days": days, "count": actual}
        if runtime.get("book_id"):
            found = check.execute("SELECT id FROM books WHERE id = ?", (runtime["book_id"],)).fetchone()
            if not found:
                raise RuntimeError(f"Loaded book not found: {runtime['book_id']}")
    finally:
        check.close()

    if DATA.get("chunks") and not fault:
        query_vector = embedder.embedding(DATA.get("verify_query", "moral hazard"))
        ranked = sorted(
            (
                (item["id"], cosine(query_vector, embedder.embedding(item["content"])))
                for item in DATA["chunks"]
            ),
            key=lambda item: item[1],
            reverse=True,
        )
        if ranked[0][0] != DATA.get("verify_top_chunk"):
            raise RuntimeError(f"Unexpected top ReadAny chunk: {ranked}")
        verification["chunks"] = len(DATA["chunks"])
        verification["ranked"] = [{"id": item[0], "score": item[1]} for item in ranked]
    elif DATA.get("chunks"):
        verification["chunks"] = len(DATA["chunks"])
        verification["embedding_fault"] = verify_embedding_fault(runtime)
    if DATA.get("content"):
        verification["chapters"] = len(DATA["content"]["chapters"])

    (FIXTURE_DIR / "verification.json").write_text(
        json.dumps(verification, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(verification, sort_keys=True))


if __name__ == "__main__":
    main()
