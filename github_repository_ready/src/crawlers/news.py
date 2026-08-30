import asyncio
import csv
import json
import re
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

import aiohttp
import feedparser
from bs4 import BeautifulSoup


OUTPUT_FILE = Path(
    "data/output/news.csv"
)

STATE_FILE = Path(
    "data/state/news_state.json"
)


# ============================================================
# AI KEYWORDS
# ============================================================

AI_KEYWORDS = [
    "ai",
    "artificial intelligence",
    "machine learning",
    "llm",
    "generative ai",
    "genai",
    "deep learning",
    "robotics",
    "chatbot",
    "openai",
    "anthropic",
    "google ai",
    "nvidia",
    "deepmind",
    "claude",
    "chatgpt",
    "gemini",
]


# ============================================================
# NEWS SOURCES
# ============================================================

NEWS_FEEDS = {
    "TechCrunch":
        "https://techcrunch.com/category/artificial-intelligence/feed/",

    "Google":
        "https://blog.google/feed/",

    "The Verge":
        "https://www.theverge.com/rss/index.xml",

    "MIT News":
        "https://news.mit.edu/rss/feed",

    "VentureBeat":
        "https://venturebeat.com/category/ai/feed/",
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


# ============================================================
# DATE PARSING
# ============================================================

def parse_date(value):

    if not value:
        return None

    value = str(value).strip()

    # RFC date
    try:
        date = parsedate_to_datetime(value)

        if date.tzinfo is None:
            date = date.replace(
                tzinfo=timezone.utc
            )

        return date.astimezone(
            timezone.utc
        )

    except Exception:
        pass

    # ISO date
    try:

        normalized = value.replace(
            "Z",
            "+00:00"
        )

        date = datetime.fromisoformat(
            normalized
        )

        if date.tzinfo is None:
            date = date.replace(
                tzinfo=timezone.utc
            )

        return date.astimezone(
            timezone.utc
        )

    except Exception:
        pass

    # Relative dates
    now = datetime.now(
        timezone.utc
    )

    text = value.lower()

    match = re.search(
        r"(\d+)\s*(minute|min|hour|hr|day|week)s?\s*ago",
        text
    )

    if match:

        amount = int(
            match.group(1)
        )

        unit = match.group(2)

        if unit.startswith("minute") or unit == "min":
            return now - timedelta(
                minutes=amount
            )

        if unit.startswith("hour") or unit == "hr":
            return now - timedelta(
                hours=amount
            )

        if unit.startswith("day"):
            return now - timedelta(
                days=amount
            )

        if unit.startswith("week"):
            return now - timedelta(
                weeks=amount
            )

    if "just now" in text:
        return now

    return None


# ============================================================
# LOAD LAST-RUN STATE
# ============================================================

def load_state():

    if not STATE_FILE.exists():
        return {
            "last_run": None,
            "seen_urls": []
        }

    try:

        with STATE_FILE.open(
            "r",
            encoding="utf-8"
        ) as file:

            return json.load(file)

    except Exception:

        return {
            "last_run": None,
            "seen_urls": []
        }


def save_state(
    now,
    urls
):

    STATE_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    data = {
        "last_run": now.isoformat(),
        "seen_urls": list(urls)[-5000:]
    }

    with STATE_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            indent=2
        )


# ============================================================
# AI DETECTION
# ============================================================

def is_ai_news(
    title,
    description
):

    text = (
        f"{title} {description}"
    ).lower()

    return any(
        keyword in text
        for keyword in AI_KEYWORDS
    )


# ============================================================
# CATEGORY
# ============================================================

def detect_category(
    title,
    description
):

    text = (
        f"{title} {description}"
    ).lower()

    if any(
        word in text
        for word in [
            "robot",
            "robotics"
        ]
    ):
        return "Robotics"

    if any(
        word in text
        for word in [
            "llm",
            "language model",
            "generative ai",
            "genai",
            "chatgpt",
            "claude",
            "gemini"
        ]
    ):
        return "Generative AI"

    if any(
        word in text
        for word in [
            "machine learning",
            "deep learning",
            "neural network"
        ]
    ):
        return "Machine Learning"

    if any(
        word in text
        for word in [
            "chip",
            "gpu",
            "nvidia",
            "semiconductor"
        ]
    ):
        return "AI Hardware"

    if any(
        word in text
        for word in [
            "startup",
            "funding",
            "investment",
            "venture"
        ]
    ):
        return "AI Business"

    return "Artificial Intelligence"


# ============================================================
# ENTITY EXTRACTION
# ============================================================

