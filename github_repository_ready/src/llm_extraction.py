import asyncio
import csv
import json
import os
import random
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiohttp


# ============================================================
# PHASE III - MULTI-TIER LLM EXTRACTION ENGINE
# ============================================================

print("=" * 60)
print("PHASE III - MULTI-TIER LLM EXTRACTION ENGINE")
print("=" * 60)


# ============================================================
# FILE CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "output"

INPUT_FILE = DATA_DIR / "products_final.csv"
JOBS_FILE = DATA_DIR / "jobs.csv"

OUTPUT_FILE = DATA_DIR / "llm_extracted.jsonl"
OUTPUT_CSV = DATA_DIR / "llm_extracted.csv"
FAILED_FILE = DATA_DIR / "llm_failed.jsonl"


# ============================================================
# API KEYS
# ============================================================

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")


# ============================================================
# LLM PROVIDERS
# ============================================================

LLM_PROVIDERS = [
    {
        "name": "Gemini Flash",
        "type": "gemini",
        "api_key": GEMINI_API_KEY,
        "url": (
            "https://generativelanguage.googleapis.com/"
            "v1beta/models/gemini-2.5-flash:generateContent"
        ),
    },
    {
        "name": "Groq Llama",
        "type": "groq",
        "api_key": GROQ_API_KEY,
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "model": "llama-3.3-70b-versatile",
    },
    {
        "name": "DeepSeek",
        "type": "deepseek",
        "api_key": DEEPSEEK_API_KEY,
        "url": "https://api.deepseek.com/chat/completions",
        "model": "deepseek-chat",
    },
]


# ============================================================
# SETTINGS
# ============================================================

MAX_INPUT_CHARS = 30000
CHUNK_SIZE = 12000
CHUNK_OVERLAP = 1000

MAX_CONCURRENT_REQUESTS = 5

MAX_RETRIES = 5
REQUEST_TIMEOUT = 60
INITIAL_BACKOFF = 2

MAX_OUTPUT_TOKENS = 2000


# ============================================================
# CSV FIELD SIZE FIX
# ============================================================

def increase_csv_field_limit():
    """
    Fixes:

    _csv.Error: field larger than field limit (131072)
    """

    limit = csv.field_size_limit()

    while True:
        try:
            csv.field_size_limit(limit)
            break
        except OverflowError:
            limit = limit // 2

    try:
        csv.field_size_limit(10_000_000)
    except OverflowError:
        csv.field_size_limit(limit)


increase_csv_field_limit()


# ============================================================
# TEXT CLEANING
# ============================================================

def clean_text(value: Any) -> str:

    if value is None:
        return ""

    return " ".join(str(value).split())


# ============================================================
# SAFE JSON EXTRACTION
# ============================================================

def extract_json(text: str) -> Optional[Dict[str, Any]]:

    if not text:
        return None

    text = text.strip()

    # Remove markdown fences
    text = re.sub(
        r"^```json\s*",
        "",
        text,
        flags=re.IGNORECASE
    )

    text = re.sub(
        r"^```\s*",
        "",
        text
    )

    text = re.sub(
        r"\s*```$",
        "",
        text
    )

    text = text.strip()

    # Direct JSON
    try:
        data = json.loads(text)

        if isinstance(data, dict):
            return data

    except Exception:
        pass

    # Find JSON object inside response
    start = text.find("{")
    end = text.rfind("}")

    if start != -1 and end != -1:

        candidate = text[start:end + 1]

        try:
            data = json.loads(candidate)

            if isinstance(data, dict):
                return data

        except Exception:
            pass

    return None


# ============================================================
# INTELLIGENT CHUNKING
# ============================================================

