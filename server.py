from __future__ import annotations

import base64
import csv
import hashlib
import hmac
import json
import io
import mimetypes
import os
import re
import secrets
import sqlite3
import zipfile
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

import assistant
import database
import image_text
import official
from note_queries import NOTE_SQL
from safe_xml import parse_xml



ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("SMART_HUB_DB", ROOT / "smart_teacher_hub.sqlite3"))
PORT = int(os.environ.get("PORT", "8001"))
# Анхдагчаар зөвхөн энэ компьютерээс хандана. Интернэтэд байршуулахад HOST=0.0.0.0 болгоно.
HOST = os.environ.get("HOST", "127.0.0.1")
PBKDF2_ROUNDS = 240_000
SESSION_DAYS = 7
MAX_BODY = 6 * 1024 * 1024
MIN_PASSWORD = 8
PUBLIC_EXTENSIONS = {".html", ".js", ".css", ".jpg", ".jpeg", ".png", ".svg", ".webp", ".ico", ".gif", ".woff", ".woff2"}


WASTE_KINDS = ("plastic",)
LEGACY_WASTE = (
    ("paper", "UPDATE waste_reports SET plastic=plastic+paper", "ALTER TABLE waste_reports DROP COLUMN paper"),
    ("glass", "UPDATE waste_reports SET plastic=plastic+glass", "ALTER TABLE waste_reports DROP COLUMN glass"),
    ("metal", "UPDATE waste_reports SET plastic=plastic+metal", "ALTER TABLE waste_reports DROP COLUMN metal"),
    ("organic", "UPDATE waste_reports SET plastic=plastic+organic", "ALTER TABLE waste_reports DROP COLUMN organic"),
    ("other", "UPDATE waste_reports SET plastic=plastic+other", "ALTER TABLE waste_reports DROP COLUMN other"),
    ("hazardous", "UPDATE waste_reports SET plastic=plastic+hazardous", "ALTER TABLE waste_reports DROP COLUMN hazardous"),
)
DOCUMENT_LIST_SQL = """
    SELECT d.* FROM documents d JOIN users u ON u.id=d.teacher_id
    WHERE (:own='' OR CAST(d.teacher_id AS TEXT)=:own)
      AND (:status='' OR d.status=:status)
      AND (:type='' OR d.document_type=:type)
      AND (:teacher='' OR CAST(d.teacher_id AS TEXT)=:teacher)
      AND (:department='' OR d.department=:department)
      AND (:search='' OR lower(d.title) LIKE lower(:pattern) OR lower(d.document_type) LIKE lower(:pattern) OR lower(d.class_name) LIKE lower(:pattern) OR lower(u.full_name) LIKE lower(:pattern))
    ORDER BY CASE d.status WHEN 'Засвар шаардлагатай' THEN 0 WHEN 'Илгээсэн' THEN 1 WHEN 'Хянаж байгаа' THEN 2 WHEN 'Ноорог' THEN 3 ELSE 4 END, d.deadline
"""
NOTE_IMAGE_LIMIT = 6
NOTE_IMAGE_BYTES = 2 * 1024 * 1024
AVATAR_TYPES = {b"\x89PNG": "image/png", b"\xff\xd8\xff": "image/jpeg", b"RIFF": "image/webp"}


def chat_channel_allowed(channel: str, user_id: int, db: sqlite3.Connection) -> bool:
    if channel == "general":
        return True
    match = re.fullmatch(r"dm:(\d+)-(\d+)", channel)
    if not match:
        return False
    first, second = int(match.group(1)), int(match.group(2))
    if first >= second or user_id not in (first, second):
        return False
    other = second if user_id == first else first
    return db.execute("SELECT 1 FROM users WHERE id=?", (other,)).fetchone() is not None


def image_type(raw: bytes) -> str | None:
    """Файлын эхний байтаар PNG, JPG, WEBP мөн эсэхийг шалгана (хэрэглэгчийн өгсөн төрөлд итгэхгүй)."""
    media_type = next((kind for magic, kind in AVATAR_TYPES.items() if raw.startswith(magic)), None)
    return None if media_type == "image/webp" and raw[8:12] != b"WEBP" else media_type


def document_note(row: sqlite3.Row, db: sqlite3.Connection) -> dict:
    images = [item["id"] for item in db.execute("SELECT id FROM document_note_images WHERE note_id=? ORDER BY id", (row["id"],))]
    return {"id": row["id"], "document_id": row["document_id"], "body": row["body"], "created_at": row["created_at"], "images": images}


def class_note(row: sqlite3.Row, db: sqlite3.Connection) -> dict:
    images = [item["id"] for item in db.execute("SELECT id FROM class_note_images WHERE note_id=? ORDER BY id", (row["id"],))]
    return {**dict(row), "images": images}


def dm_channel(a: int, b: int) -> str:
    return f"dm:{min(a, b)}-{max(a, b)}"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    if database.URL:
        with database.session() as db:
            yield db
        return
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def password_hash(password: str, salt: bytes | None = None) -> str:
    import secrets

    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ROUNDS)
    return f"{salt.hex()}:{digest.hex()}"


