from pathlib import Path
from typing import Any
from university_recommender.ingestions.base import load_json, make_course_id, make_degree_id

UNIVERITY_NAME = "California State University, Fullerton"
UNIVERSITY_SLUG = "csuf"

def parse_csuf_courses(
        json_path: Path,
        default_department: str = "Computer Science",
        catalog_year: str = "2026-2027",
        default_source_url: str = "",
) -> list[dict[str, Any]]:
    raw_data = load_json(json_path)
    items = raw_data if isinstance(raw_data, list) else raw_data.get("courses", [raw_data])
    records: list[dict[str, Any]] = []

    for item in items:
        course_code = str(item.get("coursecode") or item.get("code") or "").strip()
        course_title = str(item.get("course_title") or item.get("title") or "").strip()
        if not course_code or not course_title:
            continue

        year = str(item.get("year") or catalog_year).strip()
        prereqs = [p.strip() for p in prereqs.split(",") if p.strip()]

        records.append(
            {
                "id": item.get("id") or make_course_id(UNIVERSITY_SLUG, course_code, year),
                "record_type": "course",
                "university": UNIVERITY_NAME,
                "department": str(item.get("department") or default_department).strip(),
                "course_code": course_code,
                "course_title": course_title,
                "description": str(item.get("description") or "").strip(),
                "prerequisites": prereqs,
                "catalog_year": year,
                "source_url": str(item.get("source_url") or default_source_url).strip(), #need to add json file location 
            }
        )
    return records

def parse_csuf_degrees(
        json_path: Path,
        default_degree: str = "Bachelor of Science",
        catalog_year: str = "2026-2027",
        default_source_url: str = "",
) -> list[dict[str, Any]]:
    raw_data = load_json(json_path)
    items = raw_data if isinstance(raw_data, list) else raw_data.get("programs", [raw_data])
    records: list[dict[str ,Any]] = []

    for item in items:
        major = str(item.get("major") or item.get("program") or "").strip()
        if not major:
            continue

        degree = str(item.get("degree") or default_degree).strip()
        year = str(item.get("year") or catalog_year).strip()

        records.append(
            {
                "id": item.get("id") or make_degree_id(UNIVERSITY_SLUG, "bs", major, year),
                "record_type": "degree",
                "university": UNIVERITY_NAME,
                "major": major,
                "degree_name": degree,
                "catalog_year": year,
                "total_units": int(item.get("total_units" ,120)),
                "core_courses": item.get("core_courses") or [],
                "elective_courses": item.get("elective_courses") or [],
                "concentrations": item.get("concentrations") or [],
                "source_url": str(item.get("source_url") or default_source_url).strip(), #need to add json file location
            }
        )

    return records