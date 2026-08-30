import asyncio

import aiohttp
from bs4 import BeautifulSoup


PRODUCT_URL = (
    "https://www.producthunt.com/products/cohere-2"
)


async def test_enrichment():

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/151.0 Safari/537.36"
        )
    }

    timeout = aiohttp.ClientTimeout(total=15)

    async with aiohttp.ClientSession(
        headers=headers,
        timeout=timeout
    ) as session:

        try:

            async with session.get(
                PRODUCT_URL
            ) as response:

                print(
                    "Status:",
                    response.status
                )

                html = await response.text()

        except asyncio.TimeoutError:

            print(
                "Request timed out."
            )
            return

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    # Product title
    title_tag = soup.find(
        "meta",
        property="og:title"
    )

    # Product description
    description_tag = soup.find(
        "meta",
        property="og:description"
    )

    # Official website
    website = None

    for link in soup.find_all(
        "a",
        href=True
    ):

        href = link.get("href")

        if href and (
            "producthunt.com" not in href
        ):
            website = href
            break

    print()
    print("========== ENRICHMENT TEST ==========")

    if title_tag:
        print(
            "Title:",
            title_tag.get("content")
        )
    else:
        print("Title: Not found")

    if description_tag:
        print(
            "Description:",
            description_tag.get("content")
        )
    else:
        print(
            "Description: Not found"
        )

    print(
        "Website:",
        website
    )

    print(
        "====================================="
    )


if __name__ == "__main__":

    asyncio.run(
        test_enrichment()
    )