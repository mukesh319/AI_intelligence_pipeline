import asyncio
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Iterable

import aiohttp
from bs4 import BeautifulSoup
from src.crawlers.paperswithcode import (find_github_from_paperswithcode,)
from src.models.schemas import ResearchPaperContent, ResearchPaperRecord, Source
from src.utils.http import fetch_text


ARXIV_API = "https://export.arxiv.org/api/query"
ARXIV_ABS = "https://arxiv.org/abs/{arxiv_id}"

GITHUB_RE = re.compile(
    r"https?://(?:www\.)?github\.com/[\w.-]+/[\w.-]+",
    re.IGNORECASE,
)


def _strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_feed(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    results = []

    for entry in root:
        fields = {_strip_ns(child.tag): child.text for child in entry}
        authors = []
        for child in entry:
            if _strip_ns(child.tag) == "author":
                for grandchild in child:
                    if _strip_ns(grandchild.tag) == "name" and grandchild.text:
                        authors.append(grandchild.text.strip())

        links = []
        for child in entry:
            if _strip_ns(child.tag) == "link":
                href = child.attrib.get("href")
                if href:
                    links.append(href)

        results.append(
            {
                "id": fields.get("id"),
                "title": " ".join((fields.get("title") or "").split()),
                "authors": authors,
                "published": fields.get("published"),
                "links": links,
            }
        )
    return results


async def fetch_arxiv_page_github(
    session: aiohttp.ClientSession,
    arxiv_id: str,
    semaphore: asyncio.Semaphore,
) -> str | None:
    html = await fetch_text(
        session,
        ARXIV_ABS.format(arxiv_id=arxiv_id),
        semaphore=semaphore,
    )
    if not html:
        return None

    soup = BeautifulSoup(html, "lxml")
    # Search visible text and hrefs for repository URLs.
    candidates = set(GITHUB_RE.findall(html))
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "github.com/" in href.lower():
            candidates.add(href)

    for url in sorted(candidates):
        cleaned = url.rstrip(").,;\"'")
        if re.match(r"https?://(?:www\.)?github\.com/[^/]+/[^/]+", cleaned):
            return cleaned
    return None


async def fetch_github_stars(
    session: aiohttp.ClientSession,
    github_url: str | None,
    semaphore: asyncio.Semaphore,
    token: str | None = None,
) -> int | None:
    if not github_url:
        return None

    match = re.match(r"https?://(?:www\.)?github\.com/([^/]+)/([^/#?]+)", github_url)
    if not match:
        return None

    owner, repo = match.groups()
    api_url = f"https://api.github.com/repos/{owner}/{repo}"
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    async with semaphore:
        for attempt in range(5):
            try:
                timeout = aiohttp.ClientTimeout(total=30)
                async with session.get(api_url, headers=headers, timeout=timeout) as response:
                    if response.status == 200:
                        data = await response.json()
                        stars = data.get("stargazers_count")
                        return int(stars) if stars is not None else None

                    if response.status in {403, 429, 500, 502, 503, 504}:
                        retry_after = response.headers.get("Retry-After")
                        delay = (
                            min(float(retry_after), 60.0)
                            if retry_after and retry_after.isdigit()
                            else min(2 ** attempt, 30)
                        )
                        await asyncio.sleep(delay)
                        continue

                    return None
            except (aiohttp.ClientError, asyncio.TimeoutError):
                if attempt == 4:
                    return None
                await asyncio.sleep(min(2 ** attempt, 30))

    return None


async def collect_research_papers(
    target: int,
    *,
    concurrency: int = 20,
    batch_size: int = 100,
    github_token: str | None = None,
) -> list[ResearchPaperRecord]:
    records: list[ResearchPaperRecord] = []
    seen_ids: set[str] = set()
    semaphore = asyncio.Semaphore(concurrency)

    connector = aiohttp.TCPConnector(limit=concurrency)
    async with aiohttp.ClientSession(connector=connector) as session:
        start = 0

        while len(records) < target:
            params = {
                "search_query": "cat:cs.AI OR cat:cs.LG OR cat:cs.CL OR cat:cs.CV",
                "start": start,
                "max_results": min(batch_size, target - len(records) + 20),
                "sortBy": "submittedDate",
                "sortOrder": "descending",
            }

            async with semaphore:
                timeout = aiohttp.ClientTimeout(total=60)
                async with session.get(
                    ARXIV_API,
                    params=params,
                    timeout=timeout,
                    headers={"User-Agent": "AI-Intelligence-Pipeline/0.1"},
                ) as response:
                    response.raise_for_status()
                    xml_text = await response.text()

            papers = parse_feed(xml_text)
            

            if not papers:
                break

            ids = []
            for paper in papers:
                arxiv_id = (paper.get("id") or "").rstrip("/").split("/")[-1]
                if arxiv_id and arxiv_id not in seen_ids:
                    seen_ids.add(arxiv_id)
                    ids.append((arxiv_id, paper))

            github_tasks = [
                fetch_arxiv_page_github(session, arxiv_id, semaphore)
                for arxiv_id, _ in ids
            ]
            github_urls = await asyncio.gather(*github_tasks)
            
            # Use Papers with Code as a fallback
            pwc_tasks = []

            for (arxiv_id, paper), github_url in zip(ids, github_urls):
                if github_url is None:
                    pwc_tasks.append(
                        find_github_from_paperswithcode(
                            session,
                            paper["title"],
                            semaphore,
                        )
                    )
                else:
                    pwc_tasks.append(asyncio.sleep(0, result=github_url))

            github_urls = await asyncio.gather(*pwc_tasks)

            star_tasks = [
                fetch_github_stars(session, github_url, semaphore, github_token)
                for github_url in github_urls
            ]
            stars = await asyncio.gather(*star_tasks)

            for (arxiv_id, paper), github_url, star_count in zip(
                ids, github_urls, stars
            ):
                published_raw = paper.get("published")
                if not published_raw:
                    continue

                published = datetime.fromisoformat(
                    published_raw.replace("Z", "+00:00")
                ).astimezone(timezone.utc)

                record = ResearchPaperRecord(
                    source=Source(
                        name="arXiv",
                        url=ARXIV_ABS.format(arxiv_id=arxiv_id),
                    ),
                    content=ResearchPaperContent(
                        title=paper["title"],
                        authors=paper["authors"],
                        paper_url=ARXIV_ABS.format(arxiv_id=arxiv_id),
                        github_url=github_url,
                        github_stars=star_count,
                        published_date=published,
                    ),
                )
                records.append(record)

                # Show collection progress
                print(
                    f"\rCollecting papers: {len(records)}/{target}",
                    end="",
                    flush=True,
                )

                if len(records) >= target:
                    break
            print()
            start += len(papers)

    return records[:target]
