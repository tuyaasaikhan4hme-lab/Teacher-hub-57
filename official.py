"""Албан бичгийн стандартын дагуу Word (.docx), Excel (.xlsx) файл бичнэ. Гадны сан хэрэглэхгүй.

MNS 5140-2:2026 «Баримт бичгийн бүрдэл, тэдгээрт тавих шаардлага»-аас мөрдсөн заалт:
- 5.3, 5.4, 5.5  байгууллага, нэгж, баримт бичгийн нэр: том үсгээр, голлуулан
- 5.7  он, сар, өдөр: «2026 оны 11 дүгээр сарын 25»
- 5.13  тэргүү; 5.14  догол мөр, зүүн баруун зах тэгш
- 5.14.2  «Нэг.Гарчиг», «1.1.Бичвэр»; хүснэгтийн баганыг 9 pt-ээр дугаарлаж, дараагийн хуудсанд зөвхөн дугаар
- 5.14.3  Times New Roman 12, хүснэгт 10 pt, мөр хоорондын зай 1.15; А4 зах: дээд 20, доод 20, зүүн 30, баруун 15 мм
          (хөндлөн: 30, 15, 20, 20 мм); 2 дахь хуудаснаас дээд захаас 10 мм-т голлуулан дугаарлана
- 5.15  хавсралтын тэмдэглэл; 5.17  гарын үсэг; 5.24  БАТЛАВ
Сургуулийн бэлгэ тэмдэг, хэвлэмэл хуудас (MNS 5140-3) хамаарахгүй.
"""
from __future__ import annotations

import io
import re
import struct
import zipfile
from datetime import date
from xml.sax.saxutils import escape

SCHOOL = "НИЙСЛЭЛИЙН ЕРӨНХИЙ БОЛОВСРОЛЫН 57 ДУГААР СУРГУУЛЬ"
PLACE = "Улаанбаатар хот"
ORDINALS = ("Нэг", "Хоёр", "Гурав", "Дөрөв", "Тав", "Зургаа")
SECTION_KEYS = ("goal", "activities", "results", "evidence", "next_actions")
CHAPTERS = {
    "report": ("Ерөнхий үндэслэл", "Хэрэгжүүлсэн ажил", "Хүрсэн үр дүн", "Нотлох баримт", "Дүгнэлт, цаашид авах арга хэмжээ"),
    "plan": ("Зорилго, үндэслэл", "Хийх ажил", "Хүлээгдэж буй үр дүн", "Үндэслэл болгосон материал", "Хяналт, үнэлгээ"),
    "lesson": ("Хичээлийн зорилго", "Хичээлийн явц", "Суралцахуйн зорилт", "Эх материал", "Дараагийн алхам"),
    "meeting": ("СОНССОН нь", "ХЭЛЭЛЦСЭН нь", "Үр дүн", "Хавсаргасан баримт", "ШИЙДВЭРЛЭСЭН нь"),
    "school": ("Ерөнхий үндэслэл", "Хэрэгжүүлсэн ажил", "Хүрсэн үр дүн", "Нотлох баримт", "Дүгнэлт, цаашид авах арга хэмжээ"),
}
NAMES = {"plan": "ТӨЛӨВЛӨГӨӨ", "lesson": "ХИЧЭЭЛИЙН ТӨЛӨВЛӨГӨӨ", "meeting": "ХУРЛЫН ТЭМДЭГЛЭЛ"}
AUTHORED = {"plan": "ТӨЛӨВЛӨГӨӨ БОЛОВСРУУЛСАН:", "lesson": "БОЛОВСРУУЛСАН:", "meeting": "ТЭМДЭГЛЭЛ ХӨТӨЛСӨН:"}
PHOTOS_PER_PAGE = 4
MM = 56.6929  # 1 мм = 56.69 твип
EMU = 36000   # 1 мм = 36000 EMU


# ---------- Монгол хэлний хэлбэр ----------

def ordinal(number: int) -> str:
    """Эгшиг зохицох ёсоор «дугаар / дүгээр»."""
    return f"{number:02d} {'дүгээр' if number % 10 in (1, 4, 9) else 'дугаар'}"


def long_date(day) -> str:
    day = date.fromisoformat(str(day)[:10])
    return f"{day.year} оны {ordinal(day.month)} сарын {day.day:02d}"