def password_matches(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split(":", 1)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), PBKDF2_ROUNDS)
        return hmac.compare_digest(actual.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def demo_mode() -> bool:
    return os.environ.get("SMART_HUB_DEMO") == "1"


def initial_password(variable: str) -> str:
    """Анхны нууц үгийг орчны хувьсагчаас авна: кодонд нууц үг бичихгүй."""
    value = os.environ.get(variable, "")
    if len(value) < 12:
        raise SystemExit(f"Өгөгдлийн сан хоосон байна. {variable} орчны хувьсагчид 12-оос доошгүй тэмдэгттэй нууц үг тохируулаад дахин асаана уу.")
    return value


def initialize() -> None:
    if database.URL:
        database.wait_until_ready()
    else:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('teacher', 'admin', 'system_admin', 'director')),
                department TEXT NOT NULL DEFAULT '',
                subject TEXT NOT NULL DEFAULT '',
                homeroom_class TEXT NOT NULL DEFAULT '',
                student_count INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                csrf_token TEXT NOT NULL,
                expires_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                document_type TEXT NOT NULL,
                teacher_id INTEGER NOT NULL REFERENCES users(id),
                department TEXT NOT NULL DEFAULT '',
                class_name TEXT NOT NULL DEFAULT '',
                reporting_period TEXT NOT NULL DEFAULT '',
                deadline TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Ноорог',
                content TEXT NOT NULL DEFAULT '{}',
                reviewer_id INTEGER REFERENCES users(id),
                feedback TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                submitted_at TEXT NOT NULL DEFAULT '',
                approved_at TEXT NOT NULL DEFAULT '',
                fictional INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS versions (
                id INTEGER PRIMARY KEY,
                document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                version INTEGER NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                created_by INTEGER NOT NULL REFERENCES users(id),
                note TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS attachments (
                id INTEGER PRIMARY KEY,
                document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                filename TEXT NOT NULL,
                media_type TEXT NOT NULL,
                data BLOB NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS classes (
                id INTEGER PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                teacher_id INTEGER UNIQUE REFERENCES users(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY,
                class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
                last_name TEXT NOT NULL DEFAULT '',
                first_name TEXT NOT NULL,
                gender TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS user_avatars (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                media_type TEXT NOT NULL,
                data BLOB NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY,
                channel TEXT NOT NULL,
                sender_id INTEGER NOT NULL REFERENCES users(id),
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS chat_messages_channel ON chat_messages(channel, id);
            CREATE TABLE IF NOT EXISTS chat_reads (
                user_id INTEGER NOT NULL REFERENCES users(id),
                channel TEXT NOT NULL,
                last_read_id INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_id, channel)
            );
            CREATE TABLE IF NOT EXISTS class_notes (
                id INTEGER PRIMARY KEY,
                teacher_id INTEGER NOT NULL REFERENCES users(id),
                class_name TEXT NOT NULL,
                note_date TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Бусад',
                title TEXT NOT NULL,
                body TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS class_note_images (
                id INTEGER PRIMARY KEY,
                note_id INTEGER NOT NULL REFERENCES class_notes(id) ON DELETE CASCADE,
                media_type TEXT NOT NULL,
                data BLOB NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS class_note_images_note ON class_note_images(note_id);
            CREATE TABLE IF NOT EXISTS document_notes (
                id INTEGER PRIMARY KEY,
                document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                teacher_id INTEGER NOT NULL REFERENCES users(id),
                body TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS document_notes_document ON document_notes(document_id);
            CREATE TABLE IF NOT EXISTS document_note_images (
                id INTEGER PRIMARY KEY,
                note_id INTEGER NOT NULL REFERENCES document_notes(id) ON DELETE CASCADE,
                media_type TEXT NOT NULL,
                data BLOB NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS document_note_images_note ON document_note_images(note_id);
            CREATE TABLE IF NOT EXISTS waste_reports (
                id INTEGER PRIMARY KEY,
                teacher_id INTEGER NOT NULL REFERENCES users(id),
                class_name TEXT NOT NULL,
                report_date TEXT NOT NULL,
                plastic REAL NOT NULL DEFAULT 0,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS document_types (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                category TEXT NOT NULL DEFAULT 'other',
                guide TEXT NOT NULL DEFAULT '',
                created_by INTEGER NOT NULL REFERENCES users(id),
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS templates (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                document_type TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                filename TEXT NOT NULL,
                media_type TEXT NOT NULL,
                data BLOB NOT NULL,
                uploaded_by INTEGER NOT NULL REFERENCES users(id),
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY,
                actor_id INTEGER NOT NULL REFERENCES users(id),
                document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,
                action TEXT NOT NULL,
                details TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )
        image_text.migrate(db)
        user_columns = database.columns(db, "users")
        if "homeroom_class" not in user_columns:
            db.execute("ALTER TABLE users ADD COLUMN homeroom_class TEXT NOT NULL DEFAULT ''")
        if "student_count" not in user_columns:
            db.execute("ALTER TABLE users ADD COLUMN student_count INTEGER NOT NULL DEFAULT 0")
        if "avatar_version" not in user_columns:
            db.execute("ALTER TABLE users ADD COLUMN avatar_version INTEGER NOT NULL DEFAULT 0")
        if "level" not in user_columns:
            # Сургалтын менежерийн хариуцах түвшин: middle (6–9-р анги), senior (10–12-р анги), хоосон бол бүгд.
            db.execute("ALTER TABLE users ADD COLUMN level TEXT NOT NULL DEFAULT ''")
            db.execute("UPDATE users SET level='senior' WHERE role='admin' AND subject LIKE '%Ахлах%'")
            db.execute("UPDATE users SET level='middle' WHERE role='admin' AND subject LIKE '%Дунд%'")
        if database.URL:
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS document_types_name ON document_types(lower(name))")
            users_sql = ""
        else:
            users_sql = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='users'").fetchone()[0]
        if users_sql and "'director'" not in users_sql:
            new_sql = re.sub(r"^CREATE TABLE (IF NOT EXISTS )?\"?users\"?", "CREATE TABLE users_new", users_sql, count=1).replace("'system_admin')", "'system_admin', 'director')")
            db.commit()
            db.execute("PRAGMA foreign_keys = OFF")
            db.execute("BEGIN")
            db.execute(new_sql)
            db.execute("INSERT INTO users_new SELECT * FROM users")
            db.execute("DROP TABLE users")
            db.execute("ALTER TABLE users_new RENAME TO users")
            db.commit()
            db.execute("PRAGMA foreign_keys = ON")
        waste_columns = database.columns(db, "waste_reports")
        # Хуучин ангиллуудын кг-ыг хуванцарт нэгтгээд багануудыг устгана.
        for name, merge_sql, drop_sql in LEGACY_WASTE:
            if name in waste_columns:
                db.execute(merge_sql)
                db.execute(drop_sql)
        empty = db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        if empty and not demo_mode():
            db.execute("INSERT INTO users(username,password_hash,full_name,role,department,subject) VALUES('sysadmin',?,'Системийн администратор','system_admin','Системийн удирдлага','')", (password_hash(initial_password("SMART_HUB_ADMIN_PASSWORD")),))
        elif empty:
            demo_password = initial_password("SMART_HUB_DEMO_PASSWORD")
            demo_users = [
                ("demo.bagsh@moes.edu.mn", "Б. Сарнай", "teacher", "Гадаад хэлний тэнхим", "Англи хэлний багш", demo_password),
                ("erdene", "Д. Эрдэнэ", "teacher", "Байгалийн ухааны тэнхим", "Биологийн багш", demo_password),
                ("admin", "С. Энхжаргал", "admin", "Сургалтын менежмент", "", demo_password),
                ("sysadmin", "А. Тэмүүлэн", "system_admin", "Системийн удирдлага", "", demo_password),
                ("director", "Сургуулийн захирал", "director", "Удирдлага", "Захирал", demo_password),
            ]
            for username, name, role, department, subject, password in demo_users:
                db.execute(
                    "INSERT INTO users(username,password_hash,full_name,role,department,subject) VALUES(?,?,?,?,?,?)",
                    (username, password_hash(password), name, role, department, subject),
                )
            db.execute("UPDATE users SET homeroom_class='6В',student_count=35 WHERE username='demo.bagsh@moes.edu.mn'")
            today = datetime.now().date()
            sample_docs = [
                ("6В ангийн сарын ажлын тайлан", "Ангийн ажлын тайлан", 1, "Гадаад хэлний тэнхим", "6В", "2026 оны 10 сар", (today + timedelta(days=3)).isoformat(), "Илгээсэн", {"goal": "Ангийн хамт олны оролцоог нэмэгдүүлэх.", "activities": "Эцэг эхийн хурал зохион байгуулж, сурагчдын захидлыг хүргүүлсэн.", "results": "Мэдээлэл ирүүлээгүй.", "evidence": "Мэдээлэл ирүүлээгүй.", "next_actions": "Дараагийн арга хэмжээг багш тодруулна."}),
                ("Байгалийн ухааны сарын төлөвлөгөө", "Сарын төлөвлөгөө", 2, "Байгалийн ухааны тэнхим", "8А", "2026 оны 10 сар", (today + timedelta(days=8)).isoformat(), "Хянаж байгаа", {"goal": "Сурагчдын туршилтад суурилсан суралцахуйг дэмжих.", "activities": "Лабораторийн дадлага, аюулгүй ажиллагааны зааварчилгаа төлөвлөсөн.", "results": "Төлөвлөгөө.", "evidence": "Мэдээлэл ирүүлээгүй.", "next_actions": "Хэрэгжилтийн явцад тэмдэглэл хөтөлнө."}),
                ("6В ангийн эцэг эхийн уулзалтын тэмдэглэл", "Хурлын тэмдэглэл", 1, "Гадаад хэлний тэнхим", "6В", "2026 оны 9 сар", (today - timedelta(days=2)).isoformat(), "Засвар шаардлагатай", {"goal": "Эцэг эхэд суралцахуйн явцын талаар мэдээлэл өгөх.", "activities": "Сарын уулзалтыг зохион байгуулсан.", "results": "Мэдээлэл ирүүлээгүй.", "evidence": "Мэдээлэл ирүүлээгүй.", "next_actions": "Оролцогчдын тоог багш нэмж тодруулна."}),
                ("Байгалийн ухааны жилийн төлөвлөгөө", "Жилийн төлөвлөгөө", 2, "Байгалийн ухааны тэнхим", "", "2026-2027 оны хичээлийн жил", "2026-10-28", "Баталгаажсан", {"goal": "Сургалтын хөтөлбөрийн хэрэгжилтийг төлөвлөх.", "activities": "Улирлын сэдэв, үнэлгээний ажлыг боловсруулсан.", "results": "Жилийн төлөвлөгөө баталгаажсан.", "evidence": "Батлагдсан төлөвлөгөө.", "next_actions": "Улирал бүр хэрэгжилтийг дүгнэнэ."}),
                ("6В ангийн 10-р сарын ажлын тэмдэглэл", "Үйл ажиллагааны тайлан", 1, "Гадаад хэлний тэнхим", "6В", "2026 оны 10 сар", (today + timedelta(days=12)).isoformat(), "Ноорог", {"goal": "Мэдээлэл ирүүлээгүй.", "activities": "Тэмдэглэлээ энд үргэлжлүүлнэ.", "results": "Мэдээлэл ирүүлээгүй.", "evidence": "Мэдээлэл ирүүлээгүй.", "next_actions": "Мэдээлэл ирүүлээгүй."}),
            ]
            for title, kind, teacher, department, class_name, period, deadline, status, content in sample_docs:
                created = now_iso()
                db.execute(
                    """INSERT INTO documents(title,document_type,teacher_id,department,class_name,reporting_period,deadline,status,content,created_at,updated_at,submitted_at,approved_at,fictional)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,1)""",
                    (title, kind, teacher, department, class_name, period, deadline, status, json.dumps(content, ensure_ascii=False), created, created, created if status != "Ноорог" else "", created if status == "Баталгаажсан" else ""),
                )

        for teacher in db.execute("SELECT id,homeroom_class FROM users WHERE role='teacher' AND homeroom_class<>''").fetchall():
            if not db.execute("SELECT 1 FROM classes WHERE name=? OR teacher_id=?", (teacher["homeroom_class"], teacher["id"])).fetchone():
                db.execute("INSERT INTO classes(name,teacher_id,created_at) VALUES(?,?,?)", (teacher["homeroom_class"], teacher["id"], now_iso()))
        for item in db.execute("SELECT id FROM classes").fetchall():
            sync_class(db, item["id"])


def sync_class(db: sqlite3.Connection, class_id: int, old_name: str = "") -> None:
    item = db.execute("SELECT * FROM classes WHERE id=?", (class_id,)).fetchone()
    names = [name for name in (old_name, item["name"] if item else "") if name]
    for name in names:
        db.execute("UPDATE users SET homeroom_class='',student_count=0 WHERE homeroom_class=?", (name,))
    if item and item["teacher_id"]:
        count = db.execute("SELECT COUNT(*) FROM students WHERE class_id=?", (class_id,)).fetchone()[0]
        db.execute("UPDATE users SET homeroom_class='',student_count=0 WHERE id<>? AND homeroom_class=?", (item["teacher_id"], item["name"]))
        db.execute("UPDATE users SET homeroom_class=?,student_count=? WHERE id=?", (item["name"], count, item["teacher_id"]))


def class_summary(db: sqlite3.Connection, row: sqlite3.Row) -> dict:
    counts = db.execute("SELECT COUNT(*) total,SUM(CASE WHEN gender='Эрэгтэй' THEN 1 ELSE 0 END) boys,SUM(CASE WHEN gender='Эмэгтэй' THEN 1 ELSE 0 END) girls FROM students WHERE class_id=?", (row["id"],)).fetchone()
    teacher = db.execute("SELECT id,full_name,avatar_version FROM users WHERE id=?", (row["teacher_id"],)).fetchone() if row["teacher_id"] else None
    return {"id": row["id"], "name": row["name"], "teacher_id": row["teacher_id"], "teacher_name": teacher["full_name"] if teacher else "", "teacher_avatar": teacher["avatar_version"] if teacher else 0, "students": counts["total"] or 0, "boys": counts["boys"] or 0, "girls": counts["girls"] or 0, "created_at": row["created_at"]}


def clean_class_name(value) -> str:
    return re.sub(r"\s+", "", str(value or "")).upper()[:12]


MANAGER_LEVELS = {"primary": "Бага анги", "middle": "Дунд анги", "senior": "Ахлах анги"}
BUILTIN_DOCUMENT_TYPES = {
    "Багшийн үйл ажиллагааны төлөвлөгөө", "Жилийн төлөвлөгөө", "Улирлын төлөвлөгөө", "Сарын төлөвлөгөө", "Нэгж хичээлийн төлөвлөгөө",
    "Ээлжит хичээлийн төлөвлөгөө", "Ялгаатай / ганцаарчилсан сургалтын төлөвлөгөө", "Дугуйлан, секцийн төлөвлөгөө", "Улирлын тайлан",
    "Хагас жилийн тайлан", "Жилийн эцсийн тайлан", "Үйл ажиллагааны тайлан", "Ангийн ажлын тайлан", "Хурлын тэмдэглэл", "Бусад баримт",
}
DOCUMENT_CATEGORIES = ("plan", "report", "other")


def class_level(class_name) -> str:
    """1–5-р анги → primary, 6–9-р анги → middle, 10–12-р анги → senior, бусад (хоосон) → ''."""
    match = re.match(r"\s*(\d{1,2})", str(class_name or ""))
    grade = int(match.group(1)) if match else 0
    return "primary" if 1 <= grade <= 5 else "middle" if 6 <= grade <= 9 else "senior" if 10 <= grade <= 12 else ""


def manager_level(role: str, value) -> str:
    """Менежер нэг буюу хэд хэдэн түвшинг хариуцна. «primary,middle» хэлбэрээр хадгална."""
    if role != "admin":
        return ""
    items = value if isinstance(value, (list, tuple)) else str(value or "").split(",")
    chosen = {str(item).strip() for item in items}
    return ",".join(level for level in MANAGER_LEVELS if level in chosen)


def user_levels(user: sqlite3.Row) -> set[str]:
    return {level for level in str(user["level"] or "").split(",") if level in MANAGER_LEVELS}


def can_review(user: sqlite3.Row, document: sqlite3.Row) -> bool:
    if user["role"] == "system_admin":
        return True
    if user["role"] != "admin":
        return False
    levels = user_levels(user)
    level = class_level(document["class_name"])
    return not levels or not level or level in levels


def public_user(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "username": row["username"], "name": row["full_name"], "role": row["role"], "department": row["department"], "subject": row["subject"], "homeroom_class": row["homeroom_class"], "student_count": row["student_count"], "avatar_version": row["avatar_version"], "level": row["level"]}


def student_count(value) -> int:
    try:
        return max(0, min(int(value or 0), 999))
    except (TypeError, ValueError):
        return 0


MAX_CLASS_STUDENTS = 60
XLSX_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def _xlsx_column(ref: str) -> int:
    index = 0
    for char in re.match(r"[A-Z]*", ref).group(0):
        index = index * 26 + ord(char) - 64
    return max(index - 1, 0)


def read_xlsx_rows(raw: bytes, limit: int = 600) -> list[list[str]]:
    """Excel (.xlsx) файлын эхний хуудсыг гадны сангүйгээр уншина."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = set(archive.namelist())
        if sum(info.file_size for info in archive.infolist()) > 40 * 1024 * 1024:
            raise ValueError("Excel файл хэт том байна.")
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            for item in parse_xml(archive.read("xl/sharedStrings.xml")).findall("m:si", XLSX_NS):
                shared.append("".join(node.text or "" for node in item.iter(f"{{{XLSX_NS['m']}}}t")))
        sheet_path = "xl/worksheets/sheet1.xml"
        if "xl/workbook.xml" in names and "xl/_rels/workbook.xml.rels" in names:
            first = parse_xml(archive.read("xl/workbook.xml")).find("m:sheets/m:sheet", XLSX_NS)
            rels = parse_xml(archive.read("xl/_rels/workbook.xml.rels"))
            if first is not None:
                target = next((rel.get("Target", "") for rel in rels if rel.get("Id") == first.get(REL_NS)), "")
                if target:
                    target = target.lstrip("/")
                    sheet_path = target if target.startswith("xl/") else f"xl/{target}"
        if sheet_path not in names:
            raise ValueError("Excel файлын хуудас олдсонгүй.")
        rows: list[list[str]] = []
        for row in parse_xml(archive.read(sheet_path)).iterfind("m:sheetData/m:row", XLSX_NS):
            values: dict[int, str] = {}
            for position, cell in enumerate(row.findall("m:c", XLSX_NS)):
                kind = cell.get("t", "")
                if kind == "inlineStr":
                    text = "".join(node.text or "" for node in cell.iter(f"{{{XLSX_NS['m']}}}t"))
                else:
                    value = cell.find("m:v", XLSX_NS)
                    text = value.text if value is not None and value.text else ""
                    if kind == "s" and text.isdigit():
                        text = shared[int(text)] if int(text) < len(shared) else ""
                    elif re.fullmatch(r"-?\d+\.0+", text):
                        text = text.split(".")[0]
                values[_xlsx_column(cell.get("r", "")) if cell.get("r") else position] = text.strip()
            if values:
                rows.append([values.get(index, "") for index in range(max(values) + 1)])
            if len(rows) >= limit:
                break
        return rows


def read_csv_rows(raw: bytes, limit: int = 600) -> list[list[str]]:
    for encoding in ("utf-8-sig", "cp1251"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("CSV файлын кодчилол танигдсангүй. UTF-8 хэлбэрээр хадгална уу.")
    sample = text[:4096]
    delimiter = max((",", ";", "\t"), key=sample.count)
    return [[cell.strip() for cell in row] for row in csv.reader(io.StringIO(text), delimiter=delimiter)][:limit]


def _header_key(value: str) -> str:
    return re.sub(r"[\s.,:;/()№#_-]+", "", value.lower())


STUDENT_HEADERS = {
    "last": {"овог", "эцэгэхийннэр", "эцгийннэр", "эхийннэр", "lastname", "surname"},
    "first": {"нэр", "өөрийннэр", "сурагчийннэр", "firstname", "name"},
    "full": {"овогнэр", "бүтэннэр", "нэрс", "овогнэрс", "fullname"},
    "gender": {"хүйс", "gender", "sex"},
}


def normalize_gender(value: str) -> str:
    text = _header_key(value)
    if text in ("эр", "м", "m", "male", "boy", "хүү") or text.startswith("эрэгт"):
        return "Эрэгтэй"
    if text in ("эм", "f", "female", "girl", "охин") or text.startswith("эмэгт"):
        return "Эмэгтэй"
    return ""


def parse_student_rows(rows: list[list[str]]) -> tuple[list[dict], list[dict]]:
    """Хүснэгтийн мөрүүдээс овог, нэр, хүйсийг ялгана. Толгой мөргүй бол Овог | Нэр | Хүйс дарааллаар уншина."""
    columns: dict[str, int] = {}
    start = 0
    for index, row in enumerate(rows[:6]):
        found = {}
        for column, cell in enumerate(row):
            key = _header_key(cell)
            for field, names in STUDENT_HEADERS.items():
                if key in names and field not in found:
                    found[field] = column
        if "gender" in found and ("first" in found or "full" in found):
            columns, start = found, index + 1
            break
    parsed, skipped = [], []
    for offset, row in enumerate(rows[start:], start=start + 1):
        cells = [cell.strip() for cell in row]
        if not any(cells):
            continue
        if columns:
            get = lambda field: cells[columns[field]] if field in columns and columns[field] < len(cells) else ""
            last, first, gender = get("last"), get("first"), get("gender")
            if not first and get("full"):
                full = re.sub(r"\s+", " ", get("full").replace(".", ". ")).strip()
                last, _, first = full.rpartition(" ")
        else:
            values = [cell for cell in cells if cell]
            if values and re.fullmatch(r"\d+", values[0]):
                values = values[1:]
            last, first, gender = (values + ["", "", ""])[:3] if len(values) >= 3 else ("", *(values + ["", ""])[:2])
        last, first = last.strip(" .")[:60], first.strip(" .")[:60]
        normalized = normalize_gender(gender)
        if not first:
            skipped.append({"row": offset, "reason": "Нэр хоосон"})
        elif not normalized:
            skipped.append({"row": offset, "reason": f"Хүйс танигдсангүй: «{gender or 'хоосон'}»"})
        else:
            parsed.append({"row": offset, "last_name": last, "first_name": first, "gender": normalized})
    return parsed, skipped


def build_student_template() -> bytes:
    def cell(ref: str, text: str, style: int = 0) -> str:
        style_attr = f' s="{style}"' if style else ""
        return f'<c r="{ref}" t="inlineStr"{style_attr}><is><t>{text}</t></is></c>'
    header = "".join(cell(f"{col}1", name, 1) for col, name in zip("ABC", ("Овог", "Нэр", "Хүйс")))
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
             '<cols><col min="1" max="2" width="24" customWidth="1"/><col min="3" max="3" width="14" customWidth="1"/></cols>'
             f'<sheetData><row r="1">{header}</row></sheetData>'
             '<dataValidations count="1"><dataValidation type="list" allowBlank="1" showErrorMessage="1" errorTitle="Хүйс" error="Эрэгтэй эсвэл Эмэгтэй сонгоно уу." sqref="C2:C61">'
             '<formula1>"Эрэгтэй,Эмэгтэй"</formula1></dataValidation></dataValidations></worksheet>')
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Сурагчид" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1E4FA3"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="2"><xf/><xf fontId="1" fillId="2" applyFont="1" applyFill="1"/></cellXfs></styleSheet>',
        "xl/worksheets/sheet1.xml": sheet,
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def serialize_document(row: sqlite3.Row, db: sqlite3.Connection) -> dict:
    result = dict(row)
    result["content"] = json.loads(result["content"] or "{}")
    result["fictional"] = bool(result["fictional"])
    result["level"] = class_level(result.get("class_name"))
    teacher = db.execute("SELECT full_name FROM users WHERE id=?", (result["teacher_id"],)).fetchone()
    result["teacher_name"] = teacher["full_name"] if teacher else ""
    result["reviewer_name"] = ""
    if result["reviewer_id"]:
        reviewer = db.execute("SELECT full_name FROM users WHERE id=?", (result["reviewer_id"],)).fetchone()
        result["reviewer_name"] = reviewer["full_name"] if reviewer else ""
    result["attachments"] = [dict(item) for item in db.execute("SELECT id,filename,media_type,created_at FROM attachments WHERE document_id=? ORDER BY id", (result["id"],))]
    result["versions"] = [dict(item) for item in db.execute("SELECT id,version,created_at,note FROM versions WHERE document_id=? ORDER BY version DESC", (result["id"],))]
    return result


def after_commit(method):
    """Өөрчлөлт санд хадгалагдсаны дараа хариуг илгээнэ: хуудас шинэчлэхэд хуучин мэдээлэл харагдахгүй."""
    def wrapper(self) -> None:
        stream, self.wfile = self.wfile, io.BytesIO()
        try:
            method(self)
        except Exception:
            self.wfile = stream
            self._headers_buffer = []
            self.close_connection = True
            self.send_json({"error": "Серверийн алдаа гарлаа. Дахин оролдоно уу."}, 500)
            raise
        data, self.wfile = self.wfile.getvalue(), stream
        stream.write(data)
    return wrapper


class Handler(BaseHTTPRequestHandler):
    server_version = "SmartTeacherHub/1.0"

    def log_message(self, format: str, *args: object) -> None:
        return

    def send_json(self, payload: object, status: int = 200, headers: dict | None = None) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_BODY:
            raise ValueError("Хүсэлтийн хэмжээ хэтэрсэн байна.")
        raw = self.rfile.read(length) if length else b"{}"
        value = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("Хүсэлтийн өгөгдөл буруу байна.")
        return value

    def current_user(self, db: sqlite3.Connection) -> tuple[sqlite3.Row | None, sqlite3.Row | None]:
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        morsel = cookie.get("smart_hub_session")
        if not morsel:
            return None, None
        token_hash = hashlib.sha256(morsel.value.encode()).hexdigest()
        row = db.execute("SELECT * FROM sessions WHERE token_hash=? AND expires_at>?", (token_hash, now_iso())).fetchone()
        if not row:
            return None, None
        user = db.execute("SELECT * FROM users WHERE id=?", (row["user_id"],)).fetchone()
        return user, row

    def authorized(self, db: sqlite3.Connection, roles: tuple[str, ...] | None = None) -> tuple[sqlite3.Row | None, sqlite3.Row | None]:
        user, session = self.current_user(db)
        if not user:
            self.send_json({"error": "Нэвтэрч орно уу."}, 401)
            return None, None
        if roles and user["role"] not in roles:
            self.send_json({"error": "Энэ үйлдлийг хийх эрхгүй байна."}, 403)
            return None, None
        return user, session

    def session_cookie(self, token: str, max_age: int) -> str:
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto", "").split(",")[0].strip() == "https" else ""
        return f"smart_hub_session={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age={max_age}{secure}"

    def verify_origin(self) -> bool:
        origin = self.headers.get("Origin")
        hosts = (self.headers.get("Host"), self.headers.get("X-Forwarded-Host"))
        if origin and urlparse(origin).netloc not in hosts:
            self.send_json({"error": "Хүсэлтийн эх сурвалж зөвшөөрөгдөөгүй."}, 403)
            return False
        return True

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        with connect() as db:
            if path.startswith("/api/"):
                user, _ = self.current_user(db)
                if path == "/api/session":
                    if not user:
                        self.send_json({"authenticated": False})
                    else:
                        session = self.current_user(db)[1]
                        self.send_json({"authenticated": True, "user": public_user(user), "csrf": session["csrf_token"]})
                    return
                if path == "/api/documents":
                    user, _ = self.authorized(db, ("teacher", "admin", "system_admin"))
                    if not user:
                        return
                    query = parse_qs(parsed.query)
                    search = query.get("q", [""])[0].strip()
                    values = {key: query.get(key, [""])[0] for key in ("status", "type", "teacher", "department")}
                    values.update(own=str(user["id"]) if user["role"] == "teacher" else "", search=search, pattern=f"%{search}%")
                    documents = [serialize_document(row, db) for row in db.execute(DOCUMENT_LIST_SQL, values).fetchall()]
                    if user["role"] == "teacher":
                        counts = dict(db.execute("SELECT document_id,COUNT(*) FROM document_notes WHERE teacher_id=? GROUP BY document_id", (user["id"],)).fetchall())
                        for item in documents:
                            item["note_count"] = counts.get(item["id"], 0)
                    self.send_json(documents)
                    return
                if path == "/api/stats":
                    user, _ = self.authorized(db, ("admin", "system_admin", "director"))
                    if not user:
                        return
                    teachers = db.execute("SELECT COUNT(*) FROM users WHERE role='teacher'").fetchone()[0]
                    status_rows = db.execute("SELECT status,COUNT(*) AS count FROM documents GROUP BY status").fetchall()
                    statuses = {row["status"]: row["count"] for row in status_rows}
                    departments = [dict(row) for row in db.execute("SELECT department,COUNT(*) total,SUM(CASE WHEN status='Баталгаажсан' THEN 1 ELSE 0 END) approved FROM documents GROUP BY department ORDER BY department")]
                    by_type = [dict(row) for row in db.execute("SELECT document_type,COUNT(*) total,SUM(CASE WHEN status='Баталгаажсан' THEN 1 ELSE 0 END) approved FROM documents GROUP BY document_type ORDER BY document_type")]
                    recent = [dict(row) for row in db.execute("SELECT substr(submitted_at,1,7) AS month,COUNT(*) count FROM documents WHERE submitted_at<>'' GROUP BY month ORDER BY month DESC LIMIT 6")]
                    overdue = db.execute("SELECT COUNT(*) FROM documents WHERE deadline<>'' AND deadline<? AND status<>'Баталгаажсан'", (now_iso()[:10],)).fetchone()[0]
                    teacher_progress = [dict(row) for row in db.execute("""
                        SELECT u.id teacher_id,u.full_name teacher_name,COUNT(d.id) total,
                               COALESCE(SUM(CASE WHEN d.status='Баталгаажсан' THEN 1 ELSE 0 END),0) done,
                               COALESCE(SUM(CASE WHEN d.status IN ('Илгээсэн','Хянаж байгаа') THEN 1 ELSE 0 END),0) waiting,
                               COALESCE(SUM(CASE WHEN d.deadline<>'' AND d.deadline<? AND d.status<>'Баталгаажсан' THEN 1 ELSE 0 END),0) late
                        FROM users u LEFT JOIN documents d ON d.teacher_id=u.id
                        WHERE u.role='teacher' GROUP BY u.id ORDER BY u.full_name""", (now_iso()[:10],))]
                    self.send_json({"teachers": teachers, "total": sum(statuses.values()), "statuses": statuses, "overdue": overdue, "departments": departments, "by_type": by_type, "monthly": list(reversed(recent)), "teacher_progress": teacher_progress})
                    return
                if path == "/api/users":
                    user, _ = self.authorized(db, ("admin", "system_admin", "director"))
                    if not user:
                        return
                    query = "SELECT * FROM users WHERE role='teacher'" if user["role"] in ("admin", "director") else "SELECT * FROM users"
                    self.send_json([public_user(row) for row in db.execute(query).fetchall()])
                    return
                if path == "/api/audit":
                    user, _ = self.authorized(db, ("system_admin",))
                    if not user:
                        return
                    rows = db.execute("SELECT a.*,u.full_name actor_name FROM audit_log a JOIN users u ON u.id=a.actor_id ORDER BY a.id DESC LIMIT 100").fetchall()
                    self.send_json([dict(row) for row in rows])
                    return
                avatar_match = re.fullmatch(r"/api/avatars/(\d+)", path)
                if avatar_match:
                    user, _ = self.authorized(db)
                    if not user:
                        return
                    item = db.execute("SELECT media_type,data FROM user_avatars WHERE user_id=?", (avatar_match.group(1),)).fetchone()
                    if not item:
                        self.send_json({"error": "Зураг олдсонгүй."}, 404)
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", item["media_type"])
                    self.send_header("Content-Length", str(len(item["data"])))
                    self.send_header("Cache-Control", "private, max-age=86400")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(item["data"])
                    return
                if path == "/api/classes":
                    user, _ = self.authorized(db)
                    if not user:
                        return
                    if user["role"] == "teacher":
                        rows = db.execute("SELECT * FROM classes WHERE teacher_id=? ORDER BY length(name),name", (user["id"],)).fetchall()
                    else:
                        rows = db.execute("SELECT * FROM classes ORDER BY length(name),name").fetchall()
                    self.send_json([class_summary(db, row) for row in rows])
                    return
                if path == "/api/students/template":
                    user, _ = self.authorized(db, ("teacher",))
                    if not user:
                        return
                    package = build_student_template()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                    self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote('Сурагчдын загвар.xlsx')}")
                    self.send_header("Content-Length", str(len(package)))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(package)
                    return
                students_match = re.fullmatch(r"/api/classes/(\d+)/students", path)
                if students_match:
                    user, _ = self.authorized(db)
                    if not user:
                        return
                    item = db.execute("SELECT * FROM classes WHERE id=?", (students_match.group(1),)).fetchone()
                    if not item or item["teacher_id"] != user["id"]:
                        self.send_json({"error": "Зөвхөн анги даасан багш сурагчдын нэрсийг харна."}, 403)
                        return
                    rows = db.execute("SELECT id,last_name,first_name,gender,created_at FROM students WHERE class_id=? ORDER BY last_name,first_name", (item["id"],)).fetchall()
                    self.send_json([dict(row) for row in rows])
                    return
                if path == "/api/chat/channels":
                    user, _ = self.authorized(db)
                    if not user:
                        return
                    reads = {row["channel"]: row["last_read_id"] for row in db.execute("SELECT channel,last_read_id FROM chat_reads WHERE user_id=?", (user["id"],))}

                    def channel_info(channel: str) -> dict:
                        last = db.execute("SELECT m.id,m.body,m.created_at,u.full_name sender_name FROM chat_messages m JOIN users u ON u.id=m.sender_id WHERE m.channel=? ORDER BY m.id DESC LIMIT 1", (channel,)).fetchone()
                        unread = db.execute("SELECT COUNT(*) FROM chat_messages WHERE channel=? AND id>? AND sender_id<>?", (channel, reads.get(channel, 0), user["id"])).fetchone()[0]
                        return {"channel": channel, "last": dict(last) if last else None, "unread": unread}

                    channels = [{**channel_info("general"), "name": "57-р сургуулийн багш нар", "kind": "group"}]
                    for other in db.execute("SELECT id,full_name,role,department,subject,avatar_version FROM users WHERE id<>? ORDER BY full_name", (user["id"],)):
                        channels.append({**channel_info(dm_channel(user["id"], other["id"])), "name": other["full_name"], "kind": "direct", "role": other["role"], "department": other["department"], "user_id": other["id"], "avatar_version": other["avatar_version"], "subject": other["subject"]})
                    self.send_json({"channels": channels, "unread": sum(item["unread"] for item in channels)})
                    return
                if path == "/api/chat/messages":
                    user, _ = self.authorized(db)
                    if not user:
                        return
                    query = parse_qs(parsed.query)
                    channel = query.get("channel", ["general"])[0]
                    if not chat_channel_allowed(channel, user["id"], db):
                        self.send_json({"error": "Энэ ярианд хандах эрхгүй байна."}, 403)
                        return
                    after = int(query.get("after", ["0"])[0] or 0) if query.get("after", ["0"])[0].isdigit() else 0
                    rows = db.execute("SELECT * FROM (SELECT m.id,m.channel,m.sender_id,m.body,m.created_at,u.full_name sender_name,u.role sender_role,u.avatar_version sender_avatar FROM chat_messages m JOIN users u ON u.id=m.sender_id WHERE m.channel=? AND m.id>? ORDER BY m.id DESC LIMIT 200) recent ORDER BY id", (channel, after)).fetchall()
                    if rows:
                        db.execute("INSERT INTO chat_reads(user_id,channel,last_read_id) VALUES(?,?,?) ON CONFLICT(user_id,channel) DO UPDATE SET last_read_id=CASE WHEN excluded.last_read_id>chat_reads.last_read_id THEN excluded.last_read_id ELSE chat_reads.last_read_id END", (user["id"], channel, rows[-1]["id"]))
                    self.send_json([dict(row) for row in rows])
                    return
                if path == "/api/class-notes":
                    user, _ = self.authorized(db)
                    if not user:
                        return
                    if user["role"] == "teacher":
                        rows = db.execute("SELECT n.*,u.full_name teacher_name FROM class_notes n JOIN users u ON u.id=n.teacher_id WHERE n.teacher_id=? ORDER BY n.note_date DESC,n.id DESC LIMIT 500", (user["id"],)).fetchall()
                    else:
                        rows = db.execute("SELECT n.*,u.full_name teacher_name FROM class_notes n JOIN users u ON u.id=n.teacher_id ORDER BY n.note_date DESC,n.id DESC LIMIT 500").fetchall()
                    self.send_json([class_note(row, db) for row in rows])
                    return
                note_image_match = re.fullmatch(r"/api/(class|document)-note-images/(\d+)", path)
                if note_image_match:
                    user, _ = self.authorized(db)
                    if not user:
                        return
                    # Зурагт хүүхэд байж болох тул зөвхөн тэмдэглэл бичсэн багшид өгнө.
                    kind = note_image_match.group(1)
                    item = db.execute(NOTE_SQL[kind]["own_image"], (note_image_match.group(2), user["id"])).fetchone()
                    if not item:
                        self.send_json({"error": "Зураг олдсонгүй."}, 404)
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", item["media_type"])
                    self.send_header("Content-Length", str(len(item["data"])))
                    self.send_header("Cache-Control", "private, no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(item["data"])
                    return
                doc_notes_match = re.fullmatch(r"/api/documents/(\d+)/notes", path)
                if doc_notes_match:
                    user, _ = self.authorized(db, ("teacher",))
                    if not user:
                        return
                    if not db.execute("SELECT 1 FROM documents WHERE id=? AND teacher_id=?", (doc_notes_match.group(1), user["id"])).fetchone():
                        self.send_json({"error": "Баримт олдсонгүй."}, 404)
                        return
                    rows = db.execute("SELECT * FROM document_notes WHERE document_id=? AND teacher_id=? ORDER BY id DESC", (doc_notes_match.group(1), user["id"])).fetchall()
                    self.send_json([document_note(row, db) for row in rows])
                    return
                if path == "/api/waste":
                    user, _ = self.authorized(db)
                    if not user:
                        return
                    if user["role"] == "teacher":
                        rows = db.execute("SELECT w.*,u.full_name teacher_name FROM waste_reports w JOIN users u ON u.id=w.teacher_id WHERE w.teacher_id=? ORDER BY w.report_date DESC,w.id DESC LIMIT 1000", (user["id"],)).fetchall()
                    else:
                        rows = db.execute("SELECT w.*,u.full_name teacher_name FROM waste_reports w JOIN users u ON u.id=w.teacher_id ORDER BY w.report_date DESC,w.id DESC LIMIT 1000").fetchall()
                    self.send_json([dict(row) for row in rows])
                    return
                if path == "/api/document-types":
                    user, _ = self.authorized(db)
                    if not user:
                        return
                    rows = db.execute("SELECT t.id,t.name,t.category,t.guide,t.created_at,u.full_name created_by_name,(SELECT COUNT(*) FROM documents d WHERE d.document_type=t.name) documents,(SELECT COUNT(*) FROM templates p WHERE p.document_type=t.name) templates FROM document_types t JOIN users u ON u.id=t.created_by ORDER BY t.name").fetchall()
                    self.send_json([dict(row) for row in rows])
                    return
                if path == "/api/templates":
                    user, _ = self.authorized(db)
                    if not user:
                        return
                    rows = db.execute("SELECT t.id,t.title,t.document_type,t.description,t.filename,t.media_type,length(t.data) size,t.created_at,u.full_name uploaded_by_name FROM templates t JOIN users u ON u.id=t.uploaded_by ORDER BY t.id DESC").fetchall()
                    self.send_json([dict(row) for row in rows])
                    return
                template_match = re.fullmatch(r"/api/templates/(\d+)", path)
                if template_match:
                    user, _ = self.authorized(db)
                    if not user:
                        return
                    item = db.execute("SELECT * FROM templates WHERE id=?", (template_match.group(1),)).fetchone()
                    if not item:
                        self.send_json({"error": "Загвар олдсонгүй."}, 404)
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", item["media_type"])
                    self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(item['filename'])}")
                    self.send_header("Content-Length", str(len(item["data"])))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(item["data"])
                    return
                if path == "/api/documents/export/zip":
                    user, _ = self.authorized(db, ("admin", "system_admin"))
                    if not user:
                        return
                    ids = [int(item) for item in ",".join(parse_qs(parsed.query).get("ids", [])).split(",") if item.strip().isdigit()][:500]
                    if not ids:
                        self.send_json({"error": "Татах баримтаа сонгоно уу."}, 400)
                        return
                    rows = db.execute("SELECT d.*,u.full_name teacher_name FROM documents d JOIN users u ON u.id=d.teacher_id WHERE ? LIKE ('%,' || CAST(d.id AS TEXT) || ',%') ORDER BY u.full_name,d.id", ("," + ",".join(map(str, ids)) + ",",)).fetchall()
                    if not rows:
                        self.send_json({"error": "Баримт олдсонгүй."}, 404)
                        return
                    safe = lambda value, limit=60: re.sub(r"[^\wА-Яа-яӨөҮүЁё .-]", "", str(value)).strip()[:limit] or "barimt"
                    buffer = io.BytesIO()
                    summary = ["Багш,Баримтын нэр,Төрөл,Тэнхим,Анги,Хугацаа,Эцсийн хугацаа,Төлөв,Хавсралт"]
                    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
                        for row in rows:
                            folder = f"{safe(row['teacher_name'])}/{row['id']:03d} {safe(row['title'])}"
                            archive.writestr(f"{folder}/{safe(row['title'], 80)}.docx", self.build_docx(row, json.loads(row["content"] or "{}"), db))
                            files = db.execute("SELECT filename,data FROM attachments WHERE document_id=? ORDER BY id", (row["id"],)).fetchall()
                            for index, item in enumerate(files, 1):
                                archive.writestr(f"{folder}/Хавсралт {index} - {safe(item['filename'], 120)}", item["data"])
                            cells = [row["teacher_name"], row["title"], row["document_type"], row["department"], row["class_name"], row["reporting_period"], row["deadline"], row["status"], str(len(files))]
                            summary.append(",".join('"' + str(cell or "").replace('"', '""') + '"' for cell in cells))
                        archive.writestr("Жагсаалт.csv", "﻿" + "\r\n".join(summary))
                    package = buffer.getvalue()
                    db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Баримт татсан", f"{len(rows)} баримт ZIP", now_iso()))
                    filename = quote(f"57-surguuli-barimt-{datetime.now():%Y%m%d}.zip")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/zip")
                    self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{filename}")
                    self.send_header("Content-Length", str(len(package)))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(package)
                    return
                export_match = re.fullmatch(r"/api/documents/(\d+)/export/docx", path)
                if export_match:
                    user, _ = self.authorized(db, ("teacher", "admin", "system_admin"))
                    if not user:
                        return
                    row = db.execute("SELECT * FROM documents WHERE id=?", (export_match.group(1),)).fetchone()
                    if not row or (user["role"] == "teacher" and row["teacher_id"] != user["id"]):
                        self.send_json({"error": "Баримт олдсонгүй."}, 404)
                        return
                    content = json.loads(row["content"] or "{}")
                    package = self.build_docx(row, content, db)
                    filename = quote(re.sub(r"[^\wА-Яа-яӨөҮү -]", "", row["title"])[:90] or "barimt")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                    self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{filename}.docx")
                    self.send_header("Content-Length", str(len(package)))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(package)
                    return
                match = re.fullmatch(r"/api/documents/(\d+)", path)
                if match:
                    user, _ = self.authorized(db, ("teacher", "admin", "system_admin"))
                    if not user:
                        return
                    row = db.execute("SELECT * FROM documents WHERE id=?", (match.group(1),)).fetchone()
                    if not row or (user["role"] == "teacher" and row["teacher_id"] != user["id"]):
                        self.send_json({"error": "Баримт олдсонгүй."}, 404)
                        return
                    self.send_json(serialize_document(row, db))
                    return
                attachment_match = re.fullmatch(r"/api/attachments/(\d+)", path)
                if attachment_match:
                    user, _ = self.authorized(db, ("teacher", "admin", "system_admin"))
                    if not user:
                        return
                    item = db.execute("SELECT a.*,d.teacher_id FROM attachments a JOIN documents d ON d.id=a.document_id WHERE a.id=?", (attachment_match.group(1),)).fetchone()
                    if not item or (user["role"] == "teacher" and item["teacher_id"] != user["id"]):
                        self.send_json({"error": "Хавсралт олдсонгүй."}, 404)
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", item["media_type"])
                    self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(item['filename'])}")
                    self.send_header("Content-Length", str(len(item["data"])))
                    self.end_headers()
                    self.wfile.write(item["data"])
                    return
                self.send_json({"error": "Хүссэн мэдээлэл олдсонгүй."}, 404)
                return
            candidate = (ROOT / path.lstrip("/")).resolve()
            try:
                candidate.relative_to(ROOT.resolve())
                safe_path = True
            except ValueError:
                safe_path = False
            # Зөвхөн хөтөчид зориулсан файлыг өгнө: өгөгдлийн сан, код, түлхүүр, тэмдэглэл гарахгүй.
            public = safe_path and candidate.suffix.lower() in PUBLIC_EXTENSIONS and not any(part.startswith(".") for part in candidate.relative_to(ROOT.resolve()).parts)
            if not public or not candidate.is_file():
                candidate = ROOT / "index.html"
            if not candidate.is_file():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            data = candidate.read_bytes()
            content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
            if content_type.startswith("text/") or content_type in ("application/javascript",):
                content_type += "; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

    @staticmethod
    def build_docx(document: sqlite3.Row, content: dict, db: sqlite3.Connection) -> bytes:
        """Хадгалсан баримтыг албан бичгийн стандартын дагуу Word болгоно."""
        people = {row["id"]: row for row in db.execute("SELECT * FROM users WHERE id IN (?,?)", (document["teacher_id"], document["reviewer_id"] or 0)).fetchall()}
        teacher, reviewer = people.get(document["teacher_id"]), people.get(document["reviewer_id"])
        custom = {row["name"] for row in db.execute("SELECT name FROM document_types WHERE category='plan'")}
        signers = {"author_title": teacher["subject"] or "Багш", "author_name": teacher["full_name"], "approver_title": "Сургалтын менежер", "approver_name": reviewer["full_name"] if reviewer and document["status"] == "Баталгаажсан" else ""} if teacher else {}
        return official.build_docx({"kind": assistant.document_kind(document["document_type"], custom), "document_type": document["document_type"], "department": document["department"], "subject": document["title"],
                                    "date": (document["submitted_at"] or document["created_at"])[:10], "content": content, "signers": signers, "demo": bool(document["fictional"]),
                                    "record": f"Баримтын төрөл: {document['document_type']}. Төлөв: {document['status']}. Тайлант хугацаа: {document['reporting_period'] or '—'}."})

    @after_commit
    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if not self.verify_origin():
            return
        try:
            payload = self.body()
        except (ValueError, json.JSONDecodeError) as error:
            self.send_json({"error": str(error) or "Хүсэлтийн өгөгдөл буруу байна."}, 400)
            return
        with connect() as db:
            if path == "/api/login":
                row = db.execute("SELECT * FROM users WHERE username=?", (str(payload.get("username", "")).strip().lower(),)).fetchone()
                if not row or not password_matches(str(payload.get("password", "")), row["password_hash"]):
                    self.send_json({"error": "Нэвтрэх нэр эсвэл нууц үг буруу байна."}, 401)
                    return
                import secrets

                token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
                token_hash = hashlib.sha256(token.encode()).hexdigest()
                expires = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")
                db.execute("INSERT INTO sessions(token_hash,user_id,csrf_token,expires_at) VALUES(?,?,?,?)", (token_hash, row["id"], csrf, expires))
                self.send_json({"user": public_user(row), "csrf": csrf}, headers={"Set-Cookie": self.session_cookie(token, SESSION_DAYS * 86400)})
                return
            user, session = self.authorized(db)
            if not user:
                return
            if not hmac.compare_digest(self.headers.get("X-CSRF-Token", ""), session["csrf_token"]):
                self.send_json({"error": "Хүсэлтийн хамгаалалтын токен буруу байна."}, 403)
                return
            if path == "/api/logout":
                cookie = SimpleCookie(self.headers.get("Cookie", ""))
                morsel = cookie.get("smart_hub_session")
                if morsel:
                    db.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(morsel.value.encode()).hexdigest(),))
                self.send_json({"ok": True}, headers={"Set-Cookie": self.session_cookie("", 0)})
                return
            if path == "/api/profile/avatar":
                try:
                    raw = base64.b64decode(str(payload.get("data", "")), validate=True)
                except ValueError:
                    self.send_json({"error": "Зургийн өгөгдөл буруу байна."}, 400)
                    return
                media_type = image_type(raw)
                if not media_type:
                    self.send_json({"error": "PNG, JPG эсвэл WEBP зураг оруулна уу."}, 400)
                    return
                if len(raw) > 512 * 1024:
                    self.send_json({"error": "Зураг 512 КБ-аас ихгүй байна."}, 413)
                    return
                db.execute("INSERT INTO user_avatars(user_id,media_type,data,updated_at) VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET media_type=excluded.media_type,data=excluded.data,updated_at=excluded.updated_at", (user["id"], media_type, raw, now_iso()))
                db.execute("UPDATE users SET avatar_version=avatar_version+1 WHERE id=?", (user["id"],))
                self.send_json(public_user(db.execute("SELECT * FROM users WHERE id=?", (user["id"],)).fetchone()))
                return
            if path == "/api/classes":
                if user["role"] not in ("admin", "system_admin"):
                    self.send_json({"error": "Ангийг менежер нэмнэ."}, 403)
                    return
                name = clean_class_name(payload.get("name"))
                teacher_id = int(payload.get("teacher_id") or 0) or None
                if not re.fullmatch(r"\d{1,2}[А-ЯӨҮЁA-Z]{0,3}\d?", name):
                    self.send_json({"error": "Ангийн нэрийг зөв оруулна уу (жишээ: 6В)."}, 400)
                    return
                if teacher_id and not db.execute("SELECT 1 FROM users WHERE id=? AND role='teacher'", (teacher_id,)).fetchone():
                    self.send_json({"error": "Анги даах багшийг сонгоно уу."}, 400)
                    return
                if db.execute("SELECT 1 FROM classes WHERE name=?", (name,)).fetchone():
                    self.send_json({"error": f"{name} анги бүртгэлтэй байна."}, 409)
                    return
                if teacher_id and db.execute("SELECT 1 FROM classes WHERE teacher_id=?", (teacher_id,)).fetchone():
                    self.send_json({"error": "Энэ багш өөр анги даадаг байна."}, 409)
                    return
                cursor = db.execute("INSERT INTO classes(name,teacher_id,created_at) VALUES(?,?,?)", (name, teacher_id, now_iso()))
                sync_class(db, cursor.lastrowid)
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Анги нэмсэн", name, now_iso()))
                self.send_json(class_summary(db, db.execute("SELECT * FROM classes WHERE id=?", (cursor.lastrowid,)).fetchone()), 201)
                return
            import_match = re.fullmatch(r"/api/classes/(\d+)/students/import", path)
            if import_match:
                item = db.execute("SELECT * FROM classes WHERE id=?", (import_match.group(1),)).fetchone()
                if not item or item["teacher_id"] != user["id"]:
                    self.send_json({"error": "Зөвхөн анги даасан багш сурагч бүртгэнэ."}, 403)
                    return
                filename = str(payload.get("filename", "")).strip()
                extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
                try:
                    raw = base64.b64decode(str(payload.get("data", "")), validate=True)
                except ValueError:
                    self.send_json({"error": "Файлын өгөгдөл буруу байна."}, 400)
                    return
                if not raw or len(raw) > 2 * 1024 * 1024:
                    self.send_json({"error": "Файл хоосон эсвэл 2 МБ-аас том байна."}, 400)
                    return
                if extension == "xls":
                    self.send_json({"error": "Хуучин .xls файлыг уншихгүй. Excel-ээс «Save As → Excel Workbook (.xlsx)» гэж хадгалаад дахин оруулна уу."}, 400)
                    return
                try:
                    if extension == "xlsx" or raw[:2] == b"PK":
                        rows = read_xlsx_rows(raw)
                    elif extension in ("csv", "txt"):
                        rows = read_csv_rows(raw)
                    else:
                        raise ValueError("Зөвхөн Excel (.xlsx) эсвэл CSV файл оруулна.")
                except (ValueError, KeyError, zipfile.BadZipFile, ET.ParseError) as error:
                    message = str(error) if isinstance(error, ValueError) else "Excel файлыг уншиж чадсангүй. Файлаа шалгаад дахин оролдоно уу."
                    self.send_json({"error": message}, 400)
                    return
                parsed, skipped = parse_student_rows(rows)
                existing = {(row["last_name"].lower(), row["first_name"].lower()) for row in db.execute("SELECT last_name,first_name FROM students WHERE class_id=?", (item["id"],))}
                room = MAX_CLASS_STUDENTS - len(existing)
                added = 0
                timestamp = now_iso()
                for student in parsed:
                    key = (student["last_name"].lower(), student["first_name"].lower())
                    if key in existing:
                        skipped.append({"row": student["row"], "reason": f"Давхардсан: {student['last_name']} {student['first_name']}".strip()})
                        continue
                    if added >= room:
                        skipped.append({"row": student["row"], "reason": f"Ангийн дээд хязгаар ({MAX_CLASS_STUDENTS}) хүрсэн"})
                        continue
                    db.execute("INSERT INTO students(class_id,last_name,first_name,gender,created_at) VALUES(?,?,?,?,?)", (item["id"], student["last_name"], student["first_name"], student["gender"], timestamp))
                    existing.add(key)
                    added += 1
                if added:
                    sync_class(db, item["id"])
                    db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Сурагчдыг файлаас оруулсан", f"{item['name']} · {added} сурагч", now_iso()))
                skipped.sort(key=lambda entry: entry["row"])
                self.send_json({"added": added, "skipped": skipped[:100], "skipped_total": len(skipped)}, 201 if added else 200)
                return
            students_match = re.fullmatch(r"/api/classes/(\d+)/students", path)
            if students_match:
                item = db.execute("SELECT * FROM classes WHERE id=?", (students_match.group(1),)).fetchone()
                if not item or item["teacher_id"] != user["id"]:
                    self.send_json({"error": "Зөвхөн анги даасан багш сурагч бүртгэнэ."}, 403)
                    return
                first_name = str(payload.get("first_name", "")).strip()[:60]
                gender = str(payload.get("gender", "")).strip()
                if not first_name or gender not in ("Эрэгтэй", "Эмэгтэй"):
                    self.send_json({"error": "Сурагчийн нэр, хүйсийг оруулна уу."}, 400)
                    return
                if db.execute("SELECT COUNT(*) FROM students WHERE class_id=?", (item["id"],)).fetchone()[0] >= 60:
                    self.send_json({"error": "Нэг ангид 60-аас олон сурагч бүртгэх боломжгүй."}, 409)
                    return
                cursor = db.execute("INSERT INTO students(class_id,last_name,first_name,gender,created_at) VALUES(?,?,?,?,?)", (item["id"], str(payload.get("last_name", "")).strip()[:60], first_name, gender, now_iso()))
                sync_class(db, item["id"])
                self.send_json(dict(db.execute("SELECT id,last_name,first_name,gender,created_at FROM students WHERE id=?", (cursor.lastrowid,)).fetchone()), 201)
                return
            if path == "/api/chat/messages":
                channel = str(payload.get("channel", "general"))
                body = str(payload.get("body", "")).strip()
                if not chat_channel_allowed(channel, user["id"], db):
                    self.send_json({"error": "Энэ ярианд бичих эрхгүй байна."}, 403)
                    return
                if not body or len(body) > 2000:
                    self.send_json({"error": "Мессеж хоосон эсвэл 2000 тэмдэгтээс урт байна."}, 400)
                    return
                cursor = db.execute("INSERT INTO chat_messages(channel,sender_id,body,created_at) VALUES(?,?,?,?)", (channel, user["id"], body, now_iso()))
                db.execute("INSERT INTO chat_reads(user_id,channel,last_read_id) VALUES(?,?,?) ON CONFLICT(user_id,channel) DO UPDATE SET last_read_id=CASE WHEN excluded.last_read_id>chat_reads.last_read_id THEN excluded.last_read_id ELSE chat_reads.last_read_id END", (user["id"], channel, cursor.lastrowid))
                row = db.execute("SELECT m.id,m.channel,m.sender_id,m.body,m.created_at,u.full_name sender_name,u.role sender_role,u.avatar_version sender_avatar FROM chat_messages m JOIN users u ON u.id=m.sender_id WHERE m.id=?", (cursor.lastrowid,)).fetchone()
                self.send_json(dict(row), 201)
                return
            if path == "/api/class-notes":
                if user["role"] != "teacher":
                    self.send_json({"error": "Ангийн тэмдэглэлийг багш хөтөлнө."}, 403)
                    return
                title = str(payload.get("title", "")).strip()[:160]
                note_date = str(payload.get("note_date", "")).strip()
                class_name = str(payload.get("class_name", "") or user["homeroom_class"]).strip()[:20]
                try:
                    datetime.strptime(note_date, "%Y-%m-%d")
                except ValueError:
                    self.send_json({"error": "Огноог зөв оруулна уу."}, 400)
                    return
                if not title or not class_name:
                    self.send_json({"error": "Анги болон тэмдэглэлийн гарчгийг оруулна уу."}, 400)
                    return
                cursor = db.execute("INSERT INTO class_notes(teacher_id,class_name,note_date,category,title,body,created_at) VALUES(?,?,?,?,?,?,?)", (user["id"], class_name, note_date, str(payload.get("category", "Бусад")).strip()[:40] or "Бусад", title, str(payload.get("body", "")).strip()[:4000], now_iso()))
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Ангийн тэмдэглэл нэмсэн", f"{class_name} · {title}", now_iso()))
                row = db.execute("SELECT n.*,u.full_name teacher_name FROM class_notes n JOIN users u ON u.id=n.teacher_id WHERE n.id=?", (cursor.lastrowid,)).fetchone()
                self.send_json(class_note(row, db), 201)
                return
            doc_notes_match = re.fullmatch(r"/api/documents/(\d+)/notes", path)
            if doc_notes_match:
                document = db.execute("SELECT * FROM documents WHERE id=? AND teacher_id=?", (doc_notes_match.group(1), user["id"])).fetchone()
                if user["role"] != "teacher" or not document:
                    self.send_json({"error": "Баримт олдсонгүй."}, 404)
                    return
                body = str(payload.get("body", "")).strip()[:4000]
                if not body and not payload.get("with_images"):
                    self.send_json({"error": "Тэмдэглэл бичих эсвэл зураг хавсаргана уу."}, 400)
                    return
                note_id = db.execute("INSERT INTO document_notes(document_id,teacher_id,body,created_at) VALUES(?,?,?,?)", (document["id"], user["id"], body, now_iso())).lastrowid
                db.execute("INSERT INTO audit_log(actor_id,document_id,action,created_at) VALUES(?,?,?,?)", (user["id"], document["id"], "Баримтад хувийн тэмдэглэл нэмсэн", now_iso()))
                self.send_json(document_note(db.execute("SELECT * FROM document_notes WHERE id=?", (note_id,)).fetchone(), db), 201)
                return
            note_images_match = re.fullmatch(r"/api/(class|document)-notes/(\d+)/images", path)
            if note_images_match:
                kind = note_images_match.group(1)
                note = db.execute(NOTE_SQL[kind]["own_note"], (note_images_match.group(2), user["id"])).fetchone()
                if not note:
                    self.send_json({"error": "Тэмдэглэл олдсонгүй."}, 404)
                    return
                try:
                    raw = base64.b64decode(str(payload.get("data", "")), validate=True)
                except ValueError:
                    self.send_json({"error": "Зургийн өгөгдөл буруу байна."}, 400)
                    return
                media_type = image_type(raw)
                if not media_type:
                    self.send_json({"error": "PNG, JPG эсвэл WEBP зураг оруулна уу."}, 400)
                    return
                if len(raw) > NOTE_IMAGE_BYTES:
                    self.send_json({"error": "Нэг зураг 2 МБ-аас ихгүй байна."}, 413)
                    return
                if db.execute(NOTE_SQL[kind]["count_images"], (note["id"],)).fetchone()[0] >= NOTE_IMAGE_LIMIT:
                    self.send_json({"error": f"Нэг тэмдэглэлд {NOTE_IMAGE_LIMIT} хүртэл зураг хавсаргана."}, 409)
                    return
                image_id = db.execute(NOTE_SQL[kind]["add_image"], (note["id"], media_type, raw, now_iso())).lastrowid
                if kind == "class":
                    db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Ангийн тэмдэглэлд зураг нэмсэн", f"{note['class_name']} · {note['title']}", now_iso()))
                else:
                    db.execute("INSERT INTO audit_log(actor_id,document_id,action,created_at) VALUES(?,?,?,?)", (user["id"], note["document_id"], "Баримтын тэмдэглэлд зураг нэмсэн", now_iso()))
                self.send_json({"id": image_id}, 201)
                return
            if path == "/api/waste":
                if user["role"] != "teacher" or not user["homeroom_class"]:
                    self.send_json({"error": "Хог хаягдлын мэдээг анги даасан багш бүртгэнэ."}, 403)
                    return
                class_name = user["homeroom_class"]
                report_date = str(payload.get("report_date", "")).strip()
                try:
                    datetime.strptime(report_date, "%Y-%m-%d")
                    amounts = [round(float(payload.get(kind) or 0), 2) for kind in WASTE_KINDS]
                except (TypeError, ValueError):
                    self.send_json({"error": "Огноо болон кг-ын утгыг зөв оруулна уу."}, 400)
                    return
                if not class_name or any(value < 0 or value > 1000 for value in amounts) or not sum(amounts):
                    self.send_json({"error": "Ангилсан хуванцарын кг-ыг (0–1000) оруулна уу."}, 400)
                    return
                cursor = db.execute("INSERT INTO waste_reports(teacher_id,class_name,report_date,plastic,note,created_at) VALUES(?,?,?,?,?,?)", (user["id"], class_name, report_date, *amounts, str(payload.get("note", "")).strip()[:300], now_iso()))
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Хог хаягдлын мэдээ бүртгэсэн", f"{class_name} · {report_date} · {sum(amounts):g} кг", now_iso()))
                row = db.execute("SELECT w.*,u.full_name teacher_name FROM waste_reports w JOIN users u ON u.id=w.teacher_id WHERE w.id=?", (cursor.lastrowid,)).fetchone()
                self.send_json(dict(row), 201)
                return
            if path == "/api/document-types":
                if user["role"] not in ("admin", "system_admin"):
                    self.send_json({"error": "Баримтын төрлийг сургалтын менежер нэмнэ."}, 403)
                    return
                name = re.sub(r"\s+", " ", str(payload.get("name", ""))).strip()[:120]
                category = str(payload.get("category", "other"))
                if len(name) < 3 or category not in DOCUMENT_CATEGORIES:
                    self.send_json({"error": "Төрлийн нэр (3-аас доошгүй тэмдэгт), ангиллаа оруулна уу."}, 400)
                    return
                if name.casefold() in {item.casefold() for item in BUILTIN_DOCUMENT_TYPES} | {row["name"].casefold() for row in db.execute("SELECT name FROM document_types")}:
                    self.send_json({"error": "Ийм нэртэй баримтын төрөл аль хэдийн байна."}, 409)
                    return
                template = None
                if payload.get("data"):
                    try:
                        raw = base64.b64decode(str(payload.get("data", "")), validate=True)
                    except ValueError:
                        self.send_json({"error": "Загвар файлын өгөгдөл буруу байна."}, 400)
                        return
                    if not raw or len(raw) > 4 * 1024 * 1024:
                        self.send_json({"error": "Загвар файл 4 МБ-аас ихгүй байна."}, 413)
                        return
                    from pathlib import PurePath

                    template = (PurePath(str(payload.get("filename", "zagvar"))).name[:180] or "zagvar", raw)
                timestamp = now_iso()
                cursor = db.execute("INSERT INTO document_types(name,category,guide,created_by,created_at) VALUES(?,?,?,?,?)", (name, category, str(payload.get("guide", "")).strip()[:400], user["id"], timestamp))
                if template:
                    filename, raw = template
                    db.execute("INSERT INTO templates(title,document_type,description,filename,media_type,data,uploaded_by,created_at) VALUES(?,?,?,?,?,?,?,?)", (f"{name} · загвар", name, str(payload.get("guide", "")).strip()[:400], filename, mimetypes.guess_type(filename)[0] or "application/octet-stream", raw, user["id"], timestamp))
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Баримтын төрөл нэмсэн", name + (" · загвартай" if template else ""), timestamp))
                self.send_json(dict(db.execute("SELECT * FROM document_types WHERE id=?", (cursor.lastrowid,)).fetchone()), 201)
                return
            if path == "/api/templates":
                if user["role"] not in ("admin", "system_admin"):
                    self.send_json({"error": "Загвар файлыг удирдлага байршуулна."}, 403)
                    return
                title = str(payload.get("title", "")).strip()[:180]
                try:
                    raw = base64.b64decode(str(payload.get("data", "")), validate=True)
                except ValueError:
                    self.send_json({"error": "Файлын өгөгдөл буруу байна."}, 400)
                    return
                if not title or not raw:
                    self.send_json({"error": "Загварын нэр, файлаа оруулна уу."}, 400)
                    return
                if len(raw) > 4 * 1024 * 1024:
                    self.send_json({"error": "Загвар файл 4 МБ-аас ихгүй байна."}, 413)
                    return
                from pathlib import PurePath

                filename = PurePath(str(payload.get("filename", "zagvar"))).name[:180] or "zagvar"
                cursor = db.execute("INSERT INTO templates(title,document_type,description,filename,media_type,data,uploaded_by,created_at) VALUES(?,?,?,?,?,?,?,?)", (title, str(payload.get("document_type", "")).strip()[:120], str(payload.get("description", "")).strip()[:400], filename, str(payload.get("media_type", "application/octet-stream"))[:120] or "application/octet-stream", raw, user["id"], now_iso()))
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Загвар файл байршуулсан", title, now_iso()))
                self.send_json({"id": cursor.lastrowid, "title": title, "filename": filename}, 201)
                return
            if path == "/api/documents":
                if user["role"] != "teacher":
                    self.send_json({"error": "Баримтыг багшийн эрхээр үүсгэнэ."}, 403)
                    return
                title = str(payload.get("title", "")).strip()
                kind = str(payload.get("document_type", "")).strip()
                if not title or not kind:
                    self.send_json({"error": "Баримтын нэр, төрлийг оруулна уу."}, 400)
                    return
                timestamp = now_iso()
                content = payload.get("content") if isinstance(payload.get("content"), dict) else {}
                cursor = db.execute("INSERT INTO documents(title,document_type,teacher_id,department,class_name,reporting_period,deadline,status,content,created_at,updated_at) VALUES(?,?,?,?,?,?,?,'Ноорог',?,?,?)", (title, kind, user["id"], user["department"], str(payload.get("class_name", "")), str(payload.get("reporting_period", "")), str(payload.get("deadline", "")), json.dumps(content, ensure_ascii=False), timestamp, timestamp))
                doc_id = cursor.lastrowid
                db.execute("INSERT INTO versions(document_id,version,content,created_at,created_by,note) VALUES(?,1,?,?,?,?)", (doc_id, json.dumps(content, ensure_ascii=False), timestamp, user["id"], assistant.COMPOSED_NOTE if payload.get("composed") else "Эхний ноорог"))
                if payload.get("fictional"):
                    db.execute("UPDATE documents SET fictional=1 WHERE id=?", (doc_id,))
                db.execute("INSERT INTO audit_log(actor_id,document_id,action,created_at) VALUES(?,?,?,?)", (user["id"], doc_id, "Баримт үүсгэсэн", timestamp))
                row = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
                self.send_json(serialize_document(row, db), 201)
                return
            if path == "/api/requirements":
                if user["role"] not in ("admin", "system_admin"):
                    self.send_json({"error": "Зөвхөн удирдлага үүрэгт баримт үүсгэнэ."}, 403)
                    return
                title = str(payload.get("title", "")).strip()
                kind = str(payload.get("document_type", "")).strip()
                teacher_id = str(payload.get("teacher_id") or "")
                teacher_id = int(teacher_id) if re.fullmatch(r"[0-9]{1,9}", teacher_id) else 0
                teacher = db.execute("SELECT * FROM users WHERE id=? AND role='teacher'", (teacher_id,)).fetchone()
                if not title or not kind or not teacher:
                    self.send_json({"error": "Баримтын нэр, төрөл болон багшийг сонгоно уу."}, 400)
                    return
                timestamp = now_iso()
                cursor = db.execute("INSERT INTO documents(title,document_type,teacher_id,department,class_name,reporting_period,deadline,status,content,created_at,updated_at) VALUES(?,?,?,?,?,?,?,'Ноорог','{}',?,?)", (title, kind, teacher["id"], teacher["department"], str(payload.get("class_name", "")), str(payload.get("reporting_period", "")), str(payload.get("deadline", "")), timestamp, timestamp))
                doc_id = cursor.lastrowid
                db.execute("INSERT INTO versions(document_id,version,content,created_at,created_by,note) VALUES(?,1,'{}',?,?,'Удирдлагаас үүрэг үүсгэсэн')", (doc_id, timestamp, teacher["id"]))
                db.execute("INSERT INTO audit_log(actor_id,document_id,action,details,created_at) VALUES(?,?,?,?,?)", (user["id"], doc_id, "Үүрэгт баримт оноосон", teacher["full_name"], timestamp))
                self.send_json(serialize_document(db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone(), db), 201)
                return
            if path == "/api/users":
                if user["role"] != "system_admin":
                    self.send_json({"error": "Хэрэглэгч үүсгэх эрхгүй байна."}, 403)
                    return
                username = str(payload.get("username", "")).strip().lower()
                name = str(payload.get("name", "")).strip()
                password = str(payload.get("password", ""))
                role = str(payload.get("role", "teacher"))
                if role == "teacher" and not re.fullmatch(r"[a-z0-9_.+-]+@moes\.edu\.mn", username):
                    self.send_json({"error": "Багшийн нэвтрэх нэр нь moes имэйл хаяг байна (жишээ: ner@moes.edu.mn)."}, 400)
                    return
                if not re.fullmatch(r"[a-z0-9_.+-]{3,64}(@[a-z0-9.-]+\.[a-z]{2,})?", username) or not name or len(password) < MIN_PASSWORD or role not in ("teacher", "admin", "system_admin", "director"):
                    self.send_json({"error": f"Нэвтрэх нэр, нэр, эрхээ зөв оруулж, {MIN_PASSWORD}-аас доошгүй тэмдэгт нууц үг сонгоно уу."}, 400)
                    return
                try:
                    cursor = db.execute("INSERT INTO users(username,password_hash,full_name,role,department,subject,homeroom_class,student_count,level) VALUES(?,?,?,?,?,?,?,?,?)", (username, password_hash(password), name[:100], role, str(payload.get("department", ""))[:120], str(payload.get("subject", ""))[:100], str(payload.get("homeroom_class", "")).strip()[:20], student_count(payload.get("student_count")), manager_level(role, payload.get("level"))))
                except sqlite3.IntegrityError:
                    self.send_json({"error": "Энэ нэвтрэх нэр бүртгэлтэй байна."}, 409)
                    return
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Хэрэглэгч үүсгэсэн", f"{username} · {role}", now_iso()))
                self.send_json(public_user(db.execute("SELECT * FROM users WHERE id=?", (cursor.lastrowid,)).fetchone()), 201)
                return
            if path == "/api/ai/compose":
                if user["role"] not in ("teacher", "admin", "system_admin"):
                    self.send_json({"error": "Энэ үйлдлийг хийх эрхгүй байна."}, 403)
                    return
                try:
                    start = datetime.strptime(str(payload.get("date_from", "")), "%Y-%m-%d").date()
                    end = datetime.strptime(str(payload.get("date_to", "")), "%Y-%m-%d").date()
                except ValueError:
                    self.send_json({"error": "Хугацааг зөв оруулна уу."}, 400)
                    return
                if end < start or (end - start).days > 731 or start.year < 2000 or end.year > 2100:
                    self.send_json({"error": "Эхлэх огноо дуусах огнооноос өмнө, хугацаа 2 жилээс ихгүй байна."}, 400)
                    return
                include_demo = payload.get("include_demo") is True
                if user["role"] != "teacher":
                    levels = user_levels(user) if user["role"] == "admin" else set()
                    self.send_json(assistant.compose_school(db, user, levels, class_level, start, end, include_demo))
                    return
                document_type = str(payload.get("document_type", "")).strip()
                custom = {row["name"]: row["category"] for row in db.execute("SELECT name,category FROM document_types")}
                if document_type not in BUILTIN_DOCUMENT_TYPES and document_type not in custom:
                    self.send_json({"error": "Баримтын төрлийг сонгоно уу."}, 400)
                    return
                kind = assistant.document_kind(document_type, {name for name, category in custom.items() if category == "plan"})
                class_name = str(payload.get("class_name", "")).strip()[:40]
                image_text.read_pending(db, user["id"])
                # Хянах менежерийг ангийн түвшнээр санал болгоно; багш засаж болно.
                level = class_level(class_name or user["homeroom_class"])
                approver = next((dict(row) for row in db.execute("SELECT * FROM users WHERE role='admin' ORDER BY id").fetchall() if level and level in str(row["level"]).split(",")), None)
                try:
                    exclude_id = int(payload.get("exclude_id") or 0)
                except (TypeError, ValueError):
                    exclude_id = 0
                self.send_json(assistant.compose_teacher(db, user, document_type, kind, start, end, class_name, str(payload.get("notes", "")).strip()[:4000], include_demo, exclude_id, approver=approver))
                return
            if path in ("/api/ai/export/docx", "/api/ai/export/xlsx"):
                if user["role"] not in ("teacher", "admin", "system_admin"):
                    self.send_json({"error": "Энэ үйлдлийг хийх эрхгүй байна."}, 403)
                    return
                def entries(key, limit, fields):
                    items = payload.get(key) if isinstance(payload.get(key), list) else []
                    return [{field: str(item.get(field, ""))[:4000] for field in fields} for item in items[:limit] if isinstance(item, dict)]

                content = payload.get("content") if isinstance(payload.get("content"), dict) else {}
                signers = payload.get("signers") if isinstance(payload.get("signers"), dict) else {}
                images = []
                for item in entries("images", 60, ("kind", "id", "caption", "text")):
                    if user["role"] != "teacher" or item["kind"] not in image_text.KINDS or not item["id"].isdigit():
                        continue
                    found = db.execute(NOTE_SQL[item["kind"]]["own_image"], (int(item["id"]), user["id"])).fetchone()
                    if found:
                        images.append({"data": found["data"], "caption": item["caption"], "text": item["text"]})
                kind = str(payload.get("kind", "report"))
                document = {"kind": kind if kind in official.CHAPTERS else "report", "document_type": str(payload.get("document_type", ""))[:120], "department": str(payload.get("department", ""))[:160], "subject": str(payload.get("subject", ""))[:300],
                            "date": datetime.now(timezone(timedelta(hours=8))).date().isoformat(), "content": {key: str(content.get(key, ""))[:12000] for key in assistant.SECTION_KEYS},
                            "table": entries("table", 300, ("text", "when", "scope", "owner", "result", "done", "match")), "signers": {key: str(signers.get(key, ""))[:120] for key in ("author_title", "author_name", "approver_title", "approver_name")},
                            "images": images, "notes": entries("notes", 500, ("date", "category", "title", "body", "images", "text")), "sources": entries("sources", 500, ("n", "kind", "title", "date", "note")), "demo": payload.get("contains_demo") is True}
                word = path.endswith("docx")
                package = official.build_docx(document) if word else official.build_xlsx(document)
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument." + ("wordprocessingml.document" if word else "spreadsheetml.sheet"))
                self.send_header("Content-Length", str(len(package)))
                self.send_header("Cache-Control", "private, no-store")
                self.end_headers()
                self.wfile.write(package)
                return
            if path == "/api/ai/generate":
                if user["role"] != "teacher":
                    self.send_json({"error": "Ухаалаг туслахыг багшийн эрхээр ашиглана."}, 403)
                    return
                notes = str(payload.get("notes", "")).strip()
                if not notes:
                    self.send_json({"error": "Боловсруулах тэмдэглэлээ оруулна уу."}, 400)
                    return
                labels = {"Зорилго": "goal", "Хэрэгжүүлсэн ажил": "activities", "Хүрсэн үр дүн": "results", "Нотлох баримт": "evidence", "Дараагийн арга хэмжээ": "next_actions"}
                content = {key: "" for key in labels.values()}
                remaining = []
                for line in notes.splitlines():
                    matched = next(((label, key) for label, key in labels.items() if line.strip().startswith(label + ":")), None)
                    if matched:
                        content[matched[1]] = line.split(":", 1)[1].strip()
                    elif line.strip():
                        remaining.append(line.strip())
                if remaining:
                    content["activities"] = "\n".join(filter(None, [content["activities"], "\n".join(remaining)]))
                missing = [label for label, key in labels.items() if not content[key]]
                self.send_json({"content": content, "missing": missing, "mode": "demo", "notice": "Демо горим: өгсөн тэмдэглэлийг бүтэцлэв. Мэдээлэл нэмж зохиогоогүй; илгээхээс өмнө багш хянаж баталгаажуулна."})
                return
            match = re.fullmatch(r"/api/documents/(\d+)/(submit|review|attachments)", path)
            if match:
                doc_id, action = int(match.group(1)), match.group(2)
                row = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
                if not row or (user["role"] == "teacher" and row["teacher_id"] != user["id"]):
                    self.send_json({"error": "Баримт олдсонгүй."}, 404)
                    return
                timestamp = now_iso()
                if action == "submit":
                    if user["role"] != "teacher" or row["status"] not in ("Ноорог", "Засвар шаардлагатай"):
                        self.send_json({"error": "Энэ баримтыг одоогоор илгээх боломжгүй."}, 409)
                        return
                    db.execute("UPDATE documents SET status='Илгээсэн',submitted_at=?,updated_at=?,feedback='' WHERE id=?", (timestamp, timestamp, doc_id))
                    event = "Баримт илгээсэн"
                elif action == "review":
                    if user["role"] not in ("admin", "system_admin"):
                        self.send_json({"error": "Зөвхөн удирдлага хяналт хийнэ."}, 403)
                        return
                    if not can_review(user, row):
                        self.send_json({"error": f"Энэ баримтыг {MANAGER_LEVELS[class_level(row['class_name'])].lower()}ийн сургалтын менежер хянана."}, 403)
                        return
                    status = str(payload.get("status", ""))
                    if status not in ("Хянаж байгаа", "Засвар шаардлагатай", "Баталгаажсан"):
                        self.send_json({"error": "Сонгосон төлөв боломжгүй байна."}, 400)
                        return
                    if row["status"] not in ("Илгээсэн", "Хянаж байгаа", "Засвар шаардлагатай"):
                        self.send_json({"error": "Илгээгдээгүй баримтыг хянах боломжгүй."}, 409)
                        return
                    feedback = str(payload.get("feedback", "")).strip()
                    if status == "Засвар шаардлагатай" and not feedback:
                        self.send_json({"error": "Засварын тайлбар бичнэ үү."}, 400)
                        return
                    db.execute("UPDATE documents SET status=?,reviewer_id=?,feedback=?,updated_at=?,approved_at=? WHERE id=?", (status, user["id"], feedback, timestamp, timestamp if status == "Баталгаажсан" else "", doc_id))
                    event = {"Хянаж байгаа": "Хяналтад авсан", "Засвар шаардлагатай": "Засварт буцаасан", "Баталгаажсан": "Баримт баталгаажуулсан"}[status]
                else:
                    if user["role"] == "director" or (user["role"] == "teacher" and (row["teacher_id"] != user["id"] or row["status"] == "Баталгаажсан")):
                        self.send_json({"error": "Энэ баримтад хавсралт нэмэх эрхгүй байна."}, 403)
                        return
                    try:
                        raw = base64.b64decode(str(payload.get("data", "")), validate=True)
                    except ValueError:
                        self.send_json({"error": "Файлын өгөгдөл буруу байна."}, 400)
                        return
                    from pathlib import PurePath

                    filename = PurePath(str(payload.get("filename", "хавсралт"))).name[:180]
                    if len(raw) > 2 * 1024 * 1024:
                        self.send_json({"error": "Хавсралтын хэмжээ 2 МБ-аас ихгүй байна."}, 413)
                        return
                    attachment_id = db.execute("INSERT INTO attachments(document_id,filename,media_type,data,created_at) VALUES(?,?,?,?,?)", (doc_id, filename, str(payload.get("media_type", "application/octet-stream"))[:120], raw, timestamp)).lastrowid
                    db.execute("UPDATE documents SET updated_at=? WHERE id=?", (timestamp, doc_id))
                    db.execute("INSERT INTO audit_log(actor_id,document_id,action,created_at) VALUES(?,?,?,?)", (user["id"], doc_id, "Хавсралт нэмсэн", timestamp))
                    self.send_json({"id": attachment_id, "filename": filename})
                    return
                db.execute("INSERT INTO audit_log(actor_id,document_id,action,details,created_at) VALUES(?,?,?,?,?)", (user["id"], doc_id, event, str(payload.get("feedback", "")), timestamp))
                updated = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
                self.send_json(serialize_document(updated, db))
                return
            self.send_json({"error": "Хүссэн үйлдэл олдсонгүй."}, 404)

    @after_commit
    def do_PUT(self) -> None:
        if not self.verify_origin():
            return
        try:
            payload = self.body()
        except (ValueError, json.JSONDecodeError) as error:
            self.send_json({"error": str(error) or "Хүсэлтийн өгөгдөл буруу байна."}, 400)
            return
        class_match = re.fullmatch(r"/api/classes/(\d+)", urlparse(self.path).path)
        if class_match:
            with connect() as db:
                actor, session = self.authorized(db, ("admin", "system_admin"))
                if not actor:
                    return
                if not hmac.compare_digest(self.headers.get("X-CSRF-Token", ""), session["csrf_token"]):
                    self.send_json({"error": "Хүсэлтийн хамгаалалтын токен буруу байна."}, 403)
                    return
                item = db.execute("SELECT * FROM classes WHERE id=?", (class_match.group(1),)).fetchone()
                if not item:
                    self.send_json({"error": "Анги олдсонгүй."}, 404)
                    return
                name = clean_class_name(payload.get("name", item["name"]))
                teacher_id = int(payload.get("teacher_id") or 0) or None if "teacher_id" in payload else item["teacher_id"]
                if not re.fullmatch(r"\d{1,2}[А-ЯӨҮЁA-Z]{0,3}\d?", name):
                    self.send_json({"error": "Ангийн нэрийг зөв оруулна уу (жишээ: 6В)."}, 400)
                    return
                if teacher_id and not db.execute("SELECT 1 FROM users WHERE id=? AND role='teacher'", (teacher_id,)).fetchone():
                    self.send_json({"error": "Анги даах багшийг сонгоно уу."}, 400)
                    return
                if db.execute("SELECT 1 FROM classes WHERE name=? AND id<>?", (name, item["id"])).fetchone():
                    self.send_json({"error": f"{name} анги бүртгэлтэй байна."}, 409)
                    return
                if teacher_id and db.execute("SELECT 1 FROM classes WHERE teacher_id=? AND id<>?", (teacher_id, item["id"])).fetchone():
                    self.send_json({"error": "Энэ багш өөр анги даадаг байна."}, 409)
                    return
                db.execute("UPDATE classes SET name=?,teacher_id=? WHERE id=?", (name, teacher_id, item["id"]))
                if item["teacher_id"] and item["teacher_id"] != teacher_id:
                    db.execute("UPDATE users SET homeroom_class='',student_count=0 WHERE id=?", (item["teacher_id"],))
                sync_class(db, item["id"], item["name"])
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (actor["id"], "Ангийн мэдээлэл засварласан", name, now_iso()))
                self.send_json(class_summary(db, db.execute("SELECT * FROM classes WHERE id=?", (item["id"],)).fetchone()))
            return
        user_match = re.fullmatch(r"/api/users/(\d+)", urlparse(self.path).path)
        if user_match:
            with connect() as db:
                actor, session = self.authorized(db, ("system_admin",))
                if not actor:
                    return
                if not hmac.compare_digest(self.headers.get("X-CSRF-Token", ""), session["csrf_token"]):
                    self.send_json({"error": "Хүсэлтийн хамгаалалтын токен буруу байна."}, 403)
                    return
                target = db.execute("SELECT * FROM users WHERE id=?", (user_match.group(1),)).fetchone()
                if not target:
                    self.send_json({"error": "Хэрэглэгч олдсонгүй."}, 404)
                    return
                role = str(payload.get("role", target["role"]))
                name = str(payload.get("name", target["full_name"])).strip()
                if role not in ("teacher", "admin", "system_admin", "director") or not name:
                    self.send_json({"error": "Хэрэглэгчийн нэр, эрх буруу байна."}, 400)
                    return
                sysadmins = db.execute("SELECT COUNT(*) FROM users WHERE role='system_admin'").fetchone()[0]
                if target["role"] == "system_admin" and role != "system_admin" and sysadmins <= 1:
                    self.send_json({"error": "Сүүлийн системийн администраторын эрхийг өөрчлөх боломжгүй."}, 409)
                    return
                password = str(payload.get("password", ""))
                if password and len(password) < MIN_PASSWORD:
                    self.send_json({"error": f"Шинэ нууц үг {MIN_PASSWORD}-аас доошгүй тэмдэгт байна."}, 400)
                    return
                values = (name[:100], role, str(payload.get("department", target["department"]))[:120], str(payload.get("subject", target["subject"]))[:100], str(payload.get("homeroom_class", target["homeroom_class"])).strip()[:20], student_count(payload.get("student_count", target["student_count"])), manager_level(role, payload.get("level", target["level"])), target["id"])
                if password:
                    db.execute("UPDATE users SET full_name=?,role=?,department=?,subject=?,homeroom_class=?,student_count=?,level=?,password_hash=? WHERE id=?", (*values[:-1], password_hash(password), values[-1]))
                else:
                    db.execute("UPDATE users SET full_name=?,role=?,department=?,subject=?,homeroom_class=?,student_count=?,level=? WHERE id=?", values)
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (actor["id"], "Хэрэглэгчийн эрх засварласан", f"{target['username']} · {role}", now_iso()))
                self.send_json(public_user(db.execute("SELECT * FROM users WHERE id=?", (target["id"],)).fetchone()))
            return
        match = re.fullmatch(r"/api/documents/(\d+)", urlparse(self.path).path)
        if not match:
            self.send_json({"error": "Баримт олдсонгүй."}, 404)
            return
        doc_id = int(match.group(1))
        with connect() as db:
            user, session = self.authorized(db)
            if not user:
                return
            if not hmac.compare_digest(self.headers.get("X-CSRF-Token", ""), session["csrf_token"]):
                self.send_json({"error": "Хүсэлтийн хамгаалалтын токен буруу байна."}, 403)
                return
            row = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
            if not row or user["role"] != "teacher" or row["teacher_id"] != user["id"]:
                self.send_json({"error": "Энэ баримтыг засах эрхгүй байна."}, 403)
                return
            if row["status"] not in ("Ноорог", "Засвар шаардлагатай"):
                self.send_json({"error": "Илгээсэн баримтыг засах боломжгүй."}, 409)
                return
            content = payload.get("content")
            if not isinstance(content, dict):
                self.send_json({"error": "Баримтын бүтэц буруу байна."}, 400)
                return
            allowed = {"goal", "activities", "results", "evidence", "next_actions"}
            clean_content = {key: str(content.get(key, ""))[:12000] for key in allowed}
            title = str(payload.get("title", row["title"])).strip()[:180]
            timestamp = now_iso()
            db.execute("UPDATE documents SET title=?,class_name=?,reporting_period=?,deadline=?,content=?,updated_at=? WHERE id=?", (title or row["title"], str(payload.get("class_name", row["class_name"]))[:40], str(payload.get("reporting_period", row["reporting_period"]))[:80], str(payload.get("deadline", row["deadline"]))[:20], json.dumps(clean_content, ensure_ascii=False), timestamp, doc_id))
            version = db.execute("SELECT COALESCE(MAX(version),0)+1 FROM versions WHERE document_id=?", (doc_id,)).fetchone()[0]
            db.execute("INSERT INTO versions(document_id,version,content,created_at,created_by,note) VALUES(?,?,?,?,?,?)", (doc_id, version, json.dumps(clean_content, ensure_ascii=False), timestamp, user["id"], assistant.COMPOSED_NOTE if payload.get("composed") else "Багш засварласан"))
            db.execute("INSERT INTO audit_log(actor_id,document_id,action,created_at) VALUES(?,?,?,?)", (user["id"], doc_id, "Баримт засварласан", timestamp))
            updated = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
            self.send_json(serialize_document(updated, db))

    @after_commit
    def do_DELETE(self) -> None:
        if not self.verify_origin():
            return
        template_match = re.fullmatch(r"/api/templates/(\d+)", urlparse(self.path).path)
        type_match = re.fullmatch(r"/api/document-types/(\d+)", urlparse(self.path).path)
        waste_match = re.fullmatch(r"/api/waste/(\d+)", urlparse(self.path).path)
        note_match = re.fullmatch(r"/api/class-notes/(\d+)", urlparse(self.path).path)
        note_image_match = re.fullmatch(r"/api/(class|document)-note-images/(\d+)", urlparse(self.path).path)
        doc_note_match = re.fullmatch(r"/api/document-notes/(\d+)", urlparse(self.path).path)
        class_match = re.fullmatch(r"/api/classes/(\d+)", urlparse(self.path).path)
        student_match = re.fullmatch(r"/api/students/(\d+)", urlparse(self.path).path)
        avatar_delete = urlparse(self.path).path == "/api/profile/avatar"
        match = re.fullmatch(r"/api/documents/(\d+)", urlparse(self.path).path)
        if not match and not template_match and not type_match and not waste_match and not note_match and not note_image_match and not doc_note_match and not class_match and not student_match and not avatar_delete:
            self.send_json({"error": "Баримт олдсонгүй."}, 404)
            return
        with connect() as db:
            user, session = self.authorized(db)
            if not user:
                return
            if not hmac.compare_digest(self.headers.get("X-CSRF-Token", ""), session["csrf_token"]):
                self.send_json({"error": "Хүсэлтийн хамгаалалтын токен буруу байна."}, 403)
                return
            if type_match:
                if user["role"] not in ("admin", "system_admin"):
                    self.send_json({"error": "Баримтын төрлийг сургалтын менежер устгана."}, 403)
                    return
                item = db.execute("SELECT * FROM document_types WHERE id=?", (type_match.group(1),)).fetchone()
                if not item:
                    self.send_json({"error": "Баримтын төрөл олдсонгүй."}, 404)
                    return
                if db.execute("SELECT COUNT(*) FROM documents WHERE document_type=?", (item["name"],)).fetchone()[0]:
                    self.send_json({"error": "Энэ төрлөөр баримт үүссэн тул устгах боломжгүй."}, 409)
                    return
                db.execute("DELETE FROM templates WHERE document_type=?", (item["name"],))
                db.execute("DELETE FROM document_types WHERE id=?", (item["id"],))
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Баримтын төрөл устгасан", item["name"], now_iso()))
                self.send_json({"ok": True})
                return
            if avatar_delete:
                db.execute("DELETE FROM user_avatars WHERE user_id=?", (user["id"],))
                db.execute("UPDATE users SET avatar_version=0 WHERE id=?", (user["id"],))
                self.send_json(public_user(db.execute("SELECT * FROM users WHERE id=?", (user["id"],)).fetchone()))
                return
            if class_match:
                if user["role"] not in ("admin", "system_admin"):
                    self.send_json({"error": "Ангийг менежер устгана."}, 403)
                    return
                item = db.execute("SELECT * FROM classes WHERE id=?", (class_match.group(1),)).fetchone()
                if not item:
                    self.send_json({"error": "Анги олдсонгүй."}, 404)
                    return
                if db.execute("SELECT COUNT(*) FROM students WHERE class_id=?", (item["id"],)).fetchone()[0]:
                    self.send_json({"error": "Сурагч бүртгэлтэй ангийг устгах боломжгүй. Эхлээд багш сурагчдаа хасна."}, 409)
                    return
                db.execute("DELETE FROM classes WHERE id=?", (item["id"],))
                db.execute("UPDATE users SET homeroom_class='',student_count=0 WHERE homeroom_class=?", (item["name"],))
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Анги устгасан", item["name"], now_iso()))
                self.send_json({"ok": True})
                return
            if student_match:
                item = db.execute("SELECT s.*,c.teacher_id FROM students s JOIN classes c ON c.id=s.class_id WHERE s.id=?", (student_match.group(1),)).fetchone()
                if not item or item["teacher_id"] != user["id"]:
                    self.send_json({"error": "Сурагч олдсонгүй."}, 404)
                    return
                db.execute("DELETE FROM students WHERE id=?", (item["id"],))
                sync_class(db, item["class_id"])
                self.send_json({"ok": True})
                return
            if note_image_match:
                kind = note_image_match.group(1)
                item = db.execute(NOTE_SQL[kind]["own_image_note"], (note_image_match.group(2), user["id"])).fetchone()
                if not item:
                    self.send_json({"error": "Зураг олдсонгүй."}, 404)
                    return
                db.execute(NOTE_SQL[kind]["delete_image"], (item["image_id"],))
                if kind == "class":
                    db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Ангийн тэмдэглэлийн зураг устгасан", f"{item['class_name']} · {item['title']}", now_iso()))
                else:
                    db.execute("INSERT INTO audit_log(actor_id,document_id,action,created_at) VALUES(?,?,?,?)", (user["id"], item["document_id"], "Баримтын тэмдэглэлийн зураг устгасан", now_iso()))
                self.send_json({"ok": True})
                return
            if doc_note_match:
                item = db.execute("SELECT * FROM document_notes WHERE id=? AND teacher_id=?", (doc_note_match.group(1), user["id"])).fetchone()
                if not item:
                    self.send_json({"error": "Тэмдэглэл олдсонгүй."}, 404)
                    return
                db.execute("DELETE FROM document_notes WHERE id=?", (item["id"],))
                db.execute("INSERT INTO audit_log(actor_id,document_id,action,created_at) VALUES(?,?,?,?)", (user["id"], item["document_id"], "Баримтын хувийн тэмдэглэл устгасан", now_iso()))
                self.send_json({"ok": True})
                return
            if note_match:
                item = db.execute("SELECT * FROM class_notes WHERE id=?", (note_match.group(1),)).fetchone()
                if not item or item["teacher_id"] != user["id"]:
                    self.send_json({"error": "Тэмдэглэл олдсонгүй."}, 404)
                    return
                db.execute("DELETE FROM class_notes WHERE id=?", (item["id"],))
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Ангийн тэмдэглэл устгасан", f"{item['class_name']} · {item['title']}", now_iso()))
                self.send_json({"ok": True})
                return
            if waste_match:
                item = db.execute("SELECT * FROM waste_reports WHERE id=?", (waste_match.group(1),)).fetchone()
                if not item or user["role"] == "director" or (user["role"] == "teacher" and item["teacher_id"] != user["id"]):
                    self.send_json({"error": "Бүртгэл олдсонгүй."}, 404)
                    return
                db.execute("DELETE FROM waste_reports WHERE id=?", (item["id"],))
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Хог хаягдлын мэдээ устгасан", f"{item['class_name']} · {item['report_date']}", now_iso()))
                self.send_json({"ok": True})
                return
            if template_match:
                if user["role"] not in ("admin", "system_admin"):
                    self.send_json({"error": "Загварыг удирдлага устгана."}, 403)
                    return
                item = db.execute("SELECT title FROM templates WHERE id=?", (template_match.group(1),)).fetchone()
                if not item:
                    self.send_json({"error": "Загвар олдсонгүй."}, 404)
                    return
                db.execute("DELETE FROM templates WHERE id=?", (template_match.group(1),))
                db.execute("INSERT INTO audit_log(actor_id,action,details,created_at) VALUES(?,?,?,?)", (user["id"], "Загвар файл устгасан", item["title"], now_iso()))
                self.send_json({"ok": True})
                return
            doc_id = int(match.group(1))
            row = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
            if not row or user["role"] != "teacher" or row["teacher_id"] != user["id"] or row["status"] != "Ноорог":
                self.send_json({"error": "Зөвхөн өөрийн ноорог баримтыг устгана."}, 403)
                return
            db.execute("INSERT INTO audit_log(actor_id,document_id,action,created_at) VALUES(?,?,?,?)", (user["id"], doc_id, "Ноорог устгасан", now_iso()))
            db.execute("DELETE FROM documents WHERE id=?", (doc_id,))
            self.send_json({"ok": True})


if __name__ == "__main__":
    initialize()
    print("Мэдээллийн сан: " + ("Postgres" if database.URL else "SQLite (DATABASE_URL байхгүй тул файлд хадгална)"), flush=True)
    print(f"SMART TEACHER HUB ажиллаж байна: http://{HOST}:{PORT}", flush=True)
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    if HOST == "127.0.0.1" and os.environ.get("SMART_HUB_NO_BROWSER") != "1":
        import webbrowser

        webbrowser.open(f"http://127.0.0.1:{PORT}/")
    server.serve_forever()
