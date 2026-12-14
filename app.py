import asyncio
import base64
import os
from dotenv import load_dotenv
from flask import Flask, render_template, request
import httpx
from services.link_validator import filter_valid_results
from services.ocr_extractor import extract_text_from_image
from services.reverse_image import search_reverse_image
from services.search_client import fetch_raw_results, fetch_raw_results_async

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024


def _interleave_results(result_lists: list[list]) -> list:
    merged = []
    max_len = max((len(lst) for lst in result_lists), default=0)
    for idx in range(max_len):
        for lst in result_lists:
            if idx < len(lst):
                merged.append(lst[idx])
    return merged


async def process_image_search(
    image_bytes: bytes,
    user_hint: str,
    category: str,
    proxy_url: str | None,
) -> tuple[dict, list, int]:
    visual_task = search_reverse_image(image_bytes, proxy_url=proxy_url)
    ocr_task = asyncio.to_thread(extract_text_from_image, image_bytes)

    visual_results, ocr_data = await asyncio.gather(visual_task, ocr_task)

    for item in visual_results:
        item["match_type"] = "Visual"

    text_queries = list(ocr_data.get("queries", []))
    if user_hint and user_hint not in text_queries:
        text_queries.insert(0, user_hint)
        ocr_data["queries"] = text_queries

    ocr_web_results = []
    if text_queries:
        async with httpx.AsyncClient() as local_client:
            search_tasks = [
                fetch_raw_results_async(local_client, q_text, category)
                for q_text in text_queries
            ]
            batches = await asyncio.gather(*search_tasks, return_exceptions=True)

        valid_batches = []
        for batch in batches:
            if isinstance(batch, list):
                for entry in batch:
                    entry["match_type"] = "Teks OCR"
                valid_batches.append(batch)
        ocr_web_results = _interleave_results(valid_batches)

    combined_raw = _interleave_results([visual_results, ocr_web_results])
    raw_count = len(combined_raw)
    valid_results = await filter_valid_results(
        combined_raw,
        category,
        limit=24,
        proxy_url=proxy_url,
    )

    return ocr_data, valid_results, raw_count


@app.route("/", methods=["GET", "POST"])
def index():
    query = request.values.get("q", "").strip()
    category = request.values.get("category", "general")
    if category not in ("general", "images"):
        category = "general"

    proxy_url = os.getenv("OUTBOUND_PROXY", "").strip() or None
    results = []
    stats = {"raw_count": 0, "valid_count": 0}
    ocr_info = None
    uploaded_preview = None
    error_message = None

    uploaded_file = request.files.get("image") if request.method == "POST" else None

    if uploaded_file and uploaded_file.filename:
        mime_type = uploaded_file.mimetype or "image/jpeg"
        if not mime_type.startswith("image/"):
            error_message = "Berkas yang diunggah harus berupa gambar (JPG, PNG, atau WebP)."
        else:
            try:
                image_bytes = uploaded_file.read()
                b64_str = base64.b64encode(image_bytes).decode("utf-8")
                uploaded_preview = f"data:{mime_type};base64,{b64_str}"

                ocr_info, results, raw_count = asyncio.run(
                    process_image_search(image_bytes, query, category, proxy_url)
                )
                stats["raw_count"] = raw_count
                stats["valid_count"] = len(results)
            except Exception as exc:
                error_message = f"Gagal memproses pencarian berbasis gambar: {exc}"

    elif query:
        try:
            raw_results = fetch_raw_results(query, category)
            stats["raw_count"] = len(raw_results)
            results = asyncio.run(filter_valid_results(raw_results, category, proxy_url=proxy_url))
            stats["valid_count"] = len(results)
        except Exception as exc:
            error_message = f"Gagal terhubung ke layanan SearXNG lokal: {exc}"

    return render_template(
        "index.html",
        query=query,
        category=category,
        results=results,
        stats=stats,
        ocr_info=ocr_info,
        uploaded_preview=uploaded_preview,
        error_message=error_message,
    )


if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    app.run(host=host, port=port, debug=True)