def extract_entities(
    title,
    description
):

    text = (
        f"{title} {description}"
    ).lower()

    entities = []

    known_entities = {
        "OpenAI": [
            "openai",
            "open ai"
        ],
        "Anthropic": [
            "anthropic",
            "claude"
        ],
        "Google": [
            "google",
            "gemini",
            "deepmind"
        ],
        "Microsoft": [
            "microsoft",
            "copilot"
        ],
        "Meta": [
            "meta",
            "llama"
        ],
        "NVIDIA": [
            "nvidia"
        ],
        "Amazon": [
            "amazon",
            "aws"
        ],
        "Apple": [
            "apple"
        ],
        "xAI": [
            "xai",
            "grok"
        ],
    }

    for entity, keywords in known_entities.items():

        if any(
            keyword in text
            for keyword in keywords
        ):

            entities.append(
                entity
            )

    return ", ".join(
        sorted(set(entities))
    )


# ============================================================
# FULL TEXT EXTRACTION
# ============================================================

def extract_full_text(
    html
):

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    # Remove unnecessary elements
    for tag in soup([
        "script",
        "style",
        "noscript",
        "nav",
        "header",
        "footer",
        "aside",
        "form"
    ]):

        tag.decompose()

    # Prefer article
    article = soup.find(
        "article"
    )

    if article:

        paragraphs = article.find_all(
            "p"
        )

    else:

        paragraphs = soup.find_all(
            "p"
        )

    texts = []

    for paragraph in paragraphs:

        text = paragraph.get_text(
            " ",
            strip=True
        )

        if len(text) >= 40:
            texts.append(
                text
            )

    return "\n\n".join(
        texts
    )


# ============================================================
# ARTICLE PAGE FETCH
# ============================================================

async def fetch_article(
    session,
    url
):

    try:

        async with session.get(
            url,
            timeout=aiohttp.ClientTimeout(
                total=20
            )
        ) as response:

            if response.status != 200:
                return "", None

            html = await response.text()

        soup = BeautifulSoup(
            html,
            "html.parser"
        )

        # Try metadata dates
        date_value = None

        date_meta_names = [
            ("meta", {"property": "article:published_time"}),
            ("meta", {"property": "og:published_time"}),
            ("meta", {"name": "pubdate"}),
            ("meta", {"name": "publish_date"}),
            ("meta", {"name": "date"}),
        ]

        for tag_name, attrs in date_meta_names:

            tag = soup.find(
                tag_name,
                attrs=attrs
            )

            if tag:

                candidate = (
                    tag.get("content")
                    or tag.get("datetime")
                )

                date_value = parse_date(
                    candidate
                )

                if date_value:
                    break

        # Try time tag
        if not date_value:

            time_tag = soup.find(
                "time"
            )

            if time_tag:

                candidate = (
                    time_tag.get("datetime")
                    or time_tag.get_text(
                        " ",
                        strip=True
                    )
                )

                date_value = parse_date(
                    candidate
                )

        full_text = extract_full_text(
            html
        )

        return full_text, date_value

    except Exception as exc:

        print(
            f"Article fetch failed: "
            f"{url} -> {exc}"
        )

        return "", None


# ============================================================
# FEED FETCH
# ============================================================

async def fetch_feed(
    session,
    source,
    url
):

    try:

        async with session.get(
            url,
            headers=HEADERS,
            timeout=aiohttp.ClientTimeout(
                total=30
            )
        ) as response:

            print(
                f"{source}: "
                f"HTTP {response.status}"
            )

            if response.status != 200:
                return []

            content = await response.text()

            return parse_feed(
                source,
                content
            )

    except Exception as exc:

        print(
            f"{source} failed: {exc}"
        )

        return []


# ============================================================
# FEED PARSER
# ============================================================

def parse_feed(
    source,
    content
):

    feed = feedparser.parse(
        content
    )

    records = []

    now = datetime.now(
        timezone.utc
    )

    cutoff = (
        now - timedelta(hours=24)
    )

    for entry in feed.entries:

        title = entry.get(
            "title",
            ""
        ).strip()

        summary = entry.get(
            "summary",
            ""
        ).strip()

        url = entry.get(
            "link",
            ""
        ).strip()

        if not url:
            continue

        published = (
            entry.get(
                "published"
            )
            or entry.get(
                "updated"
            )
        )

        published_date = parse_date(
            published
        )

        records.append({
            "source_name": source,
            "source_url": url,
            "title": title,
            "summary": summary,
            "published_date": published_date
        })

    return records


# ============================================================
# COLLECT NEWS
# ============================================================

