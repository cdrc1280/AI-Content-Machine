from app.modules.agents.handoffs import Research
from app.modules.agents.roles import Role
from app.modules.agents.runner import run_agent
from app.modules.content.formats import Format

HOW_MANY = {Format.SHORT: "5 to 8", Format.STANDARD: "6 to 12", Format.LONG: "20 to 30", Format.FILM: "30 to 45"}


def research(topic: str, angle: str, earlier: list[str], video_format: Format) -> Research:
    return run_agent(
        Role.RESEARCHER,
        {
            "topic": topic,
            "suggested_angle": angle,
            "how_many_claims": HOW_MANY[video_format],
            "earlier_videos_choose_an_angle_none_has": earlier,
        },
        Research,
    )
