# 数据库与统一配置

Themis 的数据库配置只有**一份**：`config/themis.config.json`。
后端（FastAPI）和前端（Vite）都读它，PostgreSQL 容器也由它派生 —— 换库、改端口只改这一处。

```
config/themis.config.json ──┬─→ 后端 Settings（数据库 / 存储 / API）
                            ├─→ 前端 vite.config.ts（端口 / API 代理）
                            └─→ scripts/db.py → deploy/.env → docker compose
```

> 前端不直连数据库，只共用「API 地址与端口」。数据库账号仅后端使用。

## 1. 配置文件

```jsonc
{
  "database": {
    "driver": "postgresql",       // postgresql | sqlite
    "host": "127.0.0.1",
    "port": 5432,
    "name": "themis",
    "user": "themis",
    "password": "themis",         // 生产环境用 THEMIS_DATABASE_URL 覆盖
    "pool_size": 10,
    "pool_pre_ping": true,
    "sqlite_path": "backend/themis.db",       // driver=sqlite 时用
    "data_dir": "deploy/data/postgres"        // 容器数据挂载目录
  },
  "storage": { "backend": "local", "local_dir": "backend/data/roi" },
  "api": { "host": "0.0.0.0", "port": 8000, "prefix": "/api/v1" },
  "frontend": { "port": 5173, "api_proxy_target": "http://127.0.0.1:8000" }
}
```

规则：

- **相对路径一律相对项目根**，与从哪个目录启动无关。
- 优先级：环境变量（`THEMIS_*`）> `backend/.env` > 本文件 > 代码默认值。
- 也可以用 `THEMIS_CONFIG=/path/to/x.json` 指定另一份配置（容器 / 多环境）。
- 改完配置需重启后端；前端需重启 `vite`（dev 或 preview 都一样）。

常用覆盖方式（不修改仓库里的文件）：

```bash
# 临时连别的库
THEMIS_DATABASE_URL=postgresql+asyncpg://u:p@10.0.0.5:5432/themis \
  uv run uvicorn app.main:app --reload

# 临时切回 SQLite
THEMIS_DATABASE_URL=sqlite+aiosqlite:///./themis.db uv run ...
```

## 2. 启动 PostgreSQL

```bash
make db-up        # 启动并等待健康检查通过
make db-status    # 容器状态 + pg_isready
make db-tools     # 额外启动 Adminer：http://localhost:8080
make db-down      # 停止（数据保留）
```

- 镜像：`postgres:16-alpine`，端口 `5432`（改 `database.port` 即可）。
- **数据持久化**：宿主机目录 `deploy/data/postgres`（来自 `database.data_dir`），
  删容器不丢数据；备份 = 直接拷贝这个目录，或 `make db-backup`。
- compose 文件：`deploy/docker-compose.postgres.yml`；容器名 `themis-db-postgres-1`。
- `deploy/.env` 由 `make db-env`（或 `db-up`）**自动生成**，不要手改。
- 首次初始化会执行 `deploy/postgres/init/01-init.sql`（启用 `pg_trgm`、设置时区）。

> 如果旧的整栈 `deploy/docker-compose.yml` 里也定义了 PostgreSQL，不要与本 compose 同时启动（5432 端口会冲突），二者选一。

## 3. SQLite → PostgreSQL 迁移

```bash
make db-migrate ARGS="--dry-run"   # 先看每张表要迁多少行
make db-migrate                    # 正式迁移
```

迁移工具：`backend/app/tools/migrate_sqlite.py`，默认：

- 源：统一配置里的 `database.sqlite_path`（`backend/themis.db`）
- 目标：统一配置生成的 PostgreSQL DSN

行为说明：

- 按外键依赖顺序复制（`Base.metadata.sorted_tables`），保留原始主键 id；
- 复制完成后**重置自增序列**到 `max(id)`，后续新建记录不会撞主键；
- 老 SQLite 里 `ALTER TABLE ADD COLUMN` 留下的 NULL，会按 ORM 默认值补齐
  （例如 `devices.offline_forced`），否则会违反 PG 的 NOT NULL；
- 目标库已有数据时默认拒绝执行，防误覆盖：
  - `--truncate`：清空后重灌；
  - `--append`：跳过重复主键，只补新行；
- 源 SQLite 文件**只读不改**，可随时回滚；
- ROI 图片不在数据库里，仍留在 `backend/data/roi`，不需要迁移。

迁移完成后重启后端（日志会打印 `数据库：postgresql+asyncpg://...`）：

```bash
kill $(lsof -nP -iTCP:8000 -sTCP:LISTEN -t)
```

回滚：把 `database.driver` 改成 `"sqlite"`（或设 `THEMIS_DATABASE_URL` 指向 SQLite）再重启即可。

## 4. 日常运维

```bash
make db-shell     # 进入 psql
make db-backup    # pg_dump → deploy/backups/themis-日期.dump
make db-logs      # 跟踪数据库日志
make db-reset     # ⚠ 删除 deploy/data/postgres 后重建（二次确认）
```

恢复备份：

```bash
docker compose -f deploy/docker-compose.postgres.yml exec -T postgres \
  pg_restore -U themis -d themis --clean --if-exists < deploy/backups/xxx.dump
```

## 5. Docker / 跨机部署注意

容器里没有宿主机目录结构，统一配置里的相对路径不适用，需要显式覆盖：

```bash
THEMIS_DATABASE_URL=postgresql+asyncpg://themis:themis@postgres:5432/themis
```

- 容器内主机名是 compose 服务名 `postgres`，不是 `127.0.0.1`；
- `THEMIS_STORAGE_LOCAL_DIR` 建议挂到持久卷（图片不在数据库里）；
- 生产环境不要把密码写进镜像，用环境变量或 secrets 注入。

## 6. 表结构

业务表由 ORM 定义（`backend/app/models/`），后端启动时 `create_all` 建表，
并为老库自动补齐新增列（`app/core/db.py:_ensure_missing_columns`）。

| 表 | 说明 |
|---|---|
| `inspection_records` / `rois` | 检测记录与 ROI（数据管理） |
| `inference_tasks` / `inference_results` | 推理任务与结果 |
| `datasets` / `training_jobs` / `model_versions` | 数据集、训练任务、模型版本 |
| `devices` / `load_assignments` | 设备注册与负载绑定 |

迁移工具导入时用的是同一份 ORM 元数据，因此 SQLite 与 PostgreSQL 的表结构天然一致。
