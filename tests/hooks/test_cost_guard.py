"""Tests for hooks/cost_guard.py. Named after the module under test."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hooks"))

import cost_guard  # noqa: E402

CONFIG = ROOT / "hooks" / "cost_guard.config.json"
TODAY = date(2026, 10, 27)


def _event(conversation_id: str = "conv-1", **extra: object) -> str:
    payload: dict[str, object] = {"conversation_id": conversation_id}
    payload.update(extra)
    return json.dumps(payload)


class CostGuardTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.state = Path(self._tmp.name)
        self.config = cost_guard.load_config(CONFIG)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_tool_calls_never_ask_for_a_handoff_or_a_cap(self) -> None:
        for _ in range(50):
            result = self._tools(1)
            context = result.get("additional_context", "")
            self.assertNotIn("tool-call cap", context)
            self.assertNotIn("handoff", context)

    def test_malformed_stdin_returns_empty(self) -> None:
        self.assertEqual(self._handle("postToolUse", "not-json"), {})
        self.assertEqual(self._handle("postToolUse", ""), {})
        self.assertEqual(self._handle("postToolUse", "[]"), {})

    def test_missing_conversation_id_is_ignored(self) -> None:
        raw = json.dumps({"model": "claude-opus-5-5-medium-fast"})
        self.assertEqual(self._handle("postToolUse", raw), {})

    def test_unknown_slug_is_not_premium(self) -> None:
        raw = _event(model="composer-2.5", prompt="hello")
        self.assertEqual(self._handle("beforeSubmitPrompt", raw), {})

    def test_high_effort_slug_is_not_premium(self) -> None:
        raw = _event(model="claude-sonnet-5-5-high", prompt="read the ticket")
        self.assertEqual(self._handle("beforeSubmitPrompt", raw), {})

    def test_fast_slug_warns_once_and_does_not_block(self) -> None:
        raw = _event(model="claude-opus-5-5-medium-fast", prompt="ship it")
        first = self._handle("beforeSubmitPrompt", raw)
        self.assertTrue(first["continue"])
        self.assertNotIn("permission", first)
        self.assertIn("premium", first["user_message"])
        second = self._handle("beforeSubmitPrompt", raw)
        self.assertEqual(second, {})
        delivered = self._tools(1)
        self.assertIn("premium", delivered.get("additional_context", ""))

    def test_effort_param_marks_premium_when_the_slug_does_not(self) -> None:
        raw = _event(
            model="claude-sonnet-5-5-high",
            prompt="think harder",
            model_params=[{"id": "effort", "value": "max"}],
        )
        result = self._handle("beforeSubmitPrompt", raw)
        self.assertIn("premium", result["user_message"])

    def test_subagent_premium_allows(self) -> None:
        raw = _event(subagent_model="grok-4.7-xhigh-fast")
        result = self._handle("subagentStart", raw)
        self.assertEqual(result["permission"], "allow")
        self.assertIn("subagent", result["user_message"])

    def test_work_item_switch_warns(self) -> None:
        first = self._handle("beforeSubmitPrompt", _event(prompt="Fix ABC-12 only"))
        self.assertEqual(first, {})
        second = self._handle(
            "beforeSubmitPrompt", _event(prompt="Also look at DEF-99")
        )
        self.assertIn("DEF-99", second["user_message"])
        self.assertTrue(second["continue"])

    def test_two_work_items_in_the_opening_prompt_warn(self) -> None:
        raw = _event(prompt="Do ABC-1 and ABC-2 together")
        result = self._handle("beforeSubmitPrompt", raw)
        self.assertIn("ABC-2", result["user_message"])

    def test_corrupt_state_recovers(self) -> None:
        path = self.state / f"{TODAY.isoformat()}.json"
        path.write_text("{not json")
        result = self._tools(1)
        self.assertEqual(result, {})
        stored = json.loads(path.read_text())
        self.assertEqual(stored["sessions"]["conv-1"]["tool_calls"], 1)

    def test_old_day_files_are_pruned(self) -> None:
        stale = TODAY - timedelta(days=self.config.retention_days + 1)
        kept = TODAY - timedelta(days=1)
        (self.state / f"{stale.isoformat()}.json").write_text('{"sessions": {}}')
        (self.state / f"{kept.isoformat()}.json").write_text('{"sessions": {}}')
        self._tools(1)
        self.assertFalse((self.state / f"{stale.isoformat()}.json").exists())
        self.assertTrue((self.state / f"{kept.isoformat()}.json").exists())

    def test_report_uses_counts_not_dollars(self) -> None:
        self._handle(
            "beforeSubmitPrompt",
            _event(model="grok-4.7-xhigh-fast", prompt="Start ABC-1 then DEF-2"),
        )
        self._tools(1)
        text = cost_guard.build_report(self.config, self.state, TODAY)
        self.assertIn("premium-tier share:", text)
        self.assertIn("work-item switches: 1", text)
        self.assertNotIn("cap", text)
        self.assertNotIn("$", text)

    def test_concurrent_writes_keep_every_increment(self) -> None:
        errors: list[BaseException] = []

        def worker() -> None:
            try:
                for _ in range(20):
                    self._tools(1)
            except BaseException as exc:  # noqa: BLE001 — the test must surface any thread failure
                errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        stored = json.loads((self.state / f"{TODAY.isoformat()}.json").read_text())
        self.assertEqual(stored["sessions"]["conv-1"]["tool_calls"], 40)

    def test_invalid_config_fails_the_report_and_the_hook_stays_open(self) -> None:
        bad = self.state / "bad.json"
        bad.write_text('{"premium_slug_patterns": []}')
        with self.assertRaises(cost_guard.ConfigError):
            cost_guard.load_config(bad)
        self.assertIsNone(cost_guard._load_config_or_none(bad))

    def test_hook_cli_fail_open_on_malformed_stdin(self) -> None:
        script = ROOT / "hooks" / "cost_guard.py"
        completed = subprocess.run(
            [sys.executable, str(script), "postToolUse"],
            input="not-json",
            capture_output=True,
            text=True,
            env={
                **os.environ,
                "COST_GUARD_STATE_DIR": str(self.state),
                "COST_GUARD_CONFIG": str(CONFIG),
                "COST_GUARD_TODAY": TODAY.isoformat(),
            },
            check=False,
        )
        self.assertEqual(completed.returncode, 0)
        self.assertEqual(json.loads(completed.stdout), {})

    def _handle(self, command: str, raw: str) -> dict[str, str | bool]:
        return cost_guard.handle_event(command, raw, self.config, self.state, TODAY)

    def _tools(self, count: int) -> dict[str, str | bool]:
        last: dict[str, str | bool] = {}
        for _ in range(count):
            last = self._handle("postToolUse", _event(model="claude-sonnet-5-5-high"))
        return last


if __name__ == "__main__":
    unittest.main()
