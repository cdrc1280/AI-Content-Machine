from fastapi import APIRouter

from app.modules.schedule.schemas import Schedule, Slot
from app.modules.schedule.slots import get_schedule, save_slots

router = APIRouter(prefix="/schedule", tags=["schedule"])


@router.get("")
def read_schedule() -> Schedule:
    return get_schedule()


@router.put("/slots")
def update_slots(body: list[Slot]) -> Schedule:
    save_slots(body)
    return get_schedule()
