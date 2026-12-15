import json
import time
from pathlib import Path

import pytest
from pydantic import BaseModel, Field

from app.modules.content import claude
from app.modules.content.catalog import genres, styles
from app.shared.config import get_config
from app.shared.errors import Cancelled, StepFailed


class Ideas(BaseModel):
    topics: list[str] = Field(min_length=1)


def reply(
    monkeypatch: pytest.MonkeyPatch, *answers: object, limits: dict[str, object] | None = None
) -> list[dict[str, object]]:
    calls: list[dict[str, object]] = []
    queue = list(answers)

    def run(cmd: list[str], **kwargs: object) -> str:
        calls.append({"cmd": cmd, **kwargs})
        body = {
            "type": "result",
            "is_error": False,
            "structured_output": queue.pop(0),
            "usage": {"input_tokens": 1, "output_tokens": 2},
        }
        return "\n".join(
            [json.dumps({"type": "rate_limit_event", "rate_limit_info": limits or {}}), json.dumps(body)]
        )

    monkeypatch.setattr(claude, "run", run)
    return calls


@pytest.mark.parametrize(
    "name",
    [
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
        "CLAUDE_CODE_USE_BEDROCK",
        "OPENAI_API_KEY",
    ],
)
def test_claude_never_sees_anything_that_could_be_billed(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    monkeypatch.setenv(name, "would-be-billed")
    calls = reply(monkeypatch, {"topics": ["a"]})
    claude.ask_claude("s", "p", Ideas)
    assert name not in calls[0]["env"]  # type: ignore[operator]


def test_an_api_key_in_place_of_the_plan_token_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "sk-ant-api03-billed")
    calls = reply(monkeypatch, {"topics": ["a"]})
    with pytest.raises(StepFailed, match="not a subscription token"):
        claude.ask_claude("s", "p", Ideas)
    assert calls == []


@pytest.mark.parametrize(
    "limits", [{"isUsingOverage": True}, {"overageStatus": "allowed"}, {"overageStatus": "allowed_warning"}]
)
def test_work_stops_when_the_account_would_pay_past_the_plan(
    monkeypatch: pytest.MonkeyPatch, limits: dict[str, object]
) -> None:
    calls = reply(monkeypatch, {"topics": ["a"]}, {"topics": ["a"]}, limits=limits)
    with pytest.raises(StepFailed, match="not charged"):
        claude.ask_claude("s", "p", Ideas)
    assert len(calls) == 1


def test_the_plan_alone_is_enough(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "sk-ant-oat01-plan")
    reply(monkeypatch, {"topics": ["a"]}, limits={"isUsingOverage": False, "overageStatus": "rejected"})
    assert claude.ask_claude("s", "p", Ideas).topics == ["a"]


def test_an_invalid_answer_is_corrected_once_then_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = reply(monkeypatch, {"topics": []}, {"topics": ["a"]})
    assert claude.ask_claude("s", "p", Ideas).topics == ["a"]
    assert len(calls) == 2
    reply(monkeypatch, {"topics": []}, {"topics": []})
    with pytest.raises(StepFailed):
        claude.ask_claude("s", "p", Ideas)


def test_every_style_has_a_known_genre() -> None:
    assert all(any(g in genres() for g in s.genres) for s in styles().values())


def test_every_highlight_colour_stands_out_from_white_captions() -> None:
    assert all(min(s.caption_color) < 200 for s in styles().values())


def test_cancelling_ends_a_running_claude_call(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    slow = tmp_path / "claude"
    slow.write_text("#!/bin/sh\nexec sleep 30\n")
    slow.chmod(0o755)
    monkeypatch.setenv("ACM_CLAUDE_BIN", str(slow))
    get_config.cache_clear()
    started = time.monotonic()
    with claude.stoppable(lambda: True), pytest.raises(Cancelled):
        claude.ask_claude("system", "prompt", Ideas)
    assert time.monotonic() - started < 10
