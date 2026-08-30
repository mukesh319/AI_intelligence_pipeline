import json
from pathlib import Path

from src.models.schemas import ResearchPaperRecord


def write_jsonl(records: list[ResearchPaperRecord], path: str) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)

    with output.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(
                json.dumps(
                    record.model_dump(mode="json"),
                    ensure_ascii=False,
                )
                + "\n"
            )
