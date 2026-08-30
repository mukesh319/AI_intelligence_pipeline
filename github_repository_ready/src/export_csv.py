import csv
import json
from pathlib import Path


INPUT_FILE = Path("data/output/research_papers.jsonl")
OUTPUT_FILE = Path("data/output/research_papers.csv")


def export_jsonl_to_csv():
    rows = []

    with INPUT_FILE.open("r", encoding="utf-8") as file:
        for line in file:
            record = json.loads(line)

            content = record["content"]

            rows.append({
                "schemaVersion": record["schemaVersion"],
                "recordType": record["recordType"],
                "source_name": record["source"]["name"],
                "source_url": record["source"]["url"],
                "title": content["title"],
                "authors": ", ".join(content["authors"]),
                "paper_url": content["paper_url"],
                "github_url": content["github_url"],
                "github_stars": content["github_stars"],
                "published_date": content["published_date"],
                "collectedAt": record["collectedAt"],
            })

    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=rows[0].keys(),
        )

        writer.writeheader()
        writer.writerows(rows)

    print(f"Exported {len(rows)} records")
    print(f"CSV: {OUTPUT_FILE}")


if __name__ == "__main__":
    export_jsonl_to_csv()