async def collect_news():

    now = datetime.now(
        timezone.utc
    )

    cutoff = (
        now - timedelta(hours=24)
    )

    state = load_state()

    last_run = parse_date(
        state.get("last_run")
    )

    seen_previous = set(
        state.get(
            "seen_urls",
            []
        )
    )

    connector = aiohttp.TCPConnector(
        limit=10
    )

    async with aiohttp.ClientSession(
        connector=connector,
        headers=HEADERS
    ) as session:

        tasks = [
            fetch_feed(
                session,
                source,
                url
            )
            for source, url
            in NEWS_FEEDS.items()
        ]

        results = await asyncio.gather(
            *tasks
        )

        raw_records = []

        for result in results:
            raw_records.extend(
                result
            )

        final_records = []

        seen_urls = set()

        stats = {
            "discovered": len(raw_records),
            "full_text": 0,
            "fresh": 0,
            "rejected_old": 0,
            "missing_date": 0,
            "heuristic": 0,
            "duplicates": 0
        }

        for record in raw_records:

            url = record[
                "source_url"
            ]

            if url in seen_urls:

                stats[
                    "duplicates"
                ] += 1

                continue

            seen_urls.add(
                url
            )

            title = record[
                "title"
            ]

            summary = record[
                "summary"
            ]

            published_date = record[
                "published_date"
            ]

            # --------------------------------------------
            # Fetch full article
            # --------------------------------------------

            full_text, page_date = await fetch_article(
                session,
                url
            )

            if page_date:
                published_date = page_date

            if full_text:
                stats[
                    "full_text"
                ] += 1

            # --------------------------------------------
            # Missing-date heuristic
            # --------------------------------------------

            if not published_date:

                stats[
                    "missing_date"
                ] += 1

                if (
                    last_run
                    and url not in seen_previous
                ):

                    published_date = now

                    stats[
                        "heuristic"
                    ] += 1

                else:

                    continue

            # --------------------------------------------
            # HARD 24-HOUR RULE
            # --------------------------------------------

            if published_date < cutoff:

                stats[
                    "rejected_old"
                ] += 1

                continue

            if published_date > now:
                continue

            description = (
                full_text
                if full_text
                else summary
            )

            if not is_ai_news(
                title,
                description
            ):
                continue

            category = detect_category(
                title,
                description
            )

            entities = extract_entities(
                title,
                description
            )

            final_records.append({

                "schemaVersion":
                    "1.0",

                "recordType":
                    "NEWS",

                "source_name":
                    record[
                        "source_name"
                    ],

                "source_url":
                    url,

                "title":
                    title,

                "description":
                    description,

                "full_text":
                    full_text,

                "publisher":
                    record[
                        "source_name"
                    ],

                "published_date":
                    published_date.isoformat(),

                "category":
                    category,

                "entities":
                    entities,

                "freshness_hours":
                    round(
                        (
                            now -
                            published_date
                        ).total_seconds()
                        / 3600,
                        2
                    ),

                "collectedAt":
                    now.isoformat()
            })

            stats[
                "fresh"
            ] += 1

    # Sort newest first
    final_records.sort(
        key=lambda x:
            x["published_date"],
        reverse=True
    )

    save_state(
        now,
        seen_urls
    )

    return final_records, stats


# ============================================================
# SAVE CSV
# ============================================================

def save_news(
    records
):

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = [
        "schemaVersion",
        "recordType",
        "source_name",
        "source_url",
        "title",
        "description",
        "full_text",
        "publisher",
        "published_date",
        "category",
        "entities",
        "freshness_hours",
        "collectedAt"
    ]

    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(
            records
        )


# ============================================================
# MAIN
# ============================================================

async def main():

    print("=" * 60)
    print(
        "PHASE II - AI NEWS "
        "HIGH-FIDELITY PIPELINE"
    )
    print("=" * 60)

    records, stats = await collect_news()

    save_news(
        records
    )

    print()
    print("=" * 60)
    print(
        "PHASE II NEWS FRESHNESS REPORT"
    )
    print("=" * 60)

    print(
        f"Sources configured: "
        f"{len(NEWS_FEEDS)}"
    )

    print(
        f"Articles discovered: "
        f"{stats['discovered']}"
    )

    print(
        f"Full-text extracted: "
        f"{stats['full_text']}"
    )

    print(
        f"Fresh <24h: "
        f"{stats['fresh']}"
    )

    print(
        f"Rejected >24h: "
        f"{stats['rejected_old']}"
    )

    print(
        f"Missing dates: "
        f"{stats['missing_date']}"
    )

    print(
        f"Accepted by last-run heuristic: "
        f"{stats['heuristic']}"
    )

    print(
        f"Duplicates removed: "
        f"{stats['duplicates']}"
    )

    print(
        f"Final records: "
        f"{len(records)}"
    )

    print(
        f"Saved to: "
        f"{OUTPUT_FILE}"
    )

    print("=" * 60)


if __name__ == "__main__":

    asyncio.run(
        main()
    )