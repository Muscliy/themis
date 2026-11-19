"""对外推理接口相关：AOI 上报 NG 的落库、缺陷图存储、缺陷名映射。"""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.adapters.base import CanonicalRecord, CanonicalROI
from app.core.db import Base
from app.domain.defect_registry import code_by_name, defect_name
from app.models import ROI
from app.services import records as record_service
from app.storage.base import Storage
from app.storage.local import LocalStorage


def _png(width: int, height: int) -> bytes:
    """构造一个只有文件头和 IHDR 的 PNG，够用来识别类型和读尺寸。"""
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = (
        b"\x00\x00\x00\rIHDR"
        + width.to_bytes(4, "big")
        + height.to_bytes(4, "big")
        + b"\x08\x02\x00\x00\x00"
        + b"\x00\x00\x00\x00"
    )
    return sig + ihdr


@pytest.fixture()
def temp_storage(monkeypatch):
    """把对象存储换到临时目录。"""
    import app.storage.base as storage_base

    tmp = tempfile.mkdtemp(prefix="themis-test-roi-")
    monkeypatch.setattr(storage_base, "_storage", LocalStorage(tmp))
    yield Path(tmp)
    monkeypatch.setattr(storage_base, "_storage", None)


def _run(scenario):
    async def wrapper() -> None:
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as db:
            await scenario(db)
        await engine.dispose()

    asyncio.run(wrapper())


def _canon(**overrides) -> CanonicalRecord:
    data = dict(
        board_serial="22775-1",
        scenario="post_reflow",
        defect_type="WrongPart",
        defect_name="错件",
        panel_id="22775",
        station_id="mis-aoi-03",
        line="L1",
        part_ref="Y4",
        detected_at="2026-10-19T15:43:15",
        part_no="1.21-001-0014",
        rois=[CanonicalROI(defect_type="WrongPart")],
    )
    data.update(overrides)
    return CanonicalRecord(**data)


def test_record_without_image_gets_placeholder_svg(temp_storage):
    """没带图 → 生成占位 SVG，key 按 record 分目录。"""

    async def scenario(db) -> None:
        created = await record_service.create_record(db, _canon())
        roi = await db.scalar(select(ROI).where(ROI.record_id == created["id"]))
        assert roi is not None
        assert roi.image_key == f"roi/{created['id']}/{roi.id}.svg"
        assert (temp_storage / roi.image_key).exists()

    _run(scenario)


def test_record_with_image_stores_real_file_and_size(temp_storage):
    """带图 → 存原图（扩展名按文件头），并用图片尺寸补全 ROI 宽高。"""

    async def scenario(db) -> None:
        png = _png(240, 160)
        created = await record_service.create_record(
            db,
            _canon(rois=[CanonicalROI(defect_type="WrongPart", image=png, image_content_type="image/png")]),
        )
        roi = await db.scalar(select(ROI).where(ROI.record_id == created["id"]))
        assert roi is not None
        assert roi.image_key == f"roi/{created['id']}/{roi.id}.png"
        assert (temp_storage / roi.image_key).read_bytes() == png
        assert roi.w == 240 and roi.h == 160

    _run(scenario)


def test_record_without_coords_keeps_zero_when_no_image(temp_storage):
    async def scenario(db) -> None:
        created = await record_service.create_record(db, _canon())
        roi = await db.scalar(select(ROI).where(ROI.record_id == created["id"]))
        assert roi is not None and roi.w == 0 and roi.h == 0

    _run(scenario)


def test_code_by_name_maps_known_and_keeps_unknown():
    assert code_by_name("错件") == "WrongPart"
    assert code_by_name("偏移") == "Shift"
    assert code_by_name("短路") == "Short"
    assert code_by_name("缺锡") == "NoSolder"
    assert code_by_name("错件、错件") == "WrongPart"
    # 字典里没有的保持原样，不丢数据
    assert code_by_name("某个新缺陷") == "某个新缺陷"
    assert code_by_name("") == ""


def test_defect_name_falls_back_to_full_dictionary():
    # 炉后场景已挂上缺锡/短路
    assert defect_name("post_reflow", "NoSolder") == "缺锡"
    assert defect_name("post_reflow", "Short") == "短路"
    # 场景里没有、全量表里有的历史类型
    assert defect_name("pre_reflow", "Flipover") == "反贴"


def test_storage_put_get_roundtrip(temp_storage):
    async def scenario(_) -> None:
        storage: Storage = LocalStorage(str(temp_storage))
        await storage.put("roi/1/2.png", b"hello", "image/png")
        assert await storage.get("roi/1/2.png") == b"hello"

    _run(scenario)
