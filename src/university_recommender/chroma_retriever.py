"""Adapt campus-filtered Chroma results to the recommendation backend."""

from university_recommender.recommendations import CAMPUS_ALIASES, CatalogHit, SearchQuery
from university_recommender.retrieval import retrieve_relevant_chunks

_INDEX_NAMES = {
    "CSU Fullerton": "California State University, Fullerton",
    "CSU Long Beach": "Csulb",
    "Cal Poly Pomona": "California State Polytechnic University, Pomona",
}
_CAMPUS_NAMES = {
    **CAMPUS_ALIASES,
    "cpp": "Cal Poly Pomona",
    "cal poly pomona": "Cal Poly Pomona",
    "california state polytechnic university, pomona": "Cal Poly Pomona",
}


def _campus_key(name: str) -> str:
    cleaned = " ".join(name.split()).casefold()
    return _CAMPUS_NAMES.get(cleaned, cleaned).casefold()


def _major_key(name: str) -> str:
    return " ".join(name.split()).casefold()


class ChromaRetriever:
    """Search one campus per query and keep the retriever's ranking."""

    def search(self, query: SearchQuery) -> list[CatalogHit]:
        campus = query.university.strip()
        if not campus:
            return []

        campus_key = _campus_key(campus)
        requested_major = _major_key(query.major)
        canonical_name = _CAMPUS_NAMES.get(" ".join(campus.split()).casefold(), campus)
        index_name = _INDEX_NAMES.get(canonical_name, campus)
        chunks = retrieve_relevant_chunks(query=query.text, universities=[index_name])

        hits = []
        for chunk in chunks:
            indexed_campus = chunk.metadata.get("university")
            if not isinstance(indexed_campus, str) or _campus_key(indexed_campus) != campus_key:
                continue
            if chunk.metadata.get("record_type") == "degree_program":
                major = chunk.metadata.get("major")
                if (
                    not requested_major
                    or not isinstance(major, str)
                    or _major_key(major) != requested_major
                ):
                    continue
            # recommend() checks the label against the exact query university.
            metadata = {**chunk.metadata, "university": query.university}
            hits.append(CatalogHit(chunk.chunk_id, chunk.text, metadata))
        return hits
