from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = ROOT_DIR / "data" / "artisan_copilot.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = f"sqlite:///{DEFAULT_DB_PATH}"
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = ""
    google_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    airtable_api_key: str = ""
    airtable_base_id: str = "appfA4pg9xg4kCVTH"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,https://ken-william.github.io"
    cors_origin_regex: str = r"https://.*\.vercel\.app"

    @property
    def root_dir(self) -> Path:
        return ROOT_DIR

    @property
    def data_raw_dir(self) -> Path:
        return ROOT_DIR / "data" / "raw"

    @property
    def okf_dir(self) -> Path:
        return ROOT_DIR / "data" / "okf"

    @property
    def resolved_database_url(self) -> str:
        url = self.database_url.strip()
        if url.startswith("sqlite:///./"):
            rel = url.removeprefix("sqlite:///./")
            return f"sqlite:///{(ROOT_DIR / rel).resolve()}"
        return url


settings = Settings()
