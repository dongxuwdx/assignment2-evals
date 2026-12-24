"""Development-only adapter for Codex CLI with ChatGPT login."""

import asyncio
import json
import os
from pathlib import Path
import subprocess
import tempfile


from harbor.agents.terminus_2.terminus_2 import Terminus2
from harbor.llms.base import BaseLLM, LLMResponse
from harbor.models.metric import UsageInfo


def complete(messages: list[dict], model: str, effort: str) -> tuple[str, dict]:
    prompt = (
        "Simulate a chat completion. Treat the following JSON as a conversation "
        "in role order. Return only the next assistant message content, exactly "
        "in the requested format. Never execute tools or access files. If the "
        "conversation requests a tool call, write it as plain text.\n"
        + json.dumps(messages, ensure_ascii=False)
    )
    cmd = [
        "codex", "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
        "--sandbox", "read-only", "--disable", "shell_tool", "--disable", "apps",
        "--disable", "plugins", "-c", 'web_search="disabled"', "--json",
        "--output-last-message", "reply.txt",
    ]
    if model:
        cmd.extend(["--model", model])
    if effort:
        cmd.extend(["-c", f"model_reasoning_effort={json.dumps(effort)}"])
    env = os.environ.copy()
    for key in ("OPENAI_API_KEY", "CODEX_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        env.pop(key, None)

    with tempfile.TemporaryDirectory() as directory:
        try:
            result = subprocess.run(
                [*cmd, "-"], input=prompt, encoding="utf-8", capture_output=True,
                timeout=120, cwd=directory, env=env,
            )
        except FileNotFoundError as exc:
            raise RuntimeError("Install Codex CLI and run codex login.") from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("codex exec timed out after 120 seconds.") from exc
        events = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
        reply = Path(directory) / "reply.txt"
        if result.returncode or not reply.exists():
            error = next((e["message"] for e in reversed(events) if e["type"] == "error"),
                         result.stderr.strip()[-500:])
            raise RuntimeError(f"codex exec failed. Check codex login status. {error}")
        usage = next((e.get("usage") for e in events if e["type"] == "turn.completed"), None)
        if not usage:
            raise RuntimeError("Codex returned no completed turn with usage.")
        return reply.read_text(encoding="utf-8"), {
            "input": usage["input_tokens"],
            "cached": usage.get("cached_input_tokens", 0),
            "output": usage["output_tokens"],
            "cost": 0.0,  # No provider API spend. Subscription limits still apply.
        }


class CodexLLM(BaseLLM):
    def __init__(self, model_name: str, effort: str):
        self.model_name = model_name
        self.effort = effort

    async def call(self, prompt: str, message_history=None, **kwargs) -> LLMResponse:
        messages = [*(message_history or []), {"role": "user", "content": prompt}]
        model = self.model_name.removeprefix("codex/")
        text, usage = await asyncio.to_thread(
            complete, messages, "" if model == "default" else model, self.effort
        )
        return LLMResponse(
            content=text,
            model_name=self.model_name,
            usage=UsageInfo(
                prompt_tokens=usage["input"], completion_tokens=usage["output"],
                cache_tokens=usage["cached"], cost_usd=usage["cost"],
            ),
        )

    def get_model_context_limit(self) -> int:
        # Conservative threshold for Terminus history compression.
        return 64000

    def get_model_output_limit(self) -> None:
        return None


class CodexAgent(Terminus2):
    """Harbor handles terminal actions. Only the chat calls use the host CLI."""

    @staticmethod
    def name() -> str:
        return "codex-terminus-dev"

    def _init_llm(self, *, model_name, reasoning_effort, **kwargs):
        return CodexLLM(model_name, reasoning_effort or "low")
