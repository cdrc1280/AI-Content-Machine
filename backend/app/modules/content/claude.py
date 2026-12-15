"""Asks a model for an answer that fits a schema. The only provider is the owner's own Claude Code CLI."""

import json
import os
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from app.modules.costs.ledger import CallStatus, log_call
from app.modules.settings.store import load_settings
from app.shared.config import get_config
from app.shared.errors import AnswerTooLong, Cancelled, InvalidAnswer, StepFailed, TimedOut
from app.shared.process import run

# The CLI gets these and nothing else, so no API key or cloud account can ever be billed instead of the plan.
PASSED_ON = ("PATH", "HOME", "LANG", "TMPDIR", "DISABLE_AUTOUPDATER", "CLAUDE_CODE_OAUTH_TOKEN")
PLAN_PREFIX = "sk-ant-oat"  # what `claude setup-token` makes; API keys start differently
CREDITS_ON = (
    "Stopped so you are not charged: usage credits are on in your Claude account, so work past your plan's limit"
    " would cost money. Turn them off at claude.ai under Settings, Usage, then retry."
)
WEB = ("WebSearch", "WebFetch")
WEB_TIMEOUT_SECONDS = 900
RETRY_AFTER_SECONDS = 10

_should_stop: ContextVar[Callable[[], bool]] = ContextVar("should_stop", default=lambda: False)


@dataclass(frozen=True)
class Call:
    system: str
    prompt: str
    model: str
    schema: dict[str, Any] = field(default_factory=dict)
    max_tokens: int | None = None
    web: bool = False
    thinking: bool = True


@dataclass(frozen=True)
class Reply:
    data: Any
    tokens_in: int = 0
    tokens_out: int = 0
    tokens_cached: int = 0
    value_usd: float = 0
    error: str | None = None


# Takes a call, returns a reply, raises TimedOut or StepFailed. That is all another provider has to do.
type Provider = Callable[[Call], Reply]


@contextmanager
def stoppable(should_stop: Callable[[], bool]) -> Iterator[None]:
    """Calls inside this block end as soon as the owner cancels, so they stop using the plan."""
    token = _should_stop.set(should_stop)
    try:
        yield
    finally:
        _should_stop.reset(token)


def claude_cli(call: Call) -> Reply:
    """Headless Claude Code, covered by the owner's subscription."""
    config = get_config()
    tools = ",".join(WEB) if call.web else ""
    allowed = ["--allowedTools", tools] if tools else []
    cmd = [
        config.claude_bin, "-p", "--model", call.model, "--tools", tools, *allowed, "--safe-mode",
        "--no-session-persistence", "--output-format", "stream-json", "--verbose", "--system-prompt", call.system,
        "--json-schema", json.dumps(call.schema),
    ]  # fmt: skip
    env = {k: v for k, v in os.environ.items() if k in PASSED_ON}
    if not env.get("CLAUDE_CODE_OAUTH_TOKEN", PLAN_PREFIX).startswith(PLAN_PREFIX):
        raise StepFailed(
            "CLAUDE_CODE_OAUTH_TOKEN is not a subscription token. Run `claude setup-token` and use that."
        )
    if call.max_tokens:
        env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(call.max_tokens)
    if not call.thinking:
        env["MAX_THINKING_TOKENS"] = "0"
    with tempfile.TemporaryDirectory() as empty_dir:  # no project files for the CLI to load
        out = run(
            cmd, cwd=Path(empty_dir), timeout=WEB_TIMEOUT_SECONDS if call.web else config.claude_timeout_seconds,
            should_stop=_should_stop.get(), text=call.prompt, env=env, may_fail=True,
        )  # fmt: skip
    events = _events(out)
    _require_plan_only(events)
    reply = next((e for e in reversed(events) if e.get("type") == "result"), None)
    if reply is None:
        raise StepFailed(f"Claude Code failed: {out.strip()[-300:]}")
    usage = reply.get("usage", {})
    data = reply.get("structured_output")
    failed = reply.get("is_error") or data is None
    return Reply(
        data=data,
        tokens_in=usage.get("input_tokens", 0) + usage.get("cache_creation_input_tokens", 0),
        tokens_out=usage.get("output_tokens", 0),
        tokens_cached=usage.get("cache_read_input_tokens", 0),
        # The plan pays for this. The value only shows how much of the plan a call takes.
        value_usd=float(reply.get("total_cost_usd") or 0),
        error=str(reply.get("result") or reply.get("subtype"))[:300] if failed else None,
    )