def on_day(day) -> str:
    day = date.fromisoformat(str(day)[:10])
    return f"{long_date(day)}-{'ний' if day.day % 10 in (1, 4, 9) else 'ны'} өдөр"


def clean_name(name: str) -> str:
    return re.sub(r"\.\s+", ".", str(name or "").strip())


def safe(value) -> str:
    """XML-д хориотой тэмдэгтийг хасаж, тусгай тэмдэгтийг хөрвүүлнэ."""
    return escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff￾￿]", "", str(value or "")))


def strip_citations(text: str) -> str:
    return re.sub(r"(?:\s*\[\d{1,3}\])+(?=\s*$|[.;,])", "", text)


def chapter_lines(text) -> list[tuple[bool, str]]:
    """(жагсаалтын мөр эсэх, текст)"""
    lines = []
    for raw in str(text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        item = bool(re.match(r"^[–—•\-☐]\s*", line)) or (raw.startswith("   ") and bool(lines))
        line = re.sub(r"^[–—•\-]\s*", "", line)
        line = re.sub(r"^\[\d{1,3}\]\s*", "", line) if item else line
        lines.append((item, strip_citations(line).strip()))
    return [(item, line) for item, line in lines if line]


def image_size(data: bytes) -> tuple[str, int, int] | None:
    """(өргөтгөл, өргөн, өндөр). Word, Excel WEBP дэмждэггүй тул алгасна."""
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) > 24:
        width, height = struct.unpack(">II", data[16:24])
        return ("png", width, height) if width and height else None
    if data.startswith(b"\xff\xd8"):
        position = 2
        while position + 9 < len(data):
            if data[position] != 0xFF:
                position += 1
                continue
            marker = data[position + 1]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack(">HH", data[position + 5:position + 9])
                return ("jpeg", width, height) if width and height else None
            if marker in (0xD8, 0x01, 0xFF) or 0xD0 <= marker <= 0xD7:
                position += 1 if marker == 0xFF else 2
                continue
            position += 2 + struct.unpack(">H", data[position + 2:position + 4])[0]
    return None


def fit(width: int, height: int, box_width: float, box_height: float) -> tuple[float, float]:
    scale = min(box_width / width, box_height / height)
    return width * scale, height * scale


# ---------- Нийтлэг бүтэц ----------

def table_layout(kind: str, rows: list[dict]) -> tuple[list[str], list[int], list[list[str]]]:
    """Гарчиг, баганын өргөн (мм, нийт 165), мөрүүд."""
    if kind == "report":
        heads, widths = ["д/д", "Төлөвлөсөн ажил", "Хугацаа", "Хариуцах эзэн", "Биелэлт", "Холбогдох тэмдэглэл"], [10, 55, 24, 27, 24, 25]
        body = [[str(index), row.get("text", ""), row.get("when", ""), row.get("owner", ""), row.get("done", ""), row.get("match", "")] for index, row in enumerate(rows, 1)]
    else:
        heads, widths = ["д/д", "Хийх ажил", "Хугацаа", "Хамрах хүрээ", "Хариуцах эзэн", "Хүрэх үр дүн"], [10, 48, 22, 24, 25, 36]
        body = [[str(index), row.get("text", ""), row.get("when", ""), row.get("scope", ""), row.get("owner", ""), row.get("result", "")] for index, row in enumerate(rows, 1)]
    return heads, widths, body


def document_name(kind: str, document_type: str) -> str:
    return NAMES.get(kind) or ("ТАЙЛАН" if "тайлан" in document_type.lower() else document_type.upper() or "ТАЙЛАН")


# ---------- Word ----------

def run(text: str, size: float = 12, bold=False, color="") -> str:
    properties = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Times New Roman" w:cs="Times New Roman"/>' + ("<w:b/>" if bold else "") + (f'<w:color w:val="{color}"/>' if color else "") + f'<w:sz w:val="{int(size * 2)}"/><w:szCs w:val="{int(size * 2)}"/><w:lang w:val="mn-MN"/>'
    return f'<w:r><w:rPr>{properties}</w:rPr><w:t xml:space="preserve">{safe(text)}</w:t></w:r>'


