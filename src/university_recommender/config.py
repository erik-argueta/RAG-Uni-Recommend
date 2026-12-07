import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_NRP_BASE_URL = "https://ellm.nrp-nautilus.io/v1"

#override = True ensures .env file takes precedence over any blank shell var
load_dotenv(ROOT_DIR / ".env", override=True)



def get_nrp_base_url() -> str:
    return os.getenv("NRP_BASE_URL", "").strip().rstrip("/") or DEFAULT_NRP_BASE_URL

@dataclass(frozen=True)

class Settings:
    nrp_api_key: str = field(default_factory=lambda: os.getenv("NRP_API_KEY" or os.getenv("apikey") or os.getenv("APIKEY") or "").strip(), repr=False)
    nrp_base_url: str = field(default_factory=get_nrp_base_url)
    llm_model: str = os.getenv("NRP_LLM_MODEL", "gpt-oss")
    embeddings_model: str = os.getenv("NRP_EMBEDDING_MODEL", "embed-mistral")

    data_raw_dir: Path = ROOT_DIR / "data" / "raw"
    data_processed_dir: Path = ROOT_DIR / "data" / "processed"
    data_samples_dir: Path = ROOT_DIR / "data" / "sample"
    chroma_dir: Path = ROOT_DIR / "chroma"
    chroma_collection_name: str = os.getenv("CHROMA_COLLECTION_NAME", "university_catalogs")

    def validate(self) -> None:
        if not self.nrp_api_key:
            raise EnvironmentError("NRP_API_KEY is not set in the environment variables.")

settings = Settings()
