from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://konkur:konkur_local@localhost:5432/konkur"
    storage_dir: Path = Path("data")
    preview_dpi: int = Field(default=100, ge=36, le=300)
    min_text_characters: int = Field(default=20, ge=1)
    max_pages: int = Field(default=2000, ge=1)