def para(text="", align="left", size: float = 12, bold=False, first=0, left=0, line=240, before=0, after=0, keep=False, color="", page_break=False, raw="") -> str:
    properties = ("<w:keepNext/>" if keep else "") + ("<w:pageBreakBefore/>" if page_break else "") + f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>' + f'<w:ind w:left="{left}" w:firstLine="{first}"/>' + f'<w:jc w:val="{align}"/>'
    return f"<w:p><w:pPr>{properties}</w:pPr>{raw or run(text, size, bold, color)}</w:p>"


def cell(content: str, width: float, borders=True, valign="top") -> str:
    edge = "" if borders else "<w:tcBorders>" + "".join(f'<w:{side} w:val="nil"/>' for side in ("top", "left", "bottom", "right")) + "</w:tcBorders>"
    return f'<w:tc><w:tcPr><w:tcW w:w="{int(width * MM)}" w:type="dxa"/>{edge}<w:vAlign w:val="{valign}"/></w:tcPr>{content}</w:tc>'


def grid(widths, rows: list[str], borders=True) -> str:
    lines = "".join(f'<w:{side} w:val="{"single" if borders else "nil"}" w:sz="4" w:space="0" w:color="000000"/>' for side in ("top", "left", "bottom", "right", "insideH", "insideV"))
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{int(sum(widths) * MM)}" w:type="dxa"/><w:tblBorders>{lines}</w:tblBorders><w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:left w:w="70" w:type="dxa"/><w:right w:w="70" w:type="dxa"/></w:tblCellMar></w:tblPr>'
            f'<w:tblGrid>{"".join(f"<w:gridCol w:w=\"{int(width * MM)}\"/>" for width in widths)}</w:tblGrid>{"".join(rows)}</w:tbl>')


def row(cells: list[str], header=False) -> str:
    return f'<w:tr><w:trPr><w:cantSplit/>{"<w:tblHeader/>" if header else ""}</w:trPr>{"".join(cells)}</w:tr>'


def word_table(kind: str, rows: list[dict]) -> str:
    heads, widths, body = table_layout(kind, rows)
    centered = lambda text, size, bold=False: para(text, "center", size, bold)
    # Эхний хуудсанд гарчиг + дугаар, дараагийн хуудсуудад зөвхөн баганын дугаар давтагдана (5.14.2).
    top = grid(widths, [row([cell(centered(text, 10, True), width, valign="center") for text, width in zip(heads, widths)])])
    numbers = row([cell(centered(str(index), 9), width) for index, width in enumerate(widths, 1)], header=True)
    lines = [row([cell(para(text, "center" if column == 0 else "left", 10), width) for column, (text, width) in enumerate(zip(values, widths))]) for values in body]
    seam = '<w:p><w:pPr><w:keepNext/><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/></w:pPr><w:r><w:rPr><w:sz w:val="2"/></w:rPr></w:r></w:p>'
    return top + seam + grid(widths, [numbers, *lines])


def signature(title: str, name: str) -> str:
    widths = [70, 40, 55]
    return grid(widths, [row([cell(para(title.upper(), "center", 12), widths[0], False), cell(para("……………………", "center", 12), widths[1], False), cell(para(clean_name(name).upper() or "……………………", "center", 12), widths[2], False)])], borders=False)


def picture(index: int, relation: str, width_mm: float, height_mm: float, description: str) -> str:
    cx, cy = int(width_mm * EMU), int(height_mm * EMU)
    return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{index}" name="Зураг {index}" descr="{safe(description).replace(chr(34), "&quot;")}"/>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
            f'<pic:nvPicPr><pic:cNvPr id="{index}" name="Зураг {index}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="{relation}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')


def section_properties(restart=False) -> str:
    margin = lambda mm: int(round(mm * MM))
    return (f'<w:sectPr><w:headerReference w:type="default" r:id="rIdHeader"/><w:pgSz w:w="{margin(210)}" w:h="{margin(297)}"/>'
            f'<w:pgMar w:top="{margin(20)}" w:right="{margin(15)}" w:bottom="{margin(20)}" w:left="{margin(30)}" w:header="{margin(10)}" w:footer="{margin(10)}" w:gutter="0"/>'
            f'{"<w:pgNumType w:start=\"1\"/>" if restart else ""}<w:titlePg/></w:sectPr>')


