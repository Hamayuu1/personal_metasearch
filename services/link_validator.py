import asyncio
import os
from urllib.parse import urlparse
import httpx

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )
}


def is_valid_url_structure(url: str) -> bool:
    if not url:
        return False
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


async def verify_single_link(client: httpx.AsyncClient, url: str) -> bool:
    if not is_valid_url_structure(url):
        return False

    try:
        response = await client.head(url, follow_redirects=True)
        if 200 <= response.status_code < 400:
            return True

        async with client.stream("GET", url, follow_redirects=True) as get_resp:
            return 200 <= get_resp.status_code < 400
    except Exception:
        return False


async def filter_valid_results(
    raw_results: list,
    category: str,
    limit: int = 24,
    proxy_url: str | None = None,
) -> list:
    seen_urls = set()
    candidates = []

    for item in raw_results:
        target_url = item.get("img_src") if category == "images" else item.get("url")
        page_url = item.get("url", "")

        if not target_url or target_url in seen_urls:
            continue
        if category == "images" and not is_valid_url_structure(page_url):
            continue

        seen_urls.add(target_url)
        candidates.append((item, target_url))

    candidates = candidates[:limit]
    timeout = httpx.Timeout(5.0, connect=3.5)
    active_proxy = proxy_url if proxy_url is not None else (os.getenv("OUTBOUND_PROXY", "").strip() or None)

    async with httpx.AsyncClient(
        headers=DEFAULT_HEADERS,
        timeout=timeout,
        verify=False,
        proxies=active_proxy,
    ) as client:
        tasks = [verify_single_link(client, url) for _, url in candidates]
        statuses = await asyncio.gather(*tasks)

    return [item for (item, _), is_ok in zip(candidates, statuses) if is_ok]