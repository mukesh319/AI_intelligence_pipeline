import asyncio
import aiohttp
import random
import time
from dataclasses import dataclass
from typing import List
from urllib.parse import urlparse


# ============================================================
# PHASE V - ANTI-BOT & SCALE THINKING
# ============================================================

print("=" * 60)
print("PHASE V - ANTI-BOT & SCALE THINKING")
print("=" * 60)


# ============================================================
# CONFIGURATION
# ============================================================

MAX_CONCURRENT_REQUESTS = 5
REQUEST_TIMEOUT = 30

MAX_RETRIES = 4

INITIAL_BACKOFF = 2
MAX_BACKOFF = 30

REQUEST_DELAY_MIN = 0.5
REQUEST_DELAY_MAX = 1.5

USER_AGENT = (
    "AI-Intelligence-Pipeline/1.0 "
    "(Research Crawler; contact/admin configured)"
)


# ============================================================
# DEMO SOURCES
# ============================================================

SOURCES = [
    {
        "name": "Python",
        "url": "https://www.python.org/",
    },
    {
        "name": "Example",
        "url": "https://example.com/",
    },
    {
        "name": "IANA",
        "url": "https://www.iana.org/",
    },
]


# ============================================================
# RESULT MODEL
# ============================================================

@dataclass
class CrawlResult:
    source: str
    url: str
    status: int
    success: bool
    blocked: bool
    reason: str
    content_length: int
    elapsed_seconds: float


# ============================================================
# SAFE DOMAIN EXTRACTION
# ============================================================

def get_domain(url: str) -> str:
    return urlparse(url).netloc.lower()


# ============================================================
# REQUEST DELAY
# ============================================================

async def polite_delay():
    delay = random.uniform(
        REQUEST_DELAY_MIN,
        REQUEST_DELAY_MAX,
    )

    await asyncio.sleep(delay)


# ============================================================
# EXPONENTIAL BACKOFF + JITTER
# ============================================================

async def exponential_backoff(attempt: int):
    base = INITIAL_BACKOFF * (2 ** attempt)

    jitter = random.uniform(
        0,
        1.5,
    )

    delay = min(
        base + jitter,
        MAX_BACKOFF,
    )

    print(
        f"      Waiting {delay:.2f}s before retry..."
    )

    await asyncio.sleep(delay)


# ============================================================
# STATUS CLASSIFICATION
# ============================================================

def classify_status(status: int):

    if status == 200:
        return "success"

    if status == 403:
        return "forbidden"

    if status == 429:
        return "rate_limited"

    if status in (500, 502, 503, 504):
        return "server_error"

    if status == 404:
        return "not_found"

    return "other"


# ============================================================
# BLOCK DETECTION
# ============================================================

def detect_block_page(text: str) -> bool:

    if not text:
        return False

    lower = text.lower()

    block_indicators = [
        "cf-chl",
        "cloudflare",
        "checking your browser",
        "verify you are human",
        "captcha",
        "access denied",
        "bot detection",
        "automated requests",
        "security check",
    ]

    return any(
        indicator in lower
        for indicator in block_indicators
    )


# ============================================================
# SINGLE REQUEST
# ============================================================

