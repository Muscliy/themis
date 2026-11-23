#!/usr/bin/env python3
"""CLI 入口：SQLite → PostgreSQL 数据迁移。

推荐在项目根目录执行：
    make db-migrate                 # 读统一配置
    make db-migrate ARGS="--dry-run"

或：
    cd backend && .venv/bin/python scripts/migrate_sqlite_to_pg.py --truncate
"""

from __future__ import annotations

import sys
from pathlib import Path

# 允许直接以脚本方式运行（把 backend/ 加入模块搜索路径）
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.tools.migrate_sqlite import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
