import asyncio
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse
import json
from pathlib import Path

import aiohttp
from bs4 import BeautifulSoup

from src.models.schemas import (
    AIStartupProduct,
    AIStartupProductRecord,
)


BASE_URL = "https://www.producthunt.com"

TOPIC_URLS = [
    "https://www.producthunt.com/topics/artificial-intelligence",
    "https://www.producthunt.com/topics/machine-learning",
    "https://www.producthunt.com/topics/developer-tools",
    "https://www.producthunt.com/topics/productivity",
    "https://www.producthunt.com/topics/design-tools",
    "https://www.producthunt.com/topics/marketing",
    "https://www.producthunt.com/topics/saas",
    "https://www.producthunt.com/topics/automation",
    "https://www.producthunt.com/topics/no-code",
    "https://www.producthunt.com/topics/low-code",
    "https://www.producthunt.com/topics/business-tools",
    "https://www.producthunt.com/topics/project-management",
    "https://www.producthunt.com/topics/social-media",
    "https://www.producthunt.com/topics/video",
    "https://www.producthunt.com/topics/audio",
    "https://www.producthunt.com/topics/design",
    "https://www.producthunt.com/topics/web-development",
    "https://www.producthunt.com/topics/mobile-apps",
    "https://www.producthunt.com/topics/e-commerce",
]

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


def make_page_url(base_url, page):
    """
    Add/update ?page=N while preserving the original URL.
    """

    parsed = urlparse(base_url)

    query = parse_qs(
        parsed.query,
        keep_blank_values=True
    )

    query["page"] = [str(page)]

    new_query = urlencode(
        query,
        doseq=True
    )

    return urlunparse(
        (
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            parsed.fragment,
        )
    )


def extract_products(html):
    """
    Extract Product Hunt product pages.
    """

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    products = []
    local_seen = set()

    for link in soup.find_all(
        "a",
        href=True
    ):

        href = link.get(
            "href",
            ""
        ).strip()

        if not href:
            continue

        # Only product pages
        if not href.startswith(
            "/products/"
        ):
            continue

        # Ignore reviews
        if "/reviews" in href:
            continue

        # Remove query/fragment
        href = href.split("?")[0]
        href = href.split("#")[0]
        href = href.rstrip("/")

        parts = href.split("/")

        # /products/product-name
        if len(parts) != 3:
            continue

        product_url = urljoin(
            BASE_URL,
            href
        )

        product_url = (
            product_url
            .split("?")[0]
            .split("#")[0]
            .rstrip("/")
        )

        if product_url in local_seen:
            continue

        slug = product_url.split("/")[-1]

        if not slug:
            continue

        # Convert slug to readable name
        name = (
            slug
            .replace("-", " ")
            .replace("_", " ")
            .title()
        )

        if not name:
            continue

        # Ignore obvious non-product paths
        ignored = {
            "products",
            "reviews",
        }

        if name.lower() in ignored:
            continue

        local_seen.add(product_url)

        products.append(
            (
                name,
                product_url
            )
        )

    return products


async def fetch_page(
    session,
    url,
):
    """
    Download one Product Hunt page.
    """

    try:

        async with session.get(
            url,
            timeout=aiohttp.ClientTimeout(
                total=30
            ),
        ) as response:

            print(
                f"Product Hunt status: "
                f"{response.status} -> {url}"
            )

            if response.status != 200:
                return []

            html = await response.text()

            return extract_products(
                html
            )

    except (
        aiohttp.ClientError,
        asyncio.TimeoutError,
    ) as exc:

        print(
            f"Product Hunt failed: "
            f"{url} -> {exc}"
        )

        return []


async def fetch_product_hunt(
    target=1000,
    max_pages_per_topic=20,
):
    """
    Collect up to target unique Product Hunt products.

    It cycles through multiple AI/product-related topics
    and multiple pages within each topic.
    """

    records = []
    seen_urls = set()

    connector = aiohttp.TCPConnector(
        limit=5
    )

    async with aiohttp.ClientSession(
        headers=HEADERS,
        connector=connector,
    ) as session:

        for topic_url in TOPIC_URLS:

            if len(records) >= target:
                break

            print()
            print(
                "=" * 60
            )

            print(
                f"TOPIC: {topic_url}"
            )

            print(
                "=" * 60
            )

            empty_pages = 0

            for page in range(
                1,
                max_pages_per_topic + 1
            ):

                if len(records) >= target:
                    break

                page_url = make_page_url(
                    topic_url,
                    page
                )

                products = await fetch_page(
                    session,
                    page_url
                )

                print(
                    f"Page {page}: "
                    f"{len(products)} products"
                )

                if not products:

                    empty_pages += 1

                    # Stop this topic if several
                    # consecutive pages contain nothing.
                    if empty_pages >= 2:
                        break

                    continue

                empty_pages = 0

                new_products = 0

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
                            category=(
                                "Artificial Intelligence"
                            ),
                            source_name="Product Hunt",
                            source_url=product_url,
                            collectedAt=(
                                datetime.now(
                                    timezone.utc
                                ).isoformat()
                            ),
                        )
                    )

                    records.append(
                        record
                    )

                    new_products += 1

                    if len(records) >= target:
                        break

                print(
                    f"New unique products: "
                    f"{new_products}"
                )

                print(
                    f"Product Hunt total: "
                    f"{len(records)}/{target}"
                )

                # If a page contains products but
                # contributes no new URLs, further
                # pagination is unlikely to help.
                if new_products == 0:
                    break

                # Small delay to avoid hammering the site
                await asyncio.sleep(1)

    return records[:target]


async def main():

    target = 1000

    output_file = Path(
        "data/output/product_hunt_products.jsonl"
    )

    print("=" * 60)
    print("PRODUCT HUNT AI PRODUCT PIPELINE")
    print("=" * 60)

    print(
        f"Target: {target} unique products"
    )

    records = await fetch_product_hunt(
        target=target,
        max_pages_per_topic=20,
    )

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with output_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        for record in records:

            data = record.model_dump(
                mode="json"
            )

            file.write(
                json.dumps(
                    data,
                    ensure_ascii=False
                )
                + "\n"
            )

    print()
    print("=" * 60)
    print("PRODUCT HUNT REPORT")
    print("=" * 60)

    unique_urls = len({
        str(record.content.source_url)
        for record in records
        if record.content.source_url
    })

    print(
        f"Target records: {target}"
    )

    print(
        f"Total records: {len(records)}"
    )

    print(
        f"Unique URLs: {unique_urls}"
    )

    print(
        f"Missing names: "
        f"{sum(1 for r in records if not r.content.name)}"
    )

    print(
        f"Missing URLs: "
        f"{sum(1 for r in records if not r.content.source_url)}"
    )

    print()

    if len(records) >= target:

        print(
            "SUCCESS: Target of 1,000 "
            "unique products reached."
        )

    print(
        f"Saved to: {output_file}"
    )


if __name__ == "__main__":

    asyncio.run(main())


if __name__ == "__main__":

    asyncio.run(
        main()
    )