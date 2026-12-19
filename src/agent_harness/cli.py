import argparse
from pathlib import Path
from .client import LLMClient
from .config import Settings
from .react_loop import run_task
from .telemetry import TelemetryDB
from .tools import ToolBox


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--task-id", default="task_001")
    parser.add_argument("--config", default="baseline")
    parser.add_argument("--prompt", required=True)
    args = parser.parse_args()

    settings = Settings()
    client = LLMClient(settings)
    toolbox = ToolBox(
        repo_root=args.repo,
        timeout_sec=settings.tool_timeout_sec,
        max_chars=settings.tool_max_chars,
    )
    telemetry = TelemetryDB(settings.duckdb_path)

    try:
        final = run_task(
            client=client,
            toolbox=toolbox,
            telemetry=telemetry,
            task_id=args.task_id,
            repo_name=Path(args.repo).resolve().name,
            config_name=args.config,
            prompt=args.prompt,
            max_turns=settings.max_turns,
        )
        print(final)
    finally:
        telemetry.close()


if __name__ == "__main__":
    main()