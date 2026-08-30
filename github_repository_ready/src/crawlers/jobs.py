import asyncio
import csv
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urljoin

import aiohttp
from bs4 import BeautifulSoup


# ============================================================
# FILES
# ============================================================

OUTPUT_FILE = Path(
    "data/output/jobs.csv"
)

LAST_RUN_FILE = Path(
    "data/output/jobs_last_run.json"
)


# ============================================================
# HEADERS
# ============================================================

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 "
        "(KHTML, like Gecko) "
        "Chrome/151.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "*/*",
}


# ============================================================
# 5 AI JOB SOURCES
# ============================================================

JOB_SOURCES = {
    "Remotive": {
        "url": (
            "https://remotive.com/api/remote-jobs"
            "?search=artificial%20intelligence"
        ),
        "type": "remotive_api",
    },

    "Arbeitnow": {
        "url": (
            "https://www.arbeitnow.com/api/job-board-api"
        ),
        "type": "arbeitnow_api",
    },

    "RemoteOK": {
        "url": (
            "https://remoteok.com/api"
        ),
        "type": "remoteok_api",
    },

    "LinkedIn": {
        "url": (
            "https://www.linkedin.com/jobs/search/"
            "?keywords=artificial%20intelligence"
        ),
        "type": "linkedin",
    },

    "Wellfound": {
        "url": (
            "https://wellfound.com/jobs"
        ),
        "type": "wellfound",
    },
}


# ============================================================
# AI KEYWORDS
# ============================================================

AI_KEYWORDS = [
    "artificial intelligence",
    "machine learning",
    "machine-learning",
    "deep learning",
    "deep-learning",
    "generative ai",
    "genai",
    "large language model",
    "large language models",
    "llm",
    "llms",
    "natural language processing",
    "nlp",
    "computer vision",
    "robotics",
    "ai engineer",
    "ai developer",
    "ai researcher",
    "machine learning engineer",
    "ml engineer",
    "ml developer",
    "data scientist",
    "data science",
]


# ============================================================
# IRRELEVANT JOB TITLES
# ============================================================

IRRELEVANT_KEYWORDS = [
    "sales representative",
    "sales manager",
    "account executive",
    "recruiter",
    "recruitment",
    "accountant",
    "cashier",
    "driver",
    "nurse",
    "chef",
    "customer service",
    "real estate",
]


# ============================================================
# TEXT HELPERS
# ============================================================

def clean_text(value):
    """
    Clean whitespace and safely convert values to strings.
    """

    if not value:
        return ""

    return " ".join(
        str(value).split()
    )


# ============================================================
# AI JOB FILTER
# ============================================================

def is_ai_job(title, description):
    """
    Return True if the job appears to be AI-related
    and is not obviously irrelevant.
    """

    text = (
        f"{title} {description}"
    ).lower()

    has_ai = any(
        keyword in text
        for keyword in AI_KEYWORDS
    )

    title_lower = title.lower()

    irrelevant = any(
        keyword in title_lower
        for keyword in IRRELEVANT_KEYWORDS
    )

    return (
        has_ai
        and not irrelevant
    )


# ============================================================
# DATE PARSING
# ============================================================

def parse_relative_date(value):
    """
    Parse relative dates such as:
    - 5 minutes ago
    - 2 hours ago
    - 3 days ago
    - today
    - yesterday
    """

    if not value:
        return None

    text = clean_text(
        value
    ).lower()

    now = datetime.now(
        timezone.utc
    )

    if (
        "just now" in text
        or text == "now"
    ):
        return now

    # Minutes
    match = re.search(
        r"(\d+)\s*(minute|minutes|min|mins)\s*ago",
        text,
    )

    if match:
        return (
            now
            - timedelta(
                minutes=int(
                    match.group(1)
                )
            )
        )

    # Hours
    match = re.search(
        r"(\d+)\s*(hour|hours|hr|hrs)\s*ago",
        text,
    )

    if match:
        return (
            now
            - timedelta(
                hours=int(
                    match.group(1)
                )
            )
        )

    # Days
    match = re.search(
        r"(\d+)\s*(day|days)\s*ago",
        text,
    )

    if match:
        return (
            now
            - timedelta(
                days=int(
                    match.group(1)
                )
            )
        )

    if "today" in text:
        return now

    if "yesterday" in text:
        return (
            now
            - timedelta(
                days=1
            )
        )

    return None


def parse_date(value):
    """
    Convert different date formats into UTC datetime.
    """

    if not value:
        return None

    if isinstance(
        value,
        datetime
    ):

        if value.tzinfo is None:
            return value.replace(
                tzinfo=timezone.utc
            )

        return value.astimezone(
            timezone.utc
        )

    text = clean_text(
        value
    )

    relative = parse_relative_date(
        text
    )

    if relative:
        return relative

    # ISO / RFC-style timestamps
    try:

        normalized = text.replace(
            "Z",
            "+00:00"
        )

        result = datetime.fromisoformat(
            normalized
        )

        if result.tzinfo is None:
            result = result.replace(
                tzinfo=timezone.utc
            )

        return result.astimezone(
            timezone.utc
        )

    except Exception:
        pass

    # Common date formats
    formats = [
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%B %d, %Y",
        "%b %d, %Y",
        "%d %B %Y",
        "%d %b %Y",
    ]

    for fmt in formats:

        try:

            return datetime.strptime(
                text,
                fmt
            ).replace(
                tzinfo=timezone.utc
            )

        except Exception:
            continue

    # Search date inside larger text
    match = re.search(
        r"\d{4}-\d{2}-\d{2}",
        text
    )

    if match:

        try:

            return datetime.strptime(
                match.group(0),
                "%Y-%m-%d"
            ).replace(
                tzinfo=timezone.utc
            )

        except Exception:
            pass

    return None


# ============================================================
# DATE FROM HTML
# ============================================================

def extract_html_date(soup):
    """
    Try JSON-LD, meta tags and <time> tags.
    """

    # --------------------------------------------------------
    # JSON-LD
    # --------------------------------------------------------

    for script in soup.find_all(
        "script",
        type="application/ld+json"
    ):

        try:

            raw = (
                script.string
                or script.get_text()
            )

            data = json.loads(
                raw
            )

            objects = (
                data
                if isinstance(
                    data,
                    list
                )
                else [data]
            )

            for obj in objects:

                if not isinstance(
                    obj,
                    dict
                ):
                    continue

                for key in [
                    "datePosted",
                    "datePublished",
                    "dateCreated",
                    "uploadDate",
                ]:

                    value = obj.get(
                        key
                    )

                    parsed = parse_date(
                        value
                    )

                    if parsed:
                        return parsed

        except Exception:
            continue

    # --------------------------------------------------------
    # Meta tags
    # --------------------------------------------------------

    meta_names = [
        "article:published_time",
        "date",
        "publish-date",
        "pubdate",
        "datePublished",
        "datePosted",
    ]

    for name in meta_names:

        tag = soup.find(
            "meta",
            attrs={
                "property": name
            }
        )

        if not tag:

            tag = soup.find(
                "meta",
                attrs={
                    "name": name
                }
            )

        if tag:

            parsed = parse_date(
                tag.get(
                    "content"
                )
            )

            if parsed:
                return parsed

    # --------------------------------------------------------
    # <time datetime="">
    # --------------------------------------------------------

    for tag in soup.find_all(
        "time"
    ):

        value = (
            tag.get("datetime")
            or tag.get_text(
                " ",
                strip=True
            )
        )

        parsed = parse_date(
            value
        )

        if parsed:
            return parsed

    return None


# ============================================================
# WORK MODE
# ============================================================

def normalize_work_mode(text):
    """
    Normalize work arrangement.
    """

    text = clean_text(
        text
    ).lower()

    if "hybrid" in text:
        return "Hybrid"

    if "remote" in text:
        return "Remote"

    if (
        "on-site" in text
        or "onsite" in text
        or "on site" in text
    ):
        return "Onsite"

    return "Unknown"


# ============================================================
# GENERIC HTML JOB EXTRACTION
# ============================================================

def extract_html_jobs(
    html,
    source,
    base_url,
):
    """
    Generic extraction for HTML sources such as
    LinkedIn and Wellfound.

    Note:
    These websites may block automated requests.
    """

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    jobs = []

    for link in soup.find_all(
        "a",
        href=True
    ):

        title = clean_text(
            link.get_text(
                " ",
                strip=True
            )
        )

        href = link.get(
            "href",
            ""
        ).strip()

        if not title:
            continue

        if not href:
            continue

        if len(title) < 5:
            continue

        if len(title) > 180:
            continue

        parent = link.parent

        parent_text = clean_text(
            parent.get_text(
                " ",
                strip=True
            )
            if parent
            else ""
        )

        if not is_ai_job(
            title,
            parent_text
        ):
            continue

        job_url = urljoin(
            base_url,
            href
        )

        published_date = (
            extract_html_date(
                parent
            )
            if parent
            else None
        )

        jobs.append({
            "schemaVersion": "1.0",
            "recordType": "JOB",
            "source_name": source,
            "source_url": job_url,
            "title": title,
            "company": "",
            "location": "",
            "work_mode": normalize_work_mode(
                parent_text
            ),
            "description": parent_text,
            "published_date": (
                published_date.isoformat()
                if published_date
                else ""
            ),
            "collectedAt": datetime.now(
                timezone.utc
            ).isoformat(),
        })

    return jobs


# ============================================================
# REMOTIVE API
# ============================================================

def extract_remotive_jobs(
    data,
    source,
):

    jobs = []

    if not isinstance(
        data,
        dict
    ):
        return jobs

    for item in data.get(
        "jobs",
        []
    ):

        if not isinstance(
            item,
            dict
        ):
            continue

        title = clean_text(
            item.get(
                "title",
                ""
            )
        )

        description = clean_text(
            item.get(
                "description",
                ""
            )
        )

        if not is_ai_job(
            title,
            description
        ):
            continue

        published = parse_date(
            item.get(
                "publication_date",
                ""
            )
        )

        jobs.append({
            "schemaVersion": "1.0",
            "recordType": "JOB",
            "source_name": source,
            "source_url": item.get(
                "url",
                ""
            ),
            "title": title,
            "company": clean_text(
                item.get(
                    "company_name",
                    ""
                )
            ),
            "location": clean_text(
                item.get(
                    "candidate_required_location",
                    ""
                )
            ),
            "work_mode": normalize_work_mode(
                f"{item.get('job_type', '')} "
                f"{item.get('candidate_required_location', '')}"
            ),
            "description": description,
            "published_date": (
                published.isoformat()
                if published
                else ""
            ),
            "collectedAt": datetime.now(
                timezone.utc
            ).isoformat(),
        })

    return jobs


# ============================================================
# ARBEITNOW API
# ============================================================

def extract_arbeitnow_jobs(
    data,
    source,
):

    jobs = []

    if not isinstance(
        data,
        dict
    ):
        return jobs

    for item in data.get(
        "data",
        []
    ):

        if not isinstance(
            item,
            dict
        ):
            continue

        title = clean_text(
            item.get(
                "title",
                ""
            )
        )

        description = clean_text(
            item.get(
                "description",
                ""
            )
        )

        if not is_ai_job(
            title,
            description
        ):
            continue

        published = parse_date(
            item.get(
                "created",
                ""
            )
        )

        jobs.append({
            "schemaVersion": "1.0",
            "recordType": "JOB",
            "source_name": source,
            "source_url": item.get(
                "url",
                ""
            ),
            "title": title,
            "company": clean_text(
                item.get(
                    "company_name",
                    ""
                )
            ),
            "location": clean_text(
                item.get(
                    "location",
                    ""
                )
            ),
            "work_mode": (
                "Remote"
                if item.get(
                    "remote",
                    False
                )
                else "Unknown"
            ),
            "description": description,
            "published_date": (
                published.isoformat()
                if published
                else ""
            ),
            "collectedAt": datetime.now(
                timezone.utc
            ).isoformat(),
        })

    return jobs


# ============================================================
# REMOTEOK API
# ============================================================

def extract_remoteok_jobs(
    data,
    source,
):

    jobs = []

    if not isinstance(
        data,
        list
    ):
        return jobs

    for item in data:

        if not isinstance(
            item,
            dict
        ):
            continue

        title = clean_text(
            item.get(
                "position",
                ""
            )
        )

        description = clean_text(
            item.get(
                "description",
                ""
            )
        )

        if not is_ai_job(
            title,
            description
        ):
            continue

        published = parse_date(
            item.get(
                "date",
                ""
            )
        )

        jobs.append({
            "schemaVersion": "1.0",
            "recordType": "JOB",
            "source_name": source,
            "source_url": item.get(
                "url",
                ""
            ),
            "title": title,
            "company": clean_text(
                item.get(
                    "company",
                    ""
                )
            ),
            "location": clean_text(
                item.get(
                    "location",
                    ""
                )
            ),
            "work_mode": "Remote",
            "description": description,
            "published_date": (
                published.isoformat()
                if published
                else ""
            ),
            "collectedAt": datetime.now(
                timezone.utc
            ).isoformat(),
        })

    return jobs


# ============================================================
# FETCH SOURCE
# ============================================================

async def fetch_source(
    session,
    source,
    config,
):

    url = config["url"]
    source_type = config["type"]

    try:

        async with session.get(
            url,
            timeout=aiohttp.ClientTimeout(
                total=30
            ),
        ) as response:

            print(
                f"{source}: HTTP "
                f"{response.status}"
            )

            if response.status != 200:
                return []

            text = await response.text()

            # ------------------------------------------------
            # Remotive
            # ------------------------------------------------

            if source_type == "remotive_api":

                try:

                    data = json.loads(
                        text
                    )

                    jobs = extract_remotive_jobs(
                        data,
                        source
                    )

                except Exception as exc:

                    print(
                        f"{source} JSON error: "
                        f"{exc}"
                    )

                    jobs = []

            # ------------------------------------------------
            # Arbeitnow
            # ------------------------------------------------

            elif source_type == "arbeitnow_api":

                try:

                    data = json.loads(
                        text
                    )

                    jobs = extract_arbeitnow_jobs(
                        data,
                        source
                    )

                except Exception as exc:

                    print(
                        f"{source} JSON error: "
                        f"{exc}"
                    )

                    jobs = []

            # ------------------------------------------------
            # RemoteOK
            # ------------------------------------------------

            elif source_type == "remoteok_api":

                try:

                    data = json.loads(
                        text
                    )

                    jobs = extract_remoteok_jobs(
                        data,
                        source
                    )

                except Exception as exc:

                    print(
                        f"{source} JSON error: "
                        f"{exc}"
                    )

                    jobs = []

            # ------------------------------------------------
            # HTML sources
            # ------------------------------------------------

            else:

                jobs = extract_html_jobs(
                    text,
                    source,
                    url
                )

            print(
                f"{source}: "
                f"{len(jobs)} possible AI jobs"
            )

            return jobs

    except asyncio.TimeoutError:

        print(
            f"{source}: Request timed out"
        )

        return []

    except aiohttp.ClientError as exc:

        print(
            f"{source}: HTTP error -> {exc}"
        )

        return []

    except Exception as exc:

        print(
            f"{source} failed: {exc}"
        )

        return []


# ============================================================
# LAST-RUN HEURISTIC
# ============================================================

def load_last_run():

    if not LAST_RUN_FILE.exists():
        return {}

    try:

        with LAST_RUN_FILE.open(
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(
                file
            )

            if isinstance(
                data,
                dict
            ):
                return data

    except Exception as exc:

        print(
            f"Could not load last-run file: {exc}"
        )

    return {}


def save_last_run(jobs):

    LAST_RUN_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    data = {}

    for job in jobs:

        url = job.get(
            "source_url"
        )

        if not url:
            continue

        data[url] = {
            "title": job.get(
                "title",
                ""
            ),
            "first_seen": job.get(
                "collectedAt",
                ""
            ),
        }

    with LAST_RUN_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            indent=2,
            ensure_ascii=False
        )


# ============================================================
# DEDUPLICATION
# ============================================================

def normalize_url(url):

    if not url:
        return ""

    normalized = (
        url
        .strip()
        .split("?")[0]
        .split("#")[0]
        .rstrip("/")
    )

    return normalized


def deduplicate_jobs(jobs):

    unique = []
    seen_urls = set()

    for job in jobs:

        url = normalize_url(
            job.get(
                "source_url",
                ""
            )
        )

        if not url:
            continue

        if url in seen_urls:
            continue

        seen_urls.add(
            url
        )

        job["source_url"] = url

        unique.append(
            job
        )

    return unique


# ============================================================
# FRESHNESS
# ============================================================

def apply_freshness_filter(jobs, previous_jobs):

    now = datetime.now(timezone.utc)

    cutoff = now - timedelta(hours=24)

    fresh = []

    rejected_old = 0
    missing_dates = 0
    accepted_heuristic = 0

    for job in jobs:

        published = parse_date(
            job.get("published_date", "")
        )

        # ----------------------------------------------------
        # Date available
        # ----------------------------------------------------

        if published:

            # Ignore future dates
            if published > now:
                continue

            # Job posted within last 24 hours
            if published >= cutoff:

                job["published_date"] = published.isoformat()

                fresh.append(job)

            else:

                rejected_old += 1

            continue

        # ----------------------------------------------------
        # Date unavailable
        # ----------------------------------------------------

        missing_dates += 1

        url = job.get(
            "source_url",
            ""
        )

        # If this job was not present in the previous run,
        # treat it as newly discovered.
        if url not in previous_jobs:

            job["published_date"] = now.isoformat()

            job["_date_method"] = "last_run_heuristic"

            fresh.append(job)

            accepted_heuristic += 1

        else:

            # Existing job with no date.
            # Keep it instead of losing the record.
            job["published_date"] = (
                previous_jobs[url].get(
                    "first_seen",
                    now.isoformat()
                )
            )

            job["_date_method"] = "existing_missing_date"

            fresh.append(job)

    return (
        fresh,
        rejected_old,
        missing_dates,
        accepted_heuristic,
    )


# ============================================================
# SAVE CSV
# ============================================================

def save_jobs(jobs):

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
        "company",
        "location",
        "work_mode",
        "description",
        "published_date",
        "collectedAt",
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

        for job in jobs:

            writer.writerow({
                field: job.get(
                    field,
                    ""
                )
                for field in fieldnames
            })


# ============================================================
# MAIN
# ============================================================

async def main():

    print("=" * 60)

    print(
        "PHASE II - AI JOB HIGH-FIDELITY PIPELINE"
    )

    print("=" * 60)

    print()

    print(
        "Collecting jobs from 5 AI job sources..."
    )

    connector = aiohttp.TCPConnector(
        limit=10
    )

    async with aiohttp.ClientSession(
        headers=HEADERS,
        connector=connector
    ) as session:

        tasks = [
            fetch_source(
                session,
                source,
                config
            )
            for source, config
            in JOB_SOURCES.items()
        ]

        results = await asyncio.gather(
            *tasks
        )

    # --------------------------------------------------------
    # Combine results
    # --------------------------------------------------------

    all_jobs = []

    for result in results:
        all_jobs.extend(
            result
        )

    print()

    print(
        f"Jobs discovered: "
        f"{len(all_jobs)}"
    )

    # --------------------------------------------------------
    # URL deduplication
    # --------------------------------------------------------

    unique_jobs = deduplicate_jobs(
        all_jobs
    )

    print(
        f"After URL deduplication: "
        f"{len(unique_jobs)}"
    )

    # --------------------------------------------------------
    # Load previous run
    # --------------------------------------------------------

    previous_jobs = load_last_run()

    # --------------------------------------------------------
    # Freshness filter
    # --------------------------------------------------------

    (
        fresh_jobs,
        rejected_old,
        missing_dates,
        accepted_heuristic,
    ) = apply_freshness_filter(
        unique_jobs,
        previous_jobs
    )

    # --------------------------------------------------------
    # Final deduplication
    # --------------------------------------------------------

    fresh_jobs = deduplicate_jobs(
        fresh_jobs
    )

    # --------------------------------------------------------
    # Save current run reference
    # --------------------------------------------------------

    save_last_run(
        unique_jobs
    )

    # ========================================================
    # REPORT
    # ========================================================

    print()

    print("=" * 60)

    print(
        "PHASE II JOB FRESHNESS REPORT"
    )

    print("=" * 60)

    print(
        f"Sources configured: "
        f"{len(JOB_SOURCES)}"
    )

    print(
        f"Jobs discovered: "
        f"{len(all_jobs)}"
    )

    print(
        f"Unique jobs: "
        f"{len(unique_jobs)}"
    )

    print(
        f"Fresh <24h: "
        f"{len(fresh_jobs)}"
    )

    print(
        f"Rejected >24h: "
        f"{rejected_old}"
    )

    print(
        f"Missing dates: "
        f"{missing_dates}"
    )

    print(
        f"Accepted by last-run heuristic: "
        f"{accepted_heuristic}"
    )

    print(
        f"Final records: "
        f"{len(fresh_jobs)}"
    )

    # --------------------------------------------------------
    # Save CSV
    # --------------------------------------------------------

    save_jobs(
        fresh_jobs
    )

    print()

    print(
        f"Saved to: {OUTPUT_FILE}"
    )

    print("=" * 60)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    asyncio.run(
        main()
    )