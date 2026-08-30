import asyncio
import json
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import aiohttp
from bs4 import BeautifulSoup


INPUT_FILE = Path(
    "data/output/startup_products_enriched.jsonl"
)

OUTPUT_FILE = Path(
    "data/output/startup_products_final.jsonl"
)


def is_valid_external_url(url):
    """Check whether a URL looks like an external website."""

    if not url:
        return False

    try:
        parsed = urlparse(url)

        if parsed.scheme not in ("http", "https"):
            return False

        domain = parsed.netloc.lower()

        if not domain:
            return False

        blocked_domains = (
            "producthunt.com",
            "www.producthunt.com",
            "lu.ma",
            "luma.com",
            "twitter.com",
            "x.com",
            "facebook.com",
            "instagram.com",
            "linkedin.com",
            "youtube.com",
            "youtu.be",
            "tiktok.com",
        )

        if any(
            domain == blocked
            or domain.endswith("." + blocked)
            for blocked in blocked_domains
        ):
            return False

        return True

    except Exception:
        return False

def clean_website_url(url):
    """Remove tracking/query parameters from website URLs."""

    if not url:
        return None

    try:
        parsed = urlparse(url)

        cleaned = urlunparse((
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            "",
            "",
            ""
        ))

        return cleaned.rstrip("/")

    except Exception:
        return url


async def resolve_website(session, record):

    source_url = record["content"]["source_url"]
    name = record["content"]["name"]

    try:

        async with session.get(
            source_url,
            allow_redirects=True
        ) as response:

            if response.status != 200:
                print(
                    f"Skipped {name}: "
                    f"HTTP {response.status}"
                )
                return record

            html = await response.text()

        soup = BeautifulSoup(
            html,
            "html.parser"
        )

        candidates = []

        # Look for canonical external links
        for link in soup.find_all(
            "a",
            href=True
        ):

            href = link.get("href")

            if is_valid_external_url(href):
                candidates.append(href)

        # Remove duplicates while preserving order
        candidates = list(
            dict.fromkeys(candidates)
        )

        website = None

        # Look for links that are likely to be the
        # official product website.
        preferred_words = (
            "website",
            "visit website",
            "visit site",
            "official website",
            "try it",
            "visit",
        )

        for link in soup.find_all(
            "a",
            href=True
        ):

            href = link.get("href")

            if not is_valid_external_url(href):
                continue

            link_text = link.get_text(
                " ",
                strip=True
            ).lower()

            if any(
                word in link_text
                for word in preferred_words
            ):
                website = clean_website_url(href)
                break


        if website:

            record["content"][
                "website_url"
            ] = website

            print(
                f"Website found: "
                f"{name} -> {website}"
            )

        else:

            record["content"][
                "website_url"
            ] = None

            print(
                f"Website not verified: "
                f"{name}"
            )

        return record

    except asyncio.TimeoutError:

        print(
            f"Timeout: {name}"
        )

        return record

    except Exception as error:

        print(
            f"Error: {name} -> {error}"
        )

        return record


async def main():

    records = []

    with open(
        INPUT_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        for line in file:

            if line.strip():

                records.append(
                    json.loads(line)
                )

    print(
        f"Loaded {len(records)} enriched records"
    )

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/151.0 Safari/537.36"
        )
    }

    timeout = aiohttp.ClientTimeout(
        total=15
    )

    connector = aiohttp.TCPConnector(
        limit=5
    )

    async with aiohttp.ClientSession(
        headers=headers,
        timeout=timeout,
        connector=connector
    ) as session:

        tasks = [
            resolve_website(
                session,
                record
            )
            for record in records
        ]

        final_records = await asyncio.gather(
            *tasks
        )

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        for record in final_records:

            file.write(
                json.dumps(
                    record,
                    ensure_ascii=False
                )
                + "\n"
            )

    websites = sum(
        1
        for record in final_records
        if record["content"].get(
            "website_url"
        )
    )

    print()
    print(
        "========== WEBSITE REPORT =========="
    )

    print(
        f"total_records: "
        f"{len(final_records)}"
    )

    print(
        f"records_with_website: "
        f"{websites}"
    )

    print(
        f"records_without_website: "
        f"{len(final_records) - websites}"
    )

    print(
        "===================================="
    )

    print()
    print(
        f"Saved final data to "
        f"{OUTPUT_FILE}"
    )


if __name__ == "__main__":

    asyncio.run(main())