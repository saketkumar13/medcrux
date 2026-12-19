import hashlib
import os
import re
import duckdb

_TIMESTAMP_RE = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?")
_HEX_RE = re.compile(r"0x[0-9a-fA-F]+")
_TMP_PATH_RE = re.compile(r"/tmp/[^\s:]+")


def normalize_error_hash(text: str) -> str:
    cleaned = _TIMESTAMP_RE.sub("<TS>", text)
    cleaned = _HEX_RE.sub("<ADDR>", cleaned)
    cleaned = _TMP_PATH_RE.sub("<TMP>", cleaned)
    cleaned = " ".join(cleaned.split())
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:16]


class TelemetryDB:
    def __init__(self, db_path: str) -> None:
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        self.conn = duckdb.connect(db_path)
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS turn_logs (
                task_id VARCHAR,
                repo VARCHAR,
                config_name VARCHAR,
                turn INTEGER,
                input_tokens INTEGER,
                cached_tokens INTEGER,
                output_tokens INTEGER,
                tool_name VARCHAR,
                tool_error_bool BOOLEAN,
                error_hash VARCHAR,
                latency_ms INTEGER
            )
            """
        )

    def log_turn(
        self,
        task_id: str,
        repo: str,
        config_name: str,
        turn: int,
        input_tokens: int,
        cached_tokens: int,
        output_tokens: int,
        tool_name: str,
        tool_error_bool: bool,
        error_hash: str | None,
        latency_ms: int,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO turn_logs (
                task_id, repo, config_name, turn,
                input_tokens, cached_tokens, output_tokens,
                tool_name, tool_error_bool, error_hash, latency_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                task_id,
                repo,
                config_name,
                turn,
                input_tokens,
                cached_tokens,
                output_tokens,
                tool_name,
                tool_error_bool,
                error_hash,
                latency_ms,
            ],
        )

    def close(self) -> None:
        self.conn.close()