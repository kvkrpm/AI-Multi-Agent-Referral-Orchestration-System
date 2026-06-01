from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # App
    APP_NAME: str = "ConfidenceReach"
    VERSION: str = "0.1.0"
    DEBUG: bool = False

    # Ollama
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2:3b"

    # Groq fallback (optional)
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama3-8b-8192"

    # Database
    DB_PATH: str = "data/confidencereach.db"
    CHECKPOINT_DB_PATH: str = "data/checkpoints.db"

    # CORS
    #ALLOWED_ORIGINS: list[str] = ["http://localhost:8501", "http://localhost:3000"]
    # Ensure this is assigned cleanly with no env mapping dependencies
    ALLOWED_ORIGINS: list[str] = [
        "http://localhost:8501",
        "http://127.0.0.1:8501",
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ]



settings = Settings()

# Ensure data directory exists on import
Path(settings.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
