from app.modules.agents.context import channel
from app.modules.agents.handoffs import Draft, PostTexts, Track
from app.modules.agents.roles import Role
from app.modules.agents.runner import run_agent
from app.modules.content.numbers import foreign_numbers

YOUTUBE_TAG_LIMIT = 500
LINES = 12  # enough to write from; a film's full script would cost more than it helps


def write_metadata(draft: Draft, language: str) -> PostTexts:
    checked = f"{draft.title} {' '.join(s.text for s in draft.segments)}"

    def problems(texts: PostTexts) -> list[str]:
        found = []
        written = " ".join(
            [texts.title, texts.description, texts.tiktok_caption, texts.facebook_caption, *texts.thumbnail_texts]
        )
        if extra := foreign_numbers(written, checked):
            found.append(f"These numbers are not in the script: {', '.join(extra)}")
        if sum(len(t) + 3 for t in texts.tags) > YOUTUBE_TAG_LIMIT:
            found.append(f"The tags together are longer than {YOUTUBE_TAG_LIMIT} characters")
        return found

    main = draft.track(Track.MAIN) or draft.segments
    return run_agent(
        Role.METADATA_WRITER,
        {
            "language": language,
            "title_hint": draft.title,
            "summary": draft.summary,
            "script_lines": [s.text for s in main[:: max(1, len(main) // LINES)]],
            "platforms": ["youtube", "tiktok", "facebook"],
        },
        PostTexts,
        fixed=channel(),
        rule=problems,
    )
