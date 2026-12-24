import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from harbor.agents.factory import AgentFactory
from harbor.llms.chat import Chat
from run_agent import command


class AgentTests(unittest.IsolatedAsyncioTestCase):
    @patch.dict("os.environ", {"LM_BACKEND": "codex", "CS329Z_CODEX_MODEL": ""})
    async def test_harbor_turn(self):
        cmd = command(["-p", "tasks/humaneval-0"])
        with tempfile.TemporaryDirectory() as folder:
            agent = AgentFactory.create_agent_from_import_path(
                cmd[3], logs_dir=Path(folder), model_name=cmd[5]
            )
            chat = Chat(agent._llm)

            def respond(args, **kwargs):
                self.assertEqual(args[:2], ["codex", "exec"])
                self.assertNotIn("OPENAI_API_KEY", kwargs["env"])
                Path(kwargs["cwd"], "reply.txt").write_text(json.dumps({
                    "analysis": "Ready", "plan": "Print", "commands": [
                        {"keystrokes": "echo OK\n", "duration": 0.1}
                    ], "task_complete": False,
                }))
                usage = dict(input_tokens=20, cached_input_tokens=3, output_tokens=8)
                return subprocess.CompletedProcess(args, 0, json.dumps(
                    dict(type="turn.completed", usage=usage)
                ))

            with patch("codex_agent.subprocess.run", side_effect=respond) as run:
                first = await chat.chat("Print OK")
                self.assertEqual(agent._parser.parse_response(first.content).commands[0].keystrokes,
                                 "echo OK\n")
                await chat.chat("OK")
                self.assertIn("Print OK", run.call_args.kwargs["input"])
                self.assertEqual(chat.total_input_tokens, 40)

    @patch.dict("os.environ", {"LM_BACKEND": "gemini", "GEMINI_API_KEY": "test",
                               "CS329Z_API_MODEL": "gemini/example"})
    def test_course_agent(self):
        self.assertEqual(command([])[3:6], ["pinned_agent:MiniSweAgent", "--model", "gemini/example"])

    @patch.dict("os.environ", {"LM_BACKEND": "typo"})
    def test_bad_backend(self):
        with self.assertRaises(ValueError):
            command([])
