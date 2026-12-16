"""Багш нарын нэр дээр жишээ (ДЕМО) тайлан, төлөвлөгөө нэмэх.

    python seed_demo_documents.py           # нэмэх (өмнө нь нөөц хуулбар үүсгэнэ)
    python seed_demo_documents.py --remove  # энэ скриптээр нэмсэн баримтуудыг устгах

Бүх баримт fictional=1 тэмдэгтэй тул системд «ДЕМО МЭДЭЭЛЭЛ» гэж харагдана.
"""
import json
import os
import random
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

DB = os.environ.get("SMART_HUB_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "smart_teacher_hub.sqlite3"))
MARK = "demo-seed"  # versions.note дээр тэмдэглэж, дараа нь устгахад ашиглана

PLANS = [
    ("Сарын төлөвлөгөө", "{subject} · {month} сарын төлөвлөгөө"),
    ("Нэгж хичээлийн төлөвлөгөө", "{cls} анги · {subject} нэгж хичээлийн төлөвлөгөө"),
    ("Багшийн үйл ажиллагааны төлөвлөгөө", "40 цагийн төлөвлөгөө · {month} сар"),
    ("Улирлын төлөвлөгөө", "{subject} · II улирлын төлөвлөгөө"),
    ("Дугуйлан, секцийн төлөвлөгөө", "{subject} дугуйлангийн төлөвлөгөө"),
    ("Ялгаатай / ганцаарчилсан сургалтын төлөвлөгөө", "{cls} анги · ганцаарчилсан сургалтын төлөвлөгөө"),
]
REPORTS = [
    ("Үйл ажиллагааны тайлан", "{month} сарын үйл ажиллагааны тайлан"),
    ("Ангийн ажлын тайлан", "{cls} ангийн {month} сарын ажлын тайлан"),
    ("Улирлын тайлан", "{subject} · I улирлын тайлан"),
    ("Хурлын тэмдэглэл", "{cls} ангийн эцэг эхийн хурлын тэмдэглэл"),
]
GOALS = [
    "Сурагчдын {subj} хичээлийн суурь мэдлэг, чадварыг ахиулах.",
    "Үнэлгээний үр дүнд тулгуурлан хоцрогдолтой сурагчдад дэмжлэг үзүүлэх.",
    "Идэвхтэй сургалтын арга хэрэглэж сурагчдын оролцоог нэмэгдүүлэх.",
    "Сургалтын хөтөлбөрийн хэрэгжилтийг хугацаанд нь хангах.",
]
ACTIVITIES = [
    "Ээлжит хичээлүүдийг төлөвлөгөөний дагуу заасан, бүлгийн ажил болон төсөлт даалгавар хэрэгжүүлсэн.",
    "Явцын шалгалт авч, дүнгийн шинжилгээ хийсэн. Хоцрогдолтой сурагчидтай нэмэлт цагаар ажилласан.",
    "Заах арга зүйн секцийн хуралд оролцож, нээлттэй хичээл заасан.",
    "Эцэг эхтэй уулзалт зохион байгуулж, сурагчдын ахицын талаар мэдээлэл өгсөн.",
    "Цахим хэрэглэгдэхүүн бэлтгэж, ангийн цахим бүлэгт байршуулсан.",
]
RESULTS = [
    "Явцын шалгалтын гүйцэтгэл өмнөх сараас {n}%-иар өссөн.",
    "Сурагчдын {n}% нь даалгавраа хугацаандаа гүйцэтгэсэн.",
    "Төлөвлөсөн {n} цагийн хичээл бүрэн орогдсон.",
]
EVIDENCE = ["Хичээлийн зураг, сурагчдын бүтээл", "Явцын шалгалтын дүнгийн хүснэгт", "Хурлын ирцийн бүртгэл", "Нээлттэй хичээлийн үнэлгээний хуудас"]
NEXT = [
    "Дараагийн сард бие даалтын ажлыг нэмэгдүүлнэ.",
    "Хоцрогдолтой сурагчидтай ганцаарчилсан ажлыг үргэлжлүүлнэ.",
    "Улирлын шалгалтад бэлтгэл ажлыг эхлүүлнэ.",
]
FEEDBACK = [
    "Үр дүнгийн хэсэгт тоон үзүүлэлтээ тодорхой бичнэ үү.",
    "Нотлох баримтын хавсралтаа нэмж оруулна уу.",
    "Дараагийн алхмыг хугацаатай нь тодорхойлно уу.",
]
STATUSES = ["Баталгаажсан"] * 9 + ["Илгээсэн"] * 5 + ["Хянаж байгаа"] * 3 + ["Засвар шаардлагатай"] * 2 + ["Ноорог"]
MONTHS = [(9, "9"), (10, "10"), (11, "11")]


def iso(dt):
    return dt.replace(microsecond=0).isoformat()


def short_subject(subject):
    return (subject or "Хичээл").replace(" багш", "").strip()


def pick_class(rng, dept):
    if dept == "Бага анги":
        return f"{rng.randint(1, 5)}{rng.choice('АБВГД')}"
    return f"{rng.randint(6, 12)}{rng.choice('АБВГ')}"


def seed():
    backup = DB.replace(".sqlite3", f".backup-{datetime.now():%Y%m%d-%H%M%S}.sqlite3")
    shutil.copy2(DB, backup)
    print("Нөөц хуулбар:", backup)

    rng = random.Random(57)
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    teachers = db.execute("SELECT * FROM users WHERE role='teacher'").fetchall()
    reviewers = {r["level"]: r["id"] for r in db.execute("SELECT id, level FROM users WHERE role='admin'")}
    fallback_reviewer = next(iter(reviewers.values()))
    now = datetime(2026, 11, 16, 9, 0, tzinfo=timezone.utc)
    added = 0

    for t in teachers:
        subject = short_subject(t["subject"])
        cls = t["homeroom_class"] or pick_class(rng, t["department"])
        kinds = rng.sample(PLANS, rng.randint(1, 2)) + rng.sample(REPORTS, rng.randint(1, 2))
        for doc_type, title_tpl in kinds:
            month_num, month = rng.choice(MONTHS)
            title = title_tpl.format(subject=subject, cls=cls, month=month)
            uses_class = "{cls}" in title_tpl
            level = "primary" if t["department"] == "Бага анги" else ("senior" if int("".join(c for c in cls if c.isdigit()) or 0) >= 10 else "middle")
            reviewer = reviewers.get(level, fallback_reviewer)

            created = datetime(2026, month_num, rng.randint(1, 25), rng.randint(1, 10), rng.randint(0, 59), tzinfo=timezone.utc)
            if created > now - timedelta(hours=6):
                created = now - timedelta(days=rng.randint(1, 5), hours=rng.randint(0, 8))
            deadline = (created + timedelta(days=rng.randint(5, 14))).date().isoformat()
            status = rng.choice(STATUSES)
            if month_num == 9 and status in ("Ноорог", "Илгээсэн"):
                status = "Баталгаажсан"

            content = {
                "goal": rng.choice(GOALS).format(subj=subject.lower()),
                "activities": " ".join(rng.sample(ACTIVITIES, 2)),
                "results": rng.choice(RESULTS).format(n=rng.randint(10, 35)),
                "evidence": rng.choice(EVIDENCE),
                "next_actions": rng.choice(NEXT),
            }
            submitted = created + timedelta(hours=rng.randint(1, 30)) if status != "Ноорог" else None
            reviewed = submitted + timedelta(hours=rng.randint(3, 60)) if status in ("Баталгаажсан", "Хянаж байгаа", "Засвар шаардлагатай") else None
            if reviewed and reviewed > now:
                reviewed = now - timedelta(hours=rng.randint(1, 5))
            if submitted and submitted > now:
                submitted = now - timedelta(hours=rng.randint(6, 12))
            updated = reviewed or submitted or created

            cur = db.execute(
                """INSERT INTO documents(title,document_type,teacher_id,department,class_name,reporting_period,deadline,status,content,
                   reviewer_id,feedback,created_at,updated_at,submitted_at,approved_at,fictional) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)""",
                (title, doc_type, t["id"], t["department"], cls if uses_class else "", f"2026 оны {month} сар", deadline, status,
                 json.dumps(content, ensure_ascii=False), reviewer if reviewed else None,
                 rng.choice(FEEDBACK) if status == "Засвар шаардлагатай" else "",
                 iso(created), iso(updated), iso(submitted) if submitted else "",
                 iso(reviewed) if status == "Баталгаажсан" else ""),
            )
            doc_id = cur.lastrowid
            db.execute("INSERT INTO versions(document_id,version,content,created_at,created_by,note) VALUES (?,?,?,?,?,?)",
                       (doc_id, 1, json.dumps(content, ensure_ascii=False), iso(created), t["id"], MARK))
            log = [(t["id"], "Баримт үүсгэсэн", created)]
            if submitted:
                log.append((t["id"], "Баримт илгээсэн", submitted))
            if reviewed:
                log.append((reviewer, {"Баталгаажсан": "Баримт баталгаажуулсан", "Хянаж байгаа": "Хяналтад авсан",
                                       "Засвар шаардлагатай": "Засварт буцаасан"}[status], reviewed))
            for actor, action, when in log:
                db.execute("INSERT INTO audit_log(actor_id,document_id,action,details,created_at) VALUES (?,?,?,?,?)",
                           (actor, doc_id, action, "", iso(when)))
            added += 1

    db.commit()
    print(f"{len(teachers)} багшийн нэр дээр {added} баримт нэмлээ.")
    for row in db.execute("SELECT status, COUNT(*) FROM documents GROUP BY status"):
        print(f"  {row[0]}: {row[1]}")


def remove():
    db = sqlite3.connect(DB)
    ids = [r[0] for r in db.execute("SELECT document_id FROM versions WHERE note=?", (MARK,))]
    for doc_id in ids:
        db.execute("DELETE FROM audit_log WHERE document_id=?", (doc_id,))
        db.execute("DELETE FROM versions WHERE document_id=?", (doc_id,))
        db.execute("DELETE FROM documents WHERE id=? AND fictional=1", (doc_id,))
    db.commit()
    print(f"{len(ids)} демо баримт устгалаа.")


if __name__ == "__main__":
    remove() if "--remove" in sys.argv else seed()
