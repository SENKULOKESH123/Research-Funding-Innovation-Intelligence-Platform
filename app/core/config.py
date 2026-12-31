"""Settings loaded from the environment."""

import os

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./research_funding.db")
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
TOKEN_TTL_MINUTES = int(os.environ.get("TOKEN_TTL_MINUTES", "120"))
CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "*").split(",") if o.strip()]
SEED_ON_START = os.environ.get("SEED_ON_START", "1") not in {"0", "false", "False", ""}

# Optional LLM for the summariser. Without a key the endpoint returns the
# extractive summary instead.
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
