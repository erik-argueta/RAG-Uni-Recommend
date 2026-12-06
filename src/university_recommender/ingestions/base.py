import json
import re
from pathlib import Path
from typing import Any

def load_json(json_path: Path) -> Any:
    if not json_path.exists():
        raise FileNotFoundError(f"JSON file not found: {json_path}")
    return json.loads(json_path.read_text(encoding="utf-8"))

def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")

def make_course_id(university_slug: str, course_code: str, catalog_year: str) -> str:
    start_year = catalog_year.split("-")[0].strip()
    return f"{university_slug}-{course_code.strip().lower()}-{start_year}"

def make_degree_id(university_slug: str, degree_name: str, major: str, catalog_year: str) -> str:
    start_year = catalog_year.split("-")[0].strip()
    return f"{university_slug}-{slugify(degree_name)}-{slugify(major)}-{start_year}"

def save_records(records: list[dict], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(records, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )