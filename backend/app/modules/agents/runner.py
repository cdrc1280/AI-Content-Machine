"""Runs one role: one bounded call, only the context it needs, validated before anyone else sees it."""

import json
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from app.modules.agents.roles import Role, role_config, role_prompt
from app.modules.content.claude import Call, Provider, ask, claude_cli
from app.modules.costs.budget import require_tokens
from app.modules.settings.store import load_settings
from app.shared.errors import StepFailed

# Another model provider is one more entry here; agents.json picks it per role.
PROVIDERS: dict[str, Provider] = {"claude-cli": claude_cli}


def run_agent[T: BaseModel](
    role: Role,
    task: dict[str, Any],
    answer: type[T],
    *,
    fixed: str = "",
    rule: Callable[[T], list[str]] = lambda _: [],
) -> T:
    """`fixed` is context that stays the same across calls. It goes first, where the provider can cache it."""
    config = role_config(role)
    provider = PROVIDERS.get(config.provider)
    if provider is None:
        raise StepFailed(f"agents/agents.json names an unknown provider for {role}: {config.provider}")
    call = Call(
        system="\n\n".join(part for part in (role_prompt(role, config.prompt), fixed) if part),
        prompt=json.dumps(task, ensure_ascii=False),
        model=load_settings().claude_model if config.model == "owner" else config.model,
        max_tokens=config.max_tokens,
        web=config.web,
        thinking=config.thinking,
    )
    return ask(
        call, answer, purpose=role, rule=rule, provider=provider, before=lambda: require_tokens(config.max_tokens)
    )
