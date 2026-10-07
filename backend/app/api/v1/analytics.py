"""可视化分析 API（基于 mock 数据做真实聚合）。"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

from fastapi import APIRouter, Query

from app.data.mock_store import store
from app.domain.defect_registry import SCENARIOS, scenario_name
from app.schemas.common import ApiResponse, ok

router = APIRouter()


@router.get("/defects", response_model=ApiResponse)
def defects(
    scenario: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> ApiResponse:
    """缺陷 Pareto：按缺陷类型统计数量。"""
    records = store.all_records()
    if scenario:
        records = [r for r in records if r["scenario"] == scenario]
    if start:
        records = [r for r in records if r["detected_at"] >= start]
    if end:
        records = [r for r in records if r["detected_at"] <= end]

    counter: Counter[tuple[str, str, str]] = Counter()
    for r in records:
        counter[(r["scenario"], r["defect_type"], r["defect_name"])] += 1

    items = [
        {
            "scenario": s,
            "scenario_name": scenario_name(s),
            "code": code,
            "name": name,
            "count": count,
        }
        for (s, code, name), count in sorted(counter.items(), key=lambda x: -x[1])
    ]
    return ok(data={"items": items, "total": sum(c["count"] for c in items)})


@router.get("/trend", response_model=ApiResponse)
def trend(scenario: str | None = None, days: int = Query(7, ge=1, le=30)) -> ApiResponse:
    """缺陷趋势：按天统计 NG 数量。"""
    records = store.all_records()
    if scenario:
        records = [r for r in records if r["scenario"] == scenario]

    today = datetime.now().date()
    buckets = [(today - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]

    counts: Counter[str] = Counter()
    for r in records:
        day = r["detected_at"][:10]
        if day in buckets:
            counts[day] += 1

    items = [{"date": d, "count": counts.get(d, 0)} for d in buckets]
    return ok(data={"items": items})


@router.get("/overkill", response_model=ApiResponse)
def overkill() -> ApiResponse:
    """过杀率 / 漏检率（漏检率为 mock 常量）。"""
    results = store.all_results()
    total = len(results)
    overkill_count = sum(1 for r in results if not r["is_defect"])
    rate = round(overkill_count / total, 4) if total else 0.0
    return ok(
        data={
            "total": total,
            "overkill_count": overkill_count,
            "overkill_rate": rate,
            "miss_rate": 0.03,  # mock：漏检率
        }
    )


@router.get("/model-metrics", response_model=ApiResponse)
def model_metrics() -> ApiResponse:
    """模型指标（mock：由过杀率推导精确率 / 召回率 / mAP）。"""
    results = store.all_results()
    total = len(results)
    overkill = sum(1 for r in results if not r["is_defect"])
    precision = round(1 - (overkill / total), 4) if total else 0.0
    return ok(
        data={
            "precision": precision,
            "recall": 0.92,  # mock
            "map": 0.87,  # mock
            "samples": total,
        }
    )


@router.get("/scenarios", response_model=ApiResponse)
def scenarios() -> ApiResponse:
    """场景列表（供分析页筛选）。"""
    return ok(data={"scenarios": SCENARIOS})
