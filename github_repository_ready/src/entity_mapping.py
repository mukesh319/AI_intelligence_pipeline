import csv
import json
import re
from pathlib import Path


INPUT_FILE = Path(
    "data/output/startup_products_enriched.jsonl"
)

OUTPUT_FILE = Path(
    "data/output/entity_mapping_final.csv"
)

MAPPED_PRODUCTS_FILE = Path(
    "data/output/startup_products_entity_mapped.jsonl"
)


# =========================================================
# Normalize text
# =========================================================

def normalize_name(name):

    if not name:
        return ""

    value = str(name).strip().lower()

    value = re.sub(
        r"[^a-z0-9\s]",
        " ",
        value
    )

    value = re.sub(
        r"\s+",
        " ",
        value
    )

    return value.strip()


# =========================================================
# Company name normalization
# =========================================================

ENTITY_MAPPINGS = {

    # OpenAI
    "open ai": "OpenAI",
    "openai": "OpenAI",
    "openai inc": "OpenAI",
    "openai llc": "OpenAI",

    # Anthropic
    "anthropic": "Anthropic",
    "anthropic ai": "Anthropic",
    "anthropic pbc": "Anthropic",

    # Google
    "google": "Google",
    "google llc": "Google",
    "google inc": "Google",

    # Google DeepMind
    "deepmind": "Google DeepMind",
    "google deep mind": "Google DeepMind",
    "google deepmind": "Google DeepMind",

    # Microsoft
    "microsoft": "Microsoft",
    "microsoft corporation": "Microsoft",
    "microsoft corp": "Microsoft",

    # Meta
    "meta": "Meta",
    "meta platforms": "Meta",
    "meta platforms inc": "Meta",

    # Amazon
    "amazon": "Amazon",
    "amazon inc": "Amazon",

    # AWS
    "aws": "Amazon Web Services",
    "amazon aws": "Amazon Web Services",
    "amazon web services": "Amazon Web Services",

    # NVIDIA
    "nvidia": "NVIDIA",
    "nvidia corporation": "NVIDIA",
    "nvidia corp": "NVIDIA",

    # Apple
    "apple": "Apple",
    "apple inc": "Apple",

    # Adobe
    "adobe": "Adobe",
    "adobe inc": "Adobe",

    # Salesforce
    "salesforce": "Salesforce",
    "salesforce inc": "Salesforce",

    # IBM
    "ibm": "IBM",
    "international business machines": "IBM",

    # Hugging Face
    "hugging face": "Hugging Face",
    "huggingface": "Hugging Face",
    "hugging face inc": "Hugging Face",

    # Perplexity
    "perplexity": "Perplexity",
    "perplexity ai": "Perplexity",

    # xAI
    "x ai": "xAI",
    "xai": "xAI",
    "xai corp": "xAI",

    # Stability AI
    "stability ai": "Stability AI",
    "stability": "Stability AI",

    # Cohere
    "cohere": "Cohere",
    "cohere ai": "Cohere",

    # Mistral
    "mistral": "Mistral AI",
    "mistral ai": "Mistral AI",

    # Scale AI
    "scale ai": "Scale AI",
    "scale": "Scale AI",

    # Databricks
    "databricks": "Databricks",
    "databricks inc": "Databricks",

    # Canva
    "canva": "Canva",
    "canva pty ltd": "Canva",

    # Figma
    "figma": "Figma",
    "figma inc": "Figma",

    # Notion
    "notion": "Notion",
    "notion labs": "Notion",

    # Grammarly
    "grammarly": "Grammarly",
    "grammarly inc": "Grammarly",

    # GitHub
    "github": "GitHub",
    "github inc": "GitHub",

    # Vercel
    "vercel": "Vercel",
    "vercel inc": "Vercel",

    # Cursor / Anysphere
    "anysphere": "Anysphere",
    "anysphere inc": "Anysphere",

    # ElevenLabs
    "elevenlabs": "ElevenLabs",
    "eleven labs": "ElevenLabs",

    # Midjourney
    "midjourney": "Midjourney",
    "mid journey": "Midjourney",
}


