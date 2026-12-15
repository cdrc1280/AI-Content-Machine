from fastapi import APIRouter

from app.modules.series import store
from app.modules.series.schemas import Bible, EpisodePlan, MakeEpisodes, NewSeries, SeriesDetail, SeriesSummary

router = APIRouter(prefix="/series", tags=["series"])


@router.get("")
def list_series() -> list[SeriesSummary]:
    return store.list_series()


@router.post("", status_code=201)
def add_series(body: NewSeries) -> int:
    return store.add_series(body)


@router.get("/{series_id}")
def get_series(series_id: int) -> SeriesDetail:
    return store.get_series(series_id)


@router.post("/{series_id}/plan", status_code=202)
def plan_again(series_id: int) -> None:
    store.plan_again(series_id)


@router.put("/{series_id}/bible", status_code=204)
def save_bible(series_id: int, body: Bible) -> None:
    store.save_bible(series_id, body)


@router.put("/{series_id}/episodes/{number}", status_code=204)
def save_episode(series_id: int, number: int, body: EpisodePlan) -> None:
    store.save_episode(series_id, number, body)


@router.post("/{series_id}/videos", status_code=202)
def make_episodes(series_id: int, body: MakeEpisodes) -> None:
    store.make_episodes(series_id, body)


@router.delete("/{series_id}", status_code=204)
def delete_series(series_id: int) -> None:
    store.delete_series(series_id)
