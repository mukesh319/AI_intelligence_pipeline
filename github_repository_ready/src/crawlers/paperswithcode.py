import re
from urllib.parse import quote

import aiohttp

from src.utils.http import fetch_text


PWC_SEARCH_URL = "https://paperswithcode.com/search?q_meta=&q="

GITHUB_RE = re.compile(
    r"https?://(?:www\.)?github\.com/[\w.-]+/[\w.-]+",
    re.IGNORECASE,
)


async def find_github_from_paperswithcode(
    session: aiohttp.ClientSession,
    title: str,
    semaphore,
) -> str | None:
    """
    Search Papers with Code using the paper title and
    return a GitHub repository if one is exposed on the page.
    """

    query = quote(title)

    url = f"{PWC_SEARCH_URL}{query}"

    html = await fetch_text(
        session,
        url,
        semaphore=semaphore,
    )

    if not html:
        return None

    matches = GITHUB_RE.findall(html)

    for github_url in matches:
        github_url = github_url.rstrip(").,;\"'")

        if re.match(
            r"https?://(?:www\.)?github\.com/[^/]+/[^/]+",
            github_url,
        ):
            return github_url

    return None