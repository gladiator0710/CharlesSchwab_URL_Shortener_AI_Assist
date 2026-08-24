import os
from pydantic import BaseModel

class Settings(BaseModel):
    PROJECT_NAME: str = "URL Shortener Service"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./url_shortener.db")
    BASE_URL: str = os.getenv("BASE_URL", "http://localhost:8000")
    
    # Rate Limiting configuration (e.g. max 10 creations per minute per IP)
    RATE_LIMIT_REQUESTS: int = int(os.getenv("RATE_LIMIT_REQUESTS", "10"))
    RATE_LIMIT_WINDOW_SECONDS: int = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

    # Optional Gemini provider. Tests run with a fake AIClient and need no key.
    GEMINI_API_KEY: str | None = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.7-flash")

settings = Settings()