def split_into_chunks(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP
) -> List[str]:

    text = clean_text(text)

    if not text:
        return []

    if len(text) <= chunk_size:
        return [text]

    chunks = []

    # Sentence / paragraph style splitting
    parts = re.split(
        r"(?<=[.!?])\s+|\n{2,}",
        text
    )

    current = ""

    for part in parts:

        part = part.strip()

        if not part:
            continue

        if len(current) + len(part) + 1 <= chunk_size:

            if current:
                current += " "

            current += part

        else:

            if current:
                chunks.append(current)

            # Very large section
            if len(part) > chunk_size:

                start = 0

                while start < len(part):

                    end = min(
                        start + chunk_size,
                        len(part)
                    )

                    chunks.append(
                        part[start:end]
                    )

                    if end >= len(part):
                        break

                    start = max(
                        end - overlap,
                        start + 1
                    )

                current = ""

            else:

                current = part

    if current:
        chunks.append(current)

    return chunks


# ============================================================
# SEMANTIC DENSITY
# ============================================================

def calculate_density(text: str) -> float:

    if not text:
        return 0.0

    keywords = [
        "ai",
        "artificial intelligence",
        "machine learning",
        "deep learning",
        "llm",
        "generative ai",
        "genai",
        "robotics",
        "computer vision",
        "nlp",
        "startup",
        "product",
        "platform",
        "api",
        "software",
        "developer",
        "research",
        "funding",
        "investment",
        "python",
        "sql",
        "tensorflow",
        "pytorch",
        "aws",
        "docker",
    ]

    lower = text.lower()

    keyword_hits = sum(
        lower.count(keyword)
        for keyword in keywords
    )

    numbers = len(
        re.findall(
            r"\b\d+(?:\.\d+)?\b",
            text
        )
    )

    urls = len(
        re.findall(
            r"https?://\S+",
            text
        )
    )

    return (
        keyword_hits * 3
        + numbers
        + urls * 2
        + min(len(text) / 1000, 20)
    )


# ============================================================
# SELECT DENSE CHUNKS
# ============================================================

def select_dense_chunks(
    chunks: List[str],
    max_chars: int = MAX_INPUT_CHARS
) -> str:

    if not chunks:
        return ""

    total_length = sum(
        len(chunk)
        for chunk in chunks
    )

    if total_length <= max_chars:
        return "\n\n".join(chunks)

    ranked = sorted(
        enumerate(chunks),
        key=lambda item: calculate_density(item[1]),
        reverse=True
    )

    selected = []
    total = 0

    for index, chunk in ranked:

        if total + len(chunk) > max_chars:
            continue

        selected.append(
            (index, chunk)
        )

        total += len(chunk)

        if total >= max_chars * 0.90:
            break

    selected.sort(
        key=lambda item: item[0]
    )

    return "\n\n".join(
        chunk
        for _, chunk in selected
    )


# ============================================================
# RECORD TYPE
# ============================================================

def detect_record_type(
    record: Dict[str, Any]
) -> str:

    record_type = clean_text(
        record.get(
            "recordType",
            ""
        )
    ).upper()

    if record_type == "JOB":
        return "JOB"

    if any(
        key in record
        for key in [
            "title",
            "work_mode",
            "published_date"
        ]
    ):
        return "JOB"

    return "PRODUCT"


# ============================================================
# BUILD SOURCE TEXT
# ============================================================

def build_source_text(
    record: Dict[str, Any]
) -> str:

    record_type = detect_record_type(
        record
    )

    if record_type == "JOB":

        fields = [
            ("Job Title", record.get("title", "")),
            ("Company", record.get("company", "")),
            ("Location", record.get("location", "")),
            ("Work Mode", record.get("work_mode", "")),
            ("Description", record.get("description", "")),
            ("Published Date", record.get("published_date", "")),
            ("Source URL", record.get("source_url", "")),
        ]

    else:

        fields = [
            ("Product Name", record.get("name", "")),
            ("Description", record.get("description", "")),
            ("Website", record.get("website_url", "")),
            ("Company", record.get("company", "")),
            (
                "Canonical Entity",
                record.get("canonical_entity", "")
            ),
            ("Category", record.get("category", "")),
            ("Source", record.get("source_name", "")),
            ("Source URL", record.get("source_url", "")),
        ]

    output = []

    for label, value in fields:

        value = clean_text(value)

        if value:
            output.append(
                f"{label}: {value}"
            )

    return "\n".join(output)


