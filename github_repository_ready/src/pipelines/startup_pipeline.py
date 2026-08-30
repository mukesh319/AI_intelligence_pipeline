import asyncio
import json
from pathlib import Path

from src.crawlers.producthunt import fetch_product_hunt
from src.crawlers.futurepedia import fetch_futurepedia


OUTPUT_FILE = Path(
    "data/output/startup_products.jsonl"
)


async def collect_startup_products():

    print("=" * 60)
    print("STARTUP / AI PRODUCT PIPELINE")
    print("=" * 60)

    # --------------------------------------------------
    # 1. Collect Product Hunt
    # --------------------------------------------------

    print()
    print("Collecting Product Hunt products...")

    product_hunt_records = await fetch_product_hunt(
        target=1000
    )

    print(
        f"Product Hunt records: "
        f"{len(product_hunt_records)}"
    )

    # --------------------------------------------------
    # 2. Collect Futurepedia
    # --------------------------------------------------

    print()
    print("Collecting Futurepedia products...")

    futurepedia_records = await fetch_futurepedia(
        target=1000
    )

    print(
        f"Futurepedia records: "
        f"{len(futurepedia_records)}"
    )

    # --------------------------------------------------
    # 3. Combine
    # --------------------------------------------------

    all_records = (
        product_hunt_records
        + futurepedia_records
    )

    print()
    print(
        f"Total collected before deduplication: "
        f"{len(all_records)}"
    )

    # --------------------------------------------------
    # 4. Deduplicate by source URL
    # --------------------------------------------------

    unique_records = []
    seen_urls = set()

    for record in all_records:

        url = str(
            record.content.source_url
        )

        if not url:
            continue

        if url in seen_urls:
            continue

        seen_urls.add(url)
        unique_records.append(record)

    # --------------------------------------------------
    # 5. Save JSONL
    # --------------------------------------------------

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        for record in unique_records:

            data = record.model_dump(
                mode="json"
            )

            file.write(
                json.dumps(
                    data,
                    ensure_ascii=False
                )
                + "\n"
            )

    # --------------------------------------------------
    # 6. Quality Report
    # --------------------------------------------------

    total_records = len(unique_records)

    unique_urls = len({
        str(record.content.source_url)
        for record in unique_records
        if record.content.source_url
    })

    missing_names = sum(
        1
        for record in unique_records
        if not record.content.name
    )

    missing_source_urls = sum(
        1
        for record in unique_records
        if not record.content.source_url
    )

    print()
    print("=" * 50)
    print("DATA QUALITY REPORT")
    print("=" * 50)

    print(
        f"Total records: {total_records}"
    )

    print(
        f"Unique URLs: {unique_urls}"
    )

    print(
        f"Duplicate records: "
        f"{total_records - unique_urls}"
    )

    print(
        f"Missing names: {missing_names}"
    )

    print(
        f"Missing source URLs: "
        f"{missing_source_urls}"
    )

    print("=" * 50)

    print()
    print(
        f"Saved {total_records} records to "
        f"{OUTPUT_FILE}"
    )


if __name__ == "__main__":

    asyncio.run(
        collect_startup_products()
    )