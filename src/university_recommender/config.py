import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parents[2]

@dataclass(frozen=True)

class Settings:
    nrp_api_key: str = os.getenv("NRP_API_KEY", "")
    nrp_base_url: str = os.getenv("https://ellm.nrp-nautilus.io/v1")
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