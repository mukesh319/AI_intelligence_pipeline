import csv
import json
from pathlib import Path


INPUT_FILE = Path(
    "data/output/startup_products_entity_mapped.jsonl"
)

OUTPUT_FILE = Path(
    "data/output/products_final.csv"
)


def export_startup_products():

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
            except json.JSONDecodeError:
                print(
                    "Skipping invalid JSON record"
                )

    if not records:
        raise ValueError(
            "No records found"
        )

    rows = []

    for record in records:

        content = record.get(
            "content",
            {}
        )

        rows.append({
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
            "company": content.get(
                "company",
                ""
            ),
            "canonical_entity": content.get(
                "canonical_entity",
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

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = [
        "name",
        "description",
        "website_url",
        "company",
        "canonical_entity",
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
        writer.writerows(rows)

    print()
    print("=" * 60)
    print("PHASE II - FINAL PRODUCTS CSV EXPORT")
    print("=" * 60)

    print(
        f"Input records: {len(records)}"
    )

    print(
        f"Final CSV records: {len(rows)}"
    )

    print(
        f"Records with descriptions: "
        f"{sum(1 for r in rows if r['description'])}"
    )

    print(
        f"Records with websites: "
        f"{sum(1 for r in rows if r['website_url'])}"
    )

    print(
        f"Records with companies: "
        f"{sum(1 for r in rows if r['company'])}"
    )

    print(
        f"Records with canonical entities: "
        f"{sum(1 for r in rows if r['canonical_entity'])}"
    )

    print()
    print(
        f"Saved to: {OUTPUT_FILE}"
    )

    print("=" * 60)


if __name__ == "__main__":
    export_startup_products()