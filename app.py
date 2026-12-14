import asyncio
import os
from dotenv import load_dotenv
from flask import Flask, render_template, request
from services.link_validator import filter_valid_results
from services.search_client import fetch_raw_results

load_dotenv()

app = Flask(__name__)


@app.route("/", methods=["GET"])
def index():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "general")
    if category not in ("general", "images"):
        category = "general"

    results = []
    stats = {"raw_count": 0, "valid_count": 0}
    error_message = None

    if query:
        try:
            raw_results = fetch_raw_results(query, category)
            stats["raw_count"] = len(raw_results)
            results = asyncio.run(filter_valid_results(raw_results, category))
            stats["valid_count"] = len(results)
        except Exception as exc:
            error_message = f"Gagal terhubung ke layanan SearXNG lokal: {exc}"

    return render_template(
        "index.html",
        query=query,
        category=category,
        results=results,
        stats=stats,
        error_message=error_message,
    )


if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    app.run(host=host, port=port, debug=True)