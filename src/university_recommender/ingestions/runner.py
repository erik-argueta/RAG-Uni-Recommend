from typing import Any
from university_recommender.config import settings
from university_recommender.ingestions.base import save_records
from university_recommender.ingestions.catalog_parser import parse_raw_catalog_json


def run_ingestion() -> None:
    raw_files = settings.data_raw_dir.glob("*.json")

    if not raw_files:
        raise FileNotFoundError(f"No raw JSON files found in {settings.data_raw_dir}")
    
    all_records: list[dict[str, Any]] = []

    for raw_file in raw_files:
        all_records.extend(parse_raw_catalog_json(raw_file))

    if not all_records:
        raise ValueError("No records were parsed from the raw JSON files.")

    save_records(all_records, settings.data_processed_dir / "catalog_records.json")