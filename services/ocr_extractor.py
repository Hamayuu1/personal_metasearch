import re
from rapidocr_onnxruntime import RapidOCR

_ocr_engine = None


def _get_ocr_engine() -> RapidOCR:
    global _ocr_engine
    if _ocr_engine is None:
        _ocr_engine = RapidOCR()
    return _ocr_engine


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_text_from_image(image_bytes: bytes, min_confidence: float = 0.65) -> dict:
    engine = _get_ocr_engine()
    raw_detections, _ = engine(image_bytes)

    if not raw_detections:
        return {"full_text": "", "queries": []}

    valid_lines = []
    seen_lines = set()

    for detection in raw_detections:
        if len(detection) < 3:
            continue
        text_segment = _normalize_whitespace(str(detection[1]))
        try:
            score = float(detection[2])
        except (TypeError, ValueError):
            score = 0.0

        if score < min_confidence or len(text_segment) < 3:
            continue

        lowered = text_segment.lower()
        if lowered not in seen_lines:
            seen_lines.add(lowered)
            valid_lines.append(text_segment)

    full_text = " ".join(valid_lines)
    words = full_text.split()

    # Hindari memicu pencarian teks jika gambar hanya memuat potongan huruf acak
    if len(words) < 3 and len(full_text) < 15:
        return {"full_text": full_text, "queries": []}

    queries = []
    primary_query = " ".join(words[:14])[:120].strip()
    if primary_query:
        queries.append(primary_query)

    if len(words) > 14:
        secondary_query = " ".join(words[14:28])[:120].strip()
        if secondary_query and secondary_query != primary_query:
            queries.append(secondary_query)

    return {
        "full_text": full_text,
        "queries": queries,
    }