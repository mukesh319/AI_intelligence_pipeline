import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from difflib import SequenceMatcher
from typing import Any, Dict, List, Tuple


# ============================================================
# PHASE IV - DETERMINISTIC ENTITY RESOLUTION
# ============================================================

print("=" * 60)
print("PHASE IV - DETERMINISTIC ENTITY RESOLUTION")
print("=" * 60)


# ============================================================
# PATH CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data" / "output"

INPUT_FILE = DATA_DIR / "llm_extracted.jsonl"

SEED_FILE = DATA_DIR / "canonical_entities.json"

OUTPUT_JSONL = DATA_DIR / "entity_resolved.jsonl"

OUTPUT_CSV = DATA_DIR / "entity_resolved.csv"

UNMATCHED_CSV = DATA_DIR / "entity_unmatched.csv"


# ============================================================
# SEED DATABASE
# ============================================================

SEED_ENTITIES = [
    "OpenAI",
    "Anthropic",
    "Google",
    "Microsoft",
    "Meta",
    "Amazon",
    "NVIDIA",
    "Apple",
    "IBM",
    "Oracle",
    "Adobe",
    "Salesforce",
    "Figma",
    "Canva",
    "Midjourney",
    "Stability AI",
    "Hugging Face",
    "Cohere",
    "Mistral AI",
    "Perplexity",
    "Character AI",
    "Runway",
    "Jasper",
    "Scale AI",
    "DataRobot",
    "Databricks",
    "Snowflake",
    "Palantir",
    "UiPath",
    "Automation Anywhere",
    "Samsara",
    "Dataiku",
    "Weights & Biases",
    "Pinecone",
    "LangChain",
    "Replicate",
    "Together AI",
    "Groq",
    "DeepSeek",
    "xAI",
    "ElevenLabs",
    "Synthesia",
    "Copy.ai",
    "Glean",
    "Cursor",
    "Adept",
    "Inflection AI",
    "H2O.ai",
    "Scale AI",
]


# ============================================================
# KNOWN DOMAIN MAPPINGS
# ============================================================

DOMAIN_MAPPING = {

    "openai.com": "OpenAI",
    "chatgpt.com": "OpenAI",

    "anthropic.com": "Anthropic",
    "claude.ai": "Anthropic",

    "google.com": "Google",
    "deepmind.google": "Google",
    "gemini.google.com": "Google",

    "microsoft.com": "Microsoft",
    "azure.microsoft.com": "Microsoft",

    "meta.com": "Meta",
    "ai.meta.com": "Meta",

    "amazon.com": "Amazon",
    "aws.amazon.com": "Amazon",

    "nvidia.com": "NVIDIA",
    "developer.nvidia.com": "NVIDIA",

    "apple.com": "Apple",

    "ibm.com": "IBM",

    "oracle.com": "Oracle",

    "adobe.com": "Adobe",

    "salesforce.com": "Salesforce",

    "figma.com": "Figma",

    "canva.com": "Canva",

    "midjourney.com": "Midjourney",

    "stability.ai": "Stability AI",

    "huggingface.co": "Hugging Face",

    "cohere.com": "Cohere",

    "mistral.ai": "Mistral AI",

    "perplexity.ai": "Perplexity",

    "character.ai": "Character AI",

    "runwayml.com": "Runway",

    "jasper.ai": "Jasper",

    "scale.com": "Scale AI",

    "datarobot.com": "DataRobot",

    "databricks.com": "Databricks",

    "snowflake.com": "Snowflake",

    "palantir.com": "Palantir",

    "uipath.com": "UiPath",

    "automationanywhere.com": "Automation Anywhere",

    "samsara.com": "Samsara",

    "dataiku.com": "Dataiku",

    "wandb.ai": "Weights & Biases",

    "pinecone.io": "Pinecone",

    "langchain.com": "LangChain",

    "replicate.com": "Replicate",

    "together.ai": "Together AI",

    "groq.com": "Groq",

    "deepseek.com": "DeepSeek",

    "x.ai": "xAI",

    "elevenlabs.io": "ElevenLabs",

    "synthesia.io": "Synthesia",

    "copy.ai": "Copy.ai",

    "glean.com": "Glean",

    "cursor.com": "Cursor",

    "adept.ai": "Adept",

    "inflection.ai": "Inflection AI",

    "h2o.ai": "H2O.ai",
}


