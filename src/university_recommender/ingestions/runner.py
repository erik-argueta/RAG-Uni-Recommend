from university_recommender.config import settings
from university_recommender.ingestions.base import save_records
from university_recommender.ingestions.catalog_parser import parse_csuf_courses, parse_csuf_degrees


def run_ingestion() -> None:
    csuf_raw = settings.data_raw_dir / "csuf"
    all_records: list[dict] = []

    courses_file = csuf_raw / "csuf_courses.json"
    degrees_file = csuf_raw / "csuf_degrees.json"

    if courses_file.exists():
        all_records.extend(parse_csuf_courses(courses_file))
    if degrees_file.exists():
        all_records.extend(parse_csuf_degrees(degrees_file))

    save_records(all_records, settings.data_processed_dir / "catalog_records.json")