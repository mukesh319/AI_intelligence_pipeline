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

        if source_url in seen_urls:
            continue

        seen_urls.add(source_url)

        unique_records.append(
            content
        )

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = [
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
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        for product in unique_records:

            writer.writerow({
                field: product.get(field, "")
                for field in fieldnames
            })

    print()
    print("=" * 50)
    print("PRODUCT EXPORT")
    print("=" * 50)

    print(
        f"Total products: {len(unique_records)}"
    )

    print(
        f"Unique URLs: {len(seen_urls)}"
    )

    print(
        f"Saved to: {OUTPUT_FILE}"
    )

    print("=" * 50)


if __name__ == "__main__":
    export_products()