"""模型推理 API（mock 引擎，同步执行，真实任务/结果语义）。"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.data.mock_store import store
from app.domain.defect_registry import SCENARIOS
from app.inference.mock_engine import get_engine
from app.schemas.common import ApiResponse, ok

router = APIRouter()


class InferenceJobCreate(BaseModel):
    scenario: str = Field(..., description="场景 pre_reflow / post_reflow")
    record_ids: list[int] | None = None


@router.post("/jobs", response_model=ApiResponse)
def create_job(payload: InferenceJobCreate) -> ApiResponse:
    if payload.scenario not in SCENARIOS:
        raise HTTPException(status_code=400, detail="未知场景")

    # 确定待推理记录：显式指定或按场景全量
    if payload.record_ids:
        records = [store.get_record(i) for i in payload.record_ids if store.get_record(i)]
    else:
        records = [r for r in store.all_records() if r["scenario"] == payload.scenario]

    if not records:
        raise HTTPException(status_code=400, detail="无待推理记录")

    now = datetime.now().isoformat(timespec="seconds")
    engine = get_engine(payload.scenario)

    job = store.add_job(
        {
            "scenario": payload.scenario,
            "record_ids": [r["id"] for r in records],
            "status": "running",
            "model_version": engine.name,
            "created_at": now,
            "finished_at": None,
            "total": len(records),
            "overkill_count": 0,
        }
    )

    overkill = 0
    for record in records:
        for roi in store.rois_of(record["id"]):
            result = engine.predict(record["scenario"], roi)
            if not result.is_defect:
                overkill += 1
            store.add_result(
                record["id"],
                {
                    "record_id": record["id"],
                    "model_version": engine.name,
                    "category": result.category,
                    "category_name": result.category_name,
                    "confidence": result.confidence,
                    "bbox": result.bbox,
                    "is_defect": result.is_defect,
                    "inferred_at": now,
                },
            )
        record["status"] = "inferred"

    job["status"] = "done"
    job["finished_at"] = datetime.now().isoformat(timespec="seconds")
    job["overkill_count"] = overkill

    return ok(data=job)


@router.get("/jobs", response_model=ApiResponse)
def list_jobs() -> ApiResponse:
    jobs = sorted(store.jobs.values(), key=lambda j: j["id"], reverse=True)
    return ok(data={"items": jobs, "total": len(jobs)})


@router.get("/jobs/{job_id}", response_model=ApiResponse)
def get_job(job_id: int) -> ApiResponse:
    job = store.jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return ok(data=job)


@router.get("/results", response_model=ApiResponse)
def list_results(record_id: int | None = Query(None)) -> ApiResponse:
    if record_id is not None:
        items = store.results_of(record_id)
    else:
        items = store.all_results()
    return ok(data={"items": items, "total": len(items)})
