import asyncio
import subprocess
import sys


def run_command(command):
    """Run a Python module and stop if it fails."""

    print()
    print("=" * 60)
    print(f"RUNNING: {command}")
    print("=" * 60)

    result = subprocess.run(
        [sys.executable, "-m", command],
        check=False
    )

    if result.returncode != 0:
        print()
        print(f"FAILED: {command}")
        sys.exit(result.returncode)

    print()
    print(f"COMPLETED: {command}")


async def main():

    print()
    print("=" * 60)
    print("       AI INTELLIGENCE PIPELINE")
    print("=" * 60)

    # --------------------------------------------------
    # 1. Collect research papers
    # --------------------------------------------------

    run_command("src.main")

    # --------------------------------------------------
    # 2. Export research papers to CSV
    # --------------------------------------------------

    run_command("src.export_csv")

    # --------------------------------------------------
    # 3. Collect AI startup / product data
    # --------------------------------------------------

    run_command("src.pipelines.startup_pipeline")

    # --------------------------------------------------
    # 4. Enrich startup descriptions
    # --------------------------------------------------

    run_command("src.enrich_startup_products")

    # --------------------------------------------------
    # 5. Resolve startup websites
    # --------------------------------------------------

    run_command("src.resolve_product_websites")

    # --------------------------------------------------
    # 6. Export final startup dataset
    # --------------------------------------------------

    run_command("src.export_final_startup_csv")

    print()
    print("=" * 60)
    print("       PIPELINE COMPLETED SUCCESSFULLY")
    print("=" * 60)

    print()
    print("Generated datasets:")
    print("  - Research papers JSONL")
    print("  - Research papers CSV")
    print("  - Startup products JSONL")
    print("  - Enriched startup products JSONL")
    print("  - Final startup products JSONL")
    print("  - Final startup products CSV")


if __name__ == "__main__":

    asyncio.run(main())