# ============================================================
# JSON SCHEMAS
# ============================================================

PRODUCT_SCHEMA = {
    "recordType": "PRODUCT",
    "name": "",
    "description": "",
    "company": "",
    "canonical_company_name": "",
    "website_url": "",
    "category": "",
    "product_type": "",
    "target_market": "",
    "key_features": [],
    "technologies": [],
    "business_model": "",
    "funding_information": "",
    "location": "",
    "confidence": 0.0
}


JOB_SCHEMA = {
    "recordType": "JOB",
    "title": "",
    "company": "",
    "canonical_company_name": "",
    "location": "",
    "work_mode": "",
    "description": "",
    "skills": [],
    "experience": "",
    "employment_type": "",
    "source_url": "",
    "published_date": "",
    "confidence": 0.0
}


# ============================================================
# PROMPT
# ============================================================

def build_prompt(
    record: Dict[str, Any],
    source_text: str
) -> str:

    record_type = detect_record_type(
        record
    )

    if record_type == "JOB":

        schema = JOB_SCHEMA

        instruction = """
Extract the job information.

Rules:
- Return ONLY valid JSON.
- Do not invent information.
- Use empty strings for unavailable values.
- Use [] for unavailable lists.
- Preserve the original job title.
- Extract technical skills.
- Normalize obvious company name variations.
- Confidence must be between 0 and 1.
"""

    else:

        schema = PRODUCT_SCHEMA

        instruction = """
Extract the product/startup information.

Rules:
- Return ONLY valid JSON.
- Do not invent information.
- Use empty strings for unavailable values.
- Use [] for unavailable lists.
- Extract AI/ML technologies only when supported.
- Normalize obvious company name variations.
- Confidence must be between 0 and 1.
"""

    return f"""
You are a high-accuracy information extraction engine.

{instruction}

Required JSON schema:

{json.dumps(schema, indent=2)}

SOURCE RECORD:

{source_text}
""".strip()


# ============================================================
# GEMINI API
# ============================================================

async def call_gemini(
    session: aiohttp.ClientSession,
    provider: Dict[str, Any],
    prompt: str
) -> str:

    url = (
        provider["url"]
        + "?key="
        + provider["api_key"]
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": prompt
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": MAX_OUTPUT_TOKENS,
            "responseMimeType": "application/json"
        }
    }

    async with session.post(
        url,
        json=payload
    ) as response:

        text = await response.text()

        if response.status >= 400:

            raise RuntimeError(
                f"HTTP {response.status}: "
                f"{text[:1000]}"
            )

        data = json.loads(text)

        return (
            data["candidates"][0]
            ["content"]["parts"][0]
            ["text"]
        )


# ============================================================
# OPENAI COMPATIBLE API
# ============================================================

