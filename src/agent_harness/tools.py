import glob
import os
import subprocess
from pathlib import Path
from typing import Any, Callable


class ToolBox:
    def __init__(self, repo_root: str, timeout_sec: int = 30, max_chars: int = 3000) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.timeout_sec = timeout_sec
        self.max_chars = max_chars
        self._handlers: dict[str, Callable[..., tuple[str, bool]]] = {
            "read_file": self.read_file,
            "write_file": self.write_file,
            "patch_file": self.patch_file,
            "list_dir": self.list_dir,
            "glob_files": self.glob_files,
            "grep_search": self.grep_search,
            "bash": self.bash,
            "run_pytest": self.run_pytest,
            "git_status": self.git_status,
            "git_diff": self.git_diff,
            "git_log": self.git_log,
            "file_info": self.file_info,
        }

    def _safe_path(self, rel_path: str) -> Path:
        target = (self.repo_root / rel_path).resolve()
        if target != self.repo_root and self.repo_root not in target.parents:
            raise ValueError(f"Path escapes repository root: {rel_path}")
        return target

    def _truncate(self, text: str) -> str:
        if len(text) <= self.max_chars:
            return text
        half = self.max_chars // 2
        return f"{text[:half]}\n...[truncated {len(text) - self.max_chars} chars]...\n{text[-half:]}"

    def _run_cmd(self, args: list[str] | str, shell: bool = False) -> tuple[str, bool]:
        try:
            proc = subprocess.run(
                args,
                cwd=self.repo_root,
                shell=shell,
                capture_output=True,
                text=True,
                timeout=self.timeout_sec,
            )
            combined = proc.stdout
            if proc.stderr:
                combined = f"{combined}\n[stderr]\n{proc.stderr}".strip()
            return self._truncate(combined or "(no output)"), proc.returncode != 0
        except subprocess.TimeoutExpired:
            return f"Command timed out after {self.timeout_sec}s", True
        except Exception as exc:
            return f"Execution error: {exc}", True

    def execute(self, name: str, args: dict[str, Any]) -> tuple[str, bool]:
        if name not in self._handlers:
            return f"Unknown tool: {name}", True
        try:
            return self._handlers[name](**args)
        except Exception as exc:
            return f"Tool error ({name}): {exc}", True

    def read_file(self, path: str, start_line: int = 1, end_line: int = 200) -> tuple[str, bool]:
        target = self._safe_path(path)
        if not target.is_file():
            return f"File not found: {path}", True
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        start_idx = max(0, start_line - 1)
        end_idx = min(len(lines), end_line)
        numbered = [f"{i + 1}: {lines[i]}" for i in range(start_idx, end_idx)]
        return self._truncate("\n".join(numbered)), False

    def write_file(self, path: str, content: str) -> tuple[str, bool]:
        target = self._safe_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"Wrote {len(content)} chars to {path}", False

    def patch_file(self, path: str, old_text: str, new_text: str) -> tuple[str, bool]:
        target = self._safe_path(path)
        if not target.is_file():
            return f"File not found: {path}", True
        content = target.read_text(encoding="utf-8")
        count = content.count(old_text)
        if count == 0:
            return f"old_text not found in {path}", True
        if count > 1:
            return f"old_text matched {count} times in {path}; provide more context", True
        target.write_text(content.replace(old_text, new_text, 1), encoding="utf-8")
        return f"Patched {path} successfully", False

    def list_dir(self, path: str = ".") -> tuple[str, bool]:
        target = self._safe_path(path)
        if not target.is_dir():
            return f"Directory not found: {path}", True
        entries = sorted(
            f"{e.name}/" if e.is_dir() else e.name
            for e in target.iterdir()
            if e.name != ".git"
        )
        return self._truncate("\n".join(entries) or "(empty)"), False

    def glob_files(self, pattern: str = "**/*.py") -> tuple[str, bool]:
        matches = glob.glob(str(self.repo_root / pattern), recursive=True)
        rels = sorted(
            str(Path(m).resolve().relative_to(self.repo_root))
            for m in matches
            if ".git/" not in m
        )
        return self._truncate("\n".join(rels) or "(no matches)"), False

    def grep_search(self, query: str, path: str = ".") -> tuple[str, bool]:
        target = self._safe_path(path)
        return self._run_cmd(["grep", "-rn", query, str(target)])

    def bash(self, command: str) -> tuple[str, bool]:
        return self._run_cmd(command, shell=True)

    def run_pytest(self, target: str = "") -> tuple[str, bool]:
        cmd = ["pytest", "-q"]
        if target:
            cmd.append(target)
        return self._run_cmd(cmd)

    def git_status(self) -> tuple[str, bool]:
        return self._run_cmd(["git", "status", "--short"])

    def git_diff(self, path: str = "") -> tuple[str, bool]:
        cmd = ["git", "diff"]
        if path:
            cmd.append(path)
        return self._run_cmd(cmd)

    def git_log(self, count: int = 5) -> tuple[str, bool]:
        return self._run_cmd(["git", "log", f"-n{max(1, min(count, 20))}", "--oneline"])

    def file_info(self, path: str) -> tuple[str, bool]:
        target = self._safe_path(path)
        if not target.exists():
            return f"Path not found: {path}", True
        stat = target.stat()
        lines = len(target.read_text(encoding="utf-8", errors="replace").splitlines()) if target.is_file() else 0
        return f"path={path} is_file={target.is_file()} bytes={stat.st_size} lines={lines}", False

    def schemas(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": "read_file",
                    "description": "Read a file with line numbers.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"},
                            "start_line": {"type": "integer", "default": 1},
                            "end_line": {"type": "integer", "default": 200},
                        },
                        "required": ["path"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "write_file",
                    "description": "Create or overwrite a file.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"},
                            "content": {"type": "string"},
                        },
                        "required": ["path", "content"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "patch_file",
                    "description": "Replace an exact unique string in a file.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"},
                            "old_text": {"type": "string"},
                            "new_text": {"type": "string"},
                        },
                        "required": ["path", "old_text", "new_text"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "list_dir",
                    "description": "List files and directories inside a path.",
                    "parameters": {
                        "type": "object",
                        "properties": {"path": {"type": "string", "default": "."}},
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "glob_files",
                    "description": "Find files matching a glob pattern.",
                    "parameters": {
                        "type": "object",
                        "properties": {"pattern": {"type": "string", "default": "**/*.py"}},
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "grep_search",
                    "description": "Search for a text pattern inside the repository.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string"},
                            "path": {"type": "string", "default": "."},
                        },
                        "required": ["query"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "bash",
                    "description": "Run a shell command inside the repository root.",
                    "parameters": {
                        "type": "object",
                        "properties": {"command": {"type": "string"}},
                        "required": ["command"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "run_pytest",
                    "description": "Run pytest in the repository.",
                    "parameters": {
                        "type": "object",
                        "properties": {"target": {"type": "string", "default": ""}},
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "git_status",
                    "description": "Show short git status.",
                    "parameters": {"type": "object", "properties": {}},
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "git_diff",
                    "description": "Show git diff for the repository or a specific path.",
                    "parameters": {
                        "type": "object",
                        "properties": {"path": {"type": "string", "default": ""}},
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "git_log",
                    "description": "Show recent git commits.",
                    "parameters": {
                        "type": "object",
                        "properties": {"count": {"type": "integer", "default": 5}},
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "file_info",
                    "description": "Return byte size and line count for a file.",
                    "parameters": {
                        "type": "object",
                        "properties": {"path": {"type": "string"}},
                        "required": ["path"],
                    },
                },
            },
        ]