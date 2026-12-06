import json
from pathlib import Path
from university_recommender.processing.cleaner import normalize_record
from university_recommender.processing.chunker import DocumentChunk, chunk_record

def load_and_process_directory(data_dir: Path) -> list[DocumentChunk]:
    if not data_dir.exists():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")

    chunks: list[DocumentChunk] = []
    seen_ids: set[str] = set()

    for json_file in sorted(data_dir.glob("*.json")):
        raw_content = json.loads(json_file.read_text(encoding="utf-8"))
        records = raw_content if isinstance(raw_content, list) else [raw_content]

        for raw_record in records:
            cleaned = normalize_record(raw_record)
            record_chunks = chunk_record(cleaned)

            for chunk in record_chunks:
                if chunk.chunk_id in seen_ids:
                    raise ValueError(f"Duplicate chunk_id '{chunk.chunk_id}' found in {json_file.name}")

                seen_ids.add(chunk.chunk_id)
                chunks.append(chunk)
    return chunks