# ============================================================
# PRODUCT -> COMPANY MAPPINGS
#
# Useful when company field is empty.
# ============================================================

PRODUCT_MAPPING = {

    "figma": "Figma",
    "figma: the collaborative interface design tool": "Figma",

    "chatgpt": "OpenAI",
    "gpt": "OpenAI",
    "gpt-4": "OpenAI",
    "gpt-4o": "OpenAI",
    "openai": "OpenAI",

    "claude": "Anthropic",
    "claude ai": "Anthropic",

    "gemini": "Google",
    "google gemini": "Google",

    "copilot": "Microsoft",
    "microsoft copilot": "Microsoft",

    "midjourney": "Midjourney",

    "stable diffusion": "Stability AI",

    "hugging face": "Hugging Face",
    "huggingface": "Hugging Face",

    "perplexity": "Perplexity",

    "character ai": "Character AI",

    "runway": "Runway",

    "jasper": "Jasper",

    "datarobot": "DataRobot",

    "databricks": "Databricks",

    "snowflake": "Snowflake",

    "palantir": "Palantir",

    "uipath": "UiPath",

    "pinecone": "Pinecone",

    "langchain": "LangChain",

    "replicate": "Replicate",

    "groq": "Groq",

    "deepseek": "DeepSeek",

    "elevenlabs": "ElevenLabs",

    "synthesia": "Synthesia",

    "copy ai": "Copy.ai",

    "glean": "Glean",

    "cursor": "Cursor",

    "adept": "Adept",
}


# ============================================================
# TEXT NORMALIZATION
# ============================================================

def clean_text(value: Any) -> str:

    if value is None:
        return ""

    return " ".join(
        str(value).strip().split()
    )


def normalize_name(value: Any) -> str:

    text = clean_text(value).lower()

    if not text:
        return ""

    # Remove company suffixes
    suffixes = [
        r"\bincorporated\b",
        r"\binc\b",
        r"\bcorp\b",
        r"\bcorporation\b",
        r"\bltd\b",
        r"\blimited\b",
        r"\bllc\b",
        r"\bplc\b",
        r"\bco\b",
        r"\bcompany\b",
    ]

    for suffix in suffixes:

        text = re.sub(
            suffix,
            "",
            text
        )

    # Normalize ampersand
    text = text.replace("&", " and ")

    # Remove punctuation
    text = re.sub(
        r"[^a-z0-9\s]",
        " ",
        text
    )

    # Remove extra spaces
    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


# ============================================================
# DOMAIN EXTRACTION
# ============================================================

def extract_domain(url: Any) -> str:

    url = clean_text(url)

    if not url:
        return ""

    if not url.startswith(
        ("http://", "https://")
    ):
        url = "https://" + url

    try:

        parsed = urlparse(url)

        domain = (
            parsed.netloc
            .lower()
            .split(":")[0]
        )

        if domain.startswith("www."):
            domain = domain[4:]

        return domain

    except Exception:

        return ""


def resolve_domain(domain: str) -> str:

    if not domain:
        return ""

    # Exact domain
    if domain in DOMAIN_MAPPING:
        return DOMAIN_MAPPING[domain]

    # Check parent domains
    for known_domain, company in DOMAIN_MAPPING.items():

        if domain.endswith(
            "." + known_domain
        ):
            return company

    return ""


# ============================================================
# LOAD SEED DATABASE
# ============================================================

def create_seed_database():

    SEED_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    entities = []

    seen = set()

    for name in SEED_ENTITIES:

        normalized = normalize_name(
            name
        )

        if not normalized:
            continue

        if normalized in seen:
            continue

        seen.add(normalized)

        entities.append({
            "canonical_name": name,
            "normalized_name": normalized,
        })

    with SEED_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            {
                "schemaVersion": "1.0",
                "entityType": "COMPANY",
                "entities": entities,
                "createdAt":
                    datetime.now(
                        timezone.utc
                    ).isoformat(),
            },
            file,
            indent=2,
            ensure_ascii=False
        )

    print(
        f"Seed database created: {SEED_FILE}"
    )

    return entities


