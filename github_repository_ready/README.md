# AI Intelligence Pipeline

A multi-stage AI intelligence collection pipeline covering research papers, startups/products, jobs, news, extraction, deterministic entity resolution, asynchronous crawling, and production architecture.

## Pipeline phases

1. **Phase I — Research ingestion**
   - Async research-paper collection
   - Paper URLs and GitHub repository extraction
   - GitHub star enrichment
   - Pydantic validation
   - JSONL/CSV output

2. **Phase II — Fresh AI jobs**
   - Multiple job sources
   - AI-job filtering
   - URL deduplication
   - 24-hour freshness filtering
   - Last-run tracking

3. **Phase III — Multi-tier extraction**
   - Gemini Flash → Groq Llama → DeepSeek fallback architecture
   - Conservative payload limits
   - Intelligent chunking and semantic-density selection
   - HTTP 413 handling
   - HTTP 429 exponential backoff + jitter
   - Deterministic local fallback when API keys are not configured

4. **Phase IV — Deterministic entity resolution**
   - Seed canonical entity list
   - Name normalization
   - Domain mapping
   - Product mappings
   - Conservative fuzzy matching
   - Auditable entity mapping output

5. **Phase V — Anti-bot & scale thinking**
   - asyncio + aiohttp
   - Bounded concurrency
   - Timeouts and retries
   - Block/challenge detection
   - Responsible handling of protected sources without bypassing access controls

6. **Phase VI — Production architecture**
   - Horizontal workers
   - Distributed queues
   - PostgreSQL system of record
   - pgvector for semantic search
   - Optional graph database for relationship-heavy intelligence
   - Object storage for raw documents
   - Centralized monitoring

## Setup

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add credentials only if you want live LLM providers.

## Run

From the project root:

```powershell
python -m src.main --papers 1000
python -m src.crawlers.jobs
python -m src.crawlers.news
python -m src.llm_extraction
python -m src.entity_resolution
python -m src.anti_bot_crawler
```

## Trial output snapshot

The supplied trial output was validated before packaging:

| Dataset | Rows |
|---|---:|
| Startups | 1,054 |
| Products | 1,054 |
| Research Papers | 1,000 |
| Jobs | 34 |
| News | 10 |
| Entity Mapping Log | 180 |

The research-paper CSV contains `github_stars`; 676 of 1,000 records have a populated star value in the supplied file. Missing repository/star values are kept empty rather than fabricated.

## Google Sheets

`AI_Intelligence_Pipeline_Google_Sheets_Import.xlsx` contains exactly six tabs:

- Startups
- Products
- Research Papers
- Jobs
- News
- Entity Mapping Log

Upload it to Google Drive, open it with Google Sheets, verify the six tabs, enable the required sharing permission, and copy the sheet link into the submission form.

## Security

**Never commit `.env`, service-account JSON files, tokens, or other credentials.**

The original uploaded project archive contained local credential files. They are intentionally excluded from the GitHub-ready package. If any credential has ever been committed to Git or shared publicly, revoke/rotate it before publishing.

## Architecture

See `docs/architecture.pdf` for the Phase VI production design.