def _events(out: str) -> list[dict[str, Any]]:
    """One JSON object per line. Other lines are plain messages."""
    events = []
    for line in out.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def _require_plan_only(events: list[dict[str, Any]]) -> None:
    """Stops while work is still inside the plan if the account would pay for going past it."""
    for event in events:
        limits = event.get("rate_limit_info") or {}
        if limits.get("isUsingOverage") or str(limits.get("overageStatus", "")).startswith("allowed"):
            raise StepFailed(CREDITS_ON)


def ask[T: BaseModel](
    call: Call,
    answer: type[T],
    *,
    purpose: str,
    rule: Callable[[T], list[str]] = lambda _: [],
    provider: Provider = claude_cli,
    before: Callable[[], None] = lambda: None,
) -> T:
    """Returns an answer that fits the schema and the rule. One bad answer is sent back with its problems."""
    call = replace(call, schema=answer.model_json_schema())
    prompt = call.prompt
    problems: list[str] = []
    for _ in range(2):
        if _should_stop.get()():
            raise Cancelled
        before()
        reply = _patiently(provider, call, purpose)
        try:
            result = answer.model_validate(reply.data)
        except ValidationError as e:
            problems = [f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()]
        else:
            problems = rule(result)
            if not problems:
                _log(purpose, call, reply, CallStatus.OK)
                return result
        _log(purpose, call, reply, CallStatus.REJECTED)
        call = replace(
            call,
            prompt=f"{prompt}\n\nYour previous answer was rejected. Fix these problems: {'; '.join(problems)}",
        )
    raise InvalidAnswer(f"Claude's answer broke a rule twice: {problems[0]}. Retry, or reword the topic.")


def ask_claude[T: BaseModel](
    system: str,
    prompt: str,
    answer: type[T],
    *,
    purpose: str = "writing",
    rule: Callable[[T], list[str]] = lambda _: [],
) -> T:
    """For work outside the team of roles: season plans and drawings."""
    return ask(Call(system, prompt, load_settings().claude_model), answer, purpose=purpose, rule=rule)


def _patiently(provider: Provider, call: Call, purpose: str) -> Reply:
    """A slow answer is asked for once more. Every try is logged."""
    for last in (False, True):
        try:
            reply = provider(call)
        except TimedOut as e:
            _log(purpose, call, Reply(None), CallStatus.TIMEOUT)
            if last:
                raise TimedOut("Claude did not answer in time, twice. Wait a while, then retry.") from e
            time.sleep(RETRY_AFTER_SECONDS)
            continue
        except StepFailed:
            _log(purpose, call, Reply(None), CallStatus.FAILED)
            raise
        if reply.error is None:
            return reply
        _log(purpose, call, reply, CallStatus.FAILED)
        if "output token maximum" in reply.error:
            raise AnswerTooLong(
                f"The {purpose.replace('_', ' ')} needed more than its {call.max_tokens} tokens. "
                "Raise max_tokens for it in agents/agents.json, then retry."
            )
        raise StepFailed(f"Claude Code: {reply.error}")
    raise AssertionError("unreachable")


def _log(purpose: str, call: Call, reply: Reply, status: CallStatus) -> None:
    log_call(purpose, call.model, reply.tokens_in, reply.tokens_out, reply.tokens_cached, reply.value_usd, status)
