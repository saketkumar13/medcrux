import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    llm_base_url: str = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
    llm_api_key: str = os.getenv("LLM_API_KEY", "ollama")
    llm_model: str = os.getenv("LLM_MODEL", "qwen2.5-coder:7b")
    tool_timeout_sec: int = int(os.getenv("TOOL_TIMEOUT_SEC", "30"))
    tool_max_chars: int = int(os.getenv("TOOL_MAX_CHARS", "3000"))
    duckdb_path: str = os.getenv("DUCKDB_PATH", "data/telemetry.duckdb")
    max_turns: int = int(os.getenv("MAX_TURNS", "15"))