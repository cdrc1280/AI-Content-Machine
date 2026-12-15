from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse

from app.modules.facts.schemas import SourceForm
from app.modules.videos import actions, queries
from app.modules.videos.schemas import (
    BudgetCap,
    Created,
    Metadata,
    NewBatch,
    RetryRequest,
    ThumbnailChoice,
    TokenBudget,
    VideoDetail,
    VideoPage,
    VideoStatus,
)

router = APIRouter(tags=["videos"])


@router.post("/batches", status_code=201)
def create_batch(body: NewBatch) -> Created:
    return Created(id=actions.create_batch(body))


@router.delete("/batches/{batch_id}", status_code=204)
def delete_batch(batch_id: int) -> None:
    actions.delete_batch(batch_id)


@router.get("/videos")
def list_videos(
    status: VideoStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 24,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> VideoPage:
    return queries.list_videos(status, limit, offset)


@router.get("/videos/{video_id}")
def get_video(video_id: int) -> VideoDetail:
    return queries.get_video(video_id)


@router.get("/videos/{video_id}/files/{kind}", response_class=FileResponse)
def get_file(video_id: int, kind: queries.FileKind) -> FileResponse:
    return FileResponse(queries.video_file(video_id, kind))


@router.get("/videos/{video_id}/subtitles/{name}", response_class=FileResponse)
def get_subtitles(video_id: int, name: str) -> FileResponse:
    return FileResponse(queries.subtitle_file(video_id, name), media_type="text/plain", filename=name)


@router.post("/videos/{video_id}/claims/{claim_id}/source", status_code=204)
def add_claim_source(video_id: int, claim_id: int, body: SourceForm) -> None:
    actions.add_claim_source(video_id, claim_id, body.url)


@router.post("/videos/{video_id}/rewrite", status_code=204)
def rewrite_video(video_id: int) -> None:
    actions.rewrite_video(video_id)


@router.put("/videos/{video_id}/budget", status_code=204)
def raise_budget(video_id: int, body: BudgetCap) -> None:
    actions.raise_budget(video_id, body.cap_usd)


@router.put("/videos/{video_id}/tokens", status_code=204)
def raise_tokens(video_id: int, body: TokenBudget) -> None:
    actions.raise_tokens(video_id, body.tokens)


@router.post("/videos/{video_id}/accept", status_code=204)
def accept_script(video_id: int) -> None:
    actions.accept_script(video_id)


@router.put("/videos/{video_id}/thumbnail", status_code=204)
def choose_thumbnail(video_id: int, body: ThumbnailChoice) -> None:
    actions.choose_thumbnail(video_id, body.number)


@router.put("/videos/{video_id}/metadata", status_code=204)
def save_metadata(video_id: int, body: Metadata) -> None:
    actions.save_metadata(video_id, body)


@router.post("/videos/{video_id}/cancel", status_code=204)
def cancel_video(video_id: int) -> None:
    actions.cancel_video(video_id)


@router.post("/videos/{video_id}/schedule", status_code=204)
def schedule_video(video_id: int) -> None:
    actions.schedule_video(video_id)


@router.post("/videos/{video_id}/publish", status_code=204)
def publish_video(video_id: int) -> None:
    actions.publish_video(video_id)


@router.post("/videos/{video_id}/retry", status_code=204)
def retry_video(video_id: int, body: RetryRequest) -> None:
    actions.retry_video(video_id, body.include_unverified)


@router.delete("/videos/{video_id}", status_code=204)
def delete_video(video_id: int) -> None:
    actions.delete_video(video_id)
