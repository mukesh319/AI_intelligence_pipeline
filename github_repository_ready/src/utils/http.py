import asyncio
import random
from typing import Optional

import aiohttp


RETRYABLE_STATUS = {429, 500, 502, 503, 504}


async def fetch_text(
    session: aiohttp.ClientSession,
    url: str,
    *,
    semaphore: asyncio.Semaphore,
    timeout_seconds: int = 30,
    attempts: int = 5,
) -> Optional[str]:
    async with semaphore:
        for attempt in range(attempts):
            try:
                timeout = aiohttp.ClientTimeout(total=timeout_seconds)
                async with session.get(
                    url,
                    timeout=timeout,
                    headers={"User-Agent": "AI-Intelligence-Pipeline/0.1"},
                ) as response:
                    if response.status == 200:
                        return await response.text()

                    if response.status not in RETRYABLE_STATUS:
                        return None

                    retry_after = response.headers.get("Retry-After")
                    if retry_after and retry_after.isdigit():
                        delay = min(float(retry_after), 60.0)
                    else:
                        delay = min(2 ** attempt, 30) + random.uniform(0, 0.5)

                    await asyncio.sleep(delay)

            except (aiohttp.ClientError, asyncio.TimeoutError):
                if attempt == attempts - 1:
                    return None
                await asyncio.sleep(min(2 ** attempt, 30) + random.uniform(0, 0.5))

    return None
