from pathlib import Path
from typing import Any
from university_recommender.ingestions.base import load_json, make_course_id, make_degree_id, slugify



def parse_raw_catalog_json(
        json_path: Path,
        catalog_year: str = "2026-2027",
) -> list[dict[str, Any]]:
    raw_data = load_json(json_path)
    items = raw_data if isinstance(raw_data, list) else raw_data.get("programs", [raw_data])
    records: list[dict[str, Any]] = []

    for item in items:
        university = str(item.get("university") or "").strip()
        if not university:
            raise ValueError(f"Record in {json_path.name} is missing 'university': {item}")

        uni_slug = slugify(university)
        year = str(item.get("year") or catalog_year).strip()
        record_type = str(item.get("record_type") or "degree_program").strip()

        if record_type == "course":
            course_code = str(item.get("coursecode") or item.get("code") or "").strip()
            course_title = str(item.get("course_title") or item.get("title") or "").strip()
            if not course_code or not course_title:
                continue

            prereqs = item.get("prerequisites") or item.get("prereq") or []
            if isinstance(prereqs, str):
                prereqs = [p.strip() for p in prereqs.split(",") if p.strip()]

        
            records.append(
                {
                    "id": item.get("id") or make_course_id(uni_slug, course_code, year),
                    "record_type": "course",
                    "university": university,
                    "department": str(item.get("department") or "Computer Science").strip(),
                    "course_code": course_code,
                    "course_title": course_title,
                    "description": str(item.get("description") or "").strip(),
                    "prerequisites": prereqs,
                    "catalog_year": year,
                    "source_url": str(item.get("source_url") or default_source_url).strip(), #need to add json file location 
                }
            )
        else:
            major = str(item.get("major") or item.get("program") or "").strip()
            if not major:
                continue

            degree = str(item.get("degree") or "Bachelor of Science").strip()

            records.append(
                {
                    "id": item.get("id") or make_degree_id(uni_slug, "bs", major, year),
                    "record_type": "degree_program",
                    "university": university,
                    "major": major,
                    "degree_name": degree,
                    "catalog_year": year,
                    "total_units": int(item.get("total_units", 120)),
                    "core_courses": item.get("core_courses") or [],
                    "elective_courses": item.get("elective_courses") or [],
                    "concentrations": item.get("concentrations") or [],
                    "source_url": str(item.get("source_url") or default_source_url).strip(), #need to add json file location
                }
            )
    return records