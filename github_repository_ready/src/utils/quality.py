from src.models.schemas import ResearchPaperRecord


def generate_quality_report(
    records: list[ResearchPaperRecord],
) -> dict:

    total = len(records)

    unique_urls = len({
        str(record.content.paper_url)
        for record in records
    })

    github_urls = sum(
        1
        for record in records
        if record.content.github_url is not None
    )

    github_stars_available = sum(
        1
        for record in records
        if record.content.github_stars is not None
    )

    github_zero_stars = sum(
        1
        for record in records
        if record.content.github_stars == 0
    )

    github_positive_stars = sum(
        1
        for record in records
        if (
            record.content.github_stars is not None
            and record.content.github_stars > 0
        )
    )

    missing_titles = sum(
        1
        for record in records
        if not record.content.title.strip()
    )

    return {
        "total_records": total,
        "unique_paper_urls": unique_urls,
        "duplicate_records": total - unique_urls,
        "records_with_github_url": github_urls,
        "records_with_github_stars": github_stars_available,
        "github_zero_stars": github_zero_stars,
        "github_positive_stars": github_positive_stars,
        "missing_titles": missing_titles,
    }


def print_quality_report(report: dict) -> None:

    print("\n========== DATA QUALITY REPORT ==========")

    for key, value in report.items():
        print(f"{key}: {value}")

    print("=========================================\n")