# =========================================================
# Product -> Company mappings
# =========================================================

PRODUCT_TO_COMPANY = {

    # OpenAI
    "chatgpt": "OpenAI",
    "chat gpt": "OpenAI",
    "gpt": "OpenAI",
    "gpt 4": "OpenAI",
    "gpt 4o": "OpenAI",
    "dall e": "OpenAI",
    "dalle": "OpenAI",
    "sora": "OpenAI",
    "openai": "OpenAI",

    # Anthropic
    "claude": "Anthropic",
    "claude ai": "Anthropic",

    # Google
    "gemini": "Google",
    "google gemini": "Google",
    "bard": "Google",
    "google ai studio": "Google",
    "vertex ai": "Google",

    # Google DeepMind
    "alphafold": "Google DeepMind",
    "alpha fold": "Google DeepMind",
    "deepmind": "Google DeepMind",

    # Microsoft
    "copilot": "Microsoft",
    "microsoft copilot": "Microsoft",
    "github copilot": "Microsoft",

    # Meta
    "llama": "Meta",
    "llama 2": "Meta",
    "llama 3": "Meta",
    "meta ai": "Meta",

    # Amazon
    "amazon q": "Amazon",
    "amazon bedrock": "Amazon Web Services",

    # NVIDIA
    "nvidia ai": "NVIDIA",
    "nvidia nemo": "NVIDIA",

    # Adobe
    "adobe firefly": "Adobe",
    "firefly": "Adobe",

    # Figma
    "figma": "Figma",

    # Canva
    "canva": "Canva",

    # GitHub
    "github": "GitHub",

    # Vercel
    "vercel": "Vercel",

    # Cursor
    "cursor": "Anysphere",

    # ElevenLabs
    "elevenlabs": "ElevenLabs",
    "eleven labs": "ElevenLabs",

    # Midjourney
    "midjourney": "Midjourney",
    "mid journey": "Midjourney",

    # Perplexity
    "perplexity": "Perplexity",
    "perplexity ai": "Perplexity",

    # Hugging Face
    "hugging face": "Hugging Face",
    "huggingface": "Hugging Face",
}


# =========================================================
# Canonicalize company
# =========================================================

def canonicalize_company(name):

    if not name:
        return ""

    normalized = normalize_name(name)

    if normalized in ENTITY_MAPPINGS:
        return ENTITY_MAPPINGS[
            normalized
        ]

    return str(name).strip()


# =========================================================
# Find company from product
# =========================================================

def identify_company(content):

    product_name = content.get(
        "name",
        ""
    )

    company_name = (
        content.get("company_name")
        or content.get("company")
        or ""
    )

    # -----------------------------------------------------
    # 1. Use actual company name if enrichment found one
    # -----------------------------------------------------

    if company_name:

        canonical = canonicalize_company(
            company_name
        )

        return (
            company_name.strip(),
            canonical,
            "enriched_company"
        )

    # -----------------------------------------------------
    # 2. Try known product -> company mapping
    # -----------------------------------------------------

    normalized_product = normalize_name(
        product_name
    )

    if normalized_product in PRODUCT_TO_COMPANY:

        canonical = PRODUCT_TO_COMPANY[
            normalized_product
        ]

        return (
            product_name.strip(),
            canonical,
            "product_mapping"
        )

    # -----------------------------------------------------
    # 3. Company unknown
    # -----------------------------------------------------

    return (
        "",
        "",
        "unknown"
    )


# =========================================================
# Load products
# =========================================================

def load_products():

    if not INPUT_FILE.exists():

        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    records = []

    with INPUT_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        for line in file:

            line = line.strip()

            if not line:
                continue

            try:

                records.append(
                    json.loads(line)
                )

            except json.JSONDecodeError as error:

                print(
                    f"Skipping invalid JSON: {error}"
                )

    return records


# =========================================================
# Build entity mapping
# =========================================================

