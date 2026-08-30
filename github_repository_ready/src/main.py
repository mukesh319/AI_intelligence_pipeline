import argparse
import asyncio
import os

from dotenv import load_dotenv
from src.utils.quality import generate_quality_report, print_quality_report
from src.crawlers.arxiv import collect_research_papers
from src.storage.jsonl import write_jsonl
from src.utils.dedup import deduplicate_research_papers


def parse_args():
    parser = argparse.ArgumentParser(description="AI Intelligence Pipeline")
    parser.add_argument("--papers", type=int, default=1000)
    parser.add_argument("--output", default="data/output/research_papers.jsonl")
    return parser.parse_args()


async def async_main():
    load_dotenv()
    args = parse_args()

    concurrency = int(os.getenv("MAX_CONCURRENCY", "20"))
    batch_size = int(os.getenv("ARXIV_BATCH_SIZE", "100"))
    github_token = os.getenv("GITHUB_TOKEN") or None

    print(f"Collecting {args.papers} AI research papers...")
    records = await collect_research_papers(
        args.papers,
        concurrency=concurrency,
        batch_size=batch_size,
        github_token=github_token,
    )
    records = deduplicate_research_papers(records)

    write_jsonl(records, args.output)
    
    report = generate_quality_report(records)
    print_quality_report(report)

    with_github = sum(
        1 for r in records if r.content.github_url is not None
    )
    print(f"Saved {len(records)} records to {args.output}")
    print(f"Records with GitHub URL: {with_github}")
    print(
        "Note: GitHub stars are current API values when a repository was found."
    )


if __name__ == "__main__":
    asyncio.run(async_main())
