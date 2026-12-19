import json
from typing import Any
from .client import LLMClient
from .telemetry import TelemetryDB, normalize_error_hash
from .tools import ToolBox

SYSTEM_PROMPT = (
    "You are a concise software engineering agent. "
    "Use the provided tools to inspect, patch, and test the repository. "
    "Always verify fixes with run_pytest or bash before finishing."
)


def run_task(
    client: LLMClient,
    toolbox: ToolBox,
    telemetry: TelemetryDB,
    task_id: str,
    repo_name: str,
    config_name: str,
    prompt: str,
    max_turns: int = 15,
) -> str:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    tools = toolbox.schemas()

    for turn in range(1, max_turns + 1):
        result = client.chat(messages=messages, tools=tools)
        msg = result["message"]
        assistant_dict: dict[str, Any] = {
            "role": "assistant",
            "content": msg.content or "",
        }
        if msg.tool_calls:
            assistant_dict["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in msg.tool_calls
            ]
        messages.append(assistant_dict)

        if not msg.tool_calls:
            telemetry.log_turn(
                task_id=task_id,
                repo=repo_name,
                config_name=config_name,
                turn=turn,
                input_tokens=result["input_tokens"],
                cached_tokens=result["cached_tokens"],
                output_tokens=result["output_tokens"],
                tool_name="NONE",
                tool_error_bool=False,
                error_hash=None,
                latency_ms=result["latency_ms"],
            )
            return msg.content or ""

        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            output, is_err = toolbox.execute(name, args)
            err_hash = normalize_error_hash(output) if is_err else None
            telemetry.log_turn(
                task_id=task_id,
                repo=repo_name,
                config_name=config_name,
                turn=turn,
                input_tokens=result["input_tokens"],
                cached_tokens=result["cached_tokens"],
                output_tokens=result["output_tokens"],
                tool_name=name,
                tool_error_bool=is_err,
                error_hash=err_hash,
                latency_ms=result["latency_ms"],
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": name,
                    "content": output,
                }
            )

    return "Reached max_turns without final answer."