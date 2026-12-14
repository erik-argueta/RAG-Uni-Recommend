from pathlib import Path
import chromadb
from chromadb.api.models.Collection import Collection
from dotenv import load_dotenv
from openai import OpenAI

from university_recommender.config import settings
from university_recommender.processing.chunker import DocumentChunk
from university_recommender.processing.pipeline import load_and_process_directory

load_dotenv()

def get_openai_client() -> OpenAI:
    settings.validate()
    return OpenAI(
        api_key=settings.nrp_api_key,
        base_url=settings.nrp_base_url,
        )

def get_chroma_collection(
        chroma_dir: Path | None = None,
        collection_name: str | None = None,
) -> Collection:
    persist_path = chroma_dir or settings.chroma_dir
    persist_path.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=str(persist_path))
    return client.get_or_create_collection(
        name=collection_name or settings.chroma_collection_name,
        metadata={"hnsw:space": "cosine"},
    )

def embed_texts(
        # prepares the text by cleaning it and grouping it (8 chunks at a time)
        texts: list[str],
        client: OpenAI | None = None,
        batch_size: int = 8,
) -> list[list[float]]:
    if not texts:
        return[]

    openai_client = client or get_openai_client()
    all_embeddings: list[list[float]] = []

    for start in range(0, len(texts), batch_size):
        batch = [
            (t.strip()[:6000] if t and t.strip() else "empty")
            for t in texts[start : start + batch_size]
        ]

        # sends cleaned chunks to nrp model
        response = openai_client.embeddings.create(
            model=settings.embeddings_model,
            input=batch,
        )
        #sort by index to ensure the order of embeddings matches the order of input texts
        sorted_data = sorted(response.data, key=lambda item: item.index) 
        all_embeddings.extend([item.embedding for item in sorted_data])

    return all_embeddings

def _extract_chunk_fields(
        chunk: DocumentChunk | dict,
) -> tuple[str, str, dict]:
    #Safely extract (id, text, metadata) whether chunk is a dataclass or dict.

    if isinstance(chunk, dict):
        chunk_id = chunk.get("chunk_id") or chunk.get("id")
        raw_text = chunk["text"]
        raw_meta = chunk.get("meatadata", {})
    else:
        chunk_id = getattr(chunk, "chunk_id", None) or getattr(chunk, "id")
        raw_text = chunk.text
        raw_meta = chunk.metadata or {}


    if isinstance(raw_text, (set, list, tuple)):
        text = " ".join(str(x) for x in raw_text)
    else:
        text = str(raw_text) if raw_text is not None else ""

    clean_meta = {
        k: (", ".join(map(str, v)) if isinstance(v, (list, set, tuple)) else v)
        for k, v in raw_meta.items()
        if v is not None
    }
    return str(chunk_id), text, clean_meta

def upsert_chunks(
        chunks: list[DocumentChunk],
        collection: Collection | None = None,
        client: OpenAI | None = None,
        batch_size: int = 32,
) -> None:
    if not chunks:
        return 0

    target_collection = collection or get_chroma_collection()
    openai_client = client or get_openai_client()

    #saves four linked pieces of data for every chunk 
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        extracted = [_extract_chunk_fields(c) for c in batch]
        ids = [item[0] for item in extracted]
        documents = [item[1] for item in extracted]
        metadatas = [item[2] for item in extracted]

        embeddings = embed_texts(documents, client=openai_client, batch_size=len(batch))

        target_collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
    return len(chunks)

def index_directory(data_dir: Path | None = None) -> int:
    source_dir = data_dir or settings.data_processed_dir
    chunks = load_and_process_directory(source_dir)
    return upsert_chunks(chunks)