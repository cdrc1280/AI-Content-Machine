from fastapi import APIRouter
from pydantic import BaseModel

from app.shared.db import connect

router = APIRouter(prefix="/costs", tags=["costs"])


class CostLine(BaseModel):
    """`plan_value_usd` is covered by the Claude plan; `billed_usd` is money actually charged."""

    label: str
    calls: int
    tokens: int
    plan_value_usd: float
    billed_usd: float


class Costs(BaseModel):
    months: list[CostLine]
    series: list[CostLine]
    roles: list[CostLine]


SUMS = (
    "COUNT(*) AS calls, SUM(tokens_in + tokens_out) AS tokens,"
    " SUM(CASE WHEN billed THEN 0 ELSE cost_usd END) AS plan_value_usd,"
    " SUM(CASE WHEN billed THEN cost_usd ELSE 0 END) AS billed_usd"
)


@router.get("")
def read_costs() -> Costs:
    with connect() as conn:

        def lines(sql: str) -> list[CostLine]:
            return [CostLine(**dict(r)) for r in conn.execute(sql)]

        return Costs(
            months=lines(
                f"SELECT substr(at, 1, 7) AS label, {SUMS} FROM usage_log"  # noqa: S608
                " GROUP BY label ORDER BY label DESC LIMIT 12"
            ),
            series=lines(
                f"SELECT s.name AS label, {SUMS} FROM usage_log u JOIN series s ON s.id = u.series_id"  # noqa: S608
                " GROUP BY s.id ORDER BY s.id DESC LIMIT 20"
            ),
            roles=lines(
                f"SELECT purpose AS label, {SUMS} FROM usage_log GROUP BY purpose ORDER BY tokens DESC"  # noqa: S608
            ),
        )
