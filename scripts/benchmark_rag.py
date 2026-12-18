"""Benchmark latency, retrieval coverage, and citation grounding for the RAG pipeline."""
# run in terminal with:
# uv run python scripts/benchmark_rag.py

import statistics
import time
from university_recommender.config import settings
from university_recommender.recommendations import (
    ChromaCatalogRetriever,
    FixtureRetriever,
    NRPClient,
    StudentPreferences,
    recommend,
)

TEST_PROFILES: list[tuple[str, StudentPreferences]] = [
    (
        "AI & Machine Learning",
        StudentPreferences(
            interests=("artificial intelligence", "machine learning", "neural networks"),
            academic_goals=("software engineering", "hands-on AI electives"),
            preferred_major="Computer Science",
            universities=("CSU Fullerton", "CSU Long Beach"),
        ),
    ),
    (
        "Cybersecurity & Networks",
        StudentPreferences(
            interests=("cybersecurity", "network security", "cryptography"),
            academic_goals=("security analyst career", "practical lab coursework"),
            preferred_major="Computer Science",
            universities=("CSU Fullerton", "CSU Long Beach"),
        ),
    ),
    (
        "Software Engineering & Systems",
        StudentPreferences(
            interests=("software engineering", "databases", "operating systems"),
            academic_goals=("industry readiness", "full-stack development"),
            preferred_major="Computer Science",
            universities=("CSU Fullerton", "CSU Long Beach"),
        ),
    ),
    (
        "Data Science & Algorithms",
        StudentPreferences(
            interests=("data science", "algorithms", "data mining"),
            academic_goals=("graduate school preparation", "research"),
            preferred_major="Computer Science",
            universities=("CSU Fullerton", "CSU Long Beach"),
        ),
    ),
    (
        "Unsupported Major Edge Case",
        StudentPreferences(
            interests=("robotics", "embedded systems"),
            academic_goals=("hardware design"),
            preferred_major="Mechanical Engineering",
            universities=("CSU Fullerton", "CSU Long Beach"),
        ),
    ),
]


def run_benchmark(variant_name: str, retriever, llm: NRPClient) -> dict:
    latencies: list[float] = []
    valid_responses = 0
    total_findings = 0
    total_citations = 0

    print(f"\nRunning benchmark: {variant_name} ({len(TEST_PROFILES)} queries)...")
    for label, prefs in TEST_PROFILES:
        start = time.perf_counter()
        try:
            rec = recommend(preferences=prefs, retriever=retriever, llm=llm)
            elapsed = time.perf_counter() - start
            latencies.append(elapsed)
            valid_responses += 1

            findings_count = len(rec.findings)
            citations_count = sum(len(f.citations) for f in rec.findings)
            total_findings += findings_count
            total_citations += citations_count

            print(
                f"  [OK] {label:<30} | {elapsed:5.2f}s | "
                f"Findings: {findings_count} | Citations: {citations_count} | "
                f"Limitations: {len(rec.limitations)}"
            )
        except Exception as exc:
            elapsed = time.perf_counter() - start
            latencies.append(elapsed)
            print(f"  [ERR] {label:<29} | {elapsed:5.2f}s | {exc}")

    avg_latency = statistics.mean(latencies) if latencies else 0.0
    pass_rate = valid_responses / len(TEST_PROFILES)
    return {
        "variant": variant_name,
        "queries": len(TEST_PROFILES),
        "pass_rate": pass_rate,
        "avg_findings": total_findings / max(valid_responses, 1),
        "avg_citations": total_citations / max(valid_responses, 1),
        "avg_latency": avg_latency,
    }


def main() -> None:
    llm = NRPClient()

    variants = [
        ("Offline Fixture RAG (`FixtureRetriever`)", FixtureRetriever(settings.data_raw_dir)),
        ("Dense Vector Search RAG (`ChromaCatalogRetriever`)", ChromaCatalogRetriever(courses_per_school=4)),
    ]

    summaries = [run_benchmark(name, retriever, llm) for name, retriever in variants]

    print("\n=== Markdown Table for Section 6.2 ===")
    print("| Model / Pipeline Variant | Test Queries | Citation Validation Pass Rate | Avg. Findings / Query | Avg. Citations / Query | Avg. Response Latency (s) |")
    print("|---|---|---|---|---|---|")
    for s in summaries:
        print(
            f"| {s['variant']} | {s['queries']} | {s['pass_rate']:.2f} | "
            f"{s['avg_findings']:.1f} | {s['avg_citations']:.1f} | {s['avg_latency']:.2f}s |"
        )


if __name__ == "__main__":
    main()
