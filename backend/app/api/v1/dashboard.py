"""概览统计 API。"""

from __future__ import annotations

from collections import Counter
from datetime import datetime

from fastapi import APIRouter

from app.data.mock_store import store
from app.domain.defect_registry import Scenario
from app.schemas.common import ApiResponse, ok

router = APIRouter()


@router.get("/stats", response_model=ApiResponse)
def stats() -> ApiResponse:
    records = store.all_records()
    results = store.all_results()
    today = datetime.now().date().isoformat()

    today_ng = sum(1 for r in records if r["detected_at"][:10] == today)

    pre = sum(1 for r in records if r["scenario"] == Scenario.PRE_REFLOW)
    post = sum(1 for r in records if r["scenario"] == Scenario.POST_REFLOW)

    defect_counter: Counter[str] = Counter()
    for r in records:
        defect_counter[r["defect_name"]] += 1
    top_defects = [
        {"name": name, "count": count}
        for name, count in defect_counter.most_common(5)
    ]

    total = len(results)
    overkill = sum(1 for r in results if not r["is_defect"])
    overkill_rate = round(overkill / total, 4) if total else 0.0

    pending = sum(1 for r in records if r["status"] == "pending")

    return ok(
        data={
            "total_records": len(records),
            "today_ng": today_ng,
            "scenario": {"pre_reflow": pre, "post_reflow": post},
            "top_defects": top_defects,
            "overkill_rate": overkill_rate,
            "pending": pending,
            "jobs": len(store.jobs),
        }
    )
