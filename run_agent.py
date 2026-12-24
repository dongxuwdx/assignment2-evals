"""Select a Harbor agent for local experiments without changing course commands."""

import os
from pathlib import Path
import sys

from dotenv import load_dotenv


def command(args: list[str]) -> list[str]:
    backend = os.getenv("LM_BACKEND", "codex").strip().lower()
    if backend == "codex":
        agent = "codex_agent:CodexAgent"
        model = "codex/" + (os.getenv("CS329Z_CODEX_MODEL") or "default")
    elif backend in {"openrouter", "gemini"}:
        agent = "pinned_agent:MiniSweAgent"
        model = os.getenv("CS329Z_API_MODEL", "")
        if not model.startswith(backend + "/") or not os.getenv(backend.upper() + "_API_KEY"):
            raise ValueError(f"Set CS329Z_API_MODEL={backend}/<model> and {backend.upper()}_API_KEY")
    else:
        raise ValueError("LM_BACKEND must be codex, openrouter or gemini")
    return ["harbor", "run", "--agent", agent, "--model", model, *args]


if __name__ == "__main__":
    load_dotenv(Path(__file__).with_name(".env"))
    try:
        cmd = command(sys.argv[1:] or ["--help"])
    except ValueError as exc:
        sys.exit(str(exc))
    os.execvp(cmd[0], cmd)
