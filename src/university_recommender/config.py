import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_NRP_BASE_URL = "https://ellm.nrp-nautilus.io/v1"

#override = True ensures .env file takes precedence over any blank shell var
load_dotenv(ROOT_DIR / ".env", override=True)

def get_nrp_api_key() -> str:
    return (
        os.getenv("NRP_KEY")
        or os.getenv("apikey")
        or os.getenv("OPENAI_API_KEY")
        or ""
    ).strip()

def get_nrp_base_url() -> str:
    raw_url =  os.getenv("NRP_BASE_URL", "").strip().rstrip("/")
    if not raw_url:
        return DEFAULT_NRP_BASE_URL

    #strip endpoint suffixes if copied from a VSCode model config
    for suffix in ("/chat/completions", "/embeddings", "/models"):
        if raw_url.endswith(suffix):
            raw_url = raw_url[: -len(suffix)]
    return raw_url

@dataclass(frozen=True)

class Settings:
    nrp_api_key: str = field(default_factory=get_nrp_api_key, repr=False)
    nrp_base_url: str = field(default_factory=get_nrp_base_url)
    llm_model: str = os.getenv("NRP_LLM_MODEL", "gpt-oss")
    embeddings_model: str = os.getenv("NRP_EMBEDDING_MODEL", "qwen3-embedding")

    data_raw_dir: Path = ROOT_DIR / "data" / "raw" / "degree_programs.json"
    data_processed_dir: Path = ROOT_DIR / "data" / "processed" / "catalog_records.json"
    data_samples_dir: Path = ROOT_DIR / "data" / "sample"
    chroma_dir: Path = ROOT_DIR / "chroma"
    chroma_collection_name: str = os.getenv("CHROMA_COLLECTION_NAME", "university_catalogs")

    def validate(self) -> None:
        if not self.nrp_api_key:
            raise EnvironmentError("NRP_API_KEY is not set in the environment variables.")

settings = Settings()