def build_entity_mapping(records):

    rows = []
    seen = set()

    for record in records:

        content = record.get(
            "content",
            {}
        )

        product_name = content.get(
            "name",
            ""
        )

        raw_company, canonical_company, mapping_method = (
            identify_company(content)
        )

        if not canonical_company:
            continue

        normalized_company = normalize_name(
            raw_company
            if raw_company
            else canonical_company
        )

        key = (
            product_name,
            raw_company,
            canonical_company
        )

        if key in seen:
            continue

        seen.add(key)

        rows.append({

            "product_name":
                product_name,

            "raw_company_name":
                raw_company,

            "normalized_company_name":
                normalized_company,

            "canonical_company_name":
                canonical_company,

            "entity_type":
                "COMPANY",

            "mapping_method":
                mapping_method,

            "source":
                content.get(
                    "source_name",
                    ""
                ),

        })

    rows.sort(
        key=lambda row: (
            row["canonical_company_name"].lower(),
            row["product_name"].lower()
        )
    )

    return rows


# =========================================================
# Save mapping
# =========================================================

def save_entity_mapping(rows):

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = [
        "product_name",
        "raw_company_name",
        "normalized_company_name",
        "canonical_company_name",
        "entity_type",
        "mapping_method",
        "source",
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
        writer.writerows(rows)


# =========================================================
# Add canonical company to products
# =========================================================

def map_products(records):

    mapped_records = []

    for record in records:

        content = record.get(
            "content",
            {}
        )

        raw_company, canonical_company, mapping_method = (
            identify_company(content)
        )

        # Keep existing company information
        if raw_company:

            content[
                "company_name"
            ] = raw_company

        # Add canonical entity
        content[
            "canonical_company_name"
        ] = canonical_company

        # Add mapping method
        content[
            "entity_mapping_method"
        ] = mapping_method

        record[
            "content"
        ] = content

        mapped_records.append(
            record
        )

    MAPPED_PRODUCTS_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with MAPPED_PRODUCTS_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        for record in mapped_records:

            file.write(
                json.dumps(
                    record,
                    ensure_ascii=False
                )
                + "\n"
            )

    return mapped_records


# =========================================================
# Main
# =========================================================

def main():

    print("=" * 60)
    print("PHASE II - ENTITY MAPPING")
    print("=" * 60)

    print()
    print(
        f"Loading products from: {INPUT_FILE}"
    )

    records = load_products()

    print(
        f"Products loaded: {len(records)}"
    )

    # -----------------------------------------------------
    # Build mapping
    # -----------------------------------------------------

    mapping_rows = build_entity_mapping(
        records
    )

    save_entity_mapping(
        mapping_rows
    )

    # -----------------------------------------------------
    # Map products
    # -----------------------------------------------------

    mapped_records = map_products(
        records
    )

    # -----------------------------------------------------
    # Statistics
    # -----------------------------------------------------

    canonical_entities = {
        row["canonical_company_name"]
        for row in mapping_rows
        if row["canonical_company_name"]
    }

    product_mapped_count = sum(
        1
        for row in mapping_rows
        if row["mapping_method"]
        == "product_mapping"
    )

    enriched_company_count = sum(
        1
        for row in mapping_rows
        if row["mapping_method"]
        == "enriched_company"
    )

    unknown_count = sum(
        1
        for record in mapped_records
        if not record[
            "content"
        ].get(
            "canonical_company_name"
        )
    )

    print()
    print("=" * 60)
    print("ENTITY MAPPING REPORT")
    print("=" * 60)

    print(
        f"Products processed: "
        f"{len(records)}"
    )

    print(
        f"Products with mapped company: "
        f"{len(mapping_rows)}"
    )

    print(
        f"Unique canonical companies: "
        f"{len(canonical_entities)}"
    )

    print(
        f"Mapped using product rules: "
        f"{product_mapped_count}"
    )

    print(
        f"Mapped using enrichment: "
        f"{enriched_company_count}"
    )

    print(
        f"Products with unknown company: "
        f"{unknown_count}"
    )

    print()
    print(
        "Entity mapping saved to:"
    )

    print(
        OUTPUT_FILE
    )

    print()
    print(
        "Products with canonical entities saved to:"
    )

    print(
        MAPPED_PRODUCTS_FILE
    )

    print("=" * 60)


if __name__ == "__main__":

    main()