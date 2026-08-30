import asyncio
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import aiohttp
from bs4 import BeautifulSoup

from src.models.schemas import (
    AIStartupProduct,
    AIStartupProductRecord,
)


BASE_URL = "https://www.futurepedia.io"

OUTPUT_FILE = Path(
    "data/output/futurepedia_products.jsonl"
)

CATEGORY_URLS = [
    "/ai-tools/ai-agents",
    "/ai-tools/marketing",
    "/ai-tools/productivity",
    "/ai-tools/design-generators",
    "/ai-tools/video-generators",
    "/ai-tools/research-assistant",
    "/ai-tools/image-generators",
    "/ai-tools/text-generators",
    "/ai-tools/video",
    "/ai-tools/art",
    "/ai-tools/audio-generators",
    "/ai-tools/business",
    "/ai-tools/education",
    "/ai-tools/social-media",
]


CATEGORY_SLUGS = {
    "ai-agents",
    "marketing",
    "productivity",
    "design-generators",
    "video-generators",
    "research-assistant",
    "image-generators",
    "text-generators",
    "video",
    "art",
    "audio-generators",
    "business",
    "education",
    "social-media",
}


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 "
        "(KHTML, like Gecko) "
        "Chrome/151.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,"
        "application/xml;q=0.9,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


async def fetch_page(session, url):

    try:

        async with session.get(
            url,
            headers=HEADERS,
            timeout=aiohttp.ClientTimeout(total=30),
        ) as response:

            print(
                f"Futurepedia status: "
                f"{response.status} -> {url}"
            )

            if response.status != 200:
                return None

            return await response.text()

    except (
        aiohttp.ClientError,
        asyncio.TimeoutError,
    ) as exc:

        print(
            f"Failed: {url} -> {exc}"
        )

        return None


def extract_products(html):

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    products = []
    seen_urls = set()

    # -------------------------------------------------
    # Find all links
    # -------------------------------------------------

    for link in soup.find_all(
        "a",
        href=True
    ):

        href = link.get("href", "").strip()

        if not href:
            continue

        # Convert relative URL to absolute URL
        product_url = urljoin(
            BASE_URL,
            href
        )

        # Only Futurepedia URLs
        if not product_url.startswith(
            BASE_URL + "/ai-tools/"
        ):
            continue

        # Remove query parameters/fragments
        product_url = product_url.split("?")[0]
        product_url = product_url.split("#")[0]
        product_url = product_url.rstrip("/")

        # Example:
        # https://www.futurepedia.io/ai-tools/seo
        parts = product_url.split("/")

        if len(parts) != 5:
            continue

        slug = parts[-1].lower()

        # Ignore category pages
        if slug in CATEGORY_SLUGS:
            continue

        # Ignore empty slug
        if not slug:
            continue

        if product_url in seen_urls:
            continue

        # -------------------------------------------------
        # Extract name
        # -------------------------------------------------

        name = link.get_text(
            " ",
            strip=True
        )

        if not name:
            continue

        name = " ".join(
            name.split()
        )

        # Avoid very long navigation text
        if len(name) > 150:
            continue

        # Avoid obvious generic navigation
        ignored_names = {
            "visit",
            "learn more",
            "view",
            "details",
            "add bookmark",
            "get deal",
        }

        if name.lower() in ignored_names:
            continue

        seen_urls.add(product_url)

        products.append(
            (
                name,
                product_url
            )
        )

    return products


async def fetch_futurepedia_category(
    session,
    category_url,
):

    url = urljoin(
        BASE_URL,
        category_url
    )

    html = await fetch_page(
        session,
        url
    )

    if not html:
        return []

    products = extract_products(
        html
    )

    print(
        f"Discovered {len(products)} "
        f"products from {category_url}"
    )

    return products


async def fetch_futurepedia(
    target=1000
):

    all_records = []
    seen_urls = set()

    connector = aiohttp.TCPConnector(
        limit=5
    )

    async with aiohttp.ClientSession(
        connector=connector
    ) as session:

        for category_url in CATEGORY_URLS:

            if len(all_records) >= target:
                break

            products = await fetch_futurepedia_category(
                session,
                category_url
            )

            for name, product_url in products:

                if product_url in seen_urls:
                    continue

                seen_urls.add(
                    product_url
                )

                record = AIStartupProductRecord(
                    content=AIStartupProduct(
                        name=name,
                        description="",
                        website_url=None,
                        category="Artificial Intelligence",
                        source_name="Futurepedia",
                        source_url=product_url,
                        collectedAt=datetime.now(
                            timezone.utc
                        ).isoformat(),
                    )
                )

                all_records.append(
                    record
                )

                if len(all_records) >= target:
                    break

            print(
                f"Futurepedia total so far: "
                f"{len(all_records)}/{target}"
            )

    return all_records[:target]


def save_jsonl(records):

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        for record in records:

            data = record.model_dump(
                mode="json"
            )

            import json

            file.write(
                json.dumps(
                    data,
                    ensure_ascii=False
                )
                + "\n"
            )

async def main():

    TARGET = 1000

    print()
    print("=" * 50)
    print("FUTUREPEDIA AI PRODUCT PIPELINE")
    print("=" * 50)

    print(
        f"Collecting {TARGET} "
        f"Futurepedia products..."
    )

    records = await fetch_futurepedia(
        target=TARGET
    )

    save_jsonl(
        records
    )

    print()
    print("=" * 50)
    print("FUTUREPEDIA REPORT")
    print("=" * 50)

    total_records = len(records)
    unique_urls = len({
        record.content.source_url
        for record in records
        if record.content.source_url
    })

    print(f"Target records: {TARGET}")
    print(f"Total records: {total_records}")
    print(f"Unique URLs: {unique_urls}")
    print(f"Missing names: {sum(1 for r in records if not r.content.name)}")
    print(f"Missing source URLs: {sum(1 for r in records if not r.content.source_url)}")

    if total_records <TARGET:
        print(
            f"Note: Only {total_records} products were discovered "
            f"from the available Futurepedia category pages."
        )

    print(f"Saved to: {OUTPUT_FILE}")
    print("=" * 50)

    print()
    print("Sample records:")

    for record in records[:10]:

        print(
            record.content.name,
            "->",
            record.content.source_url
        )


if __name__ == "__main__":

    asyncio.run(
        main()
    )