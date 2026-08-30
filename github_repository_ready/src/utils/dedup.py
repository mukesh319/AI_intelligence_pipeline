from src.models.schemas import ResearchPaperRecord


def deduplicate_research_papers(
    records: list[ResearchPaperRecord],
) -> list[ResearchPaperRecord]:
    """
    Remove duplicate research papers using the canonical paper URL.
    Keeps the first occurrence.
    """

    seen: set[str] = set()
    unique_records: list[ResearchPaperRecord] = []

    for record in records:
        paper_url = str(record.content.paper_url).rstrip("/").lower()

        if paper_url in seen:
            continue

        seen.add(paper_url)
        unique_records.append(record)

    return unique_records