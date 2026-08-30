import csv
import json
from pathlib import Path


INPUT_FILES = [
    Path("data/output/startup_products.jsonl"),
    Path("data/output/futurepedia_products.jsonl"),
]

OUTPUT_FILE = Path(
    "data/output/products.csv"
)


def load_records():

    records = []

    for input_file in INPUT_FILES:

        if not input_file.exists():
            print(f"File not found: {input_file}")
            continue

        print(f"Reading: {input_file}")

        with input_file.open(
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

                except json.JSONDecodeError:
                    print(
                        f"Skipping invalid JSON in {input_file}"
                    )

    return records


def export_products():

    records = load_records()

    print()
    print(
        f"Total records loaded: {len(records)}"
    )

    unique_records = []
    seen_urls = set()

    for record in records:

        content = record.get(
            "content",
            {}
        )

        source_url = content.get(
            "source_url"
        )

        if not source_url:
            continue

        # Remove duplicates
        if source_url in seen_urls:
            continue

        seen_urls.add(source_url)

        unique_records.append(
            record
        )

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = [
        "schemaVersion",
        "recordType",
        "name",
        "description",
        "website_url",
        "category",
        "source_name",
        "source_url",
        "collectedAt",
    ]

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        for record in unique_records:

            content = record.get(
                "content",
                {}
            )

            writer.writerow({

                "schemaVersion": record.get(
                    "schemaVersion",
                    "1.0"
                ),

                "recordType": record.get(
                    "recordType",
                    "AI_STARTUP_PRODUCT"
                ),

                "name": content.get(
                    "name",
                    ""
                ),

                "description": content.get(
                    "description",
                    ""
                ),

                "website_url": content.get(
                    "website_url",
                    ""
                ),

                "category": content.get(
                    "category",
                    ""
                ),

                "source_name": content.get(
                    "source_name",
                    ""
                ),

                "source_url": content.get(
                    "source_url",
                    ""
                ),

                "collectedAt": content.get(
                    "collectedAt",
                    ""
                ),
            })

    print()
    print("=" * 60)
    print("PRODUCTS CSV EXPORT")
    print("=" * 60)

    print(
        f"Records loaded: {len(records)}"
    )

    print(
        f"Unique products: {len(unique_records)}"
    )

    print(
        f"Duplicate products removed: "
        f"{len(records) - len(unique_records)}"
    )

    print(
        f"Saved to: {OUTPUT_FILE}"
    )

    print("=" * 60)


if __name__ == "__main__":
    export_products()