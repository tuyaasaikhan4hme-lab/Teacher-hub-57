"""Зураг доторх бичгийг уншигч. setup_ocr.bat-аар үүсгэсэн тусдаа Python орчинд ажиллана.

Оролт (stdin): [{"id": "...", "data": "<base64>"}]   Гаралт (stdout): {"id": {"text": "...", "ok": true}}
Загвар нь компьютер дээр ажиллана, зураг гадагш явахгүй.
"""
import base64
import io
import json
import logging
import sys

MIN_SCORE = 0.75


def main() -> None:
    logging.disable(logging.CRITICAL)
    output, sys.stdout = sys.stdout, sys.stderr  # сангийн мэдэгдэл JSON гаралттай холилдохгүй
    import numpy
    from PIL import Image, ImageOps
    from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR

    engine = RapidOCR(params={"Rec.lang_type": LangRec.CYRILLIC, "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.model_type": ModelType.MOBILE})
    results = {}
    for item in json.loads(sys.stdin.read() or "[]"):
        try:
            Image.MAX_IMAGE_PIXELS = 60_000_000
            image = ImageOps.exif_transpose(Image.open(io.BytesIO(base64.b64decode(item["data"])))).convert("RGB")
            found = engine(numpy.asarray(image)[:, :, ::-1])
            lines = [text.strip() for text, score in zip(found.txts or [], found.scores or []) if float(score) >= MIN_SCORE and len(text.strip()) > 1]
            unique = list(dict.fromkeys(lines))
            results[item["id"]] = {"ok": True, "text": "\n".join(unique)[:3000]}
        except Exception as error:  # нэг зураг эвдэрсэн ч бусдыг уншина
            results[item["id"]] = {"ok": False, "text": "", "error": str(error)[:200]}
    output.write(json.dumps(results, ensure_ascii=True))
    output.flush()


if __name__ == "__main__":
    main()
