"""SQLite → PostgreSQL 数据迁移。

用途：把开发期 `backend/themis.db` 里的业务数据搬到统一配置指定的 PostgreSQL，
迁移后后端直接连 PG，SQLite 文件保留作为回滚备份（本工具不修改源库）。

覆盖的表由 `app.models` 的 ORM 元数据决定（按外键依赖排序），
ROI 图片不在数据库里，仍留在 `backend/data/roi`，无需迁移。

用法见 `backend/scripts/migrate_sqlite_to_pg.py` 或 `make db-migrate`。
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    Integer,
    Numeric,
    String,
    Text,
    func,
    inspect,
    select,
    text,
)
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from app import models  # noqa: F401  确保所有模型已注册到 Base.metadata
from app.core.config import get_settings
from app.core.db import Base, _ensure_missing_columns
from app.core.project_config import (
    as_path,
    load_project_config,
    mask_dsn,
)


@dataclass
class MigrationResult:
    """迁移结果：每张表实际写入的行数。"""

    copied: dict[str, int] = field(default_factory=dict)
    skipped: dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return sum(self.copied.values())


def _sorted_tables() -> list[Any]:
    return list(Base.metadata.sorted_tables)


async def ensure_schema(engine: AsyncEngine) -> None:
    """在目标库建表并补齐 ORM 新增列（与后端启动逻辑一致）。"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_missing_columns)


async def _table_row_counts(conn: AsyncConnection) -> dict[str, int]:
    counts: dict[str, int] = {}
    for table in _sorted_tables():
        counts[table.name] = int(
            await conn.scalar(select(func.count()).select_from(table)) or 0
        )
    return counts


def _source_columns(sync_conn: Connection, table_name: str) -> set[str]:
    inspector = inspect(sync_conn)
    if not inspector.has_table(table_name):
        return set()
    return {col["name"] for col in inspector.get_columns(table_name)}


async def _clear_target(conn: AsyncConnection) -> None:
    """清空目标表（保留结构），PG 下重置自增序列。"""
    dialect = conn.dialect.name
    names = ", ".join(f'"{t.name}"' for t in reversed(_sorted_tables()))
    if dialect == "postgresql":
        await conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
    else:
        for table in reversed(_sorted_tables()):
            await conn.execute(table.delete())


async def _reset_sequences(conn: AsyncConnection) -> None:
    """把 PG 自增序列推到 max(id)，否则后续插入会撞主键。"""
    if conn.dialect.name != "postgresql":
        return
    for table in _sorted_tables():
        pk_columns = list(table.primary_key.columns)
        if len(pk_columns) != 1:
            continue
        pk = pk_columns[0]
        if not isinstance(pk.type, Integer):
            continue
        seq = await conn.scalar(
            text("SELECT pg_get_serial_sequence(:t, :c)"),
            {"t": table.name, "c": pk.name},
        )
        if not seq:
            continue
        await conn.execute(
            text(
                f'SELECT setval(:seq, COALESCE((SELECT MAX("{pk.name}") '
                f'FROM "{table.name}"), 1), EXISTS (SELECT 1 FROM "{table.name}"))'
            ),
            {"seq": seq},
        )


def _default_value(column: Any) -> Any:
    """列缺省值：优先 ORM 默认，其次按类型给安全值（仅 NOT NULL 列）。"""
    default = column.default
    if default is not None:
        if getattr(default, "is_scalar", False):
            return default.arg
        if getattr(default, "is_callable", False):
            try:
                return default.arg(None)
            except TypeError:
                return default.arg()
    if column.nullable:
        return None
    col_type = column.type
    if isinstance(col_type, Boolean):
        return False
    if isinstance(col_type, (Integer, Float, Numeric)):
        return 0
    if isinstance(col_type, DateTime):
        from datetime import datetime

        return datetime.now()
    if isinstance(col_type, JSON):
        return {}
    if isinstance(col_type, (String, Text)):
        return ""
    return None


def _insert_statement(table: Any, dialect: str, append: bool) -> Any:
    if not append:
        return table.insert()
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        return pg_insert(table).on_conflict_do_nothing()
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert

    return sqlite_insert(table).on_conflict_do_nothing()


async def _copy_table(
    src: AsyncConnection,
    dst: AsyncConnection,
    table: Any,
    *,
    batch: int,
    append: bool,
    dry_run: bool,
) -> int:
    src_columns = await src.run_sync(lambda c: _source_columns(c, table.name))
    if not src_columns:
        print(f"  - {table.name}: 源库无此表，跳过")
        return 0

    all_columns = list(table.columns)
    columns = [col for col in all_columns if col.name in src_columns]
    missing = [col for col in all_columns if col.name not in src_columns]
    if missing:
        print(f"  ! {table.name}: 源库缺列 {[c.name for c in missing]}，用默认值补齐")

    rows = (
        await src.execute(select(*columns).order_by(*table.primary_key.columns))
    ).mappings().all()
    if not rows:
        return 0
    if dry_run:
        return len(rows)

    stmt = _insert_statement(table, dst.dialect.name, append)
    by_name = {col.name: col for col in all_columns}
    base = {col.name: _default_value(col) for col in missing}
    payload: list[dict[str, Any]] = []
    repaired = 0
    for row in rows:
        item: dict[str, Any] = dict(base)
        for name, value in row.items():
            if value is None:
                # 老库后加的列（ALTER TABLE ADD COLUMN）在存量行上是 NULL，
                # 而 ORM 声明为 NOT NULL，直接插入会违反约束，这里补默认值
                fallback = _default_value(by_name[name])
                if fallback is not None:
                    repaired += 1
                item[name] = fallback
            else:
                item[name] = value
        payload.append(item)
    if repaired:
        print(f"  · {table.name}: 修复 {repaired} 个 NULL（老库新增列无默认值）")
    for start in range(0, len(payload), batch):
        chunk = payload[start : start + batch]
        await dst.execute(stmt, chunk)
    return len(payload)


