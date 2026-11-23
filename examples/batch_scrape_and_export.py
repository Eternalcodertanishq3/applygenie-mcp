"""ApplyGenie Batch Scraping and Multi-Format Export Example.

Demonstrates scraping multiple job URLs or offline HTML documents,
normalizing compensation, skills, and extracting data into Markdown, JSON, and CSV.
"""

import asyncio
from pathlib import Path

from applygenie.scraper.engine import JobScraperEngine, extract_job_details
from applygenie.scraper.exporter import (
    export_to_csv,
    export_to_json,
    export_to_markdown,
    export_batch_to_markdown,
)
from applygenie.scraper.models import JobPosting, JobLocation, RemotePolicy, SalaryInfo, EmploymentType


SAMPLE_JOBS = [
    JobPosting(
        id="job-stripe-001",
        url="https://boards.greenhouse.io/stripe/jobs/1001",
        title="Staff Infrastructure Engineer",
        company="Stripe",
        location=JobLocation(city="San Francisco", state="CA", country="USA", remote_policy=RemotePolicy.HYBRID),
        employment_type=EmploymentType.FULL_TIME,
        salary=SalaryInfo(min_amount=210000, max_amount=270000, currency="USD", period="yearly"),
        skills=["Go", "Kubernetes", "AWS", "Terraform", "Distributed Systems", "gRPC"],
        requirements=["7+ years in distributed systems", "Experience scaling high-throughput networks"],
        source_ats="greenhouse",
    ),
    JobPosting(
        id="job-datadog-002",
        url="https://jobs.lever.co/datadog/2002",
        title="Senior Python Backend Engineer",
        company="Datadog",
        location=JobLocation(city="New York", state="NY", country="USA", remote_policy=RemotePolicy.REMOTE),
        employment_type=EmploymentType.FULL_TIME,
        salary=SalaryInfo(min_amount=175000, max_amount=215000, currency="USD", period="yearly"),
        skills=["Python", "PostgreSQL", "Kafka", "Redis", "Docker", "FastAPI"],
        requirements=["5+ years Python backend development", "Deep experience with async concurrency"],
        source_ats="lever",
    ),
    JobPosting(
        id="job-figma-003",
        url="https://jobs.ashbyhq.com/figma/3003",
        title="Full Stack Software Engineer",
        company="Figma",
        location=JobLocation(city="San Francisco", state="CA", country="USA", remote_policy=RemotePolicy.HYBRID),
        employment_type=EmploymentType.FULL_TIME,
        salary=SalaryInfo(min_amount=160000, max_amount=200000, currency="USD", period="yearly"),
        skills=["TypeScript", "React", "Rust", "WebAssembly", "Node.js"],
        requirements=["3+ years building high-performance web applications", "Proficiency in React and TypeScript"],
        source_ats="ashby",
    ),
]


def main():
    print("=" * 65)
    print("🧞‍♂️ APPLYGENIE BATCH SCRAPE & EXPORT DEMONSTRATION 🧞‍♂️")
    print("=" * 65)

    print(f"\nProcessing {len(SAMPLE_JOBS)} sample structured job postings...")

    # 1. Export Batch to Markdown Summary
    md_summary = export_batch_to_markdown(SAMPLE_JOBS)
    print("\n--- BATCH MARKDOWN TABLE (PREVIEW) ---")
    print("\n".join(md_summary.split("\n")[:12]))

    # 2. Export to JSON
    json_data = export_to_json(SAMPLE_JOBS, indent=2)
    print(f"\n✓ Serialized {len(SAMPLE_JOBS)} jobs to JSON ({len(json_data)} bytes)")

    # 3. Export to CSV
    csv_data = export_to_csv(SAMPLE_JOBS)
    print("\n--- CSV EXPORT (PREVIEW) ---")
    print("\n".join(csv_data.split("\n")[:4]))

    # 4. Save to files in ~/.applygenie/exports/
    from applygenie.config import EXPORTS_DIR
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    
    csv_file = EXPORTS_DIR / "sample_batch_export.csv"
    csv_file.write_text(csv_data, encoding="utf-8")
    print(f"\n✓ Saved CSV export to: {csv_file}")

    print("\n" + "=" * 65)
    print("✨ Batch export completed successfully!")
    print("=" * 65)


if __name__ == "__main__":
    main()
