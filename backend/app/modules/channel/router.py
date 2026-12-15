from fastapi import APIRouter

from app.modules.channel import queries
from app.modules.channel.schemas import Channel

router = APIRouter(prefix="/channel", tags=["channel"])


@router.get("")
def read_channel() -> Channel:
    return queries.get_channel()
