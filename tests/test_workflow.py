import base64
import http.cookiejar
import os
import io
import json
import secrets
import tempfile
import threading
import unittest
import unittest.mock
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

# Тест зураг уншигч (OCR)-ийг ажиллуулахгүй.
os.environ["SMART_HUB_OCR"] = "off"
# Демо бүртгэлийн нууц үгийг тест бүрд шинээр үүсгэнэ.
PASSWORD = secrets.token_urlsafe(16)
os.environ["SMART_HUB_DEMO"] = "1"
os.environ["SMART_HUB_DEMO_PASSWORD"] = PASSWORD

# Postgres тест бүрийн өмнө санг бүрэн цэвэрлэдэг тул DATABASE_URL-ийг хэзээ ч ашиглахгүй.
os.environ["DATABASE_URL"] = os.environ.get("SMART_HUB_TEST_DATABASE_URL", "")

import database
import image_text
import official
import server
from safe_xml import parse_xml


def empty_postgres():
    if database.URL:
        with database.session() as db:
            db.execute("DROP SCHEMA public CASCADE")
            db.execute("CREATE SCHEMA public")


class ApiClient:
    def __init__(self, base_url):
        self.csrf = ""
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.base_url = base_url

    def request(self, path, method="GET", payload=None, expected=200):
        headers = {}
        data = None
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if method not in ("GET", "POST_LOGIN") and self.csrf:
            headers["X-CSRF-Token"] = self.csrf
        request = urllib.request.Request(self.base_url + path, data=data, headers=headers, method="POST" if method == "POST_LOGIN" else method)
        try:
            with self.opener.open(request) as response:
                raw = response.read()
                status = response.status
        except urllib.error.HTTPError as error:
            raw = error.read()
            status = error.code
        self.assert_status(status, expected, raw)
        return json.loads(raw.decode("utf-8")) if raw.startswith((b"{", b"[")) else raw

    @staticmethod
    def assert_status(actual, expected, raw):
        if actual != expected:
            raise AssertionError(f"Expected HTTP {expected}, got {actual}: {raw.decode('utf-8', errors='replace')}")

    def login(self, username, password):
        result = self.request("/api/login", "POST_LOGIN", {"username": username, "password": password})
        self.csrf = result["csrf"]
        return result["user"]


class WorkflowIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db = server.DB_PATH
        server.DB_PATH = Path(self.temp_dir.name) / "test.sqlite3"
        empty_postgres()
        server.initialize()
        self.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.httpd.server_port}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        server.DB_PATH = self.original_db
        self.temp_dir.cleanup()

    def test_production_start_has_only_the_configured_administrator(self):
        server.DB_PATH = Path(self.temp_dir.name) / "new" / "live.sqlite3"
        empty_postgres()
        with unittest.mock.patch.dict(os.environ, {"SMART_HUB_DEMO": "", "SMART_HUB_ADMIN_PASSWORD": ""}):
            with self.assertRaises(SystemExit):
                server.initialize()
        live_password = secrets.token_urlsafe(16)
        with unittest.mock.patch.dict(os.environ, {"SMART_HUB_DEMO": "", "SMART_HUB_ADMIN_PASSWORD": live_password}):
            server.initialize()
            server.initialize()
        with server.connect() as db:
            self.assertEqual([tuple(row) for row in db.execute("SELECT username,role FROM users")], [("sysadmin", "system_admin")])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM documents").fetchone()[0], 0)
        client = ApiClient(self.base_url)
        client.request("/api/login", "POST_LOGIN", {"username": "sysadmin", "password": PASSWORD}, expected=401)
        self.assertEqual(client.login("sysadmin", live_password)["role"], "system_admin")

    def test_uploaded_xml_keeps_names_and_refuses_entities(self):
        sample = '<a xmlns="urn:x" xmlns:r="urn:r" r:id="7" plain="1"><b>Сайн &amp; уу</b> сүүл<c/></a>'.encode()
        root = parse_xml(sample)
        self.assertEqual((root.tag, root.attrib), ("{urn:x}a", {"{urn:r}id": "7", "plain": "1"}))
        self.assertEqual([(node.tag, node.text, node.tail) for node in root], [("{urn:x}b", "Сайн & уу", " сүүл"), ("{urn:x}c", None, None)])
        for hostile in (b'<!DOCTYPE a [<!ENTITY x "y">]><a>&x;</a>', b'<!DOCTYPE a SYSTEM "file:///etc/passwd"><a/>'):
            with self.assertRaises(ValueError):
                parse_xml(hostile)
        with self.assertRaises(ET.ParseError):
            parse_xml(b"<a>")

    def test_postgres_settings_and_parameters(self):
        self.assertEqual(database.numbered("SELECT '?' WHERE a=? AND b='it''s ?' AND c=?", (1, 2)), ("SELECT '?' WHERE a=:p0 AND b='it''s ?' AND c=:p1", {"p0": 1, "p1": 2}))
        with self.assertRaises(ValueError):
            database.numbered("SELECT ?", ())
        found = database.settings("postgres://" + ":".join(("hub", "a%40b")) + "@db.example:6432/site?sslmode=require")
        self.assertEqual((found["user"], found["password"], found["host"], found["port"], found["database"], found["ssl_context"]), ("hub", "a@b", "db.example", 6432, "site", True))
        with self.assertRaises(SystemExit):
            database.settings("mysql://hub@db/site")
        row = database.Row(["id", "name"], [7, "Сарнай"])
        self.assertEqual((row["name"], row[0], dict(row), tuple(row), dict([row])), ("Сарнай", 7, {"id": 7, "name": "Сарнай"}, (7, "Сарнай"), {7: "Сарнай"}))

    def test_failed_request_leaves_nothing_behind(self):
        with self.assertRaises(RuntimeError):
            with server.connect() as db:
                db.execute("UPDATE users SET full_name='Өөрчилсөн'")
                raise RuntimeError
        admin = ApiClient(self.base_url)
        admin.login("sysadmin", PASSWORD)
        self.assertNotIn("Өөрчилсөн", [item["name"] for item in admin.request("/api/users")])
        new_user = {"username": "davhar@moes.edu.mn", "name": "Давхар", "password": PASSWORD}
        admin.request("/api/users", "POST", new_user, expected=201)
        admin.request("/api/users", "POST", new_user, expected=409)
        admin.request("/api/requirements", "POST", {"title": "Тест", "document_type": "Бусад", "teacher_id": "буруу"}, expected=400)

    def test_document_list_filters(self):
        admin = ApiClient(self.base_url)
        admin.login("sysadmin", PASSWORD)
        everything = admin.request("/api/documents")
        self.assertGreater(len(everything), 1)
        for key, field in (("status", "status"), ("type", "document_type"), ("teacher", "teacher_id"), ("department", "department")):
            wanted = everything[0][field]
            found = admin.request(f"/api/documents?{urllib.parse.urlencode({key: wanted})}")
            self.assertEqual({item["id"] for item in found}, {item["id"] for item in everything if item[field] == wanted})
        hostile = urllib.parse.urlencode({"q": "' OR 1=1 --"})
        self.assertEqual(admin.request(f"/api/documents?{hostile}"), [])

    def test_cookie_is_secure_and_origin_is_checked_behind_https_proxy(self):
        def login(origin):
            request = urllib.request.Request(self.base_url + "/api/login", method="POST", data=json.dumps({"username": "admin", "password": PASSWORD}).encode(),
                                             headers={"Origin": origin, "X-Forwarded-Host": "hub.example.mn", "X-Forwarded-Proto": "https"})
            return ApiClient(self.base_url).opener.open(request)
        with login("https://hub.example.mn") as response:
            self.assertIn("; Secure", response.headers["Set-Cookie"])
        with self.assertRaises(urllib.error.HTTPError) as caught:
            login("https://evil.example")
        self.assertEqual(caught.exception.code, 403)
        caught.exception.close()

    def test_teacher_to_admin_approval_workflow_and_privacy(self):
        teacher = ApiClient(self.base_url)
        user = teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        self.assertEqual(user["role"], "teacher")
        visible = teacher.request("/api/documents")
        self.assertTrue(visible)
        self.assertTrue(all(item["teacher_id"] == user["id"] for item in visible))
        teacher.request("/api/documents/2", expected=404)
        teacher.request("/api/documents/2/export/docx", expected=404)
        teacher.request("/api/users", "POST", {"username": "blocked", "name": "Хориглосон", "password": "LongPassword57!"}, expected=403)

        notes = "9-р сард 6В ангийн эцэг эхийн хурал зохион байгуулсан."
        generated = teacher.request("/api/ai/generate", "POST", {"notes": notes})
        self.assertEqual(generated["mode"], "demo")
        self.assertEqual(generated["content"]["activities"], notes)
        self.assertIn("Нотлох баримт", generated["missing"])

        admin = ApiClient(self.base_url)
        admin.login("admin", PASSWORD)
        assigned = admin.request("/api/requirements", "POST", {
            "title": "10-р сарын туршилтын тайлан",
            "document_type": "Үйл ажиллагааны тайлан",
            "teacher_id": user["id"],
            "class_name": "6В",
            "reporting_period": "2026 оны 10 сар",
            "deadline": "2026-10-30",
        }, expected=201)
        assigned_id = assigned["id"]
        exported = teacher.request(f"/api/documents/{assigned_id}/export/docx")
        with zipfile.ZipFile(__import__("io").BytesIO(exported)) as document:
            self.assertIn("word/document.xml", document.namelist())
            self.assertIn("Үйл ажиллагааны тайлан".encode(), document.read("word/document.xml"))
        assigned["content"] = generated["content"]
        teacher.request(f"/api/documents/{assigned_id}", "PUT", {"title": assigned["title"], "content": assigned["content"]})

        admin.request(f"/api/documents/{assigned_id}/review", "POST", {"status": "Баталгаажсан"}, expected=409)
        attachment = base64.b64encode(b"demo evidence").decode("ascii")
        teacher.request(f"/api/documents/{assigned_id}/attachments", "POST", {"filename": "temdeglel.txt", "media_type": "text/plain", "data": attachment})
        teacher.request(f"/api/documents/{assigned_id}/submit", "POST", {})
        admin.request(f"/api/documents/{assigned_id}/review", "POST", {"status": "Засвар шаардлагатай", "feedback": "Үр дүнгийн мэдээллийг нэмж тодруулна уу."})

        returned = teacher.request(f"/api/documents/{assigned_id}")
        self.assertEqual(returned["status"], "Засвар шаардлагатай")
        self.assertEqual(returned["attachments"][0]["filename"], "temdeglel.txt")
        revised = {**returned["content"], "results": "Уулзалтыг зохион байгуулсан."}
        teacher.request(f"/api/documents/{assigned_id}", "PUT", {"title": returned["title"], "content": revised})
        teacher.request(f"/api/documents/{assigned_id}/submit", "POST", {})
        approved = admin.request(f"/api/documents/{assigned_id}/review", "POST", {"status": "Баталгаажсан", "feedback": ""})
        self.assertEqual(approved["status"], "Баталгаажсан")
        self.assertTrue(approved["approved_at"])
        stats = admin.request("/api/stats")
        self.assertGreaterEqual(stats["statuses"]["Баталгаажсан"], 2)
        system_admin = ApiClient(self.base_url)
        system_admin.login("sysadmin", PASSWORD)
        self.assertGreaterEqual(len(system_admin.request("/api/audit")), 5)
        system_admin.request("/api/users/4", "PUT", {"role": "teacher"}, expected=409)
        system_admin.request("/api/users", "POST", {"username": "newteacher", "name": "Жишээ багш", "password": "LongPassword57!", "role": "teacher"}, expected=400)
        created_user = system_admin.request("/api/users", "POST", {
            "username": "newteacher@moes.edu.mn",
            "name": "Жишээ багш",
            "password": "LongPassword57!",
            "role": "teacher",
            "department": "Туршилтын тэнхим",
            "subject": "Монгол хэл",
        }, expected=201)
        self.assertEqual(created_user["role"], "teacher")
        changed_user = system_admin.request(f"/api/users/{created_user['id']}", "PUT", {"role": "admin", "password": "Short!"}, expected=400)
        self.assertIn("error", changed_user)
        changed_user = system_admin.request(f"/api/users/{created_user['id']}", "PUT", {"role": "admin"})
        self.assertEqual(changed_user["role"], "admin")
        teacher.request("/api/audit", expected=403)

    def test_manager_shares_template_files_with_teachers(self):
        admin = ApiClient(self.base_url)
        admin.login("admin", PASSWORD)
        content = b"PK template bytes"
        created = admin.request("/api/templates", "POST", {
            "title": "Үйл ажиллагааны төлөвлөгөөний загвар",
            "document_type": "Багшийн үйл ажиллагааны төлөвлөгөө",
            "filename": "zagvar.docx",
            "media_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "data": base64.b64encode(content).decode(),
        }, expected=201)

        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        listed = teacher.request("/api/templates")
        self.assertEqual([item["id"] for item in listed], [created["id"]])
        self.assertNotIn("data", listed[0])
        self.assertEqual(teacher.request(f"/api/templates/{created['id']}"), content)
        teacher.request("/api/templates", "POST", {"title": "x", "filename": "x.docx", "data": base64.b64encode(b"x").decode()}, expected=403)
        teacher.request(f"/api/templates/{created['id']}", "DELETE", expected=403)

        admin.request(f"/api/templates/{created['id']}", "DELETE")
        self.assertEqual(teacher.request("/api/templates"), [])
        teacher.request(f"/api/templates/{created['id']}", expected=404)

    def test_class_waste_reports(self):
        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        teacher.request("/api/waste", "POST", {"report_date": "2026-10-10", "plastic": ""}, expected=400)
        teacher.request("/api/waste", "POST", {"report_date": "bad", "plastic": 2}, expected=400)
        created = teacher.request("/api/waste", "POST", {"report_date": "2026-10-10", "plastic": "3.5", "paper": 1.2, "note": "Туршилт"}, expected=201)
        self.assertEqual(created["class_name"], "6В")
        self.assertEqual(created["plastic"], 3.5)
        self.assertNotIn("paper", created)

        other_teacher = ApiClient(self.base_url)
        other_teacher.login("erdene", PASSWORD)
        self.assertEqual(other_teacher.request("/api/waste"), [])
        other_teacher.request(f"/api/waste/{created['id']}", "DELETE", expected=404)

        admin = ApiClient(self.base_url)
        admin.login("admin", PASSWORD)
        self.assertEqual(len(admin.request("/api/waste")), 1)
        admin.request("/api/waste", "POST", {"report_date": "2026-10-10", "plastic": 1}, expected=403)

        teacher.request(f"/api/waste/{created['id']}", "DELETE")
        self.assertEqual(teacher.request("/api/waste"), [])

    def test_homeroom_class_notes(self):
        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        teacher.request("/api/class-notes", "POST", {"note_date": "2026-10-10", "title": ""}, expected=400)
        note = teacher.request("/api/class-notes", "POST", {"note_date": "2026-10-10", "category": "Ангийн цаг", "title": "Ногоон анги", "body": "Хог ангилах сэдвээр ярилцсан."}, expected=201)
        self.assertEqual(note["class_name"], "6В")
        self.assertEqual([item["id"] for item in teacher.request("/api/class-notes")], [note["id"]])

        other_teacher = ApiClient(self.base_url)
        other_teacher.login("erdene", PASSWORD)
        self.assertEqual(other_teacher.request("/api/class-notes"), [])
        other_teacher.request(f"/api/class-notes/{note['id']}", "DELETE", expected=404)

        admin = ApiClient(self.base_url)
        admin.login("admin", PASSWORD)
        admin.request("/api/class-notes", "POST", {"note_date": "2026-10-10", "title": "x"}, expected=403)

        teacher.request(f"/api/class-notes/{note['id']}", "DELETE")
        self.assertEqual(teacher.request("/api/class-notes"), [])

    def test_class_note_images_are_private_and_limited(self):
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 64
        encoded = base64.b64encode(png).decode()
        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        note = teacher.request("/api/class-notes", "POST", {"note_date": "2026-10-10", "title": "Аялал"}, expected=201)
        self.assertEqual(note["images"], [])
        path = f"/api/class-notes/{note['id']}/images"
        image = teacher.request(path, "POST", {"data": encoded}, expected=201)
        self.assertEqual(teacher.request(f"/api/class-note-images/{image['id']}"), png)
        self.assertEqual(teacher.request("/api/class-notes")[0]["images"], [image["id"]])

        teacher.request(path, "POST", {"data": "%%%"}, expected=400)
        teacher.request(path, "POST", {"data": base64.b64encode(b"<svg onload=alert(1)>").decode()}, expected=400)
        teacher.request(path, "POST", {"data": base64.b64encode(png + b"0" * server.NOTE_IMAGE_BYTES).decode()}, expected=413)

        for username, password in (("erdene", PASSWORD), ("admin", PASSWORD), ("sysadmin", PASSWORD)):
            other = ApiClient(self.base_url)
            other.login(username, password)
            other.request(path, "POST", {"data": encoded}, expected=404)
            other.request(f"/api/class-note-images/{image['id']}", expected=404)
            other.request(f"/api/class-note-images/{image['id']}", "DELETE", expected=404)
        ApiClient(self.base_url).request(f"/api/class-note-images/{image['id']}", expected=401)

        for _ in range(server.NOTE_IMAGE_LIMIT - 1):
            teacher.request(path, "POST", {"data": encoded}, expected=201)
        teacher.request(path, "POST", {"data": encoded}, expected=409)
        teacher.request(f"/api/class-note-images/{image['id']}", "DELETE")
        teacher.request(f"/api/class-note-images/{image['id']}", expected=404)
        self.assertEqual(len(teacher.request("/api/class-notes")[0]["images"]), server.NOTE_IMAGE_LIMIT - 1)

        teacher.request(f"/api/class-notes/{note['id']}", "DELETE")
        with server.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM class_note_images").fetchone()[0], 0)

    def test_document_notes_with_images_in_every_status(self):
        encoded = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 64).decode()
        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        doc = teacher.request("/api/documents", "POST", {"title": "Тайлан", "document_type": "Үйл ажиллагааны тайлан", "class_name": "6В", "content": {"goal": "Зорилго"}}, expected=201)
        path = f"/api/documents/{doc['id']}/notes"
        teacher.request(path, "POST", {"body": "  "}, expected=400)
        note = teacher.request(path, "POST", {"body": "Нотлох зураг"}, expected=201)
        image = teacher.request(f"/api/document-notes/{note['id']}/images", "POST", {"data": encoded}, expected=201)
        self.assertTrue(teacher.request(f"/api/document-note-images/{image['id']}").startswith(b"\x89PNG"))
        self.assertEqual(teacher.request(path)[0]["images"], [image["id"]])
        # Ангийн тэмдэглэлийн замаар баримтын зураг нээгдэхгүй.
        teacher.request(f"/api/class-note-images/{image['id']}", expected=404)

        for username, password, blocked in (("erdene", PASSWORD, 404), ("admin", PASSWORD, 403), ("sysadmin", PASSWORD, 403), ("director", PASSWORD, 403)):
            other = ApiClient(self.base_url)
            other.login(username, password)
            other.request(path, expected=blocked)
            other.request(path, "POST", {"body": "x"}, expected=404)
            other.request(f"/api/document-notes/{note['id']}/images", "POST", {"data": encoded}, expected=404)
            other.request(f"/api/document-note-images/{image['id']}", expected=404)
            other.request(f"/api/document-note-images/{image['id']}", "DELETE", expected=404)
            other.request(f"/api/document-notes/{note['id']}", "DELETE", expected=404)

        before = teacher.request(f"/api/documents/{doc['id']}")
        self.assertEqual(before["status"], "Ноорог")
        teacher.request(f"/api/documents/{doc['id']}/submit", "POST", {})
        teacher.request(path, "POST", {"body": "Илгээсний дараах тэмдэглэл"}, expected=201)
        with server.connect() as db:
            db.execute("UPDATE documents SET status='Баталгаажсан' WHERE id=?", (doc["id"],))
        photo_only = teacher.request(path, "POST", {"body": "", "with_images": True}, expected=201)
        teacher.request(f"/api/document-notes/{photo_only['id']}/images", "POST", {"data": encoded}, expected=201)
        after = teacher.request(f"/api/documents/{doc['id']}")
        self.assertEqual((after["status"], after["content"], len(after["versions"])), ("Баталгаажсан", before["content"], len(before["versions"])))
        listed = next(item for item in teacher.request("/api/documents") if item["id"] == doc["id"])
        self.assertEqual(listed["note_count"], 3)
        admin = ApiClient(self.base_url)
        admin.login("admin", PASSWORD)
        self.assertNotIn("note_count", next(item for item in admin.request("/api/documents") if item["id"] == doc["id"]))

        teacher.request(f"/api/document-note-images/{image['id']}", "DELETE")
        teacher.request(f"/api/document-notes/{photo_only['id']}", "DELETE")
        with server.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM document_note_images").fetchone()[0], 0)

        draft = teacher.request("/api/documents", "POST", {"title": "Ноорог", "document_type": "Үйл ажиллагааны тайлан", "content": {}}, expected=201)
        teacher.request(f"/api/documents/{draft['id']}/notes", "POST", {"body": "устах"}, expected=201)
        teacher.request(f"/api/documents/{draft['id']}", "DELETE")
        with server.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM document_notes WHERE document_id=?", (draft["id"],)).fetchone()[0], 0)

    @staticmethod
    def plan_workbook():
        """Саруудыг нүдний өнгөөр тэмдэглэсэн ажлын төлөвлөгөө."""
        def cell(ref, text="", style=0):
            return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t>{text}</t></is></c>' if text else f'<c r="{ref}" s="{style}"/>'

        rows = [
            [cell("A1", "Сургуулийн зорилго: Бие даан суралцахыг дэмжих")],
            [cell("A2", "2026-2027 оны хичээлийн жил")],
            [cell("A3", "№"), cell("B3", "Үйл ажиллагаа"), cell("C3", "Хариуцах эзэн"), cell("D3", "Хамрах хүрээ"), cell("I3", "Хүрэх үр дүн")],
            [cell("E4", "IX"), cell("F4", "X"), cell("G4", "XI"), cell("H4", "XII")],
            [cell("A5", "Зорилт 1: Сургалт")],
            [cell("A6", "1"), cell("B6", "Явцын шалгалт"), cell("C6", "Багш"), cell("D6", "6В"), cell("G6", "", 1), cell("I6", "Ахиц тодорхойлно")],
            [cell("A7", "2"), cell("B7", "Илтгэлийн уралдаан"), cell("C7", "Багш"), cell("D7", "10а"), cell("H7", "", 1)],
            [cell("A8", "3"), cell("B8", "Клуб ажиллуулах"), cell("C8", "Багш"), cell("D8", "6В"), cell("E8", "жилийн турш")],
            [cell("A9", "ТӨЛӨВЛӨГӨӨ ГАРГАСАН: Багш")],
        ]
        main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr("xl/worksheets/sheet1.xml", f"<worksheet {main}><sheetData>{''.join(f'<row>{chr(10).join(row)}</row>' for row in rows)}</sheetData></worksheet>")
            archive.writestr("xl/styles.xml", f'<styleSheet {main}><fills><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF00FF00"/></patternFill></fill></fills><cellXfs><xf fillId="0"/><xf fillId="1"/></cellXfs></styleSheet>')
        return output.getvalue()

    def test_assistant_composes_from_stored_data(self):
        teacher = ApiClient(self.base_url)
        user = teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        with server.connect() as db:
            db.execute("UPDATE documents SET fictional=1 WHERE teacher_id=?", (user["id"],))
            demo = db.execute("SELECT id FROM documents WHERE teacher_id=? LIMIT 1", (user["id"],)).fetchone()[0]
            db.execute("UPDATE documents SET reporting_period='2026 оны 11 сар',content=? WHERE id=?", (json.dumps({"results": "Зохиомол үр дүн 99% болсон."}, ensure_ascii=False), demo))
        doc = teacher.request("/api/documents", "POST", {"title": "Ажлын тайлан", "document_type": "Үйл ажиллагааны тайлан", "reporting_period": "2026 оны 11 сар", "content": {"goal": "Уншлагыг дэмжих.", "activities": "Мэдээлэл ирүүлээгүй.", "results": "Уншлага 12%-иар өссөн.", "next_actions": "Клуб үргэлжлүүлэх."}}, expected=201)
        teacher.request(f"/api/documents/{doc['id']}/attachments", "POST", {"filename": "төлөвлөгөө.xlsx", "data": base64.b64encode(self.plan_workbook()).decode()})
        teacher.request(f"/api/documents/{doc['id']}/attachments", "POST", {"filename": "гэмтсэн.docx", "data": base64.b64encode(b"not a zip").decode()})
        teacher.request(f"/api/documents/{doc['id']}/attachments", "POST", {"filename": "скан.pdf", "data": base64.b64encode(b"%PDF-1.4").decode()})
        teacher.request("/api/class-notes", "POST", {"note_date": "2026-11-13", "category": "Амжилт", "title": "Урлагийн үзлэг", "body": "Найрал дуу тэргүүн байр"}, expected=201)
        teacher.request("/api/class-notes", "POST", {"note_date": "2026-10-01", "title": "Хугацаанаас гадуур"}, expected=201)
        teacher.request(f"/api/documents/{doc['id']}/notes", "POST", {"body": "Нууц тэмдэглэл: 20 сурагч оролцсон."}, expected=201)
        with server.connect() as db:
            db.execute("UPDATE document_notes SET created_at='2026-11-20T02:00:00+00:00'")
        november = {"document_type": "Үйл ажиллагааны тайлан", "date_from": "2026-11-01", "date_to": "2026-11-30"}
        report = teacher.request("/api/ai/compose", "POST", {**november, "notes": "Нэмэлт мөр"})
        body = report["content"]
        self.assertIn("Уншлагыг дэмжих", body["goal"])
        for text in ("Урлагийн үзлэг", "Нэмэлт мөр", "2026 оны 11 дүгээр сарын 13-ны өдөр"):
            self.assertIn(text, body["activities"])
        self.assertEqual([row["text"] for row in report["table"]], ["Явцын шалгалт", "Клуб ажиллуулах"])
        # Төлөвлөсөн ажлыг систем «биелсэн» гэж бөглөхгүй.
        self.assertEqual({row["done"] for row in report["table"]}, {""})
        self.assertEqual(report["signers"]["author_name"], "Б.Сарнай")
        self.assertNotIn("Хугацаанаас гадуур", json.dumps(body, ensure_ascii=False))
        self.assertNotIn("Мэдээлэл ирүүлээгүй", body["activities"])
        self.assertIn("Найрал дуу тэргүүн байр", body["results"])
        self.assertIn("12%", body["results"])
        self.assertIn("20 сурагч", body["results"])
        self.assertIn("Илтгэлийн уралдаан", body["next_actions"])
        self.assertIn("төлөвлөгөө.xlsx", body["evidence"])
        self.assertNotIn("99%", json.dumps(report, ensure_ascii=False))
        self.assertFalse(report["contains_demo"])
        warnings = " ".join(report["warnings"])
        for text in ("гэмтсэн.docx", "скан.pdf", "демо баримт"):
            self.assertIn(text, warnings)
        # [n] дугаар бүр эх сурвалжийн жагсаалтад байна.
        import re
        used = {int(item) for item in re.findall(r"\[(\d+)\]", " ".join(body.values()))}
        self.assertTrue(used <= {item["n"] for item in report["sources"]})

        demo_report = teacher.request("/api/ai/compose", "POST", {**november, "include_demo": True})
        self.assertIn("99%", demo_report["content"]["results"])
        self.assertTrue(demo_report["contains_demo"])

        plan = teacher.request("/api/ai/compose", "POST", {"document_type": "Сарын төлөвлөгөө", "date_from": "2026-12-01", "date_to": "2026-12-31"})
        self.assertEqual([row["text"] for row in plan["table"]], ["Илтгэлийн уралдаан", "Клуб ажиллуулах"])
        self.assertEqual(plan["subject"], "2026 оны 12 дугаар сарын төлөвлөгөөний тухай")
        self.assertIn("Клуб үргэлжлүүлэх", plan["content"]["activities"])
        self.assertIn("Бие даан суралцахыг дэмжих", plan["content"]["goal"])

        # Хурлын тэмдэглэлд хуралд хамаарахгүй мэдээлэл орохгүй.
        teacher.request("/api/class-notes", "POST", {"note_date": "2026-11-05", "category": "Эцэг эхийн хурал", "title": "Улирлын хурал", "body": "Сарын мэдээлэл өгөхөөр шийдвэрлэв"}, expected=201)
        meeting = teacher.request("/api/ai/compose", "POST", {"document_type": "Хурлын тэмдэглэл", "date_from": "2026-11-01", "date_to": "2026-11-20"})
        everything = json.dumps(meeting["content"], ensure_ascii=False)
        self.assertIn("Улирлын хурал", everything)
        self.assertIn("2026 оны 11 дүгээр сарын 01-ний өдрөөс 2026 оны 11 дүгээр сарын 20-ны өдөр хүртэлх", everything)
        for text in ("Урлагийн үзлэг", "төлөвлөгөө.xlsx", "12%"):
            self.assertNotIn(text, everything)
        # Туслахын өөрийн ноорог дараагийн боловсруулалтад эх сурвалж болж давтагдахгүй.
        teacher.request("/api/documents", "POST", {"title": "Туслахын ноорог", "document_type": "Үйл ажиллагааны тайлан", "reporting_period": "2026 оны 11 сар", "content": {"results": "Давтагдсан үр дүн"}, "composed": True}, expected=201)
        again = teacher.request("/api/ai/compose", "POST", november)
        self.assertNotIn("Давтагдсан", again["content"]["results"])
        saved = teacher.request("/api/documents", "POST", {"title": "Демо ноорог", "document_type": "Үйл ажиллагааны тайлан", "content": {}, "fictional": True}, expected=201)
        self.assertTrue(saved["fictional"])

        for bad in ({**november, "date_to": "2026-10-01"}, {**november, "date_from": "x"}, {**november, "document_type": "Байхгүй"}, {**november, "date_to": "2030-01-01"}):
            teacher.request("/api/ai/compose", "POST", bad, expected=400)

        other = ApiClient(self.base_url)
        other.login("erdene", PASSWORD)
        self.assertNotIn("Найрал дуу", json.dumps(other.request("/api/ai/compose", "POST", november), ensure_ascii=False))
        teacher.request(f"/api/documents/{doc['id']}/submit", "POST", {})
        admin = ApiClient(self.base_url)
        admin.login("sysadmin", PASSWORD)
        school = json.dumps(admin.request("/api/ai/compose", "POST", november), ensure_ascii=False)
        self.assertIn("12%", school)
        for private in ("Нууц тэмдэглэл", "Найрал дуу", "Туслахын ноорог", "99%"):
            self.assertNotIn(private, school)
        director = ApiClient(self.base_url)
        director.login("director", PASSWORD)
        director.request("/api/ai/compose", "POST", november, expected=403)

    def test_official_word_and_excel_with_note_photos(self):
        jpeg = bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffc0000b080040006001011100ffd9")
        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        note = teacher.request("/api/class-notes", "POST", {"note_date": "2026-11-13", "category": "Амжилт", "title": "Урлагийн үзлэг", "body": "Найрал дуу тэргүүн байр"}, expected=201)
        image = teacher.request(f"/api/class-notes/{note['id']}/images", "POST", {"data": base64.b64encode(jpeg).decode()}, expected=201)
        # Зургийг автоматаар илрүүлж, уншигчийн гаргасан бичгийг ашиглана.
        calls = []
        saved = image_text.available, image_text.run_engine
        image_text.available = lambda: True
        image_text.run_engine = lambda images: calls.append(len(images)) or {key: {"ok": True, "text": "БАТЛАМЖ"} for key, _ in images}
        try:
            payload = {"document_type": "Ангийн ажлын тайлан", "date_from": "2026-11-01", "date_to": "2026-11-30"}
            result = teacher.request("/api/ai/compose", "POST", payload)
            teacher.request("/api/ai/compose", "POST", payload)
        finally:
            image_text.available, image_text.run_engine = saved
        self.assertEqual(calls, [1])  # нэг зургийг нэг л удаа уншина
        self.assertEqual([(item["id"], item["text"], item["use"]) for item in result["images"]], [(image["id"], "БАТЛАМЖ", True)])
        self.assertIn("«БАТЛАМЖ» гэсэн бичиг", result["content"]["activities"])
        export = {**result, "images": [*result["images"], {"kind": "class", "id": "999"}, {"kind": "users; DROP", "id": "1"}], "table": [{"text": "Ажил & <туршилт>", "done": "Биелсэн"}], "content": {**result["content"], "results": "Нэг [1]\n– Хоёр\u0001 [2]"}}
        with zipfile.ZipFile(io.BytesIO(teacher.request("/api/ai/export/docx", "POST", export))) as archive:
            xml, names = archive.read("word/document.xml").decode(), archive.namelist()
        self.assertEqual([name for name in names if name.startswith("word/media/")], ["word/media/image1.jpeg"])
        for text in ("НИЙСЛЭЛИЙН ЕРӨНХИЙ БОЛОВСРОЛЫН 57 ДУГААР СУРГУУЛЬ", ">ТАЙЛАН<", "Нэг.Ерөнхий үндэслэл", "Гурав.Хүрсэн үр дүн", ">3.1.Нэг<", ">– Хоёр<", "Ажил &amp; &lt;туршилт&gt;", "Хавсралт 1 хуудастай.", "Б.САРНАЙ", "Зураг дээрх бичиг: «БАТЛАМЖ»"):
            self.assertIn(text, xml)
        # MNS 5140-2:2026, 5.14.3: А4, зах 20-15-20-30 мм.
        self.assertIn('w:top="1134" w:right="850" w:bottom="1134" w:left="1701"', xml)
        with zipfile.ZipFile(io.BytesIO(teacher.request("/api/ai/export/xlsx", "POST", export))) as archive:
            workbook, sheet = archive.read("xl/workbook.xml").decode(), archive.read("xl/worksheets/sheet1.xml").decode()
            self.assertIn("xl/media/image1.jpeg", archive.namelist())
        for text in ("Баримт бичиг", "Тэмдэглэлийн бүртгэл", "Нотлох зураг"):
            self.assertIn(text, workbook)
        self.assertIn("Биелсэн", sheet)

        other = ApiClient(self.base_url)
        other.login("erdene", PASSWORD)
        with zipfile.ZipFile(io.BytesIO(other.request("/api/ai/export/docx", "POST", export))) as archive:
            self.assertFalse([name for name in archive.namelist() if "media" in name])
        director = ApiClient(self.base_url)
        director.login("director", PASSWORD)
        director.request("/api/ai/export/xlsx", "POST", export, expected=403)

        self.assertEqual([official.ordinal(number) for number in (1, 4, 9, 10, 11, 12)], ["01 дүгээр", "04 дүгээр", "09 дүгээр", "10 дугаар", "11 дүгээр", "12 дугаар"])
        self.assertEqual(official.on_day("2026-12-31"), "2026 оны 12 дугаар сарын 31-ний өдөр")

    def test_classes_students_and_avatars(self):
        admin = ApiClient(self.base_url)
        admin.login("admin", PASSWORD)
        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        other_teacher = ApiClient(self.base_url)
        other_teacher.login("erdene", PASSWORD)

        classes = admin.request("/api/classes")
        self.assertEqual([(item["name"], item["teacher_id"], item["students"]) for item in classes], [("6В", 1, 0)])
        own = teacher.request("/api/classes")[0]

        other_teacher.request("/api/waste", "POST", {"report_date": "2026-10-10", "plastic": 1}, expected=403)
        teacher.request("/api/classes", "POST", {"name": "7А"}, expected=403)
        admin.request("/api/classes", "POST", {"name": "6в"}, expected=409)
        admin.request("/api/classes", "POST", {"name": "7А", "teacher_id": 1}, expected=409)
        created = admin.request("/api/classes", "POST", {"name": "7а", "teacher_id": 2}, expected=201)
        self.assertEqual(created["name"], "7А")
        self.assertEqual(other_teacher.request("/api/session")["user"]["homeroom_class"], "7А")

        teacher.request(f"/api/classes/{own['id']}/students", "POST", {"first_name": "Тэмүүлэн"}, expected=400)
        teacher.request(f"/api/classes/{own['id']}/students", "POST", {"last_name": "Бат", "first_name": "Тэмүүлэн", "gender": "Эрэгтэй"}, expected=201)
        student = teacher.request(f"/api/classes/{own['id']}/students", "POST", {"last_name": "Дорж", "first_name": "Номин", "gender": "Эмэгтэй"}, expected=201)
        other_teacher.request(f"/api/classes/{own['id']}/students", "POST", {"first_name": "X", "gender": "Эрэгтэй"}, expected=403)
        admin.request(f"/api/classes/{own['id']}/students", expected=403)
        self.assertEqual(len(teacher.request(f"/api/classes/{own['id']}/students")), 2)
        summary = next(item for item in admin.request("/api/classes") if item["name"] == "6В")
        self.assertEqual((summary["students"], summary["boys"], summary["girls"]), (2, 1, 1))
        self.assertEqual(teacher.request("/api/session")["user"]["student_count"], 2)
        admin.request(f"/api/classes/{own['id']}", "DELETE", expected=409)
        other_teacher.request(f"/api/students/{student['id']}", "DELETE", expected=404)
        teacher.request(f"/api/students/{student['id']}", "DELETE")
        self.assertEqual(teacher.request("/api/session")["user"]["student_count"], 1)

        moved = admin.request(f"/api/classes/{created['id']}", "PUT", {"teacher_id": ""})
        self.assertIsNone(moved["teacher_id"])
        self.assertEqual(other_teacher.request("/api/session")["user"]["homeroom_class"], "")
        admin.request(f"/api/classes/{created['id']}", "DELETE")

        png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 64).decode()
        teacher.request("/api/profile/avatar", "POST", {"data": base64.b64encode(b"not an image").decode()}, expected=400)
        user = teacher.request("/api/profile/avatar", "POST", {"data": png})
        self.assertEqual(user["avatar_version"], 1)
        self.assertTrue(other_teacher.request("/api/avatars/1").startswith(b"\x89PNG"))
        self.assertEqual(teacher.request("/api/profile/avatar", "DELETE")["avatar_version"], 0)
        other_teacher.request("/api/avatars/1", expected=404)

    def test_director_has_read_only_school_view(self):
        director = ApiClient(self.base_url)
        user = director.login("director", PASSWORD)
        self.assertEqual(user["role"], "director")

        stats = director.request("/api/stats")
        self.assertGreaterEqual(stats["total"], 5)
        self.assertEqual(sum(item["total"] for item in stats["teacher_progress"]), stats["total"])
        self.assertTrue(all(item["role"] == "teacher" for item in director.request("/api/users")))
        # Захирал баримтын санг зөвхөн нэгдсэн тоогоор харна, баримт тус бүрийг нээхгүй.
        admin = ApiClient(self.base_url)
        admin.login("admin", PASSWORD)
        docs = admin.request("/api/documents")
        director.request("/api/documents", expected=403)
        director.request(f"/api/documents/{docs[0]['id']}", expected=403)
        director.request(f"/api/documents/{docs[0]['id']}/export/docx", expected=403)
        director.request(f"/api/documents/export/zip?ids={docs[0]['id']}", expected=403)
        self.assertEqual(director.request("/api/classes")[0]["name"], "6В")
        director.request("/api/waste")

        director.request(f"/api/documents/{docs[0]['id']}/review", "POST", {"status": "Баталгаажсан"}, expected=403)
        director.request("/api/requirements", "POST", {"title": "x", "document_type": "Бусад баримт", "teacher_id": 1, "deadline": "2026-12-01"}, expected=403)
        director.request("/api/classes", "POST", {"name": "9А"}, expected=403)
        director.request("/api/templates", "POST", {"title": "x", "filename": "x.docx", "data": base64.b64encode(b"x").decode()}, expected=403)
        director.request(f"/api/documents/{docs[0]['id']}/attachments", "POST", {"filename": "x.txt", "data": base64.b64encode(b"x").decode()}, expected=403)
        director.request("/api/waste", "POST", {"report_date": "2026-10-10", "plastic": 1}, expected=403)
        director.request("/api/audit", expected=403)

    def test_teacher_chat_rooms_and_privacy(self):
        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        other_teacher = ApiClient(self.base_url)
        other_teacher.login("erdene", PASSWORD)
        admin = ApiClient(self.base_url)
        admin.login("admin", PASSWORD)

        teacher.request("/api/chat/messages", "POST", {"channel": "general", "body": "   "}, expected=400)
        sent = teacher.request("/api/chat/messages", "POST", {"channel": "general", "body": "Сайн байна уу, хамт олноо"}, expected=201)
        self.assertEqual([item["id"] for item in admin.request("/api/chat/messages?channel=general")], [sent["id"]])

        direct = "dm:1-2"
        teacher.request("/api/chat/messages", "POST", {"channel": direct, "body": "Хурлын материалаа явуулъя"}, expected=201)
        channels = other_teacher.request("/api/chat/channels")
        self.assertEqual(channels["unread"], 2)
        self.assertEqual(len(other_teacher.request(f"/api/chat/messages?channel={direct}")), 1)
        self.assertEqual(other_teacher.request("/api/chat/channels")["unread"], 1)

        admin.request(f"/api/chat/messages?channel={direct}", expected=403)
        admin.request("/api/chat/messages", "POST", {"channel": direct, "body": "x"}, expected=403)
        teacher.request("/api/chat/messages?channel=dm:2-1", expected=403)
        teacher.request("/api/chat/messages", "POST", {"channel": "dm:1-999", "body": "x"}, expected=403)

    def test_middle_and_senior_managers_review_their_own_level(self):
        self.assertEqual([server.class_level(name) for name in ("1А", "5А", "6В", "9а", "10А", "12Б", "", "2026 он")], ["primary", "primary", "middle", "middle", "senior", "senior", "", ""])
        system_admin = ApiClient(self.base_url)
        system_admin.login("sysadmin", PASSWORD)
        middle_user = system_admin.request("/api/users", "POST", {"username": "dund", "name": "Дунд менежер", "password": "LongPassword57!", "role": "admin", "level": "middle"}, expected=201)
        senior_user = system_admin.request("/api/users", "POST", {"username": "ahlah", "name": "Ахлах менежер", "password": "LongPassword57!", "role": "admin", "level": "senior"}, expected=201)
        self.assertEqual((middle_user["level"], senior_user["level"]), ("middle", "senior"))
        teacher_user = system_admin.request("/api/users", "POST", {"username": "bagsh@moes.edu.mn", "name": "Багш", "password": "LongPassword57!", "role": "teacher", "level": "senior"}, expected=201)
        self.assertEqual(teacher_user["level"], "")

        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        middle = ApiClient(self.base_url)
        middle.login("dund", "LongPassword57!")
        senior = ApiClient(self.base_url)
        senior.login("ahlah", "LongPassword57!")

        def submitted(class_name):
            doc = teacher.request("/api/documents", "POST", {"title": f"{class_name or 'Ерөнхий'} тайлан", "document_type": "Улирлын тайлан", "class_name": class_name, "content": {"goal": "x"}}, expected=201)
            teacher.request(f"/api/documents/{doc['id']}/submit", "POST", {})
            return doc

        middle_doc, senior_doc, general_doc = submitted("7А"), submitted("11Б"), submitted("")
        self.assertEqual((middle_doc["level"], senior_doc["level"], general_doc["level"]), ("middle", "senior", ""))
        # Хоёр менежер бүх баримтыг харна.
        self.assertEqual({doc["id"] for doc in senior.request("/api/documents")}, {doc["id"] for doc in middle.request("/api/documents")})
        senior.request(f"/api/documents/{middle_doc['id']}")
        # Харин зөвхөн өөрийн түвшний баримтыг хянана.
        senior.request(f"/api/documents/{middle_doc['id']}/review", "POST", {"status": "Баталгаажсан"}, expected=403)
        middle.request(f"/api/documents/{senior_doc['id']}/review", "POST", {"status": "Баталгаажсан"}, expected=403)
        middle.request(f"/api/documents/{middle_doc['id']}/review", "POST", {"status": "Баталгаажсан"})
        senior.request(f"/api/documents/{senior_doc['id']}/review", "POST", {"status": "Баталгаажсан"})
        senior.request(f"/api/documents/{general_doc['id']}/review", "POST", {"status": "Хянаж байгаа"})
        middle.request(f"/api/documents/{general_doc['id']}/review", "POST", {"status": "Баталгаажсан"})

        updated = system_admin.request(f"/api/users/{middle_user['id']}", "PUT", {"level": "senior"})
        self.assertEqual(updated["level"], "senior")

        # Бага ангийн менежер, мөн нэг менежерт хэд хэдэн түвшин нэмж оноох.
        primary_user = system_admin.request("/api/users", "POST", {"username": "baga", "name": "Бага менежер", "password": "LongPassword57!", "role": "admin", "level": "primary"}, expected=201)
        self.assertEqual(primary_user["level"], "primary")
        primary = ApiClient(self.base_url)
        primary.login("baga", "LongPassword57!")
        primary_doc, other_middle_doc = submitted("3А"), submitted("8Б")
        self.assertEqual(primary_doc["level"], "primary")
        senior.request(f"/api/documents/{primary_doc['id']}/review", "POST", {"status": "Хянаж байгаа"}, expected=403)
        primary.request(f"/api/documents/{other_middle_doc['id']}/review", "POST", {"status": "Хянаж байгаа"}, expected=403)
        widened = system_admin.request(f"/api/users/{primary_user['id']}", "PUT", {"level": "middle,primary,bogus"})
        self.assertEqual(widened["level"], "primary,middle")
        primary.request(f"/api/documents/{other_middle_doc['id']}/review", "POST", {"status": "Баталгаажсан"})
        primary.request(f"/api/documents/{primary_doc['id']}/review", "POST", {"status": "Баталгаажсан"})

    def test_manager_adds_document_type_with_template(self):
        admin = ApiClient(self.base_url)
        admin.login("admin", PASSWORD)
        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        director = ApiClient(self.base_url)
        director.login("director", PASSWORD)

        payload = {"name": "Олимпиадын бэлтгэлийн төлөвлөгөө", "category": "plan", "guide": "Зорилго · Хуваарь · Оролцогчид", "filename": "olimpiad.docx", "data": base64.b64encode(b"template-bytes").decode()}
        teacher.request("/api/document-types", "POST", payload, expected=403)
        director.request("/api/document-types", "POST", payload, expected=403)
        admin.request("/api/document-types", "POST", {**payload, "name": "Жилийн төлөвлөгөө"}, expected=409)
        admin.request("/api/document-types", "POST", {**payload, "category": "x"}, expected=400)
        created = admin.request("/api/document-types", "POST", payload, expected=201)
        admin.request("/api/document-types", "POST", {**payload, "name": "олимпиадын бэлтгэлийн төлөвлөгөө"}, expected=409)

        types = teacher.request("/api/document-types")
        self.assertEqual([(item["name"], item["category"], item["templates"]) for item in types], [(payload["name"], "plan", 1)])
        template = next(item for item in teacher.request("/api/templates") if item["document_type"] == payload["name"])
        self.assertEqual(teacher.request(f"/api/templates/{template['id']}"), b"template-bytes")

        no_file = admin.request("/api/document-types", "POST", {"name": "Сургалтын хэрэглэгдэхүүний бүртгэл", "category": "other"}, expected=201)
        admin.request(f"/api/document-types/{no_file['id']}", "DELETE")
        doc = teacher.request("/api/documents", "POST", {"title": "Олимпиад", "document_type": payload["name"], "class_name": "6В", "content": {}}, expected=201)
        self.assertEqual(doc["document_type"], payload["name"])
        teacher.request(f"/api/document-types/{created['id']}", "DELETE", expected=403)
        admin.request(f"/api/document-types/{created['id']}", "DELETE", expected=409)

    def test_password_minimum_is_eight_characters(self):
        system_admin = ApiClient(self.base_url)
        system_admin.login("sysadmin", PASSWORD)
        system_admin.request("/api/users", "POST", {"username": "bagsh8@moes.edu.mn", "name": "Багш", "password": "Abc1234", "role": "teacher"}, expected=400)
        created = system_admin.request("/api/users", "POST", {"username": "bagsh8@moes.edu.mn", "name": "Багш", "password": "Abc12345", "role": "teacher"}, expected=201)
        system_admin.request(f"/api/users/{created['id']}", "PUT", {"password": "short7!"}, expected=400)
        system_admin.request(f"/api/users/{created['id']}", "PUT", {"password": "Shine123"})
        ApiClient(self.base_url).login("bagsh8@moes.edu.mn", "Shine123")

    def test_private_files_are_not_served(self):
        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)

        # Хөтчөөр зөвхөн нийтийн файл татагдана.
        for private in ("/smart_teacher_hub.sqlite3", "/server.py", "/README.md", "/start.bat", "/tests/test_workflow.py"):
            body = teacher.request(private)
            self.assertTrue(body.startswith(b"<!doctype html") or body.lower().startswith(b"<!doctype html"), private)
        self.assertIn(b"function render", teacher.request("/app.js"))

    @staticmethod
    def make_xlsx(rows):
        """Excel-ийн хадгалдаг шиг shared strings болон тоон нүдтэй xlsx үүсгэнэ."""
        strings, sheet_rows = [], []
        for r, row in enumerate(rows, 1):
            cells = []
            for c, value in enumerate(row):
                ref = f"{chr(65 + c)}{r}"
                if isinstance(value, (int, float)):
                    cells.append(f'<c r="{ref}"><v>{value}</v></c>')
                elif value != "":
                    strings.append(value)
                    cells.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
            sheet_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
        ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("xl/workbook.xml", f'<workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Анги" sheetId="1" r:id="rId7"/></sheets></workbook>')
            archive.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId7" Type="worksheet" Target="worksheets/data.xml"/></Relationships>')
            archive.writestr("xl/sharedStrings.xml", f'<sst {ns}>' + "".join(f"<si><t>{text}</t></si>" for text in strings) + "</sst>")
            archive.writestr("xl/worksheets/data.xml", f'<worksheet {ns}><sheetData>{"".join(sheet_rows)}</sheetData></worksheet>')
        return base64.b64encode(buffer.getvalue()).decode()

    def test_student_import_from_excel_and_csv(self):
        teacher = ApiClient(self.base_url)
        teacher.login("demo.bagsh@moes.edu.mn", PASSWORD)
        other_teacher = ApiClient(self.base_url)
        other_teacher.login("erdene", PASSWORD)
        own = teacher.request("/api/classes")[0]
        url = f"/api/classes/{own['id']}/students/import"

        template = teacher.request("/api/students/template")
        self.assertTrue(template.startswith(b"PK"))
        self.assertEqual(server.parse_student_rows(server.read_xlsx_rows(template)), ([], []))

        teacher.request(f"/api/classes/{own['id']}/students", "POST", {"last_name": "Бат", "first_name": "Тэмүүлэн", "gender": "Эрэгтэй"}, expected=201)
        xlsx = self.make_xlsx([
            ["6В ангийн сурагчид"],
            ["№", "Овог", "Нэр", "Хүйс"],
            [1, "Бат", "Тэмүүлэн", "эр"],
            [2, "Дорж", "Номин", "Эмэгтэй"],
            [3, "Сүх", "Анар", "охин"],
            [4, "Гантулга", "", "Эрэгтэй"],
            [5, "Болд", "Мөнх", "?"],
            [],
        ])
        other_teacher.request(url, "POST", {"filename": "a.xlsx", "data": xlsx}, expected=403)
        result = teacher.request(url, "POST", {"filename": "Анги.xlsx", "data": xlsx}, expected=201)
        self.assertEqual(result["added"], 2)
        self.assertEqual([item["row"] for item in result["skipped"]], [3, 6, 7])
        students = {(item["last_name"], item["first_name"], item["gender"]) for item in teacher.request(f"/api/classes/{own['id']}/students")}
        self.assertIn(("Сүх", "Анар", "Эмэгтэй"), students)
        self.assertEqual(len(students), 3)

        csv_data = base64.b64encode("﻿Овог нэр;Хүйс\nБ.Тэмүүжин;Эрэгтэй\nДоржийн Сараа;F\n".encode("utf-8")).decode()
        result = teacher.request(url, "POST", {"filename": "list.csv", "data": csv_data}, expected=201)
        self.assertEqual(result["added"], 2)
        names = {(item["last_name"], item["first_name"]) for item in teacher.request(f"/api/classes/{own['id']}/students")}
        self.assertTrue({("Б", "Тэмүүжин"), ("Доржийн", "Сараа")} <= names)
        self.assertEqual(teacher.request("/api/session")["user"]["student_count"], 5)

        teacher.request(url, "POST", {"filename": "old.xls", "data": base64.b64encode(b"\xd0\xcf\x11\xe0").decode()}, expected=400)
        teacher.request(url, "POST", {"filename": "bad.xlsx", "data": base64.b64encode(b"PK not a zip").decode()}, expected=400)
        teacher.request(url, "POST", {"filename": "a.pdf", "data": base64.b64encode(b"%PDF").decode()}, expected=400)


if __name__ == "__main__":
    unittest.main()