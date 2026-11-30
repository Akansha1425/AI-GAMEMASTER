"""Environment-driven application configuration."""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime settings loaded from the environment or a local .env file."""

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    world_file: Path = ROOT_DIR / "world.yaml"
    database_path: Path = ROOT_DIR / "data" / "game.db"

    llm_base_url: str = "http://localhost:11434/v1"
    llm_model: str = "qwen3:4b"
    llm_api_key: str = "none"
    llm_timeout: float = 25.0
    llm_temperature: float = 0.1
    llm_max_tokens: int = 700
    parser_max_tokens: int = 700
    narrator_max_tokens: int = 500
    llm_retries: int = 1

    mock_llm: bool = False

    max_player_input_chars: int = 500
    max_actions_per_turn: int = 8

    @property
    def database_url(self) -> str:
        """SQLAlchemy URL built without machine-specific literals in source."""
        return f"sqlite:///{self.database_path.as_posix()}"

    @property
    def mode(self) -> str:
        return "mock" if self.mock_llm else "llm"
