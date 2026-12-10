#!/usr/bin/env python3
"""Soft cost guard for Cursor agent sessions.

Spike (Cursor hooks docs, https://cursor.com/docs/hooks, read 2026-10-27):
every agent hook receives conversation_id, model, and model_params (including
effort). subagentStart also receives subagent_model. beforeSubmitPrompt and
subagentStart only document user_message as shown when the action is blocked
or denied. postToolUse additional_context is the channel that reaches the
agent without blocking. This hook never sets continue to false and never
denies. It still emits user_message, and queues the same text as
additional_context on the next tool result.

Warn-only. fail open. No prices and no project-specific identifiers.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import TypedDict

_PREMIUM = (
    "Cost discipline: the selected model is a premium speed tier or a "
    "maximum reasoning effort ({slug}). The default is the standard speed "
    "tier at medium effort. Use a premium tier only after a recorded failed "
    "check, or when someone is waiting on a live reply."
)
_SUBAGENT = (
    "Cost discipline: this subagent requests a premium-tier model ({slug}). "
    "Prefer the lane's standard-tier model unless a failed check is recorded."
)
_WORK_ITEM = (
    "Cost discipline: this prompt names {new_id}, which is not this "
    "session's work item ({first_id}). One work item per session — start a "
    "new session for the new one."
)
_HOOK_COMMANDS = ("postToolUse", "beforeSubmitPrompt", "subagentStart")
_DATE_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")


class ConfigError(Exception):
    """The cost-guard config file is missing a required field or is invalid."""


@dataclass(frozen=True)
class CostGuardConfig:
    premium_slug_patterns: tuple[re.Pattern[str], ...]
    premium_effort_values: frozenset[str]
    work_item_pattern: re.Pattern[str]
    retention_days: int
    report_window_days: int


@dataclass
class SessionState:
    tool_calls: int = 0
    premium_tool_calls: int = 0
    premium_warned: bool = False
    first_work_item: str | None = None
    work_item_switched: bool = False
    pending_notice: str | None = None


@dataclass
class DayLedger:
    sessions: dict[str, SessionState]


class SessionJson(TypedDict):
    tool_calls: int
    premium_tool_calls: int
    premium_warned: bool
    first_work_item: str | None
    work_item_switched: bool
    pending_notice: str | None


class DayJson(TypedDict):
    sessions: dict[str, SessionJson]


@dataclass(frozen=True)
class ReportTotals:
    sessions: int
    tool_calls: int
    premium_tool_calls: int
    largest_session_calls: int
    work_item_switches: int


def config_path_from_env() -> Path:
    override = os.environ.get("COST_GUARD_CONFIG")
    if override:
        return Path(override)
    return Path(__file__).with_name("cost_guard.config.json")


def state_dir_from_env() -> Path:
    override = os.environ.get("COST_GUARD_STATE_DIR")
    if override:
        return Path(override)
    return Path.home() / ".cursor" / "cost-guard"


def today_from_env() -> date:
    override = os.environ.get("COST_GUARD_TODAY")
    if not override:
        return date.today()
    return date.fromisoformat(override)


def load_config(path: Path) -> CostGuardConfig:
    raw = _read_json_object(path)
    return CostGuardConfig(
        premium_slug_patterns=_compile_all(_string_tuple(raw, "premium_slug_patterns")),
        premium_effort_values=frozenset(_string_tuple(raw, "premium_effort_values")),
        work_item_pattern=_compile_one(_require_str(raw, "work_item_pattern")),
        retention_days=_positive_int(raw.get("retention_days"), "retention_days"),
        report_window_days=_positive_int(
            raw.get("report_window_days"), "report_window_days"
        ),
    )


def is_premium(slug: str, efforts: tuple[str, ...], config: CostGuardConfig) -> bool:
    if _slug_is_premium(slug, config.premium_slug_patterns):
        return True
    return any(effort in config.premium_effort_values for effort in efforts)


def handle_event(
    command: str,
    raw: str,
    config: CostGuardConfig,
    state_dir: Path,
    today: date,
) -> dict[str, str | bool]:
    event = _parse_event(raw)
    if event is None:
        return {}
    conversation_id = _optional_str(event, "conversation_id")
    if not conversation_id:
        return {}
    if command == "postToolUse":
        return _on_tool(state_dir, today, conversation_id, event, config)
    if command == "beforeSubmitPrompt":
        return _on_submit(state_dir, today, conversation_id, event, config)
    if command == "subagentStart":
        return _on_subagent(state_dir, today, conversation_id, event, config)
    return {}


def build_report(config: CostGuardConfig, state_dir: Path, today: date) -> str:
    totals = _collect_report(config, state_dir, today)
    share = _percent(totals.premium_tool_calls, totals.tool_calls)
    largest = _percent(totals.largest_session_calls, totals.tool_calls)
    end = today.isoformat()
    window = config.report_window_days
    return (
        f"cost-guard report ({window} days ending {end})\n"
        f"sessions: {totals.sessions}\n"
        f"tool calls: {totals.tool_calls}\n"
        f"premium-tier share: {share}% of tool calls\n"
        f"largest session share: {largest}% of tool calls\n"
        f"work-item switches: {totals.work_item_switches}\n"
    )


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        _print_usage()
        return 2
    if argv[1] == "report":
        return _report_main()
    if argv[1] not in _HOOK_COMMANDS:
        _print_usage()
        return 2
    try:
        _emit_hook(argv[1])
    except Exception:
        json.dump({}, sys.stdout)
    return 0


def _emit_hook(command: str) -> None:
    config = _load_config_or_none(config_path_from_env())
    if config is None:
        json.dump({}, sys.stdout)
        return
    payload = handle_event(
        command, sys.stdin.read(), config, state_dir_from_env(), today_from_env()
    )
    json.dump(payload, sys.stdout)


def _report_main() -> int:
    config = load_config(config_path_from_env())
    sys.stdout.write(build_report(config, state_dir_from_env(), today_from_env()))
    return 0


def _print_usage() -> None:
    sys.stderr.write(
        "usage: cost_guard.py postToolUse|beforeSubmitPrompt|subagentStart|report\n"
    )


def _on_tool(
    state_dir: Path,
    today: date,
    conversation_id: str,
    event: dict[str, object],
    config: CostGuardConfig,
) -> dict[str, str | bool]:
    premium = is_premium(_slug(event, ("model_id", "model")), _efforts(event), config)

    def mutate(session: SessionState) -> str | None:
        session.tool_calls += 1
        if premium:
            session.premium_tool_calls += 1
        return _take_pending(session)

    notice = _update(state_dir, today, conversation_id, config, mutate)
    return _response(additional_context=notice)


def _on_submit(
    state_dir: Path,
    today: date,
    conversation_id: str,
    event: dict[str, object],
    config: CostGuardConfig,
) -> dict[str, str | bool]:
    slug = _slug(event, ("model_id", "model"))
    prompt = _optional_str(event, "prompt")

    def mutate(session: SessionState) -> str | None:
        return _submit_notice(session, slug, _efforts(event), prompt, config)

    notice = _update(state_dir, today, conversation_id, config, mutate)
    if not notice:
        return {}
    return _response(user_message=notice, continue_submission=True)


def _on_subagent(
    state_dir: Path,
    today: date,
    conversation_id: str,
    event: dict[str, object],
    config: CostGuardConfig,
) -> dict[str, str | bool]:
    slug = _slug(event, ("subagent_model", "model_id", "model"))

    def mutate(session: SessionState) -> str | None:
        return _premium_notice(session, slug, _efforts(event), config, _SUBAGENT)

    notice = _update(state_dir, today, conversation_id, config, mutate)
    if not notice:
        return {}
    return _response(user_message=notice, permission="allow")


def _submit_notice(
    session: SessionState,
    slug: str,
    efforts: tuple[str, ...],
    prompt: str,
    config: CostGuardConfig,
) -> str | None:
    parts: list[str] = []
    premium = _premium_notice(session, slug, efforts, config, _PREMIUM)
    if premium:
        parts.append(premium)
    switched = _note_work_items(session, prompt, config.work_item_pattern)
    if switched:
        parts.append(switched)
        session.pending_notice = _append_notice(session.pending_notice, switched)
    return _join(parts)


def _premium_notice(
    session: SessionState,
    slug: str,
    efforts: tuple[str, ...],
    config: CostGuardConfig,
    template: str,
) -> str | None:
    if session.premium_warned:
        return None
    if not is_premium(slug, efforts, config):
        return None
    session.premium_warned = True
    shown = slug or "unknown"
    text = template.format(slug=shown)
    session.pending_notice = _append_notice(session.pending_notice, text)
    return text


def _note_work_items(
    session: SessionState, prompt: str, pattern: re.Pattern[str]
) -> str | None:
    found = list(dict.fromkeys(pattern.findall(prompt)))
    if not found:
        return None
    if session.first_work_item is None:
        return _record_first_work_item(session, found)
    return _record_later_work_item(session, found)


def _record_first_work_item(session: SessionState, found: list[str]) -> str | None:
    session.first_work_item = found[0]
    if len(found) == 1:
        return None
    session.work_item_switched = True
    return _WORK_ITEM.format(new_id=found[1], first_id=found[0])


def _record_later_work_item(session: SessionState, found: list[str]) -> str | None:
    first = session.first_work_item or ""
    for item in found:
        if item != first:
            session.work_item_switched = True
            return _WORK_ITEM.format(new_id=item, first_id=first)
    return None


def _take_pending(session: SessionState) -> str | None:
    notice = session.pending_notice
    session.pending_notice = None
    return notice


def _update(
    state_dir: Path,
    today: date,
    conversation_id: str,
    config: CostGuardConfig,
    mutate: Callable[[SessionState], str | None],
) -> str | None:
    state_dir.mkdir(parents=True, exist_ok=True)
    with _file_lock(state_dir / ".lock"):
        path = _day_path(state_dir, today)
        ledger = _load_day(path)
        session = ledger.sessions.get(conversation_id, SessionState())
        notice = mutate(session)
        ledger.sessions[conversation_id] = session
        _save_day(path, ledger)
        _prune(state_dir, today, config.retention_days)
        return notice


@contextmanager
def _file_lock(path: Path) -> Iterator[None]:
    handle = path.open("a")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()


def _load_day(path: Path) -> DayLedger:
    if not path.exists():
        return DayLedger({})
    try:
        value = json.loads(path.read_text())
    except json.JSONDecodeError:
        return DayLedger({})
    return _decode_day(value)


def _save_day(path: Path, ledger: DayLedger) -> None:
    payload = json.dumps(_encode_day(ledger), indent=2, sort_keys=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(payload)
    os.replace(temporary, path)


def _prune(state_dir: Path, today: date, retention_days: int) -> None:
    cutoff = today - timedelta(days=retention_days)
    for path in state_dir.glob("*.json"):
        _unlink_if_older(path, cutoff)


def _unlink_if_older(path: Path, cutoff: date) -> None:
    stamped = _file_date(path)
    if stamped is not None and stamped < cutoff:
        path.unlink(missing_ok=True)


def _collect_report(
    config: CostGuardConfig, state_dir: Path, today: date
) -> ReportTotals:
    totals = ReportTotals(0, 0, 0, 0, 0)
    if not state_dir.exists():
        return totals
    start = today - timedelta(days=config.report_window_days - 1)
    for path in sorted(state_dir.glob("*.json")):
        totals = _add_file(totals, path, start, today)
    return totals


def _add_file(
    totals: ReportTotals, path: Path, start: date, today: date
) -> ReportTotals:
    stamped = _file_date(path)
    if stamped is None or stamped < start or stamped > today:
        return totals
    return _add_ledger(totals, _load_day(path))


def _add_ledger(totals: ReportTotals, ledger: DayLedger) -> ReportTotals:
    sessions = totals.sessions
    tool_calls = totals.tool_calls
    premium = totals.premium_tool_calls
    largest = totals.largest_session_calls
    switches = totals.work_item_switches
    for session in ledger.sessions.values():
        sessions += 1
        tool_calls += session.tool_calls
        premium += session.premium_tool_calls
        switches += 1 if session.work_item_switched else 0
        if session.tool_calls > largest:
            largest = session.tool_calls
    return ReportTotals(sessions, tool_calls, premium, largest, switches)


def _encode_day(ledger: DayLedger) -> DayJson:
    encoded = {key: _encode_session(value) for key, value in ledger.sessions.items()}
    return {"sessions": encoded}


def _encode_session(session: SessionState) -> SessionJson:
    return {
        "tool_calls": session.tool_calls,
        "premium_tool_calls": session.premium_tool_calls,
        "premium_warned": session.premium_warned,
        "first_work_item": session.first_work_item,
        "work_item_switched": session.work_item_switched,
        "pending_notice": session.pending_notice,
    }


def _decode_day(value: object) -> DayLedger:
    if not isinstance(value, dict):
        return DayLedger({})
    raw_sessions = value.get("sessions")
    if not isinstance(raw_sessions, dict):
        return DayLedger({})
    sessions: dict[str, SessionState] = {}
    for key, raw in raw_sessions.items():
        _put_session(sessions, key, raw)
    return DayLedger(sessions)


def _put_session(sessions: dict[str, SessionState], key: object, raw: object) -> None:
    if not isinstance(key, str):
        return
    parsed = _decode_session(raw)
    if parsed is None:
        return
    sessions[key] = parsed


def _decode_session(raw: object) -> SessionState | None:
    if not isinstance(raw, dict):
        return None
    tool_calls = raw.get("tool_calls")
    if type(tool_calls) is not int:
        return None
    return SessionState(
        tool_calls=tool_calls,
        premium_tool_calls=_int_or_zero(raw.get("premium_tool_calls")),
        premium_warned=raw.get("premium_warned") is True,
        first_work_item=_optional_text(raw.get("first_work_item")),
        work_item_switched=raw.get("work_item_switched") is True,
        pending_notice=_optional_text(raw.get("pending_notice")),
    )


def _parse_event(raw: str) -> dict[str, object] | None:
    if not raw.strip():
        return None
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(value, dict):
        return None
    return value


def _load_config_or_none(path: Path) -> CostGuardConfig | None:
    try:
        return load_config(path)
    except (ConfigError, OSError, json.JSONDecodeError, UnicodeError, re.error):
        return None


def _read_json_object(path: Path) -> dict[str, object]:
    try:
        value = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise ConfigError(f"config is not valid JSON: {path}") from exc
    if not isinstance(value, dict):
        raise ConfigError("config root must be an object")
    return value


def _string_tuple(raw: dict[str, object], key: str) -> tuple[str, ...]:
    value = raw.get(key)
    if not isinstance(value, list) or not value:
        raise ConfigError(f"{key} must be a non-empty list of strings")
    return tuple(_string_item(key, item) for item in value)


def _string_item(key: str, item: object) -> str:
    if not isinstance(item, str) or not item:
        raise ConfigError(f"{key} entries must be non-empty strings")
    return item


def _compile_all(patterns: tuple[str, ...]) -> tuple[re.Pattern[str], ...]:
    return tuple(_compile_one(pattern) for pattern in patterns)


def _compile_one(pattern: str) -> re.Pattern[str]:
    try:
        return re.compile(pattern)
    except re.error as exc:
        raise ConfigError(f"invalid pattern: {pattern}") from exc


def _require_str(raw: dict[str, object], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value:
        raise ConfigError(f"{key} must be a non-empty string")
    return value


def _positive_int(value: object, label: str) -> int:
    if type(value) is not int or value < 1:
        raise ConfigError(f"{label} must be an integer >= 1")
    return value


def _slug(event: dict[str, object], keys: tuple[str, ...]) -> str:
    for key in keys:
        value = _optional_str(event, key)
        if value:
            return value
    return ""


def _efforts(event: dict[str, object]) -> tuple[str, ...]:
    params = event.get("model_params")
    if not isinstance(params, list):
        return ()
    found: list[str] = []
    for item in params:
        _append_effort(found, item)
    return tuple(found)


def _append_effort(found: list[str], item: object) -> None:
    if not isinstance(item, dict):
        return
    if item.get("id") != "effort":
        return
    value = item.get("value")
    if isinstance(value, str) and value:
        found.append(value.lower())


def _slug_is_premium(slug: str, patterns: tuple[re.Pattern[str], ...]) -> bool:
    if not slug:
        return False
    return any(pattern.search(slug) for pattern in patterns)


def _optional_str(event: dict[str, object], key: str) -> str:
    value = event.get(key)
    if isinstance(value, str):
        return value
    return ""


def _optional_text(value: object) -> str | None:
    if isinstance(value, str) and value:
        return value
    return None


def _int_or_zero(value: object) -> int:
    if type(value) is int and value >= 0:
        return value
    return 0


def _append_notice(existing: str | None, text: str) -> str:
    if not existing:
        return text
    return f"{existing}\n{text}"


def _join(parts: list[str]) -> str | None:
    if not parts:
        return None
    return "\n".join(parts)


def _response(
    additional_context: str | None = None,
    user_message: str | None = None,
    continue_submission: bool | None = None,
    permission: str | None = None,
) -> dict[str, str | bool]:
    payload: dict[str, str | bool] = {}
    if additional_context:
        payload["additional_context"] = additional_context
    if user_message:
        payload["user_message"] = user_message
    if continue_submission is not None:
        payload["continue"] = continue_submission
    if permission:
        payload["permission"] = permission
    return payload


def _file_date(path: Path) -> date | None:
    match = _DATE_NAME.match(path.name)
    if match is None:
        return None
    try:
        return date.fromisoformat(match.group(1))
    except ValueError:
        return None


def _day_path(state_dir: Path, today: date) -> Path:
    return state_dir / f"{today.isoformat()}.json"


def _percent(part: int, whole: int) -> str:
    if whole == 0:
        return "0"
    return f"{(100 * part) / whole:.0f}"


if __name__ == "__main__":
    sys.exit(main(sys.argv))
