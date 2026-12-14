import asyncio
from PicImageSearch import Bing, Network, Yandex


async def _query_yandex(client: Network, image_bytes: bytes) -> list[dict]:
    yandex = Yandex(client=client)
    resp = await yandex.search(file=image_bytes)
    items = []
    for entry in getattr(resp, "raw", []) or []:
        url = getattr(entry, "url", "") or ""
        if not url:
            continue
        title = getattr(entry, "title", "") or url
        content = getattr(entry, "content", "") or getattr(entry, "source", "") or "Kecocokan visual Yandex"
        thumbnail = getattr(entry, "thumbnail", "") or ""
        items.append(
            {
                "title": title,
                "url": url,
                "content": content,
                "engine": "yandex visual",
                "img_src": thumbnail,
            }
        )
    return items


async def _query_bing(client: Network, image_bytes: bytes) -> list[dict]:
    bing = Bing(client=client)
    resp = await bing.search(file=image_bytes)
    raw_entries = []
    raw_entries.extend(getattr(resp, "pages_including", []) or [])
    raw_entries.extend(getattr(resp, "visual_search", []) or [])

    items = []
    for entry in raw_entries:
        url = getattr(entry, "url", "") or ""
        if not url:
            continue
        title = getattr(entry, "name", "") or getattr(entry, "title", "") or url
        snippet = getattr(entry, "host_page_display_url", "") or "Kecocokan visual Bing"
        thumbnail = getattr(entry, "thumbnail", "") or ""
        items.append(
            {
                "title": title,
                "url": url,
                "content": snippet,
                "engine": "bing visual",
                "img_src": thumbnail,
            }
        )
    return items


async def search_reverse_image(image_bytes: bytes, proxy_url: str | None = None) -> list[dict]:
    network_kwargs = {"timeout": 20.0}
    if proxy_url:
        network_kwargs["proxies"] = proxy_url

    async with Network(**network_kwargs) as client:
        results = await asyncio.gather(
            _query_yandex(client, image_bytes),
            _query_bing(client, image_bytes),
            return_exceptions=True,
        )

    merged = []
    for batch in results:
        if isinstance(batch, list):
            merged.extend(batch)
    return merged