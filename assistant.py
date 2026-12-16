"""Ухаалаг туслах: санд хадгалсан өгөгдлөөс тайлан, төлөвлөгөөний дэлгэрэнгүй ноорог боловсруулна.

Дүрэм:
- Гадаад AI дуудахгүй, өгөгдөл компьютерээс гарахгүй.
- Зөвхөн санд байгаа мэдээллийг эх сурвалжийн дугаартай ([1], [2]...) бичнэ, зохиож нэмэхгүй.
- Төлөвлөсөн ажлыг «хийсэн» гэж бичихгүй: биелэлтийг багш хүснэгтэд тэмдэглэнэ.
- Бичвэрийг албан найруулгаар (official.py) гаргана.
- Демо (fictional) баримтын агуулгыг зөвшөөрөөгүй бол оруулахгүй.
- Сурагчийн нэр оруулахгүй, зөвхөн тоо.
"""
from __future__ import annotations

import calendar
import csv
import hashlib
import io
import json
import re
import sqlite3
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, timedelta

import official
from note_queries import NOTE_SQL
from safe_xml import parse_xml

SECTION_KEYS = ("goal", "activities", "results", "evidence", "next_actions")
COMPOSED_NOTE = "Ухаалаг туслах боловсруулсан ноорог"
MAX_SECTION = 11_500
MAX_UNZIPPED = 40 * 1024 * 1024
MAX_FILES = 40
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12}
ROMAN_NAMES = {value: key for key, value in ROMAN.items()}
QUARTERS = {1: {9, 10}, 2: {11, 12}, 3: {1, 2, 3}, 4: {4, 5}}
ENGLISH_MONTHS = {name.lower(): index for index, name in enumerate(calendar.month_name) if name}
WEEKDAYS = ("Даваа", "Мягмар", "Лхагва", "Пүрэв", "Баасан", "Бямба", "Ням")
PLACEHOLDERS = ("мэдээлэл ирүүлээгүй", "тэмдэглэлээ энд үргэлжлүүлнэ", "дараагийн арга хэмжээг багш тодруулна")
RESULT_WORDS = re.compile(r"байр|эзэн|шагнал|медал|цом|диплом|өргөмжлөл|амжилт|ахиц|өссөн|нэмэгдсэн|сайжирсан|%|\d+\s*(?:сурагч|хүүхэд|эцэг эх|оноо)", re.I)
SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
DRAWING = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
RELATION = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


# ---------- Текст, хугацаа ----------