async def fetch_url(
    session: aiohttp.ClientSession,
    source: dict,
    semaphore: asyncio.Semaphore,
) -> CrawlResult:

    name = source["name"]
    url = source["url"]

    async with semaphore:

        print()
        print(
            f"[{name}] Requesting:"
        )

        print(
            f"    {url}"
        )

        start_time = time.perf_counter()

        for attempt in range(MAX_RETRIES):

            try:

                await polite_delay()

                async with session.get(
                    url,
                    allow_redirects=True,
                ) as response:

                    status = response.status

                    text = await response.text(
                        errors="ignore"
                    )

                    elapsed = (
                        time.perf_counter()
                        - start_time
                    )

                    classification = (
                        classify_status(status)
                    )

                    print(
                        f"    HTTP {status} "
                        f"({classification})"
                    )

                    # ------------------------------------------------
                    # SUCCESS
                    # ------------------------------------------------

                    if status == 200:

                        blocked = (
                            detect_block_page(
                                text
                            )
                        )

                        if blocked:

                            print(
                                "    BLOCK DETECTED"
                            )

                            return CrawlResult(
                                source=name,
                                url=url,
                                status=status,
                                success=False,
                                blocked=True,
                                reason=(
                                    "Anti-bot or "
                                    "challenge page detected"
                                ),
                                content_length=len(
                                    text
                                ),
                                elapsed_seconds=elapsed,
                            )

                        print(
                            f"    SUCCESS - "
                            f"{len(text)} characters"
                        )

                        return CrawlResult(
                            source=name,
                            url=url,
                            status=status,
                            success=True,
                            blocked=False,
                            reason="OK",
                            content_length=len(
                                text
                            ),
                            elapsed_seconds=elapsed,
                        )

                    # ------------------------------------------------
                    # RATE LIMIT
                    # ------------------------------------------------

                    if status == 429:

                        retry_after = response.headers.get(
                            "Retry-After"
                        )

                        if retry_after:

                            try:

                                delay = float(
                                    retry_after
                                )

                                delay = min(
                                    delay,
                                    MAX_BACKOFF
                                )

                            except ValueError:

                                delay = None

                        else:

                            delay = None

                        if attempt < MAX_RETRIES - 1:

                            if delay is None:

                                await exponential_backoff(
                                    attempt
                                )

                            else:

                                print(
                                    f"    Retry-After: "
                                    f"{delay}s"
                                )

                                await asyncio.sleep(
                                    delay
                                )

                            continue

                        return CrawlResult(
                            source=name,
                            url=url,
                            status=status,
                            success=False,
                            blocked=False,
                            reason=(
                                "Rate limit exceeded "
                                "after retries"
                            ),
                            content_length=len(
                                text
                            ),
                            elapsed_seconds=elapsed,
                        )

                    # ------------------------------------------------
                    # FORBIDDEN / BOT PROTECTION
                    # ------------------------------------------------

                    if status == 403:

                        return CrawlResult(
                            source=name,
                            url=url,
                            status=status,
                            success=False,
                            blocked=True,
                            reason=(
                                "Access forbidden; "
                                "no bypass attempted"
                            ),
                            content_length=len(
                                text
                            ),
                            elapsed_seconds=elapsed,
                        )

                    # ------------------------------------------------
                    # TEMPORARY SERVER ERRORS
                    # ------------------------------------------------

                    if status in (
                        500,
                        502,
                        503,
                        504,
                    ):

                        if attempt < MAX_RETRIES - 1:

                            await exponential_backoff(
                                attempt
                            )

                            continue

                        return CrawlResult(
                            source=name,
                            url=url,
                            status=status,
                            success=False,
                            blocked=False,
                            reason=(
                                "Server error "
                                "after retries"
                            ),
                            content_length=len(
                                text
                            ),
                            elapsed_seconds=elapsed,
                        )

                    # ------------------------------------------------
                    # OTHER HTTP ERROR
                    # ------------------------------------------------

                    return CrawlResult(
                        source=name,
                        url=url,
                        status=status,
                        success=False,
                        blocked=False,
                        reason=(
                            f"HTTP {status}"
                        ),
                        content_length=len(
                            text
                        ),
                        elapsed_seconds=elapsed,
                    )

            except asyncio.TimeoutError:

                print(
                    f"    Timeout "
                    f"(attempt {attempt + 1})"
                )

                if attempt < MAX_RETRIES - 1:

                    await exponential_backoff(
                        attempt
                    )

                    continue

                return CrawlResult(
                    source=name,
                    url=url,
                    status=0,
                    success=False,
                    blocked=False,
                    reason="Request timeout",
                    content_length=0,
                    elapsed_seconds=(
                        time.perf_counter()
                        - start_time
                    ),
                )

            except aiohttp.ClientError as exc:

                print(
                    f"    Network error: "
                    f"{exc}"
                )

                if attempt < MAX_RETRIES - 1:

                    await exponential_backoff(
                        attempt
                    )

                    continue

                return CrawlResult(
                    source=name,
                    url=url,
                    status=0,
                    success=False,
                    blocked=False,
                    reason=(
                        f"Network error: {exc}"
                    ),
                    content_length=0,
                    elapsed_seconds=(
                        time.perf_counter()
                        - start_time
                    ),
                )

            except Exception as exc:

                return CrawlResult(
                    source=name,
                    url=url,
                    status=0,
                    success=False,
                    blocked=False,
                    reason=str(exc),
                    content_length=0,
                    elapsed_seconds=(
                        time.perf_counter()
                        - start_time
                    ),
                )

        return CrawlResult(
            source=name,
            url=url,
            status=0,
            success=False,
            blocked=False,
            reason="Maximum retries exceeded",
            content_length=0,
            elapsed_seconds=(
                time.perf_counter()
                - start_time
            ),
        )


# ============================================================
# ASYNC CRAWLER
# ============================================================

async def run_crawler():

    print()
    print(
        "Starting asynchronous crawler..."
    )

    print(
        f"Maximum concurrency: "
        f"{MAX_CONCURRENT_REQUESTS}"
    )

    timeout = aiohttp.ClientTimeout(
        total=REQUEST_TIMEOUT
    )

    connector = aiohttp.TCPConnector(
        limit=MAX_CONCURRENT_REQUESTS,
        limit_per_host=2,
        ttl_dns_cache=300,
    )

    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "en-US,en;q=0.9",
    }

    semaphore = asyncio.Semaphore(
        MAX_CONCURRENT_REQUESTS
    )

    async with aiohttp.ClientSession(
        timeout=timeout,
        connector=connector,
        headers=headers,
    ) as session:

        tasks = [
            fetch_url(
                session=session,
                source=source,
                semaphore=semaphore,
            )
            for source in SOURCES
        ]

        results = await asyncio.gather(
            *tasks
        )

    return results


# ============================================================
# REPORT
# ============================================================

def print_report(
    results: List[CrawlResult]
):

    successful = [
        r for r in results
        if r.success
    ]

    blocked = [
        r for r in results
        if r.blocked
    ]

    failed = [
        r for r in results
        if not r.success
    ]

    print()
    print("=" * 60)
    print("PHASE V CRAWLER REPORT")
    print("=" * 60)

    print(
        f"Sources tested: {len(results)}"
    )

    print(
        f"Successful: {len(successful)}"
    )

    print(
        f"Blocked / protected: {len(blocked)}"
    )

    print(
        f"Failed: {len(failed)}"
    )

    print()

    for result in results:

        print(
            f"{result.source}: "
            f"HTTP {result.status} | "
            f"{result.reason}"
        )

    print()
    print("=" * 60)


# ============================================================
# MAIN
# ============================================================

async def main():

    results = await run_crawler()

    print_report(
        results
    )

    print()
    print(
        "PHASE V ASYNC CRAWLER COMPLETED"
    )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    try:

        asyncio.run(
            main()
        )

    except KeyboardInterrupt:

        print()
        print(
            "Crawler stopped by user."
        )