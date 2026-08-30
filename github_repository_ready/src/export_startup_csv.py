import json
import csv
from pathlib import Path


INPUT_FILE = Path(
    "data/output/startup_products_entity_mapped.jsonl"
)

OUTPUT_FILE = Path(
    "data/output/products_final.csv"
)


def export_to_csv():

    records = []

    with open(
        INPUT_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        for line in file:

            if line.strip():

                records.append(
                    json.loads(line)
                )

    rows = []

    for record in records:

        content = record["content"]

        rows.append({
            "name": content.get("name"),
            "description": content.get("description"),
            "website_url": content.get("website_url"),
            "category": content.get("category"),
            "source_name": content.get("source_name"),
            "source_url": content.get("source_url"),
            "collectedAt": content.get("collectedAt"),
        })

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "name",
                "description",
                "website_url",
                "category",
                "source_name",
                "source_url",
                "collectedAt",
            ]
        )

        writer.writeheader()
        writer.writerows(rows)

    print(
        f"Exported {len(rows)} startup/product records"
    )

    print(
        f"CSV: {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    export_to_csv()