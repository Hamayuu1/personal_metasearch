import os
import httpx


def fetch_raw_results(query: str, category: str) -> list:
    searxng_url = os.getenv("SEARXNG_URL", "http://localhost:8080/search")
    params = {
        "q": query,
        "categories": category,
        "format": "json",
    }
    response = httpx.get(searxng_url, params=params, timeout=12.0)
    response.raise_for_status()
    payload = response.json()
    return payload.get("results", [])


async def fetch_raw_results_async(client: httpx.AsyncClient, query: str, category: str = "general") -> list:
    searxng_url = os.getenv("SEARXNG_URL", "http://localhost:8080/search")
    params = {
        "q": query,
        "categories": category,
        "format": "json",
    }
    response = await client.get(searxng_url, params=params, timeout=12.0)
    response.raise_for_status()
    payload = response.json()
    return payload.get("results", [])