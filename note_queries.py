"""Ангийн болон баримтын тэмдэглэлийн SQL асуулгууд.

Хүснэгтийн нэрийг текстэд залгахгүйн тулд төрөл бүрийн асуулгыг бүтнээр нь бичсэн.
Утгыг үргэлж «?» параметрээр дамжуулна.
"""
from __future__ import annotations

NOTE_SQL = {
    "class": {
        "image_columns": "PRAGMA table_info(class_note_images)",
        "add_ocr_status": "ALTER TABLE class_note_images ADD COLUMN ocr_status TEXT NOT NULL DEFAULT ''",
        "add_ocr_text": "ALTER TABLE class_note_images ADD COLUMN ocr_text TEXT NOT NULL DEFAULT ''",
        "pending_images": "SELECT i.id,i.data FROM class_note_images i JOIN class_notes n ON n.id=i.note_id WHERE n.teacher_id=? AND i.ocr_status='' ORDER BY i.id DESC LIMIT 60",
        "save_ocr": "UPDATE class_note_images SET ocr_status=?,ocr_text=? WHERE id=?",
        "image_texts": "SELECT id,ocr_status,ocr_text FROM class_note_images WHERE note_id=? ORDER BY id",
        "own_note": "SELECT * FROM class_notes WHERE id=? AND teacher_id=?",
        "own_image": "SELECT i.media_type,i.data FROM class_note_images i JOIN class_notes n ON n.id=i.note_id WHERE i.id=? AND n.teacher_id=?",
        "own_image_note": "SELECT i.id AS image_id,n.* FROM class_note_images i JOIN class_notes n ON n.id=i.note_id WHERE i.id=? AND n.teacher_id=?",
        "count_images": "SELECT COUNT(*) FROM class_note_images WHERE note_id=?",
        "add_image": "INSERT INTO class_note_images(note_id,media_type,data,created_at) VALUES(?,?,?,?)",
        "delete_image": "DELETE FROM class_note_images WHERE id=?",
    },
    "document": {
        "image_columns": "PRAGMA table_info(document_note_images)",
        "add_ocr_status": "ALTER TABLE document_note_images ADD COLUMN ocr_status TEXT NOT NULL DEFAULT ''",
        "add_ocr_text": "ALTER TABLE document_note_images ADD COLUMN ocr_text TEXT NOT NULL DEFAULT ''",
        "pending_images": "SELECT i.id,i.data FROM document_note_images i JOIN document_notes n ON n.id=i.note_id WHERE n.teacher_id=? AND i.ocr_status='' ORDER BY i.id DESC LIMIT 60",
        "save_ocr": "UPDATE document_note_images SET ocr_status=?,ocr_text=? WHERE id=?",
        "image_texts": "SELECT id,ocr_status,ocr_text FROM document_note_images WHERE note_id=? ORDER BY id",
        "own_note": "SELECT * FROM document_notes WHERE id=? AND teacher_id=?",
        "own_image": "SELECT i.media_type,i.data FROM document_note_images i JOIN document_notes n ON n.id=i.note_id WHERE i.id=? AND n.teacher_id=?",
        "own_image_note": "SELECT i.id AS image_id,n.* FROM document_note_images i JOIN document_notes n ON n.id=i.note_id WHERE i.id=? AND n.teacher_id=?",
        "count_images": "SELECT COUNT(*) FROM document_note_images WHERE note_id=?",
        "add_image": "INSERT INTO document_note_images(note_id,media_type,data,created_at) VALUES(?,?,?,?)",
        "delete_image": "DELETE FROM document_note_images WHERE id=?",
    },
}