def load_seed_database():

    if not SEED_FILE.exists():

        return create_seed_database()

    try:

        with SEED_FILE.open(
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(file)

        entities = data.get(
            "entities",
            []
        )

        if entities:

            print(
                f"Seed database loaded: "
                f"{SEED_FILE}"
            )

            return entities

    except Exception as exc:

        print(
            f"Seed database read error: {exc}"
        )

    return create_seed_database()


# ============================================================
# LOAD JSONL
# ============================================================

def load_jsonl(
    file_path: Path
) -> List[Dict[str, Any]]:

    if not file_path.exists():

        raise FileNotFoundError(
            f"Input file not found:\n{file_path}"
        )

    records = []

    with file_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        for line_number, line in enumerate(
            file,
            start=1
        ):

            line = line.strip()

            if not line:
                continue

            try:

                record = json.loads(
                    line
                )

                if isinstance(
                    record,
                    dict
                ):
                    records.append(
                        record
                    )

            except json.JSONDecodeError as exc:

                print(
                    f"Warning: invalid JSON "
                    f"on line {line_number}: {exc}"
                )

    return records


# ============================================================
# EXACT / NORMALIZED MATCH
# ============================================================

def exact_match(
    company_name: str,
    seed_entities: List[Dict[str, Any]]
) -> str:

    normalized = normalize_name(
        company_name
    )

    if not normalized:
        return ""

    for entity in seed_entities:

        if normalized == entity[
            "normalized_name"
        ]:

            return entity[
                "canonical_name"
            ]

    return ""


# ============================================================
# FUZZY MATCH
# ============================================================

def fuzzy_match(
    company_name: str,
    seed_entities: List[Dict[str, Any]],
    threshold: float = 0.88,
) -> Tuple[str, float]:

    normalized = normalize_name(
        company_name
    )

    if not normalized:
        return "", 0.0

    best_name = ""
    best_score = 0.0

    for entity in seed_entities:

        candidate = entity[
            "normalized_name"
        ]

        score = SequenceMatcher(
            None,
            normalized,
            candidate
        ).ratio()

        if score > best_score:

            best_score = score

            best_name = entity[
                "canonical_name"
            ]

    if best_score >= threshold:

        return (
            best_name,
            best_score
        )

    return "", best_score


# ============================================================
# PRODUCT NAME MATCH
# ============================================================

def product_match(
    product_name: str
) -> str:

    normalized = normalize_name(
        product_name
    )

    if not normalized:
        return ""

    # Exact product mapping
    if normalized in PRODUCT_MAPPING:

        return PRODUCT_MAPPING[
            normalized
        ]

    # Check whether known product appears
    # inside the product name.

    for product, company in PRODUCT_MAPPING.items():

        normalized_product = normalize_name(
            product
        )

        if not normalized_product:
            continue

        if normalized_product in normalized:

            return company

    return ""


# ============================================================
# RESOLVE COMPANY
# ============================================================

def resolve_company(
    record: Dict[str, Any],
    seed_entities: List[Dict[str, Any]]
) -> Tuple[str, str, float]:

    company_candidates = [

        record.get(
            "canonical_company_name",
            ""
        ),

        record.get(
            "company",
            ""
        ),

        record.get(
            "canonical_entity",
            ""
        ),

    ]

    # --------------------------------------------------------
    # 1. Exact company match
    # --------------------------------------------------------

    for candidate in company_candidates:

        candidate = clean_text(
            candidate
        )

        if not candidate:
            continue

        matched = exact_match(
            candidate,
            seed_entities
        )

        if matched:

            return (
                matched,
                "exact_normalized",
                1.0
            )

    # --------------------------------------------------------
    # 2. Domain match
    # --------------------------------------------------------

    website = record.get(
        "website_url",
        ""
    )

    if not website:

        website = record.get(
            "_source_url",
            ""
        )

    if not website:

        website = record.get(
            "source_url",
            ""
        )

    domain = extract_domain(
        website
    )

    domain_company = resolve_domain(
        domain
    )

    if domain_company:

        return (
            domain_company,
            "domain",
            0.99
        )

    # --------------------------------------------------------
    # 3. Product name match
    # --------------------------------------------------------

    product_name = record.get(
        "name",
        ""
    )

    if not product_name:

        product_name = record.get(
            "_source_name",
            ""
        )

    product_company = product_match(
        product_name
    )

    if product_company:

        return (
            product_company,
            "product_mapping",
            0.98
        )

    # --------------------------------------------------------
    # 4. Fuzzy company match
    # --------------------------------------------------------

    for candidate in company_candidates:

        candidate = clean_text(
            candidate
        )

        if not candidate:
            continue

        matched, score = fuzzy_match(
            candidate,
            seed_entities
        )

        if matched:

            return (
                matched,
                "fuzzy",
                round(score, 4)
            )

    # --------------------------------------------------------
    # 5. Product fuzzy matching
    # --------------------------------------------------------

    normalized_product = normalize_name(
        product_name
    )

    if normalized_product:

        best_company = ""
        best_score = 0.0

        for entity in seed_entities:

            candidate = entity[
                "normalized_name"
            ]

            score = SequenceMatcher(
                None,
                normalized_product,
                candidate
            ).ratio()

            if score > best_score:

                best_score = score
                best_company = entity[
                    "canonical_name"
                ]

        if best_score >= 0.90:

            return (
                best_company,
                "product_fuzzy",
                round(best_score, 4)
            )

    return "", "unmatched", 0.0


# ============================================================
# PROCESS RECORD
# ============================================================

def process_record(
    record: Dict[str, Any],
    seed_entities: List[Dict[str, Any]]
) -> Tuple[
    Dict[str, Any],
    bool,
    str
]:

    result = dict(record)

    canonical_company, method, confidence = (
        resolve_company(
            record,
            seed_entities
        )
    )

    result[
        "canonical_company_name"
    ] = canonical_company

    result[
        "_entity_resolution_method"
    ] = method

    result[
        "_entity_resolution_confidence"
    ] = confidence

    result[
        "_resolved_at"
    ] = datetime.now(
        timezone.utc
    ).isoformat()

    result[
        "_entity_resolution_version"
    ] = "1.0"

    # Keep company populated when we successfully
    # discovered it from domain/product mapping.

    if canonical_company:

        result["company"] = (
            canonical_company
        )

        return (
            result,
            True,
            ""
        )

    # Determine useful unmatched value
    unmatched_value = clean_text(
        record.get(
            "company",
            ""
        )
    )

    if not unmatched_value:

        unmatched_value = clean_text(
            record.get(
                "name",
                record.get(
                    "_source_name",
                    ""
                )
            )
        )

    return (
        result,
        False,
        unmatched_value
    )


# ============================================================
# SAVE JSONL
# ============================================================

def save_jsonl(
    records: List[Dict[str, Any]],
    file_path: Path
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
# SAVE CSV
# ============================================================

def save_csv(
    records: List[Dict[str, Any]],
    file_path: Path
):

    file_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    if not records:

        with file_path.open(
            "w",
            encoding="utf-8",
            newline=""
        ) as file:
            file.write("")

        return

    fields = set()

    for record in records:

        fields.update(
            record.keys()
        )

    fieldnames = sorted(
        fields
    )

    with file_path.open(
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
# SAVE UNMATCHED
# ============================================================

def save_unmatched(
    records: List[Dict[str, Any]]
):

    rows = []

    for record in records:

        rows.append({

            "name":
                record.get(
                    "name",
                    record.get(
                        "_source_name",
                        ""
                    )
                ),

            "company":
                record.get(
                    "company",
                    ""
                ),

            "website_url":
                record.get(
                    "website_url",
                    record.get(
                        "_source_url",
                        ""
                    )
                ),

            "domain":
                extract_domain(
                    record.get(
                        "website_url",
                        record.get(
                            "_source_url",
                            ""
                        )
                    )
                ),

            "resolution_method":
                record.get(
                    "_entity_resolution_method",
                    ""
                ),

            "resolution_confidence":
                record.get(
                    "_entity_resolution_confidence",
                    0
                ),
        })

    save_csv(
        rows,
        UNMATCHED_CSV
    )


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print("=" * 60)
    print(
        "PHASE IV - DETERMINISTIC ENTITY RESOLUTION"
    )
    print("=" * 60)

    print()
    print(
        "Loading Phase III output..."
    )

    # --------------------------------------------------------
    # Seed database
    # --------------------------------------------------------

    seed_entities = load_seed_database()

    print(
        f"Seed entities: "
        f"{len(seed_entities)}"
    )

    # --------------------------------------------------------
    # Input records
    # --------------------------------------------------------

    records = load_jsonl(
        INPUT_FILE
    )

    print(
        f"Records loaded: "
        f"{len(records)}"
    )

    if not records:

        print(
            "No records found."
        )

        return

    # --------------------------------------------------------
    # Counters
    # --------------------------------------------------------

    resolved_records = []

    unmatched_records = []

    exact_count = 0

    fuzzy_count = 0

    domain_count = 0

    product_mapping_count = 0

    product_fuzzy_count = 0

    missing_company_count = 0

    canonical_companies = set()

    # --------------------------------------------------------
    # Process
    # --------------------------------------------------------

    for index, record in enumerate(
        records,
        start=1
    ):

        result, resolved, unmatched_value = (
            process_record(
                record,
                seed_entities
            )
        )

        method = result.get(
            "_entity_resolution_method",
            ""
        )

        if resolved:

            resolved_records.append(
                result
            )

            canonical_company = result.get(
                "canonical_company_name",
                ""
            )

            if canonical_company:

                canonical_companies.add(
                    canonical_company
                )

            if method == "exact_normalized":

                exact_count += 1

            elif method == "fuzzy":

                fuzzy_count += 1

            elif method == "domain":

                domain_count += 1

            elif method == "product_mapping":

                product_mapping_count += 1

            elif method == "product_fuzzy":

                product_fuzzy_count += 1

        else:

            unmatched_records.append(
                result
            )

            if not clean_text(
                record.get(
                    "company",
                    ""
                )
            ):

                missing_company_count += 1

        if index % 100 == 0:

            print(
                f"Processed "
                f"{index}/{len(records)}"
            )

    # --------------------------------------------------------
    # Save
    # --------------------------------------------------------

    save_jsonl(
        resolved_records,
        OUTPUT_JSONL
    )

    save_csv(
        resolved_records,
        OUTPUT_CSV
    )

    save_unmatched(
        unmatched_records
    )

    # --------------------------------------------------------
    # Statistics
    # --------------------------------------------------------

    total = len(records)

    resolved = len(
        resolved_records
    )

    coverage = (
        resolved / total * 100
        if total
        else 0
    )

    # --------------------------------------------------------
    # Report
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print(
        "PHASE IV ENTITY RESOLUTION REPORT"
    )
    print("=" * 60)

    print(
        f"Input records: "
        f"{total}"
    )

    print(
        f"Seed entities: "
        f"{len(seed_entities)}"
    )

    print(
        f"Unique canonical companies: "
        f"{len(canonical_companies)}"
    )

    print()

    print(
        f"Exact / normalized matches: "
        f"{exact_count}"
    )

    print(
        f"Domain matches: "
        f"{domain_count}"
    )

    print(
        f"Product mappings: "
        f"{product_mapping_count}"
    )

    print(
        f"Fuzzy matches: "
        f"{fuzzy_count}"
    )

    print(
        f"Product fuzzy matches: "
        f"{product_fuzzy_count}"
    )

    print(
        f"Missing company names: "
        f"{missing_company_count}"
    )

    print(
        f"Unmatched companies: "
        f"{len(unmatched_records)}"
    )

    print()

    print(
        f"Resolution coverage: "
        f"{coverage:.2f}%"
    )

    print()

    print(
        "Resolved JSONL:"
    )

    print(
        f"  {OUTPUT_JSONL}"
    )

    print()

    print(
        "Resolved CSV:"
    )

    print(
        f"  {OUTPUT_CSV}"
    )

    print()

    print(
        "Unmatched CSV:"
    )

    print(
        f"  {UNMATCHED_CSV}"
    )

    print()
    print("=" * 60)
    print(
        "PHASE IV COMPLETED"
    )
    print("=" * 60)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    try:

        main()

    except KeyboardInterrupt:

        print()
        print(
            "Phase IV stopped by user."
        )

    except Exception as exc:

        print()
        print("=" * 60)
        print(
            "PHASE IV ERROR"
        )
        print("=" * 60)

        print(
            str(exc)
        )