async def call_openai_compatible(
    session: aiohttp.ClientSession,
    provider: Dict[str, Any],
    prompt: str
) -> str:

    headers = {
        "Authorization":
            f"Bearer {provider['api_key']}",
        "Content-Type":
            "application/json"
    }

    payload = {
        "model": provider["model"],
        "messages": [
            {
                "role": "system",
                "content": "Return only valid JSON."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.1,
        "max_tokens": MAX_OUTPUT_TOKENS
    }

    async with session.post(
        provider["url"],
        headers=headers,
        json=payload
    ) as response:

        text = await response.text()

        if response.status >= 400:

            raise RuntimeError(
                f"HTTP {response.status}: "
                f"{text[:1000]}"
            )

        data = json.loads(text)

        return (
            data["choices"][0]
            ["message"]["content"]
        )


# ============================================================
# PROVIDER CALL
# ============================================================

async def call_provider(
    session: aiohttp.ClientSession,
    provider: Dict[str, Any],
    prompt: str
) -> str:

    if provider["type"] == "gemini":

        return await call_gemini(
            session,
            provider,
            prompt
        )

    return await call_openai_compatible(
        session,
        provider,
        prompt
    )


# ============================================================
# RETRYABLE ERROR
# ============================================================

def is_retryable_error(
    error: Exception
) -> bool:

    text = str(error).lower()

    retry_words = [
        "429",
        "too many requests",
        "rate limit",
        "rate_limit",
        "413",
        "payload too large",
        "timeout",
        "temporarily unavailable",
        "502",
        "503",
        "504",
        "connection",
    ]

    return any(
        word in text
        for word in retry_words
    )


# ============================================================
# BACKOFF + JITTER
# ============================================================

async def backoff_sleep(
    attempt: int
):

    base = INITIAL_BACKOFF * (2 ** attempt)

    jitter = random.uniform(
        0.0,
        1.5
    )

    delay = min(
        base + jitter,
        30
    )

    print(
        f"      Retry delay: {delay:.2f}s"
    )

    await asyncio.sleep(delay)


# ============================================================
# LOCAL EXTRACTOR
# ============================================================

def extract_company(
    text: str
) -> str:

    patterns = [
        r"Company:\s*([^\n]+)",
        r"Employer:\s*([^\n]+)",
        r"Organization:\s*([^\n]+)",
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:
            return clean_text(
                match.group(1)
            )

    return ""


def extract_job_title(
    text: str
) -> str:

    match = re.search(
        r"Job Title:\s*([^\n]+)",
        text,
        re.IGNORECASE
    )

    if match:
        return clean_text(
            match.group(1)
        )

    return ""


def extract_location(
    text: str
) -> str:

    match = re.search(
        r"Location:\s*([^\n]+)",
        text,
        re.IGNORECASE
    )

    if match:
        return clean_text(
            match.group(1)
        )

    return ""


def extract_work_mode(
    text: str
) -> str:

    lower = text.lower()

    if "hybrid" in lower:
        return "Hybrid"

    if "remote" in lower:
        return "Remote"

    if (
        "on-site" in lower
        or "onsite" in lower
        or "on site" in lower
    ):
        return "Onsite"

    return "Unknown"


def extract_skills(
    text: str
) -> List[str]:

    known_skills = [
        "Python",
        "SQL",
        "Java",
        "JavaScript",
        "TypeScript",
        "C++",
        "C#",
        "TensorFlow",
        "PyTorch",
        "Scikit-learn",
        "Pandas",
        "NumPy",
        "AWS",
        "Azure",
        "GCP",
        "Docker",
        "Kubernetes",
        "Git",
        "NLP",
        "LLM",
        "Generative AI",
        "Machine Learning",
        "Deep Learning",
        "Computer Vision",
        "Data Science",
        "Power BI",
        "Spark",
    ]

    lower = text.lower()

    found = []

    for skill in known_skills:

        if skill.lower() in lower:
            found.append(skill)

    return found


def local_extract(
    record: Dict[str, Any]
) -> Dict[str, Any]:
    """
    API-free deterministic extraction.

    This is the final fallback when
    no LLM API key is available.
    """

    record_type = detect_record_type(
        record
    )

    source_text = build_source_text(
        record
    )

    if record_type == "JOB":

        title = clean_text(
            record.get(
                "title",
                ""
            )
        )

        company = clean_text(
            record.get(
                "company",
                ""
            )
        )

        location = clean_text(
            record.get(
                "location",
                ""
            )
        )

        work_mode = clean_text(
            record.get(
                "work_mode",
                ""
            )
        )

        description = clean_text(
            record.get(
                "description",
                ""
            )
        )

        if not work_mode:
            work_mode = extract_work_mode(
                source_text
            )

        result = {
            "recordType": "JOB",
            "title": title,
            "company": company,
            "canonical_company_name": company,
            "location": location,
            "work_mode": work_mode or "Unknown",
            "description": description[:3000],
            "skills": extract_skills(
                source_text
            ),
            "experience": "",
            "employment_type": "",
            "source_url": clean_text(
                record.get(
                    "source_url",
                    ""
                )
            ),
            "published_date": clean_text(
                record.get(
                    "published_date",
                    ""
                )
            ),
            "confidence": 0.75,
        }

    else:

        name = clean_text(
            record.get(
                "name",
                ""
            )
        )

        company = clean_text(
            record.get(
                "company",
                ""
            )
        )

        description = clean_text(
            record.get(
                "description",
                ""
            )
        )

        result = {
            "recordType": "PRODUCT",
            "name": name,
            "description": description[:3000],
            "company": company,
            "canonical_company_name": company,
            "website_url": clean_text(
                record.get(
                    "website_url",
                    ""
                )
            ),
            "category": clean_text(
                record.get(
                    "category",
                    ""
                )
            ),
            "product_type": "",
            "target_market": "",
            "key_features": [],
            "technologies": extract_skills(
                source_text
            ),
            "business_model": "",
            "funding_information": "",
            "location": clean_text(
                record.get(
                    "location",
                    ""
                )
            ),
            "confidence": 0.70,
        }

    result["_llm_provider"] = "Local Deterministic Extractor"

    result["_extracted_at"] = (
        datetime.now(
            timezone.utc
        ).isoformat()
    )

    return result


# ============================================================
# LLM FALLBACK CHAIN
# ============================================================

async def extract_with_fallback(
    session: aiohttp.ClientSession,
    prompt: str,
    original_record: Dict[str, Any]
) -> Dict[str, Any]:

    errors = []

    # --------------------------------------------------------
    # Try external providers
    # --------------------------------------------------------

    for provider in LLM_PROVIDERS:

        if not provider.get("api_key"):

            print(
                f"      {provider['name']}: "
                f"SKIPPED - API key missing"
            )

            continue

        print(
            f"      Trying {provider['name']}..."
        )

        current_prompt = prompt

        for attempt in range(
            MAX_RETRIES
        ):

            try:

                raw = await call_provider(
                    session,
                    provider,
                    current_prompt
                )

                parsed = extract_json(
                    raw
                )

                if parsed:

                    parsed["_llm_provider"] = (
                        provider["name"]
                    )

                    parsed["_extracted_at"] = (
                        datetime.now(
                            timezone.utc
                        ).isoformat()
                    )

                    return parsed

                raise RuntimeError(
                    "LLM returned invalid JSON"
                )

            except Exception as exc:

                error_text = str(exc)

                print(
                    f"      {provider['name']} "
                    f"attempt {attempt + 1}: "
                    f"{error_text[:250]}"
                )

                errors.append(
                    f"{provider['name']}: "
                    f"{error_text}"
                )

                lower_error = (
                    error_text.lower()
                )

                # --------------------------------------------
                # 413 Payload Too Large
                # --------------------------------------------

                if (
                    "413" in error_text
                    or "payload too large"
                    in lower_error
                ):

                    if len(current_prompt) > 8000:

                        new_length = max(
                            8000,
                            len(current_prompt) // 2
                        )

                        current_prompt = (
                            current_prompt[:new_length]
                        )

                        print(
                            "      413 detected. "
                            f"Reducing payload to "
                            f"{new_length} chars."
                        )

                        continue

                # --------------------------------------------
                # 429 / Temporary failure
                # --------------------------------------------

                if is_retryable_error(exc):

                    if attempt < MAX_RETRIES - 1:

                        await backoff_sleep(
                            attempt
                        )

                        continue

                break

        print(
            f"      Falling back from "
            f"{provider['name']}"
        )

    # --------------------------------------------------------
    # LOCAL FALLBACK
    # --------------------------------------------------------

    print(
        "      Using Local Deterministic Extractor..."
    )

    result = local_extract(
        original_record
    )

    result["_fallback_reason"] = (
        "No configured LLM provider succeeded"
    )

    if errors:
        result["_provider_errors"] = errors[-5:]

    return result


# ============================================================
# PROCESS ONE RECORD
# ============================================================

async def process_record(
    index: int,
    record: Dict[str, Any],
    session: aiohttp.ClientSession,
    semaphore: asyncio.Semaphore
) -> Dict[str, Any]:

    async with semaphore:

        print(
            f"[{index}] Processing..."
        )

        try:

            source_text = build_source_text(
                record
            )

            chunks = split_into_chunks(
                source_text
            )

            dense_text = select_dense_chunks(
                chunks
            )

            prompt = build_prompt(
                record,
                dense_text
            )

            extracted = (
                await extract_with_fallback(
                    session,
                    prompt,
                    record
                )
            )

            result = dict(
                extracted
            )

            result["_source_index"] = index

            result["_source_name"] = clean_text(
                record.get(
                    "name",
                    record.get(
                        "title",
                        ""
                    )
                )
            )

            result["_source_url"] = clean_text(
                record.get(
                    "website_url",
                    record.get(
                        "source_url",
                        ""
                    )
                )
            )

            print(
                f"[{index}] SUCCESS - "
                f"{result.get('_llm_provider', '')}"
            )

            return {
                "success": True,
                "record": result
            }

        except Exception as exc:

            print(
                f"[{index}] FAILED: "
                f"{str(exc)[:500]}"
            )

            return {
                "success": False,
                "index": index,
                "record": record,
                "error": str(exc)
            }


# ============================================================
# LOAD CSV
# ============================================================

def load_csv(
    file_path: Path
) -> List[Dict[str, Any]]:

    if not file_path.exists():

        raise FileNotFoundError(
            f"Input file not found:\n"
            f"{file_path}"
        )

    increase_csv_field_limit()

    records = []

    with file_path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(
            file
        )

        for row in reader:

            clean_row = {}

            for key, value in row.items():

                clean_row[str(key)] = (
                    value
                    if value is not None
                    else ""
                )

            records.append(
                clean_row
            )

    return records


# ============================================================
# FIND INPUT FILE
# ============================================================

def find_input_file() -> Path:

    if INPUT_FILE.exists():
        return INPUT_FILE

    if JOBS_FILE.exists():
        return JOBS_FILE

    raise FileNotFoundError(
        "No input file found.\n\n"
        f"Expected:\n"
        f"  {INPUT_FILE}\n"
        f"or\n"
        f"  {JOBS_FILE}"
    )


# ============================================================
# SAVE JSONL
# ============================================================

def save_jsonl(
    file_path: Path,
    records: List[Dict[str, Any]]
):

    file_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with file_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        for record in records:

            file.write(
                json.dumps(
                    record,
                    ensure_ascii=False
                )
                + "\n"
            )


# ============================================================
# SAVE FAILED
# ============================================================

def save_failed(
    failures: List[Dict[str, Any]]
):

    save_jsonl(
        FAILED_FILE,
        failures
    )


# ============================================================
# SAVE CSV
# ============================================================

def save_extracted_csv(
    records: List[Dict[str, Any]]
):

    OUTPUT_CSV.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    keys = set()

    for record in records:
        keys.update(
            record.keys()
        )

    fieldnames = sorted(
        keys
    )

    with OUTPUT_CSV.open(
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
            extrasaction="ignore"
        )

        writer.writeheader()

        for record in records:

            row = {}

            for field in fieldnames:

                value = record.get(
                    field,
                    ""
                )

                if isinstance(
                    value,
                    (list, dict)
                ):

                    value = json.dumps(
                        value,
                        ensure_ascii=False
                    )

                row[field] = value

            writer.writerow(row)


# ============================================================
# MAIN
# ============================================================

async def main():

    print()
    print("=" * 60)
    print(
        "PHASE III - MULTI-TIER LLM EXTRACTION ENGINE"
    )
    print("=" * 60)

    print()
    print("LLM PROVIDERS")
    print("-" * 60)

    print(
        "Gemini Flash: "
        + (
            "READY"
            if GEMINI_API_KEY
            else "NOT CONFIGURED"
        )
    )

    print(
        "Groq Llama: "
        + (
            "READY"
            if GROQ_API_KEY
            else "NOT CONFIGURED"
        )
    )

    print(
        "DeepSeek: "
        + (
            "READY"
            if DEEPSEEK_API_KEY
            else "NOT CONFIGURED"
        )
    )

    print()
    print(
        "Local Deterministic Extractor: READY"
    )

    # --------------------------------------------------------
    # Input
    # --------------------------------------------------------

    input_file = find_input_file()

    print()
    print(
        f"Input file: {input_file}"
    )

    records = load_csv(
        input_file
    )

    print(
        f"Records loaded: {len(records)}"
    )

    if not records:

        print(
            "No records found."
        )

        return

    # --------------------------------------------------------
    # HTTP
    # --------------------------------------------------------

    timeout = aiohttp.ClientTimeout(
        total=REQUEST_TIMEOUT
    )

    connector = aiohttp.TCPConnector(
        limit=MAX_CONCURRENT_REQUESTS,
        limit_per_host=MAX_CONCURRENT_REQUESTS,
        ttl_dns_cache=300
    )

    semaphore = asyncio.Semaphore(
        MAX_CONCURRENT_REQUESTS
    )

    async with aiohttp.ClientSession(
        timeout=timeout,
        connector=connector,
        headers={
            "User-Agent":
                "AI-Intelligence-Pipeline/1.0"
        }
    ) as session:

        tasks = [
            process_record(
                index=index,
                record=record,
                session=session,
                semaphore=semaphore
            )
            for index, record
            in enumerate(
                records,
                start=1
            )
        ]

        results = await asyncio.gather(
            *tasks
        )

    # --------------------------------------------------------
    # Results
    # --------------------------------------------------------

    successful = []
    failures = []

    for result in results:

        if result["success"]:

            successful.append(
                result["record"]
            )

        else:

            failures.append(
                result
            )

    # --------------------------------------------------------
    # Save
    # --------------------------------------------------------

    save_jsonl(
        OUTPUT_FILE,
        successful
    )

    save_extracted_csv(
        successful
    )

    save_failed(
        failures
    )

    # --------------------------------------------------------
    # Provider statistics
    # --------------------------------------------------------

    provider_counts = {}

    for record in successful:

        provider = record.get(
            "_llm_provider",
            "Unknown"
        )

        provider_counts[provider] = (
            provider_counts.get(
                provider,
                0
            ) + 1
        )

    # --------------------------------------------------------
    # Report
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print(
        "PHASE III EXTRACTION REPORT"
    )
    print("=" * 60)

    print(
        f"Input records: "
        f"{len(records)}"
    )

    print(
        f"Successful extractions: "
        f"{len(successful)}"
    )

    print(
        f"Failed extractions: "
        f"{len(failures)}"
    )

    success_rate = (
        len(successful)
        / len(records)
        * 100
    )

    print(
        f"Success rate: "
        f"{success_rate:.2f}%"
    )

    print()
    print("Extraction Providers:")

    for provider, count in provider_counts.items():

        print(
            f"  {provider}: {count}"
        )

    print()
    print(
        "Output files:"
    )

    print(
        f"  JSONL: {OUTPUT_FILE}"
    )

    print(
        f"  CSV:   {OUTPUT_CSV}"
    )

    print(
        f"  Failed:{FAILED_FILE}"
    )

    print()
    print("=" * 60)
    print(
        "PHASE III COMPLETED"
    )
    print("=" * 60)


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
            "Pipeline stopped by user."
        )

    except Exception as exc:

        print()
        print("=" * 60)
        print("PIPELINE ERROR")
        print("=" * 60)
        print(str(exc))