def squash(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def real_text(value) -> str:
    """Хоосон болон «Мэдээлэл ирүүлээгүй.» мэт орлуулга текстийг хасна."""
    text = squash(value)
    return "" if not text or text.lower().startswith(PLACEHOLDERS) or text.lower().startswith("хавсралт:") else text


def sentences(value) -> list[str]:
    parts = []
    for line in str(value or "").splitlines():
        line = re.sub(r"^[\s•\-–—*☐]+", "", line).strip()
        parts.extend(re.split(r"(?<=[.!?])\s+(?=[А-ЯӨҮЁA-Z])", line))
    return [text for text in (real_text(part) for part in parts) if text]


def parse_period(text) -> tuple[int, int] | None:
    text = str(text or "")
    match = re.search(r"(20\d{2})\D{0,8}?(\d{1,2})\s*-?\s*р?\s*сар", text, re.I)
    if match and 1 <= int(match.group(2)) <= 12:
        return int(match.group(1)), int(match.group(2))
    match = re.search(r"([A-Za-z]{3,9})\s+(20\d{2})", text)
    if match and match.group(1).lower() in ENGLISH_MONTHS:
        return int(match.group(2)), ENGLISH_MONTHS[match.group(1).lower()]
    return None


def month_range(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def school_year_start(day: date) -> date:
    return date(day.year if day.month >= 9 else day.year - 1, 9, 1)


def months_between(start: date, end: date) -> list[int]:
    months, cursor = [], start.replace(day=1)
    while cursor <= end and len(months) < 24:
        months.append(cursor.month)
        cursor = (cursor.replace(day=28) + timedelta(days=5)).replace(day=1)
    return months


def show(day) -> str:
    return str(day)[:10].replace("-", ".")


def document_span(row) -> tuple[date, date]:
    period = parse_period(row["reporting_period"])
    if period:
        return month_range(*period)
    day = date.fromisoformat((row["submitted_at"] or row["created_at"])[:10])
    return day, day


def class_key(value) -> str:
    return squash(value).lower().replace(" ", "").translate(str.maketrans("abcekmhoptxy", "авсекмнортху"))


# ---------- Хавсралт файл унших ----------

def _open_zip(raw: bytes) -> zipfile.ZipFile:
    archive = zipfile.ZipFile(io.BytesIO(raw))
    if sum(item.file_size for item in archive.infolist()) > MAX_UNZIPPED:
        raise ValueError("Файл хэт том байна.")
    return archive


def _column(ref: str) -> int:
    index = 0
    for char in re.match(r"[A-Z]*", ref or "").group(0):
        index = index * 26 + ord(char) - 64
    return index - 1


def _marked_styles(archive: zipfile.ZipFile) -> set[int]:
    """Будсан (цагаан биш дэвсгэртэй) нүдний загварын дугаарууд."""
    if "xl/styles.xml" not in archive.namelist():
        return set()
    root = parse_xml(archive.read("xl/styles.xml"))
    filled = []
    for fill in root.findall(f"{SHEET}fills/{SHEET}fill"):
        pattern = fill.find(f"{SHEET}patternFill")
        if pattern is None or pattern.get("patternType") in (None, "none"):
            filled.append(False)
            continue
        color = pattern.find(f"{SHEET}fgColor")
        if color is None:
            filled.append(pattern.get("patternType") != "solid")
        elif color.get("rgb"):
            filled.append(color.get("rgb")[-6:].upper() != "FFFFFF")
        elif color.get("theme") is not None:
            filled.append(not (color.get("theme") == "0" and float(color.get("tint") or 0) == 0))
        else:
            filled.append(color.get("indexed") not in ("9", "64", "65"))
    marked = set()
    for index, style in enumerate(root.findall(f"{SHEET}cellXfs/{SHEET}xf")):
        fill_id = int(style.get("fillId") or 0)
        if fill_id < len(filled) and filled[fill_id]:
            marked.add(index)
    return marked


def read_workbook(raw: bytes) -> list[list[dict[int, tuple[str, bool]]]]:
    """Хуудас бүрийн мөрүүд: {багана: (текст, будсан эсэх)}."""
    with _open_zip(raw) as archive:
        names = set(archive.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = ["".join(node.text or "" for node in item.iter(f"{SHEET}t")) for item in parse_xml(archive.read("xl/sharedStrings.xml")).findall(f"{SHEET}si")]
        marked = _marked_styles(archive)
        sheets = []
        for name in sorted(item for item in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", item))[:8]:
            rows = []
            for row in parse_xml(archive.read(name)).iterfind(f"{SHEET}sheetData/{SHEET}row"):
                cells = {}
                for position, cell in enumerate(row.findall(f"{SHEET}c")):
                    kind, value = cell.get("t", ""), cell.find(f"{SHEET}v")
                    if kind == "inlineStr":
                        text = "".join(node.text or "" for node in cell.iter(f"{SHEET}t"))
                    else:
                        text = value.text if value is not None and value.text else ""
                        if kind == "s" and text.isdigit() and int(text) < len(shared):
                            text = shared[int(text)]
                        elif kind == "" and re.fullmatch(r"\d+\.0+\d*|\d+\.\d{6,}", text):
                            text = f"{float(text):g}"
                    column = _column(cell.get("r", "")) if cell.get("r") else position
                    cells[column] = (squash(text), int(cell.get("s") or 0) in marked)
                rows.append(cells)
                if len(rows) >= 800:
                    break
            sheets.append(rows)
        return sheets


def month_number(text: str) -> int:
    text = squash(text).upper().replace("Х", "X").replace("І", "I")
    if text in ROMAN:
        return ROMAN[text]
    match = re.fullmatch(r"(\d{1,2})\s*(?:-?Р)?\s*(?:САР)?", text)
    return int(match.group(1)) if match and 1 <= int(match.group(1)) <= 12 else 0


def timing_months(text: str) -> set[int]:
    """«жилийн турш», «III,IV улиралд» гэх мэт хугацааг сар болгоно. Тодорхойгүй бол бүх сар."""
    clean = squash(text).upper().replace("Х", "X")
    if "УЛИРАЛ" in clean or "УЛИРЛ" in clean:
        quarters = [ROMAN[item] for item in re.findall(r"\b(IV|III|II|I)\b", clean)]
        if quarters:
            return set().union(*(QUARTERS[item] for item in quarters))
    found = {int(item) for item in re.findall(r"\b(\d{1,2})\s*-?р?\s*сар", text, re.I) if 1 <= int(item) <= 12}
    return found or set(range(1, 13))


def plan_tasks(rows: list[dict[int, tuple[str, bool]]]) -> dict:
    """Ажлын төлөвлөгөөний хүснэгтийг таньж, ажил бүрийг сар, хариуцагч, үр дүнтэй нь гаргана."""
    result = {"tasks": [], "goals": [], "school_year": ""}
    month_columns, header_row = {}, -1
    for index, row in enumerate(rows[:40]):
        months = {column: month_number(text) for column, (text, _) in row.items() if text and re.search(r"[IVXХІ]|сар", text, re.I) and month_number(text)}
        if len(months) >= 4:
            month_columns, header_row = months, index
            break

    def find_columns(row) -> dict:
        found = {}
        for column, (text, _) in row.items():
            low = text.lower()
            for key, pattern in (("act", r"үйл ажиллагаа|хийх ажил|ажлын агуулга|арга хэмжээ"), ("owner", r"хариуц"), ("scope", r"хамрах"), ("result", r"үр\s*дүн"), ("when", r"хугацаа|хэзээ")):
                if key not in found and len(text) < 60 and re.search(pattern, low) and column not in month_columns:
                    found[key] = column
        return found

    columns = {}
    for index in (range(max(0, header_row - 3), header_row + 1) if header_row >= 0 else range(min(len(rows), 40))):
        found = find_columns(rows[index])
        if "act" in found and (header_row >= 0 or len(found) >= 3):
            columns, header_row = found, max(header_row, index)
            break
    for row in rows[:40]:
        for text, _ in row.values():
            year = re.search(r"(20\d{2})\s*[-–]\s*(20\d{2})", text)
            if year and not result["school_year"]:
                result["school_year"] = f"{year.group(1)}-{year.group(2)}"
            goal = re.match(r".{0,20}зорилго\s*:\s*(.+)", text, re.I)
            if goal and real_text(goal.group(1)):
                result["goals"].append(squash(goal.group(1)))
    if "act" not in columns:
        return result
    objective = ""
    for row in rows[header_row + 1:]:
        texts = [row[column][0] for column in sorted(row) if row[column][0]]
        if not texts:
            continue
        if re.match(r"зорилт\s*\d*", texts[0], re.I):
            objective = texts[0]
            continue
        if re.search(r"төлөвлөгөө гаргасан|боловсруулсан\s*:|хянасан\s*:", texts[0], re.I):
            break
        cell = lambda key: row.get(columns.get(key, -1), ("", False))[0]
        if not cell("act"):
            continue
        label = next((row[column][0] for column in sorted(month_columns) if column in row and row[column][0]), "") or cell("when")
        months = timing_months(label) if label else {month for column, month in month_columns.items() if row.get(column, ("", False))[1]}
        if not label and months:
            label = ", ".join(ROMAN_NAMES[item] for item in sorted(months, key=lambda value: (value < 9, value))) + " сар"
        result["tasks"].append({"objective": objective, "text": cell("act").strip(" '\"’"), "owner": cell("owner"), "scope": cell("scope"), "result": re.sub(r"\s*•\s*", "; ", cell("result")).strip("; "), "when": label, "months": months})
    return result


def week_schedule(rows) -> list[str]:
    lines = []
    for row in rows:
        texts = [row[column][0] for column in sorted(row) if row[column][0]]
        if texts and texts[0] in WEEKDAYS and len(texts) > 1:
            lines.append(f"{texts[0]}: {', '.join(texts[1:])}")
    return lines


def docx_lines(raw: bytes) -> list[str]:
    with _open_zip(raw) as archive:
        root = parse_xml(archive.read("word/document.xml"))
    text_of = lambda node: squash("".join((part.text or "") if part.tag == f"{WORD}t" else " " for part in node.iter() if part.tag in (f"{WORD}t", f"{WORD}tab", f"{WORD}br")))
    lines = []
    for block in root.find(f"{WORD}body"):
        if block.tag == f"{WORD}p":
            lines.append(text_of(block))
        elif block.tag == f"{WORD}tbl":
            for row in block.findall(f"{WORD}tr"):
                cells = []
                for cell in row.findall(f"{WORD}tc"):
                    text = " / ".join(filter(None, (text_of(item) for item in cell.iter(f"{WORD}p"))))
                    if text:
                        cells.append(text)
                lines.append(" | ".join(cells))
    return [line for line in lines if line]


def lesson_parts(lines: list[str]) -> dict:
    """Ээлжит хичээлийн төлөвлөгөөний сэдэв, зорилго, зорилт, явцыг ялгана."""
    parts, current = {"topic": [], "goal": [], "objectives": [], "steps": []}, ""
    labels = (("topic", r"сэдэв\s*:?\s*"), ("goal", r"(?:хичээлийн\s+)?зорилго\s*:?\s*"), ("objectives", r"(?:суралцахуйн\s+)?зорилт\w*\s*:?\s*"), ("steps", r"хичээлийн\s+явц\s*:?\s*"), ("", r"(?:анги|хугацаа|огноо|хэрэглэгдэхүүн|арга)\s*:\s*"))
    for line in lines:
        if current == "steps":
            if " | " in line and not re.match(r"хугацаа\s*\|", line, re.I):
                parts["steps"].append(line)
            continue
        for key, pattern in labels:
            match = re.match(pattern, line, re.I)
            if match:
                current = key
                rest = line[match.end():].strip()
                if key and rest:
                    parts[key].append(rest)
                break
        else:
            if current:
                parts[current].append(line)
    return {"topic": " ".join(parts["topic"]), "goal": " ".join(parts["goal"]), "objectives": parts["objectives"], "steps": parts["steps"]}


def read_attachment(filename: str, raw: bytes) -> dict:
    """Файлаас ашиглах мэдээлэл. «read» худал бол шалтгааныг «reason»-д бичнэ."""
    found = {"read": True, "reason": "", "tasks": [], "goals": [], "school_year": "", "schedule": [], "lesson": {}, "lines": []}
    extension = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    try:
        if extension in ("xlsx", "xlsm"):
            for rows in read_workbook(raw):
                plan = plan_tasks(rows)
                found["tasks"].extend(plan["tasks"])
                found["goals"].extend(plan["goals"])
                found["school_year"] = found["school_year"] or plan["school_year"]
                found["schedule"].extend(week_schedule(rows))
            if not (found["tasks"] or found["schedule"] or found["goals"]):
                found.update(read=False, reason="Хүснэгтийн бүтцийг таньсангүй (Үйл ажиллагаа, Хариуцах эзэн, сар гэсэн баганатай байх хэрэгтэй).")
        elif extension == "docx":
            lesson = lesson_parts(docx_lines(raw))
            if lesson["topic"] or lesson["goal"] or lesson["objectives"]:
                found["lesson"] = lesson
            else:
                found.update(read=False, reason="«Сэдэв», «Зорилго» гэсэн хэсэг олдсонгүй.")
        elif extension in ("txt", "csv"):
            text = raw.decode("utf-8-sig", errors="replace")
            found["lines"] = [squash(" | ".join(row)) for row in csv.reader(io.StringIO(text))][:200] if extension == "csv" else [squash(line) for line in text.splitlines()][:200]
            found["lines"] = [line for line in found["lines"] if line]
        elif extension == "pptx":
            with _open_zip(raw) as archive:
                slides = sorted((name for name in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)), key=lambda name: int(re.search(r"\d+", name).group()))
                for name in slides[:60]:
                    for paragraph in parse_xml(archive.read(name)).iter(f"{DRAWING}p"):
                        text = squash("".join(node.text or "" for node in paragraph.iter(f"{DRAWING}t")))
                        if text:
                            found["lines"].append(text)
            found["lines"] = found["lines"][:200]
        elif extension == "pdf":
            found.update(read=False, reason="PDF файлын текстийг уншихгүй. Word эсвэл Excel хэлбэрээр хавсаргавал ашиглана.")
        elif extension in ("jpg", "jpeg", "png", "webp"):
            found.update(read=False, reason="Зураг: нотлох баримтад нэрээр нь орно, доторх бичгийг уншихгүй.")
        else:
            found.update(read=False, reason="Энэ төрлийн файлыг уншихгүй (docx, xlsx, pptx, csv, txt уншина).")
    except (ValueError, KeyError, ET.ParseError, zipfile.BadZipFile, RuntimeError, AttributeError, OverflowError):
        found.update(read=False, reason="Файлыг уншиж чадсангүй (гэмтсэн эсвэл нууц үгтэй).")
    return found


# ---------- Боловсруулах ----------

def document_kind(document_type: str, plan_types: set[str] = frozenset()) -> str:
    low = document_type.lower()
    if "ээлжит хичээл" in low or "нэгж хичээл" in low:
        return "lesson"
    if "төлөвлөгөө" in low or document_type in plan_types:
        return "plan"
    return "meeting" if "хурлын" in low or "хурал" in low else "report"


class Sources:
    def __init__(self):
        self.items = []
        self.index = {}

    def cite(self, key, kind: str, title: str, when="", note="", demo=False) -> str:
        if key not in self.index:
            self.index[key] = len(self.items) + 1
            self.items.append({"n": self.index[key], "kind": kind, "title": title, "date": show(when) if when else "", "note": note, "demo": demo})
        return f"[{self.index[key]}]"


class Section:
    """Албан бичвэрийн догол мөрүүд. «– » мөр нь жагсаалт."""

    def __init__(self):
        self.lines = []
        self.seen = set()
        self.facts = 0

    def add(self, text: str, cite: str = "", fact=True) -> bool:
        text = squash(text)
        key = text.lower().rstrip(". ")
        if not key or key in self.seen:
            return False
        self.seen.add(key)
        self.facts += fact
        self.lines.append(text + (f" {cite}" if cite else ""))
        return True

    def item(self, text: str, cite: str = "", fact=True) -> bool:
        text = squash(text)
        key = "–" + text.lower().rstrip(". ;")
        if not text or key in self.seen:
            return False
        self.seen.add(key)
        self.facts += fact
        self.lines.append(f"– {text}" + (f" {cite}" if cite else ""))
        return True

    def group(self, lead: str, rows) -> int:
        """Жагсаалттай бол оршил өгүүлбэрийг өмнө нь тавина."""
        place, added = len(self.lines), 0
        for text, cite in rows:
            added += self.item(text, cite)
        if added:
            self.lines.insert(place, lead)
        return added

    def text(self) -> tuple[str, bool]:
        out, used = [], 0
        for line in self.lines:
            if used + len(line) + 1 > MAX_SECTION:
                return "\n".join(out), True
            out.append(line)
            used += len(line) + 1
        return "\n".join(out), False


# Төлөвлөсөн ажил ба тэмдэглэлийг тулгахад хэт түгээмэл үгсийг тооцохгүй.
COMMON = ("сургу", "сураг", "багш", "ангий", "хичээ", "зохио", "явуул", "оролц", "ажилл", "ажлын", "үйл а", "төлөв", "хөгжү", "дэмжи", "удирд", "мэдээ", "хамры", "хамра", "бүрэн", "байгу", "нэмэг", "чадва", "эцэг", "хүүхэ", "нэгдс")


def stems(text: str) -> set[str]:
    return {word[:5] for word in re.findall(r"[a-zа-яөүё]{5,}", str(text).lower()) if not word.startswith(COMMON)}


def school_sentence(user) -> str:
    subject = squash(user["subject"]) or "багш"
    subject = subject[0].lower() + subject[1:]
    return f"Нийслэлийн Ерөнхий боловсролын 57 дугаар сургуулийн {subject} {official.clean_name(user['full_name'])}"


def period_words(start: date, end: date) -> str:
    if start == month_range(start.year, start.month)[0] and end == month_range(end.year, end.month)[1] and (start.year, start.month) == (end.year, end.month):
        return f"{start.year} оны {official.ordinal(start.month)} сард"
    return f"{span_words(start, end)} хугацаанд"


def span_words(start: date, end: date) -> str:
    return f"{official.on_day(start).removesuffix('өдөр')}өдрөөс {official.on_day(end)} хүртэлх"


def local_day(created_at: str) -> str:
    """Цагийг UTC-ээр хадгалдаг тул Улаанбаатарын өдрийг (UTC+8) гаргана."""
    return (datetime.fromisoformat(created_at) + timedelta(hours=8)).date().isoformat()


def rows_of(db: sqlite3.Connection, sql: str, values=()) -> list[dict]:
    return [dict(row) for row in db.execute(sql, values).fetchall()]


def gather_teacher(db, user, start: date, end: date, class_name: str, include_demo: bool, exclude_id: int) -> dict:
    wanted = class_key(class_name)
    documents, hidden_demo, all_ids = [], 0, []
    composed = {row[0] for row in db.execute("SELECT DISTINCT document_id FROM versions WHERE note=?", (COMPOSED_NOTE,))}
    for row in rows_of(db, "SELECT d.*,u.full_name reviewer_name FROM documents d LEFT JOIN users u ON u.id=d.reviewer_id WHERE d.teacher_id=? ORDER BY d.created_at", (user["id"],)):
        if row["id"] == exclude_id or (wanted and class_key(row["class_name"]) != wanted):
            continue
        first, last = document_span(row)
        row["in_period"] = first <= end and last >= start
        all_ids.append(row["id"])
        row["content"] = json.loads(row["content"] or "{}")
        row["composed"] = row["id"] in composed
        if row["in_period"] and row["fictional"] and not include_demo:
            hidden_demo += 1
        row["usable"] = not row["fictional"] or include_demo
        documents.append(row)
    class_notes = [row for row in rows_of(db, "SELECT n.*,(SELECT COUNT(*) FROM class_note_images i WHERE i.note_id=n.id) images FROM class_notes n WHERE n.teacher_id=? AND n.note_date BETWEEN ? AND ? ORDER BY n.note_date,n.id", (user["id"], start.isoformat(), end.isoformat())) if not wanted or class_key(row["class_name"]) == wanted]
    by_id = {row["id"]: row for row in documents}
    document_notes = [{**row, "day": local_day(row["created_at"])} for row in rows_of(db, "SELECT n.*,(SELECT COUNT(*) FROM document_note_images i WHERE i.note_id=n.id) images FROM document_notes n WHERE n.teacher_id=? ORDER BY n.id", (user["id"],)) if row["document_id"] in by_id]
    document_notes = [row for row in document_notes if start.isoformat() <= row["day"] <= end.isoformat()]
    files, seen = [], set()
    for row in rows_of(db, "SELECT a.* FROM attachments a JOIN documents d ON d.id=a.document_id WHERE d.teacher_id=? ORDER BY a.id DESC", (user["id"],)):
        if row["document_id"] not in by_id:
            continue
        digest = hashlib.sha256(row["data"]).digest()
        if digest in seen:
            continue
        seen.add(digest)
        if len(files) >= MAX_FILES:
            break
        files.append({"id": row["id"], "filename": row["filename"], "document": by_id[row["document_id"]], **read_attachment(row["filename"], row["data"])})
    files.reverse()
    images = {}
    for kind, notes in (("class", class_notes), ("document", document_notes)):
        for note in notes:
            images[(kind, note["id"])] = rows_of(db, NOTE_SQL[kind]["image_texts"], (note["id"],))
    waste = [row for row in rows_of(db, "SELECT * FROM waste_reports WHERE teacher_id=? AND report_date BETWEEN ? AND ? ORDER BY report_date", (user["id"], start.isoformat(), end.isoformat())) if not wanted or class_key(row["class_name"]) == wanted]
    school_class = db.execute("SELECT * FROM classes WHERE teacher_id=?", (user["id"],)).fetchone()
    students = None
    if school_class and (not wanted or class_key(school_class["name"]) == wanted):
        genders = [row[0] for row in db.execute("SELECT gender FROM students WHERE class_id=?", (school_class["id"],))]
        students = {"class": school_class["name"], "total": len(genders), "boys": genders.count("Эрэгтэй"), "girls": genders.count("Эмэгтэй")}
    return {"documents": documents, "class_notes": class_notes, "document_notes": document_notes, "files": files, "waste": waste, "students": students, "hidden_demo": hidden_demo, "images": images}


def compose_teacher(db, user, document_type: str, kind: str, start: date, end: date, class_name="", extra="", include_demo=False, exclude_id=0, today: date | None = None, approver: dict | None = None) -> dict:
    today = today or date.today()
    base_start = min(start, school_year_start(start)) if kind in ("plan", "lesson") else start
    data = gather_teacher(db, user, base_start, end, class_name, include_demo, exclude_id)
    sources, parts, warnings = Sources(), {key: Section() for key in SECTION_KEYS}, []
    goal, acts, results, evidence, nexts = (parts[key] for key in SECTION_KEYS)
    wanted_months = set(months_between(start, end))
    next_day = end + timedelta(days=1)
    titles = {row["id"]: row["title"] for row in data["documents"]}
    doc_cite = lambda row: sources.cite(("doc", row["id"]), "Баримт", row["title"], (row["submitted_at"] or row["created_at"])[:10], row["status"], bool(row["fictional"]))
    note_cite = lambda row: sources.cite(("note", row["id"]), "Ангийн тэмдэглэл", row["title"], row["note_date"], row["category"])
    private_cite = lambda row: sources.cite(("dnote", row["id"]), "Баримтын тэмдэглэл", titles[row["document_id"]], row["day"])
    file_cite = lambda row: sources.cite(("file", row["id"]), "Хавсралт файл", row["filename"], (row["document"]["submitted_at"] or row["document"]["created_at"])[:10], row["document"]["title"])
    content_docs = [row for row in data["documents"] if row["usable"] and not row["composed"] and document_span(row)[0] <= end and document_span(row)[1] >= base_start]
    wanted_class = class_key(class_name)

    tasks = []
    for item in data["files"]:
        if item["tasks"] and item["school_year"] and kind in ("plan", "report"):
            first, last = (int(value) for value in item["school_year"].split("-"))
            if not (date(first, 8, 1) <= start <= date(last, 8, 31)):
                warnings.append(f"«{item['filename']}» файлд {item['school_year']} оны хичээлийн жил гэж бичсэн байна. Сонгосон хугацаанд хамаарах эсэхийг шалгана уу.")
        tasks.extend((task, item) for task in item["tasks"] if not wanted_class or wanted_class in class_key(task["scope"]) or wanted_class in class_key(task["text"]))
    due = [(task, item) for task, item in tasks if task["months"] & wanted_months]
    unscheduled = [(task, item) for task, item in tasks if not task["months"]]

    def bodies(value) -> list[str]:
        return [text for text in (real_text(re.sub(r"^[\s•\-–—*]+", "", line)) for line in str(value or "").splitlines()) if text]

    def note_lines(row) -> list[str]:
        title = squash(row["title"]).lower()
        return list(dict.fromkeys(line.rstrip(". ;") for line in bodies(row["body"]) if line.lower().rstrip(". ;") != title))

    def from_documents(key: str, rows):
        for row in rows:
            for text in sentences(row["content"].get(key)):
                yield text, doc_cite(row)

    def picture_text(kind_name: str, row) -> str:
        return "; ".join(filter(None, (squash(image["ocr_text"]) for image in data["images"].get((kind_name, row["id"]), []))))[:500]

    def narrate(row) -> str:
        """Тэмдэглэлийг албан өгүүлбэр болгоно. Агуулгыг өөрчлөхгүй."""
        place = f"{row['class_name']} ангид " if row["class_name"] else ""
        text = f"{official.on_day(row['note_date'])} {place}«{squash(row['title'])}» ажлыг ({row['category'].lower()}) хэрэгжүүлж, тэмдэглэл хөтөлсөн."
        lines = note_lines(row)
        if lines:
            text += f" Тэмдэглэлд: {'; '.join(lines)} гэж бүртгэсэн."
        if row["images"]:
            text += f" Ажлыг {row['images']} зургаар баримтжуулсан."
        read = picture_text("class", row)
        return text + (f" Зураг дээр «{read}» гэсэн бичиг байна." if read else "")

    if kind == "meeting":
        # Хурлын тэмдэглэлд зөвхөн хурал, уулзалтын мэдээлэл орно.
        about_meeting = lambda *texts: any(word in " ".join(map(str, texts)).lower() for word in ("хурал", "хурл", "уулзалт"))
        data["class_notes"] = [row for row in data["class_notes"] if about_meeting(row["category"], row["title"])]
        data["documents"] = [row for row in data["documents"] if about_meeting(row["document_type"], row["title"])]
        kept = {row["id"] for row in data["documents"]}
        content_docs = [row for row in content_docs if row["id"] in kept]
        data["document_notes"] = [row for row in data["document_notes"] if row["document_id"] in kept]
        data["files"] = [item for item in data["files"] if item["document"]["id"] in kept]
    achieved_notes = []
    for row in data["class_notes"]:
        lines = [line for line in note_lines(row) if RESULT_WORDS.search(line) or row["category"] == "Амжилт"]
        if lines:
            achieved_notes.append((f"«{squash(row['title'])}» ажлаар: {'; '.join(lines)}.", note_cite(row)))
    achieved_private = [(text, private_cite(row)) for row in data["document_notes"] for text in sentences(row["body"]) if RESULT_WORDS.search(text)]

    def students_sentence():
        info = data["students"]
        if info and info["total"]:
            goal.add(f"{info['class']} ангид нийт {info['total']} сурагч (эрэгтэй {info['boys']}, эмэгтэй {info['girls']}) бүртгэлтэй байна.", sources.cite(("students",), "Сурагчдын бүртгэл", f"{info['class']} анги", "", "Зөвхөн тоо ашигласан"), fact=False)

    notes, table = data["class_notes"], []
    if kind == "lesson":
        lessons = [item for item in data["files"] if item["lesson"]]
        goal.add(f"{school_sentence(user)} санд хадгалсан хичээлийн төлөвлөгөөнд үндэслэн дараах төлөвлөгөөг боловсруулав.", fact=False)
        for item in lessons:
            lesson, cite = item["lesson"], file_cite(item)
            if lesson["topic"]:
                goal.add(f"Хичээлийн сэдэв: {lesson['topic']}.", cite)
            if lesson["goal"]:
                goal.add(f"Хичээлийн зорилго: {lesson['goal']}", cite)
            acts.group(f"«{(lesson['topic'] or item['filename']).strip(chr(34) + '“”')}» хичээлийн явц:", [(line.replace(" | ", "; "), cite) for line in lesson["steps"]])
            results.group("Суралцахуйн дараах зорилтыг хангана:", [(line, cite) for line in lesson["objectives"]])
            evidence.item(item["filename"], cite)
        goal.group("Өмнөх баримтад тусгасан зорилго:", from_documents("goal", content_docs))
        nexts.group("Өмнөх баримтад тусгасан дараагийн алхам:", from_documents("next_actions", content_docs))
        if lessons:
            warnings.append("Энэ нь өмнө хадгалсан хичээлийн төлөвлөгөөг загвар болгож буулгасан ноорог. Шинэ хичээлийн сэдэв, зорилго, даалгаврыг багш өөрчилнө.")
    elif kind == "plan":
        goal.add(f"{school_sentence(user)} {period_words(start, end)} хийх ажлаа сургуулийн цахим санд бүртгэсэн баримт, тэмдэглэл, хавсралт файлд үндэслэн төлөвлөв.", fact=False)
        students_sentence()
        goal.group("Баримтлах зорилго:", ((text, file_cite(item)) for item in data["files"] for text in item["goals"]))
        goal.group("Дараах зорилтын хүрээнд ажиллана:", ((task["objective"], file_cite(item)) for task, item in due if task["objective"]))
        goal.group("Өмнөх баримтад тавьсан зорилго:", from_documents("goal", content_docs))
        if due:
            acts.add(f"{period_words(start, end)[0].upper() + period_words(start, end)[1:]} {len(due)} ажил хийхээр төлөвлөсөн бөгөөд 1 дүгээр хүснэгтэд тусгав.", "".join(dict.fromkeys(file_cite(item) for _, item in due)))
        table = [{**row_of(task, item), "objective": task["objective"]} for task, item in due]
        acts.group("Хугацааг нь тодруулах ажил:", ((task["text"], file_cite(item)) for task, item in unscheduled))
        acts.group("Өмнөх хугацаанаас үргэлжлүүлэн хийх ажил:", from_documents("next_actions", content_docs))
        acts.group("Удирдлагын саналыг хэрэгжүүлэх ажил:", ((f"{row['title']}: {squash(row['feedback'])}", doc_cite(row)) for row in content_docs if row["status"] == "Засвар шаардлагатай" and real_text(row["feedback"])))
        acts.group("Долоо хоногийн ажлын хуваарь:", ((line, file_cite(item)) for item in data["files"] for line in item["schedule"]))
        if any(task["result"] for task, _ in due):
            results.add("Ажил тус бүрийн хүрэх үр дүнг 1 дүгээр хүснэгтэд тусгав.")
        results.group("Өмнөх хугацаанд хүрсэн үр дүнг суурь болгоно:", [*achieved_notes, *achieved_private])
        evidence.group("Төлөвлөгөөг боловсруулахад ашигласан файл:", ((f"{item['filename']} («{item['document']['title']}»)", file_cite(item)) for item in data["files"]))
        evidence.group("Ангийн тэмдэглэл:", ((f"{official.long_date(row['note_date'])}, «{row['title']}»" + (f", {row['images']} зураг" if row["images"] else ""), note_cite(row)) for row in notes))
        nexts.group("Дуусгах баримт, эцсийн хугацаа:", ((f"{row['title']}: {official.long_date(row['deadline'])}", doc_cite(row)) for row in data["documents"] if row["usable"] and row["status"] != "Баталгаажсан" and row["deadline"]))
        if due:
            nexts.add(f"Төлөвлөсөн {len(due)} ажлын биелэлтийг {official.on_day(end).removesuffix('өдөр')}өдрийн дотор дүгнэж, ажил бүрийг тэмдэглэл, зургаар баримтжуулна.")
    else:
        period_docs = [row for row in content_docs if row["in_period"]]
        word = "хурал, уулзалтын" if kind == "meeting" else ""
        goal.add(f"{school_sentence(user)} {period_words(start, end)} хийсэн {word + ' ' if word else ''}ажлаа сургуулийн цахим санд бүртгэсэн баримт, тэмдэглэл, хавсралт файлд үндэслэн тайлагнаж байна.", fact=False)
        students_sentence()
        goal.group("Тайлант хугацаанд дараах зорилго тавьж ажилласан:", from_documents("goal", period_docs))
        goal.group("Ажлыг дараах зорилтын хүрээнд төлөвлөсөн:", ((task["objective"], file_cite(item)) for task, item in due if task["objective"]))
        for row in notes:
            acts.add(narrate(row), note_cite(row))
        for text, cite in from_documents("activities", period_docs):
            acts.add(text, cite)
        for row in data["document_notes"]:
            text = "; ".join(line.rstrip(". ;") for line in bodies(row["body"]))
            read = picture_text("document", row)
            if text or read:
                acts.add(f"{official.on_day(row['day'])} «{titles[row['document_id']]}» баримтын явцад{': ' + text + '.' if text else ' зураг хадгалсан.'}" + (f" Зураг дээр «{read}» гэсэн бичиг байна." if read else ""), private_cite(row))
        if kind == "report":
            for item in data["files"]:
                if item["lines"] and item["document"]["in_period"]:
                    acts.group(f"«{item['filename']}» хавсралтад:", [(line, file_cite(item)) for line in item["lines"][:25]])
            acts.group("Санд хадгалсан хичээлийн төлөвлөгөө:", ((item["lesson"]["topic"] or item["filename"], file_cite(item)) for item in data["files"] if item["lesson"] and item["document"]["in_period"]))
            if due:
                acts.add(f"Төлөвлөгөөнд энэ хугацаанд тусгасан {len(due)} ажлыг 1 дүгээр хүснэгтэд жагсаав.", "".join(dict.fromkeys(file_cite(item) for _, item in due)), fact=False)
            for task, item in due:
                words = stems(task["text"])
                found = [row for row in notes if len(words & stems(f"{row['title']} {row['body']}")) >= 2]
                match = "; ".join(f"{show(row['note_date'])} «{row['title']}» {note_cite(row)}" for row in found[:3])
                table.append({**row_of(task, item), "match": official.strip_citations(match), "done": ""})
            if due:
                warnings.append(f"1 дүгээр хүснэгтийн {len(due)} ажлын «Биелэлт» баганыг багш бөглөнө: төлөвлөсөн ажлыг систем өөрөө «биелсэн» гэж бичихгүй.")
        counted = [row for row in data["documents"] if row["usable"] and row["in_period"]]
        if counted:
            statuses = {}
            for row in counted:
                statuses[row["status"]] = statuses.get(row["status"], 0) + 1
            results.add(f"Тайлант хугацаанд {len(counted)} баримт бүрдүүлсэн ({', '.join(f'{key.lower()} {value}' for key, value in statuses.items())})." + (" Үүнд демо баримт орсон." if any(row["fictional"] for row in counted) else ""), fact=False)
        photos = sum(row["images"] for row in [*notes, *data["document_notes"]])
        if notes or data["document_notes"]:
            kept = " болон ".join(filter(None, (f"ангийн {len(notes)}" if notes else "", f"баримтын {len(data['document_notes'])}" if data["document_notes"] else "")))
            results.add(f"Тайлант хугацаанд {kept} тэмдэглэл хөтөлсөн" + (f" бөгөөд {photos} зургаар баримтжуулсан." if photos else "."), fact=False)
        if data["waste"] and kind == "report":
            total = sum(row["plastic"] for row in data["waste"])
            results.add(f"Хуванцар хог хаягдлыг {len(data['waste'])} удаа, нийт {total:g} кг ангилан ялгасан.", sources.cite(("waste",), "Хог хаягдлын мэдээ", f"{len(data['waste'])} бүртгэл", data["waste"][-1]["report_date"]))
        achieved = results.facts
        for text, cite in [*achieved_notes, *achieved_private, *from_documents("results", period_docs)]:
            results.add(text, cite)
        achieved = results.facts - achieved
        evidence.group("Тайланд дараах тэмдэглэл, зургийг нотлох баримт болгов:", [*((f"{official.long_date(row['note_date'])}, «{row['title']}»" + (f", {row['images']} зураг" if row["images"] else ""), note_cite(row)) for row in notes), *((f"{official.long_date(row['day'])}, «{titles[row['document_id']]}» баримтын тэмдэглэл" + (f", {row['images']} зураг" if row["images"] else ""), private_cite(row)) for row in data["document_notes"])])
        evidence.group("Хавсралт файл:", ((f"{item['filename']} («{item['document']['title']}»)", file_cite(item)) for item in data["files"] if item["document"]["in_period"]))
        evidence.group("Баримтад дурдсан нотолгоо:", from_documents("evidence", period_docs))
        evidence.group("Баталгаажсан баримт:", ((f"{row['title']}" + (f", баталгаажуулсан {official.clean_name(row['reviewer_name'])}" if row["reviewer_name"] else "") + (f", {official.long_date(row['approved_at'])}" if row["approved_at"] else ""), doc_cite(row)) for row in counted if row["status"] == "Баталгаажсан"))
        approved = sum(row["status"] == "Баталгаажсан" for row in counted)
        if notes or counted:
            summed = ", ".join(filter(None, (f"{len(notes)} ажлыг тэмдэглэлээр бүртгэсэн" if notes else "", f"{len(counted)} баримт бүрдүүлснээс {approved} нь баталгаажсан" if counted else "")))
            nexts.add(f"Дүгнэвэл, тайлант хугацаанд {summed} байна.", fact=False)
        nexts.group("Цаашид дараах ажлыг үргэлжлүүлнэ:", from_documents("next_actions", period_docs))
        nexts.group("Удирдлагын саналын дагуу засах:", ((f"{row['title']}: {squash(row['feedback'])}", doc_cite(row)) for row in counted if row["status"] == "Засвар шаардлагатай" and real_text(row["feedback"])))
        nexts.group("Дуусгах баримт:", ((row["title"] + (f", эцсийн хугацаа {official.long_date(row['deadline'])}" if row["deadline"] else "") + (" (хугацаа хэтэрсэн)" if row["deadline"] and row["deadline"] < today.isoformat() else ""), doc_cite(row)) for row in counted if row["status"] == "Ноорог"))
        if kind == "report":
            upcoming = [(task, item) for task, item in tasks if next_day.month in task["months"]]
            nexts.group(f"{next_day.year} оны {official.ordinal(next_day.month)} сард төлөвлөгөөгөөр хийх {len(upcoming)} ажил:", ((task["text"] + (f" ({task['when']})" if task["when"] else ""), file_cite(item)) for task, item in upcoming))
        if not achieved:
            warnings.append("Хүрсэн үр дүнгийн мэдээлэл санд алга. Үр дүнгээ ангийн тэмдэглэл эсвэл баримтын тэмдэглэлд бүртгээд дахин боловсруулна уу.")

    for line in extra.splitlines():
        acts.add(line)
    images, unread = [], 0
    for kind_name, rows in (("class", notes), ("document", data["document_notes"])):
        for row in rows:
            for image in data["images"].get((kind_name, row["id"]), []):
                title = squash(row["title"]) if kind_name == "class" else titles[row["document_id"]]
                images.append({"kind": kind_name, "id": image["id"], "caption": f"«{title}», {official.long_date(row['note_date'] if kind_name == 'class' else row['day'])}", "text": squash(image["ocr_text"]), "status": image["ocr_status"], "use": kind not in ("plan", "lesson")})
                unread += image["ocr_status"] != "read"
    if unread:
        warnings.append(f"{unread} зургийн доторх бичгийг уншаагүй. Зургийг хавсралтад оруулж болно. Уншуулах бол setup_ocr.bat-аар уншигчийг нэг удаа суулгана.")
    if any(image["text"] for image in images):
        warnings.append("Зураг дээрх бичгийг автоматаар уншсан тул алдаатай байж болно. Хүний нэр орсон эсэхийг шалгана уу.")
    for item in data["files"]:
        if not item["read"]:
            warnings.append(f"«{item['filename']}» файлын агуулга ороогүй. {item['reason']}")
    if data["hidden_demo"]:
        warnings.append(f"{data['hidden_demo']} демо баримтын агуулгыг оруулаагүй (зохиомол өгөгдөл).")
    demo = any(source["demo"] for source in sources.items) or (include_demo and any(row["fictional"] and row["usable"] and row["in_period"] for row in data["documents"]))
    if demo:
        warnings.append("Энэ ноорогт ДЕМО баримтын зохиомол мэдээлэл орсон. Бодит тайлан болгож илгээхгүй.")
    listing = [{"date": show(row["note_date"]), "category": row["category"], "title": row["title"], "body": "\n".join(note_lines(row)), "images": row["images"], "text": picture_text("class", row)} for row in notes]
    listing += [{"date": show(row["day"]), "category": "Баримтын тэмдэглэл", "title": titles[row["document_id"]], "body": "\n".join(bodies(row["body"])), "images": row["images"], "text": picture_text("document", row)} for row in data["document_notes"]]
    signers = {"author_title": squash(user["subject"]) or "Багш", "author_name": official.clean_name(user["full_name"]), "approver_title": "Сургалтын менежер", "approver_name": official.clean_name((approver or {}).get("full_name", ""))}
    return finish(document_type, kind, start, end, class_name, parts, sources, warnings, demo, department=user["department"], table=table, images=images, notes=listing, signers=signers)


def row_of(task: dict, item: dict) -> dict:
    return {"text": task["text"], "when": task["when"] or "", "scope": task["scope"], "owner": task["owner"], "result": task["result"]}


def compose_school(db, user, levels: set[str], level_of, start: date, end: date, include_demo=False, today: date | None = None) -> dict:
    """Сургалтын менежерийн нэгдсэн тайлан. Багшийн хувийн тэмдэглэл, зураг, ноорог орохгүй."""
    today = today or date.today()
    sources, parts, warnings = Sources(), {key: Section() for key in SECTION_KEYS}, []
    goal, acts, results, evidence, nexts = (parts[key] for key in SECTION_KEYS)
    documents, hidden = [], 0
    for row in rows_of(db, "SELECT d.*,u.full_name teacher_name,(SELECT COUNT(*) FROM attachments a WHERE a.document_id=d.id) files FROM documents d JOIN users u ON u.id=d.teacher_id WHERE d.status<>'Ноорог' ORDER BY u.full_name,d.id"):
        first, last = document_span(row)
        level = level_of(row["class_name"])
        if not (first <= end and last >= start) or (levels and level and level not in levels):
            continue
        if row["fictional"] and not include_demo:
            hidden += 1
            continue
        row["content"] = json.loads(row["content"] or "{}")
        documents.append(row)
    name = lambda row: official.clean_name(row["teacher_name"])
    cite = lambda row: sources.cite(("doc", row["id"]), "Баримт", f"{name(row)}: {row['title']}", (row["submitted_at"] or row["created_at"])[:10], row["status"], bool(row["fictional"]))
    goal.add(f"Нийслэлийн Ерөнхий боловсролын 57 дугаар сургуулийн багш нарын {period_words(start, end)} ирүүлсэн баримтад үндэслэн нэгдсэн тайланг гаргав.", fact=False)
    goal.add(f"Тайланд {len({row['teacher_id'] for row in documents})} багшийн {len(documents)} баримтыг хамруулав. Багшийн ноорог баримтыг оруулаагүй болно.", fact=False)

    def group(lead, key):
        counts = {}
        for row in documents:
            entry = counts.setdefault(row[key] or "Тодорхойгүй", [0, 0])
            entry[0] += 1
            entry[1] += row["status"] == "Баталгаажсан"
        acts.group(lead, ((f"{label}: {total} баримт, үүнээс баталгаажсан {done} ({done * 100 // total} хувь)", "") for label, (total, done) in sorted(counts.items(), key=lambda item: -item[1][0])))

    group("Баримтын төрлөөр:", "document_type")
    group("Тэнхимээр:", "department")
    acts.group("Багш нарын хэрэгжүүлсэн ажил:", ((f"{name(row)}: {text}", cite(row)) for row in documents for text in sentences(row["content"].get("activities"))))
    if documents:
        done = sum(row["status"] == "Баталгаажсан" for row in documents)
        counts = {status: sum(row["status"] == status for row in documents) for status in ("Илгээсэн", "Хянаж байгаа", "Засвар шаардлагатай")}
        results.add(f"Нийт {len(documents)} баримтаас {done} нь баталгаажсан ({done * 100 // len(documents)} хувь), {', '.join(f'{key.lower()} {value}' for key, value in counts.items())} байна.")
    results.group("Багш нарын ирүүлсэн үр дүн:", ((f"{name(row)}: {text}", cite(row)) for row in documents for text in sentences(row["content"].get("results"))))
    if documents:
        evidence.add(f"{sum(row['files'] > 0 for row in documents)} баримтад нийт {sum(row['files'] for row in documents)} файл хавсаргасан байна.")
    evidence.group("Баталгаажсан баримт:", ((f"{name(row)}: {row['title']}", cite(row)) for row in documents if row["status"] == "Баталгаажсан"))
    nexts.group("Хугацаа хэтэрсэн, баталгаажаагүй баримт:", ((f"{name(row)}, {row['title']}, эцсийн хугацаа {official.long_date(row['deadline'])}", cite(row)) for row in documents if row["deadline"] and row["deadline"] < today.isoformat() and row["status"] != "Баталгаажсан"))
    nexts.group("Засварт буцаасан баримт:", ((f"{name(row)}, {row['title']}: {squash(row['feedback'])}", cite(row)) for row in documents if row["status"] == "Засвар шаардлагатай"))
    nexts.group("Хянах шаардлагатай баримт:", ((f"{name(row)}, {row['title']}", cite(row)) for row in documents if row["status"] in ("Илгээсэн", "Хянаж байгаа")))
    if hidden:
        warnings.append(f"{hidden} демо баримтыг оруулаагүй (зохиомол өгөгдөл).")
    demo = any(row["fictional"] for row in documents)
    if demo:
        warnings.append("Энэ тайланд ДЕМО баримтын зохиомол мэдээлэл орсон. Бодит тайлан болгож ашиглахгүй.")
    if not documents:
        warnings.append("Сонгосон хугацаанд тайлагнах баримт алга.")
    signers = {"author_title": squash(user["subject"]) or "Сургалтын менежер", "author_name": official.clean_name(user["full_name"]), "approver_title": "Захирал", "approver_name": ""}
    return finish("Сургуулийн нэгдсэн тайлан", "school", start, end, "", parts, sources, warnings, demo, signers=signers)


SECTION_LABELS = {
    "plan": {"goal": "Зорилго", "activities": "Хийх ажил", "results": "Хүлээгдэж буй үр дүн", "evidence": "Суурь материал", "next_actions": "Хяналт, дараагийн алхам"},
    "lesson": {"goal": "Зорилго", "activities": "Хичээлийн явц", "results": "Суралцахуйн зорилт", "evidence": "Эх материал", "next_actions": "Дараагийн алхам"},
}
DEFAULT_LABELS = {"goal": "Зорилго", "activities": "Хэрэгжүүлсэн ажил", "results": "Хүрсэн үр дүн", "evidence": "Нотлох баримт", "next_actions": "Дараагийн арга хэмжээ"}


def finish(document_type, kind, start, end, class_name, parts, sources, warnings, demo, department="", table=(), images=(), notes=(), signers=None) -> dict:
    labels, content, missing = SECTION_LABELS.get(kind, DEFAULT_LABELS), {}, []
    for key in SECTION_KEYS:
        if not parts[key].facts and not (key == "activities" and table):
            missing.append(labels[key])
        content[key], cut = parts[key].text()
        if cut:
            warnings.append(f"«{labels[key]}» хэсэг хэт урт тул зарим мөр ороогүй. Хугацааг богиносгоно уу.")
    same_month = (start.year, start.month) == (end.year, end.month)
    period = f"{start.year} оны {start.month} сар" if same_month else f"{show(start)} – {show(end)}"
    formal = f"{start.year} оны {official.ordinal(start.month)} сарын" if same_month else span_words(start, end)
    named = document_type[0].lower() + document_type[1:]
    if same_month:
        named = re.sub(r"^сарын\s+", "", named)
    for ending, genitive in (("тайлан", "тайлангийн"), ("төлөвлөгөө", "төлөвлөгөөний"), ("тэмдэглэл", "тэмдэглэлийн")):
        if named.endswith(ending):
            named = f"{named[:-len(ending)]}{genitive} тухай"
            break
    subject = " ".join(filter(None, (f"{class_name} ангийн" if class_name else "", formal, named)))
    subject = subject[0].upper() + subject[1:]
    return {"document_type": document_type, "kind": kind, "title": " · ".join(filter(None, (f"{class_name} анги" if class_name else "", document_type, period))), "class_name": class_name, "reporting_period": period,
            "subject": subject, "department": department, "table": list(table), "images": list(images), "notes": list(notes), "signers": signers or {},
            "content": content, "labels": labels, "sources": sources.items, "warnings": list(dict.fromkeys(warnings)), "missing": missing, "contains_demo": bool(demo),
            "notice": "Зөвхөн системд хадгалсан өгөгдлөөс боловсруулав. [1] зэрэг дугаар нь эх сурвалж (Word, Excel-д арилна). Бичвэрийг энд засаад татна."}
