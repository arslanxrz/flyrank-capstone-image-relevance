from fastapi import APIRouter

from app.repository import costs as costs_repo
from app.repository.db import connect

router = APIRouter()


@router.get("/costs", summary="Log of every AI call with its cost")
def get_costs():
    with connect() as conn:
        calls = costs_repo.list_calls(conn)
        total = costs_repo.totals(conn)
    return {
        "total_calls": total["calls"],
        "total_cost_usd": float(total["total_usd"]),
        "calls": [{**c, "cost_usd": float(c["cost_usd"])} for c in calls],
    }