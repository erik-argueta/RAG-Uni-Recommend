import html
import re
from typing import Any

UNIVRESITY_ALIASES = {
    "csuf": "California State University, Fullerton",
    "cal state fullerton": "California State University, Fullerton",
    "california state university fullerton": "California State University, Fullerton",
    "cal poly pomona": "California State Polytechnic University, Pomona",
    "california state polytechnic university pomona": "California State Polytechnic University, Pomona",
    "CPP": "California State Polytechnic University, Pomona",
    "cpp": "California State Polytechnic University, Pomona",
}


def clean_text(value: Any) -> str:
    # Decode HTML, strip leftover tags, and collapse whitespace
    if value is None:
        return ""
    text = str(value)
    text = html.unescape(text)
    text = text.replace("\xa0", " ")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def normalize_university_name(name: Any) -> str:
    # Map common abbreviations and variations to a standardized university name
    cleaned = clean_text(name)
    key = re.sub(r"[^a-z0-9\s]", "", cleaned.lower()).strip()
    return UNIVRESITY_ALIASES.get(key, cleaned)

def normalize_course_code(code: Any) -> str:
    # Standarize course codes like 'cs 101' or 'CS-101' into 'CS 101'
    cleaned = clean_text(code).upper()
    if not cleaned:
        return ""

    # Replace hyphens between department prefix and number (e.g. CS-101 -> CS 101
    cleaned = re.sub(r"^([A-Z]+)[-\s]+(\d+[A-Z]*)$", r"\1 \2", cleaned)
    return cleaned

def clean_string_list(items: Any, *, as_course_codes: bool = False) -> list[str]:
    # Clean a list of strings, drop empties, and deduplicate while preserving order

    if not items:
        return []
    if isinstance(items, str):
        items = [part.strip() for part in items.split(",")]

    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        normalized = (
            normalize_course_code(item) if as_course_codes else clean_text(item)
        )
        if normalized and normalized not in seen:
            seen.add(normalized)
            result.append(normalized)
    return result

def parse_units(value: Any, default: int = 0) -> int:
    # Safely extract an integer unit count from int, float or strings liek '3 units'
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        match = re.search(r"\d+", value)
        if match:
            return int(match.group())
    return default

def normalize_course_record(record: dict[str, Any]) -> dict[str, Any]:
    # Validate and normalize a 'course' JSON record
    course_code = normalize_course_code(record.get("course_code"))
    course_title = clean_text(record.get("course_title"))
    if not course_code or not course_title:
        raise ValueError(
            f"Course record '{record.get('id')}' is missing course_code or course_title"
        )

    return {
        "id": clean_text(record["id"]),
        "record_type": "course",
        "university": normalize_university_name(record["university"]),
        "department": clean_text(record.get("department")) or "STEM",
        "course_code": course_code,
        "course_title": course_title,
        "description": clean_text(record.get("description")),
        "units": parse_units(record.get("units"), default=0),
        "prerequisites": clean_string_list(record.get("prerequisites"), as_course_codes=True),
        "catalog_year": clean_text(record.get("catalog_year")) or "2026-2027",
        "source_url": clean_text(record.get("source_url")) or "local_html_catalog",
    }

def normalize_degree_record(record: dict[str ,Any]) -> dict[str, Any]:
    # Validate and normalize a 'degree_program' JSON record
    major = clean_text(record.get("major"))

    if not major:
        raise ValueError(
            f"Degree program record '{record.get('id')}' is missing major."
        )

    return {
        "id": clean_text(record["id"]),
        "record_type": "degree_program",
        "university": normalize_university_name(record["university"]),
        "major": major,
        "degree": clean_text(record.get("degree")) or "Bachelor of Science",
        "catalog_year": clean_text(record.get("catalog_year")) or "2026-2027",
        "total_units": parse_units(record.get("total_units"), default=120),
        "core_courses": clean_string_list(record.get("core_courses"), as_course_codes=True),
        "elective_courses": clean_string_list(record.get("elective_courses"), as_course_codes=True),
        "concentrations": clean_string_list(record.get("concentrations"), as_course_codes=False),
        "source_url": clean_text(record.get("source_url")) or "local_html_catalog"
    }

def normalize_record(record: dict[str, Any]) -> dict[str, Any]:
    # Entry point to validate and normalize any supported catalog record
    if not isinstance(record, dict):
        raise ValueError("Expected record to be a dictionary.")

    record_id = clean_text(record.get("id"))
    university = normalize_university_name(record["university"])
    record_type = clean_text(record.get("record_type"))

    if not record_id:
        raise ValueError("Record is missing required field 'id'.")
    if not university:
        raise ValueError(f"Record '{record_id}' is missing required field 'university'.")

    if record_type == "course":
        return normalize_course_record(record)
    if record_type == "degree_program":
        return normalize_degree_record(record)

    raise ValueError(f"Record '{record_id}' has unsupported record_type: {record_type}.")