def build_docx(doc: dict) -> bytes:
    """doc: kind, document_type, department, subject, date, content, table, signers, images, demo, project"""
    kind = doc.get("kind") or "report"
    signers = doc.get("signers") or {}
    out = []
    if doc.get("demo"):
        out.append(para("ДЕМО: ЗОХИОМОЛ МЭДЭЭЛЭЛ ОРСОН. БОДИТ БАРИМТ БИШ.", "center", 11, True, color="B00000", after=120))
    if kind in ("plan", "lesson"):
        block = [para("БАТЛАВ", "center"), para((signers.get("approver_title") or "СУРГАЛТЫН МЕНЕЖЕР").upper(), "center"), para(f"………………  {clean_name(signers.get('approver_name')).upper() or '………………………'}", "center"), para("…… оны …… дугаар сарын ……", "center")]
        out.append(grid([75, 90], [row([cell(para(), 75, False), cell("".join(block), 90, False)])], borders=False))
        out.append(para(before=0, after=120))
    out.append(para(SCHOOL, "center", 12, True))
    if doc.get("department"):
        out.append(para(doc["department"].upper(), "center", 12))
    out.append(para(document_name(kind, doc.get("document_type", "")), "center", 14, True, before=240, after=160))
    widths = [62, 48, 55]
    out.append(grid(widths, [row([cell(para(long_date(doc.get("date") or date.today().isoformat())), widths[0], False), cell(para("Дугаар ………", "center"), widths[1], False), cell(para(PLACE, "right"), widths[2], False)])], borders=False))
    out.append(para(doc.get("subject", ""), "left", 12, before=200))
    out.append(para())  # тэргүүгээс бичвэр хүртэл 2 интервал
    content = doc.get("content") or {}
    table = [item for item in doc.get("table") or [] if isinstance(item, dict)]
    chapter = 0
    for key, title in zip(SECTION_KEYS, CHAPTERS.get(kind, CHAPTERS["report"])):
        lines = chapter_lines(content.get(key))
        has_table = key == "activities" and table
        if not lines and not has_table:
            continue
        chapter += 1
        heading = title if kind == "meeting" and title.split()[0].isupper() else f"{ORDINALS[chapter - 1]}.{title}"
        out.append(para(heading, "center", 12, True, line=276, before=160, after=80, keep=True))
        number = 0
        for item, text in lines:
            if item:
                out.append(para(f"– {text}", "both", 12, line=276, left=720))
            else:
                number += 1
                out.append(para(f"{chapter}.{number}.{text}", "both", 12, line=276, first=720))
        if has_table:
            out.append(para("1 дүгээр хүснэгт", "right", 10, before=80, after=40, keep=True))
            out.append(word_table(kind, table))
            out.append(para())
    images = []
    for item in doc.get("images") or []:
        info = image_size(item["data"])
        if info:
            images.append({**item, "info": info})
    if images:
        pages = -(-len(images) // PHOTOS_PER_PAGE)
        out.append(para(f"Хавсралт {pages} хуудастай.", "both", 12, line=276, first=720, before=80))
    out.extend(para() for _ in range(3))  # бичвэрээс гарын үсэг хүртэл 3 интервал
    out.append(para(AUTHORED.get(kind, "ТАЙЛАН БИЧСЭН:"), "left", 12, keep=True))
    out.append(signature(signers.get("author_title") or "БАГШ", signers.get("author_name", "")))
    if kind not in ("plan", "lesson"):
        out.append(para())
        out.append(para("ХЯНАСАН:", "left", 12, keep=True))
        out.append(signature(signers.get("approver_title") or "СУРГАЛТЫН МЕНЕЖЕР", signers.get("approver_name", "")))
    if doc.get("record"):
        out.append(para(doc["record"], "right", 9, before=240))
    media = []
    if images:
        out.append(f"<w:p><w:pPr>{section_properties()}</w:pPr></w:p>")
        for page_start in range(0, len(images), PHOTOS_PER_PAGE):
            page = images[page_start:page_start + PHOTOS_PER_PAGE]
            if page_start == 0:
                out.append(para(f"«{doc.get('subject', '')}» баримт бичгийн хавсралт", "right", 11, left=4600, after=120))
                out.append(para("НОТЛОХ ЗУРАГ", "center", 12, True, after=120))
            rows = []
            for left in range(0, len(page), 2):
                cells = []
                for offset in (0, 1):
                    if left + offset < len(page):
                        item, index = page[left + offset], page_start + left + offset + 1
                        extension, width, height = item["info"]
                        shown = fit(width, height, 76, 62)
                        media.append((f"image{index}.{extension}", item["data"]))
                        text = " ".join(str(item.get("text") or "").split())[:260]
                        body = para(align="center", before=80, raw=picture(index, f"rIdImage{index}", *shown, item.get("caption", ""))) + para(f"{ordinal(index).lstrip('0')} зураг. {str(item.get('caption', ''))[:140]}", "center", 10, before=40)
                        body += para(f"Зураг дээрх бичиг: «{text}»", "both", 9, before=20) if text else ""
                        cells.append(cell(body, 82.5))
                    else:
                        cells.append(cell(para(), 82.5))
                rows.append(row(cells))
            if page_start:
                out.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
            out.append(grid([82.5, 82.5], rows))
        out.append(para())
    namespaces = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"'
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    document = f"{head}<w:document {namespaces}><w:body>{''.join(out)}{section_properties(restart=bool(images))}</w:body></w:document>"
    style = '<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="24"/></w:rPr>'
    field = "".join(f"<w:r>{style}{part}</w:r>" for part in ('<w:fldChar w:fldCharType="begin"/>', '<w:instrText xml:space="preserve"> PAGE </w:instrText>', '<w:fldChar w:fldCharType="separate"/>', "<w:t>2</w:t>", '<w:fldChar w:fldCharType="end"/>'))
    header = f'{head}<w:hdr {namespaces}><w:p><w:pPr><w:jc w:val="center"/></w:pPr>{field}</w:p></w:hdr>'
    office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package = "http://schemas.openxmlformats.org/package/2006"
    relations = f'<Relationship Id="rIdHeader" Type="{office}/header" Target="header1.xml"/>' + "".join(f'<Relationship Id="rIdImage{re.search(r"\d+", name).group()}" Type="{office}/image" Target="media/{name}"/>' for name, _ in media)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", f'{head}<Types xmlns="{package}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="jpeg" ContentType="image/jpeg"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/></Types>')
        archive.writestr("_rels/.rels", f'{head}<Relationships xmlns="{package}/relationships"><Relationship Id="rId1" Type="{office}/officeDocument" Target="word/document.xml"/></Relationships>')
        archive.writestr("word/document.xml", document)
        archive.writestr("word/header1.xml", header)
        archive.writestr("word/_rels/document.xml.rels", f'{head}<Relationships xmlns="{package}/relationships">{relations}</Relationships>')
        for name, data in media:
            archive.writestr(f"word/media/{name}", data)
    return output.getvalue()


# ---------- Excel ----------

# Загварын дугаар: 0 энгийн, 1 гарчиг, 2 бүлэг, 3 бичвэр, 4 хүснэгтийн толгой, 5 баганын дугаар, 6 нүд, 7 голлосон нүд, 8 голлосон бичвэр, 9 улаан тэмдэглэл, 10 баруун
STYLES = ('<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="6">'
          + "".join(f'<font>{"<b/>" if bold else ""}<sz val="{size}"/>{f"<color rgb=\"{color}\"/>" if color else ""}<name val="Times New Roman"/><family val="1"/></font>' for size, bold, color in ((12, 0, ""), (14, 1, ""), (12, 1, ""), (10, 0, ""), (10, 1, ""), (9, 0, "")))
          + '</fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
          '<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border><left style="thin"/><right style="thin"/><top style="thin"/><bottom style="thin"/><diagonal/></border></borders>'
          '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="11">'
          + "".join(f'<xf numFmtId="0" fontId="{font}" fillId="0" borderId="{border}" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="{horizontal}" vertical="{vertical}" wrapText="1"/></xf>' for font, border, horizontal, vertical in ((0, 0, "left", "top"), (1, 0, "center", "center"), (2, 0, "center", "center"), (0, 0, "justify", "top"), (4, 1, "center", "center"), (5, 1, "center", "center"), (3, 1, "left", "top"), (3, 1, "center", "top"), (0, 0, "center", "top"), (2, 0, "center", "center"), (0, 0, "right", "top")))
          + '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')


def column_name(index: int) -> str:
    name = ""
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(65 + rest) + name
    return name


class Sheet:
    def __init__(self, name: str, widths: list[float], landscape=False):
        self.name, self.widths, self.landscape = name, widths, landscape
        self.rows, self.merges, self.images, self.title_row = [], [], [], 0

    def add(self, values: list, styles, height: float = 0, merge=False) -> int:
        number = len(self.rows) + 1
        styles = [styles] * len(self.widths) if isinstance(styles, int) else styles
        values = [*values, *[""] * (len(self.widths) - len(values))]
        cells = []
        for index, (value, style) in enumerate(zip(values, styles), 1):
            reference = f"{column_name(index)}{number}"
            text = safe(str(value)[:32000])
            cells.append(f'<c r="{reference}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>' if text else f'<c r="{reference}" s="{style}"/>')
        if not height:
            # Нэгтгэсэн нүдэнд Excel мөрийн өндрийг өөрөө тохируулдаггүй тул урьдчилан тооцно.
            small = all(style in (4, 5, 6, 7) for style in styles)
            needed = 1
            for index, value in enumerate(values):
                width = sum(self.widths) if merge else self.widths[index]
                per_line = max(4, width * (1.15 if small else 0.92))
                needed = max(needed, sum(max(1, -(-len(part) // int(per_line))) for part in str(value).split("\n")))
                if merge:
                    break
            height = needed * (13.5 if small else 16.5) + 2
        self.rows.append(f'<row r="{number}" ht="{min(409, height):.1f}" customHeight="1">{"".join(cells)}</row>')
        if merge and len(self.widths) > 1:
            self.merges.append(f"A{number}:{column_name(len(self.widths))}{number}")
        return number

    def xml(self, drawing: bool) -> str:
        columns = "".join(f'<col min="{index}" max="{index}" width="{width}" customWidth="1"/>' for index, width in enumerate(self.widths, 1))
        inch = lambda mm: f"{mm / 25.4:.4f}"
        left, right, top, bottom = (20, 20, 30, 15) if self.landscape else (30, 15, 20, 20)
        merges = f'<mergeCells count="{len(self.merges)}">{"".join(f"<mergeCell ref=\"{item}\"/>" for item in self.merges)}</mergeCells>' if self.merges else ""
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                '<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr><sheetViews><sheetView showGridLines="0" workbookViewId="0"/></sheetViews>'
                f'<sheetFormatPr defaultRowHeight="15.75"/><cols>{columns}</cols><sheetData>{"".join(self.rows)}</sheetData>{merges}'
                f'<pageMargins left="{inch(left)}" right="{inch(right)}" top="{inch(top)}" bottom="{inch(bottom)}" header="{inch(10)}" footer="{inch(10)}"/>'
                f'<pageSetup paperSize="9" orientation="{"landscape" if self.landscape else "portrait"}" fitToWidth="1" fitToHeight="0"/>'
                '<headerFooter differentFirst="1"><oddHeader>&amp;C&amp;"Times New Roman,Regular"&amp;12&amp;P</oddHeader></headerFooter>'
                f'{"<drawing r:id=\"rId1\"/>" if drawing else ""}</worksheet>')


def build_xlsx(doc: dict) -> bytes:
    kind = doc.get("kind") or "report"
    signers = doc.get("signers") or {}
    table = [item for item in doc.get("table") or [] if isinstance(item, dict)]
    sheets = []
    main = Sheet("Баримт бичиг", [8, 30, 14, 18, 20, 22], landscape=False)
    if doc.get("demo"):
        main.add(["ДЕМО: ЗОХИОМОЛ МЭДЭЭЛЭЛ ОРСОН. БОДИТ БАРИМТ БИШ."], 9, merge=True)
    if kind in ("plan", "lesson"):
        for text in ("БАТЛАВ", (signers.get("approver_title") or "СУРГАЛТЫН МЕНЕЖЕР").upper(), f"………………  {clean_name(signers.get('approver_name')).upper() or '………………………'}", "…… оны …… дугаар сарын ……"):
            number = main.add(["", "", "", text], [0, 0, 0, 8, 8, 8], height=17)
            main.merges.append(f"D{number}:F{number}")
        main.add([""], 0, height=10)
    main.add([SCHOOL], 2, merge=True)
    if doc.get("department"):
        main.add([doc["department"].upper()], 8, merge=True)
    main.add([document_name(kind, doc.get("document_type", ""))], 1, height=30, merge=True)
    number = main.add([long_date(doc.get("date") or date.today().isoformat()), "", "Дугаар ………", "", PLACE], [0, 0, 8, 8, 10, 10], height=18)
    main.merges.extend([f"A{number}:B{number}", f"C{number}:D{number}", f"E{number}:F{number}"])
    main.add([doc.get("subject", "")], 0, merge=True)
    main.add([""], 0, height=12)
    content = doc.get("content") or {}
    chapter = 0
    for key, title in zip(SECTION_KEYS, CHAPTERS.get(kind, CHAPTERS["report"])):
        lines = chapter_lines(content.get(key))
        has_table = key == "activities" and table
        if not lines and not has_table:
            continue
        chapter += 1
        main.add([title if kind == "meeting" and title.split()[0].isupper() else f"{ORDINALS[chapter - 1]}.{title}"], 2, height=24, merge=True)
        counter = 0
        for item, text in lines:
            if not item:
                counter += 1
            main.add([f"      – {text}" if item else f"      {chapter}.{counter}.{text}"], 3, merge=True)
        if has_table:
            heads, _, body = table_layout(kind, table)
            main.add(["1 дүгээр хүснэгт"], 10, merge=True)
            main.add(heads, 4)
            main.title_row = main.add([str(index) for index in range(1, 7)], 5)
            for values in body:
                main.add(values, [7, 6, 6, 6, 6, 6])
            main.add([""], 0, height=10)
    main.add([""], 0, height=48)
    blocks = [(AUTHORED.get(kind, "ТАЙЛАН БИЧСЭН:"), signers.get("author_title") or "БАГШ", signers.get("author_name", ""))]
    if kind not in ("plan", "lesson"):
        blocks.append(("ХЯНАСАН:", signers.get("approver_title") or "СУРГАЛТЫН МЕНЕЖЕР", signers.get("approver_name", "")))
    for label, title, name in blocks:
        main.add([label], 0, merge=True)
        number = main.add([title.upper(), "", "…………………", "", clean_name(name).upper() or "…………………"], 8, height=34)
        main.merges.extend([f"A{number}:B{number}", f"C{number}:D{number}", f"E{number}:F{number}"])
        main.add([""], 0, height=12)
    sheets.append(main)

    def listing(name: str, heads: list[str], widths: list[float], rows: list[list], landscape=True):
        sheet = Sheet(name, widths, landscape)
        sheet.add([name.upper()], 2, height=24, merge=True)
        sheet.add(heads, 4)
        sheet.title_row = sheet.add([str(index) for index in range(1, len(heads) + 1)], 5)
        for values in rows:
            sheet.add(values, [7, *[6] * (len(heads) - 1)])
        sheets.append(sheet)

    notes = [item for item in doc.get("notes") or [] if isinstance(item, dict)]
    if notes:
        listing("Тэмдэглэлийн бүртгэл", ["д/д", "Огноо", "Төрөл", "Гарчиг", "Агуулга", "Зургийн тоо", "Зураг дээрх бичиг"], [6, 13, 18, 28, 52, 10, 34], [[index, item.get("date", ""), item.get("category", ""), item.get("title", ""), item.get("body", ""), item.get("images", 0), item.get("text", "")] for index, item in enumerate(notes, 1)])
    sources = [item for item in doc.get("sources") or [] if isinstance(item, dict)]
    if sources:
        listing("Үндэслэл болгосон баримт", ["д/д", "Төрөл", "Нэр", "Огноо", "Тайлбар"], [6, 24, 62, 14, 40], [[item.get("n", index), item.get("kind", ""), item.get("title", ""), item.get("date", ""), item.get("note", "") + (" (ДЕМО)" if item.get("demo") else "")] for index, item in enumerate(sources, 1)])
    images = [{**item, "info": image_size(item["data"])} for item in doc.get("images") or []]
    images = [item for item in images if item["info"]]
    if images:
        photos = Sheet("Нотлох зураг", [6, 44, 50])
        photos.add(["НОТЛОХ ЗУРАГ"], 2, height=24, merge=True)
        photos.add(["д/д", "Зураг", "Тайлбар, зураг дээрх бичиг"], 4)
        photos.title_row = photos.add(["1", "2", "3"], 5)
        for index, item in enumerate(images, 1):
            text = " ".join(str(item.get("text") or "").split())
            number = photos.add([index, "", str(item.get("caption", "")) + (f"\nЗураг дээрх бичиг: «{text}»" if text else "")], [7, 6, 6], height=190)
            photos.images.append((index, number, item))
        sheets.append(photos)

    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package = "http://schemas.openxmlformats.org/package/2006"
    main_type = "application/vnd.openxmlformats-officedocument"
    types = [f'<Override PartName="/xl/workbook.xml" ContentType="{main_type}.spreadsheetml.sheet.main+xml"/>', f'<Override PartName="/xl/styles.xml" ContentType="{main_type}.spreadsheetml.styles+xml"/>']
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        names, sheet_tags, relations = [], [], []
        for index, sheet in enumerate(sheets, 1):
            archive.writestr(f"xl/worksheets/sheet{index}.xml", sheet.xml(bool(sheet.images)))
            types.append(f'<Override PartName="/xl/worksheets/sheet{index}.xml" ContentType="{main_type}.spreadsheetml.worksheet+xml"/>')
            sheet_tags.append(f'<sheet name="{safe(sheet.name)}" sheetId="{index}" r:id="rId{index}"/>')
            relations.append(f'<Relationship Id="rId{index}" Type="{office}/worksheet" Target="worksheets/sheet{index}.xml"/>')
            if sheet.title_row:
                names.append(f"<definedName name=\"_xlnm.Print_Titles\" localSheetId=\"{index - 1}\">'{safe(sheet.name)}'!${sheet.title_row}:${sheet.title_row}</definedName>")
            if sheet.images:
                anchors, image_relations = [], []
                for number, row_number, item in sheet.images:
                    extension, width, height = item["info"]
                    shown = fit(width, height, 76, 62)
                    archive.writestr(f"xl/media/image{number}.{extension}", item["data"])
                    image_relations.append(f'<Relationship Id="rId{number}" Type="{office}/image" Target="../media/image{number}.{extension}"/>')
                    anchors.append(f'<xdr:oneCellAnchor><xdr:from><xdr:col>1</xdr:col><xdr:colOff>72000</xdr:colOff><xdr:row>{row_number - 1}</xdr:row><xdr:rowOff>72000</xdr:rowOff></xdr:from><xdr:ext cx="{int(shown[0] * EMU)}" cy="{int(shown[1] * EMU)}"/><xdr:pic><xdr:nvPicPr><xdr:cNvPr id="{number + 1}" name="Зураг {number}"/><xdr:cNvPicPr><a:picLocks noChangeAspect="1"/></xdr:cNvPicPr></xdr:nvPicPr><xdr:blipFill><a:blip r:embed="rId{number}"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill><xdr:spPr><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr></xdr:pic><xdr:clientData/></xdr:oneCellAnchor>')
                archive.writestr("xl/drawings/drawing1.xml", f'{head}<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="{office}">{"".join(anchors)}</xdr:wsDr>')
                archive.writestr("xl/drawings/_rels/drawing1.xml.rels", f'{head}<Relationships xmlns="{package}/relationships">{"".join(image_relations)}</Relationships>')
                archive.writestr(f"xl/worksheets/_rels/sheet{index}.xml.rels", f'{head}<Relationships xmlns="{package}/relationships"><Relationship Id="rId1" Type="{office}/drawing" Target="../drawings/drawing1.xml"/></Relationships>')
                types.append(f'<Override PartName="/xl/drawings/drawing1.xml" ContentType="{main_type}.drawing+xml"/>')
        relations.append(f'<Relationship Id="rIdStyles" Type="{office}/styles" Target="styles.xml"/>')
        defined = f"<definedNames>{''.join(names)}</definedNames>" if names else ""
        archive.writestr("xl/workbook.xml", f'{head}<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{office}"><sheets>{"".join(sheet_tags)}</sheets>{defined}</workbook>')
        archive.writestr("xl/_rels/workbook.xml.rels", f'{head}<Relationships xmlns="{package}/relationships">{"".join(relations)}</Relationships>')
        archive.writestr("xl/styles.xml", head + STYLES)
        archive.writestr("[Content_Types].xml", f'{head}<Types xmlns="{package}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="jpeg" ContentType="image/jpeg"/><Default Extension="png" ContentType="image/png"/>{"".join(types)}</Types>')
        archive.writestr("_rels/.rels", f'{head}<Relationships xmlns="{package}/relationships"><Relationship Id="rId1" Type="{office}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    return output.getvalue()
