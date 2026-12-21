import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.agents import runner
from app.modules.agents.roles import Role, role_prompt
from app.modules.connections.keys import EnvKey
from app.modules.connections.vault import Secret, save_secret
from app.modules.content import meaning
from app.modules.content.claude import Call, Reply
from app.modules.content.schemas import Scene, Script
from app.shared.config import get_config
from app.shared.db import migrate

PASSWORD = "correct horse battery"


@pytest.fixture(autouse=True)
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.setenv("ACM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ACM_STATIC_DIR", str(tmp_path / "static"))
    monkeypatch.setattr(meaning, "load_model", lambda: None)  # tests never download it
    for key in EnvKey:
        monkeypatch.delenv(key, raising=False)  # never the keys of whoever runs the tests
    get_config.cache_clear()
    migrate()
    yield tmp_path / "data"
    get_config.cache_clear()


@pytest.fixture
def visitor() -> Iterator[TestClient]:
    with TestClient(create_app(), base_url="http://localhost") as client:
        yield client


@pytest.fixture
def owner(visitor: TestClient) -> TestClient:
    assert visitor.post("/api/auth/setup", json={"password": PASSWORD}).status_code == 204
    return visitor


@pytest.fixture
def connected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(EnvKey.PEXELS_API_KEY, "pexels")
    save_secret(Secret.YOUTUBE_REFRESH_TOKEN, "token")
    save_secret(Secret.TIKTOK_REFRESH_TOKEN, "token")


@pytest.fixture
def script() -> Script:
    scene = Scene(narration="An octopus has three hearts.", on_screen_text="Three hearts", search_query="octopus")
    return Script(
        title="Octopus hearts", thumbnail_text="3 HEARTS", scenes=[scene, scene], short_scenes=[scene, scene],
        description="About octopuses", tags=["octopus"], tiktok_caption="Hearts", facebook_caption="Hearts",
    )  # fmt: skip


class Team:
    """Stands in for the model. Each role answers with its usual good work unless a test says otherwise."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.answers: dict[str, Callable[[dict[str, Any]], Any]] = {
            "scout": lambda _: {"repeats": False},
            "researcher": lambda _: {
                "angle": "Why three",
                "claims": [found_claim(n) for n in (1, 2, 3)],
            },
            "scriptwriter": self.write,
            "fact_checker": lambda task: {
                "script_version": task["script_version"],
                "results": [
                    {"segment_id": s["id"], "statement": s["text"], "claim_id": c, "status": "supported"}
                    for s in task["segments"]
                    for c in s["claim_ids"]
                ],
            },
            "editor": lambda task: {"script_version": task["script_version"], "pass": True, "fixes": []},
            "scene_writer": lambda task: {
                "shots": [
                    {"segment_id": s["id"], "on_screen_text": "", "search_query": "octopus", "picture": "One"}
                    for s in task["segments"]
                ]
            },
            "metadata_writer": lambda _: {
                "title": "Octopus hearts", "description": "About octopuses", "tags": ["octopus", "sea", "heart"],
                "tiktok_caption": "Hearts", "facebook_caption": "Hearts", "thumbnail_texts": ["THREE HEARTS"],
            },
        }  # fmt: skip

    @staticmethod
    def write(task: dict[str, Any]) -> dict[str, Any]:
        if "fixes" in task:
            named = {f["segment_id"] for f in task["fixes"]} - {0}
            changed = [s | {"text": f"{s['text']} Changed."} for s in task["segments"] if s["id"] in named]
            return {"title": "Octopus hearts" if not changed else None, "segments": changed}
        known = [c["id"] for c in task["claims"]][:1]
        lines = [("An octopus has three hearts.", known), ("One of them stops when it swims.", known)]
        return {
            "title": "Octopus hearts",
            "summary": "An octopus has three hearts.",
            "segments": [
                {"id": n, "text": text, "claim_ids": claims, "track": track}
                for n, (track, (text, claims)) in enumerate(((t, x) for t in ("main", "short") for x in lines), 1)
            ],
        }

    def __call__(self, call: Call) -> Reply:
        prompt, _, problems = call.prompt.partition("\n\nYour previous answer was rejected.")
        task = json.loads(prompt)
        role = next(r for r in Role if role_prompt(r, "v1") in call.system)
        self.calls.append((role, task | {"_system": call.system, "_problems": problems}))
        return Reply(self.answers[role](task), tokens_in=1000, tokens_out=100, value_usd=0.01)

    def count(self, role: str) -> int:
        return sum(r == role for r, _ in self.calls)


def found_claim(n: int) -> dict[str, Any]:
    return {
        "text": f"Octopus fact {n}", "source_url": f"https://example.org/{n}", "source_title": "Octopus",
        "published_at": None, "excerpt": "An octopus has three hearts.",
    }  # fmt: skip


@pytest.fixture
def team(monkeypatch: pytest.MonkeyPatch) -> Team:
    fake = Team()
    monkeypatch.setitem(runner.PROVIDERS, "claude-cli", fake)
    return fake
