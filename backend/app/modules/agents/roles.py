"""The roles of the team. Models, ceilings and prompts live in the `agents` folder, not in code."""

import json
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.shared.config import get_config
from app.shared.errors import StepFailed


class Role(StrEnum):
    SCOUT = "scout"
    RESEARCHER = "researcher"
    SCRIPTWRITER = "scriptwriter"
    FACT_CHECKER = "fact_checker"
    EDITOR = "editor"
    SCENE_WRITER = "scene_writer"
    METADATA_WRITER = "metadata_writer"


class RoleConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    model: str  # "owner" is the model from Settings
    max_tokens: int = Field(ge=500, le=64_000)
    prompt: str = Field(pattern=r"^[\w-]+$")
    web: bool = False
    thinking: bool = True


def role_config(role: Role) -> RoleConfig:
    path = get_config().agents_dir / "agents.json"
    try:
        return RoleConfig.model_validate(json.loads(path.read_text(encoding="utf-8"))[role])
    except (OSError, KeyError, json.JSONDecodeError, ValidationError) as e:
        raise StepFailed(f"agents/agents.json has no valid entry for {role}. Correct it, then retry.") from e


def role_prompt(role: Role, version: str) -> str:
    path = get_config().agents_dir / "prompts" / role / f"{version}.md"
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError as e:
        raise StepFailed(
            f"The prompt agents/prompts/{role}/{version}.md is missing. Restore it, then retry."
        ) from e
