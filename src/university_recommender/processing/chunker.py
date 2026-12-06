import re
from dataclasses import dataclass

MAX_DEGRERE_TEXT_CHARS = 1500




@dataclass(frozen=True)
class DocumentChunk:
    chunk_id: str
    text: str
    metadata: dict[str, str | int | float | bool]


"""
Every chunk carries three distinct payloads that map directly to ChromaDB's collection.upsert() arguments
    chunk_id -> ids: uses schemas deterministic id. Re-running the indexer overwrites existing entries cleanly
    rather than creating duplicate vectors

    text -> documents: the text content of the chunk, which is what will be embedded and stored in the vector database

    metadata -> metadatas: structured key-value pairs used for pre-filtering before vector similarity search. 
    This is useful for filtering by university, department, course code, etc.

"""

def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.strip().lower().strip("-"))

def _ensure_university_prefixed_id(record:dict)-> str:
    raw_id = str(record["id"]).strip()
    uni_slug = _slugify(str(record["university"]))
    if not raw_id.lower().startswith(uni_slug):
        return f"{uni_slug}-{raw_id}"
    return raw_id


def _format_list(items: list[str] | None, fallback: str = "None") -> str:
    if not items:
        return fallback
    cleaned = [str(item).strip() for item in items if str(item).strip()]
    return ", ".join(cleaned) if cleaned else fallback


"""

Lists are flattened because chroma rejects Pythons nested lists or None values inside metadata dictionaries. Fields like 
prerequisites, core_courses, and elective_courses are stored as comma-separated strings in the metadata dictionary.

source_url has a fallback since our scope scrapes saved local html files without live urls, guarantees Role 3 always has a valid
string for catalog citations without craashing ChromaDB

"""


def chunk_course_record(record: dict) -> list[DocumentChunk]:
    prereq_str = _format_list(record.get("prerequisites"), fallback="None")
    source_url = record.get("source_url") or "local_html_catalog"
    chunk_id = _ensure_university_prefixed_id(record)

    text = (
        f"University: {record['university']} | Department: {record['department']}\n"
        f"Course: {record['course_code']} - {record['course_title']} ({record['units']} units)\n"
        f"Catalog Year: {record['catalog_year']}\n"
        f"Prerequisites: {prereq_str}\n"
        f"Description: {record['description']}"
    )

    metadata = {
        "record_type": "course",
        "university": str(record["university"]),
        "department": str(record["department"]),
        "course_code": str(record["course_code"]),
        "course_title": str(record["course_title"]),
        "units": int(record["units"]),
        "prerequisites": prereq_str,
        "catalog_year": str(record["catalog_year"]),
        "source_url": str(source_url),
    }

    return [
        DocumentChunk(
            chunk_id = chunk_id,
            text = text,
            metadata = metadata
        )
    ]

"""
Context header Injection: Since University and Department are embedded directly into the top of text, not just 
stored in metadata. When a User searches "best university for AI and ML courses", the LLM can use the University 
and Department context to provide more relevant answers.

Intact Prerequisites: Keeping Prerequesites attached to the descriptions allows the LLM to warn a student if an 
advanced elective requires lower-division coursework

"""

def chunk_degree_record(record: dict) -> list[DocumentChunk]:
    core_str = _format_list(record.get("core_courses"), fallback = "None listed")
    elective_str = _format_list(record.get("elective_courses"), fallback = "None listed")
    concentration_str = _format_list(record.get("concentrations"), fallback = "General")
    source_url = record.get("source_url") or "local_html_catalog"
    base_id = _ensure_university_prefixed_id(record)

    header = (
        f"University: {record['university']} | Program: {record['major']} ({record['degree']})\n"
        f"Catalog Year: {record['catalog_year']} | Total Units: {record['total_units']}\n"
        f"Concentrations: {concentration_str}"
    )
    """
    Contextual Header: Builds reusable summary block containing the university, major, degree type (B.S.), total units, 
    and concentrations
    """

    base_metadata = {
        "record_type": "degree_program",
        "university": str(record["university"]),
        "major": str(record["major"]),
        "degree": str(record["degree"]),
        "total_units": int(record["total_units"]),
        "concentrations": concentration_str,
        "catalog_year": str(record["catalog_year"]),
        "source_url": str(source_url),
    }

    full_text = {
        f"{header}\n"
        f"Core Courses: {core_str}\n"
        f"Elective Courses: {elective_str}\n"
    }

    # Return a single chunk if the degree program fits comfortably withing token limits

    if len(full_text) <= MAX_DEGRERE_TEXT_CHARS:
        return [
            DocumentChunk(
                chunk_id = base_id,
                text = full_text,
                metadata = {**base_metadata, "section": "full_program"},
            )
        ]
    # OTherwise, split the degree program into multiple chunks based on core and elective courses
    return [
        DocumentChunk(
            chunk_id = f"{base_id}-core",
            text = f"{header}\nCore Courses: {core_str}",
            metadata = {**base_metadata, "section": "core_courses"},
        ),
        DocumentChunk(
            chunk_id = f"{base_id}-electives",
            text = f"{header}\nElective Courses: {elective_str}",
            metadata = {**base_metadata, "section": "elective_courses"},
        )
    ]

def chunk_record(record: dict) -> list[DocumentChunk]:
    record_type = record.get("record_type")
    if record_type == "course":
        return chunk_course_record(record)
    elif record_type == "degree_program":
        return chunk_degree_record(record)
    else:
        raise ValueError(f"Unknown record type: {record_type!r}")
"""
Always returns list[DocumentChunk]: returns a unifor list type from both functions lets pipeline.py simply call
chunks.extend(chunk_record)) without checking whether a record was split into 1 or 2 pieces

Fail-Fast Validation: Raising ValueError on unknown record_type values catched malformed JSON from Role 1's scraper
immediately during ingestion rather than silently skipping records

"""