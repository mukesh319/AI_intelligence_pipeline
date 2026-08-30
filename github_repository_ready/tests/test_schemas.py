from datetime import datetime, timezone

from src.models.schemas import ResearchPaperContent, ResearchPaperRecord, Source


def test_research_paper_schema():
    record = ResearchPaperRecord(
        source=Source(
            name="arXiv",
            url="https://arxiv.org/abs/1706.03762",
        ),
        content=ResearchPaperContent(
            title="Attention Is All You Need",
            authors=["Ashish Vaswani"],
            paper_url="https://arxiv.org/abs/1706.03762",
            github_url=None,
            github_stars=None,
            published_date=datetime(2017, 6, 12, tzinfo=timezone.utc),
        ),
    )

    assert record.recordType == "RESEARCH_PAPER"
    assert record.schemaVersion == "1.0"
