from typing import Annotated

from pydantic import BaseModel, Field

Time = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class Slot(BaseModel):
    weekday: int = Field(ge=0, le=6, description="0 is Monday")
    time: Time


class Schedule(BaseModel):
    slots: list[Slot]
    waiting: int = Field(0, description="Rendered videos waiting for a slot")
    next_slot: str | None = None