async def migrate(
    source_url: str,
    target_url: str,
    *,
    truncate: bool = False,
    append: bool = False,
    batch: int = 500,
    dry_run: bool = False,
) -> MigrationResult:
    """执行迁移；目标库非空且未指定 truncate/append 时抛错，避免误覆盖。"""
    if source_url == target_url:
        raise ValueError("源库与目标库相同，无需迁移")

    src_engine = create_async_engine(source_url)
    dst_engine = create_async_engine(target_url)
    result = MigrationResult()

    try:
        async with src_engine.connect() as src:
            await ensure_schema(dst_engine)
            async with dst_engine.connect() as dst:
                existing = await _table_row_counts(dst)
                non_empty = {name: n for name, n in existing.items() if n}
                if non_empty and not truncate and not append:
                    detail = ", ".join(f"{k}={v}" for k, v in non_empty.items())
                    raise RuntimeError(
                        f"目标库已有数据（{detail}）。"
                        "如需覆盖请加 --truncate，如需跳过重复行请加 --append"
                    )

            async with dst_engine.begin() as dst:
                if truncate and not dry_run:
                    await _clear_target(dst)
                # 清空之后的行数，用于计算「实际新增」而非「总量」
                before = await _table_row_counts(dst)

                for table in _sorted_tables():
                    copied = await _copy_table(
                        src,
                        dst,
                        table,
                        batch=batch,
                        append=append,
                        dry_run=dry_run,
                    )
                    result.copied[table.name] = copied

                if not dry_run:
                    await _reset_sequences(dst)

            async with dst_engine.connect() as dst:
                final = await _table_row_counts(dst)
                for name, count in result.copied.items():
                    inserted = final.get(name, 0) - before.get(name, 0)
                    if not dry_run and inserted < count:
                        result.skipped[name] = count - inserted
    finally:
        await src_engine.dispose()
        await dst_engine.dispose()

    return result


def _default_source_url() -> str:
    cfg = load_project_config()
    section = cfg.get("database") or {}
    path = str(section.get("sqlite_path") or "backend/themis.db")
    return f"sqlite+aiosqlite:///{as_path(path)}"


def _default_target_url() -> str:
    return get_settings().database_url


def _print_report(result: MigrationResult, dry_run: bool) -> None:
    verb = "待迁移" if dry_run else "已写入"
    print(f"\n{verb}：{result.total} 行")
    for name, count in result.copied.items():
        extra = f"（跳过重复 {result.skipped[name]}）" if name in result.skipped else ""
        print(f"  {name:<20} {count:>6} 行{extra}")
    if result.skipped:
        print("  提示：--append 模式下重复主键会被跳过，属正常现象")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="把 SQLite 数据迁移到 PostgreSQL（默认读统一配置）",
    )
    parser.add_argument("--source", help="源 SQLite 文件或 DSN（默认 backend/themis.db）")
    parser.add_argument("--target", help="目标 DSN（默认取统一配置的数据库）")
    parser.add_argument("--truncate", action="store_true", help="先清空目标表")
    parser.add_argument("--append", action="store_true", help="保留目标已有数据，跳过重复主键")
    parser.add_argument("--batch", type=int, default=500, help="批量插入行数（默认 500）")
    parser.add_argument("--dry-run", action="store_true", help="只统计，不写目标库")
    args = parser.parse_args(argv)

    if args.source:
        source_url = (
            args.source
            if "://" in args.source
            else f"sqlite+aiosqlite:///{Path(args.source).expanduser().resolve()}"
        )
    else:
        source_url = _default_source_url()

    target_url = args.target or _default_target_url()
    if target_url.startswith("sqlite"):
        print("目标库是 SQLite；本工具用于迁移到 PostgreSQL，请检查统一配置", file=sys.stderr)
        return 2

    print(f"源库  ：{source_url}")
    print(f"目标库：{mask_dsn(target_url)}")
    if args.dry_run:
        print("模式  ：dry-run（不写目标库）")

    try:
        result = asyncio.run(
            migrate(
                source_url,
                target_url,
                truncate=args.truncate,
                append=args.append,
                batch=args.batch,
                dry_run=args.dry_run,
            )
        )
    except Exception as exc:  # noqa: BLE001 - CLI 需要友好报错
        print(f"\n✗ 迁移失败：{exc}", file=sys.stderr)
        return 1

    _print_report(result, args.dry_run)
    if not args.dry_run:
        print("\n✓ 完成。重启后端即可切到 PostgreSQL（SQLite 文件未改动，可回滚）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
