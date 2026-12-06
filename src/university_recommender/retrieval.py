from dataclasses import dataclass
from typing import Any

from university_recommender.embeddings import embed_texts, get_chroma_collection

@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    text: str
    metadata: dict[str, Any]
    distance: float

def _build_where_filter(
        universities: list[str] | None = None,
        record_type: str | None = None
    ) -> dict[str, Any] | None:
    conditions: list[dict[str, Any]] =[]

    if universities:
        cleaned_unis = [u.strip() for u in universities if u and u.strip()]
        if len(cleaned_unis) == 1:
            conditions.append({"university": cleaned_unis[0]})
        elif len(cleaned_unis) > 1:
            conditions.append({"university": {"$in": cleaned_unis}})

    if record_type and record_type.strip():
        conditions.append({"record_type": record_type.strip()})

    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}

def retrieve_relevant_chunks(
    query: str,
    top_k: int = 8,
    universities: list[str] | None = None,
    record_type: str | None = None,
) -> list[RetrievedChunk]:
    cleaned_query = query.strip()
    if not cleaned_query:
        return []

    collection = get_chroma_collection()
    total_docs = collection.count()
    if total_docs == 0:
        return []

    query_embedding = embed_texts([cleaned_query])[0]
    where_filter = _build_where_filter(
        universities=universities,
        record_type=record_type,
    )

    query_kwargs: dict[str, Any] = {
        "query_embeddings": [query_embedding],
        "n_results": min(top_k, total_docs),
        "include": ["documents", "metadatas", "distances"],
    }
    if where_filter:
        query_kwargs["where"] = where_filter

    raw_results = collection.query(**query_kwargs)

    ids = raw_results.get("ids", [[]])[0]
    documents = raw_results.get("documents", [[]])[0]
    metadatas = raw_results.get("metadatas", [[]])[0]
    distances = raw_results.get("distances", [[]])[0]

    return [
        RetrievedChunk(
            chunk_id=chunk_id,
            text=doc,
            metadata=meta or {},
            distance=float(dist),
        )
        for chunk_id, doc, meta, dist in zip(ids, documents, metadatas, distances)
    ]

def retrieve_for_comparison(
    query: str,
    universities: list[str],
    courses_per_school: int = 4,
    include_degree_programs: bool=True,
) -> list[RetrievedChunk]:
    """
    Fetches top course and degree program per university so one school with more
    indexed records never crowds out anothe rin comparisons
    """

    results: list[RetrievedChunk] = []

    for uni in universities:
        results.extend(
            retrieve_relevant_chunks(
                query=query,
                top_k=courses_per_school,
                universities=[uni],
                record_type="course",
            )
        )

        if include_degree_programs:
            results.extend(
                retrieve_relevant_chunks(
                    query=query,
                    top_k=2,
                    universities=[uni],
                    record_type="degree_program",
                )
            )
    return results