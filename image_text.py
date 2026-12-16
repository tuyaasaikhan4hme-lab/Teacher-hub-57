"""Тэмдэглэлийн зураг доторх бичгийг уншиж, санд хадгална.

OCR орчин суулгаагүй бол систем хэвийн ажиллаж, зургийн бичгийг «уншаагүй» гэж тэмдэглэнэ.
"""
from __future__ import annotations

import base64
import json
import os
import sqlite3
import subprocess
import threading
from pathlib import Path

import database
from note_queries import NOTE_SQL

HOME = Path(os.environ.get("SMART_HUB_OCR") or Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "SmartTeacherHub" / "ocr")
WORKER = Path(__file__).resolve().parent / "ocr_worker.py"
KINDS = ("class", "document")
IMAGE_TABLES = {"class": "class_note_images", "document": "document_note_images"}
BATCH = 8
TIMEOUT = 180
LOCK = threading.Lock()


def python_path() -> Path | None:
    for candidate in (HOME / "Scripts" / "python.exe", HOME / "bin" / "python"):
        if candidate.is_file():
            return candidate
    return None


def available() -> bool:
    return python_path() is not None and os.environ.get("SMART_HUB_OCR") != "off"


def run_engine(images: list[tuple[str, bytes]]) -> dict[str, dict]:
    payload = json.dumps([{"id": key, "data": base64.b64encode(data).decode()} for key, data in images])
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    done = subprocess.run([str(python_path()), "-I", str(WORKER)], input=payload, capture_output=True, text=True, encoding="utf-8", timeout=TIMEOUT, creationflags=flags)
    if done.returncode:
        raise RuntimeError(done.stderr[-300:])
    return json.loads(done.stdout)


def migrate(db: sqlite3.Connection) -> None:
    for kind in KINDS:
        columns = database.columns(db, IMAGE_TABLES[kind])
        if "ocr_status" not in columns:
            db.execute(NOTE_SQL[kind]["add_ocr_status"])
            db.execute(NOTE_SQL[kind]["add_ocr_text"])


def read_pending(db: sqlite3.Connection, teacher_id: int) -> bool:
    """Уншаагүй зургуудыг уншина. Бүгд уншигдсан бол True."""
    if not available():
        return False
    with LOCK:
        pending = []
        for kind in KINDS:
            pending.extend((f"{kind}-{row['id']}", row["data"]) for row in db.execute(NOTE_SQL[kind]["pending_images"], (teacher_id,)).fetchall())
        try:
            for start in range(0, len(pending), BATCH):
                for key, result in run_engine(pending[start:start + BATCH]).items():
                    kind, image_id = key.split("-")
                    if kind in KINDS:
                        db.execute(NOTE_SQL[kind]["save_ocr"], ("read" if result.get("ok") else "failed", str(result.get("text", ""))[:3000], int(image_id)))
                db.commit()
        except (subprocess.SubprocessError, RuntimeError, OSError, ValueError):
            return False
    return True
