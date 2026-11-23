# Themis 技术方案

> 面向 AOI 场景的 AI 智能复判系统技术实现方案。
> 版本：v0.2（推理/训练服务分离）｜更新：2026-10-07

---

## 1. 技术选型总览

| 分类 | 选型 | 说明 |
|---|---|---|
| 后端框架 | FastAPI | 异步、类型友好、自动 OpenAPI 文档 |
| 后端校验 | Pydantic v2 | 数据校验、schema 定义 |
| 依赖管理 | uv | `pyproject.toml` + `uv.lock`，可复现、快 |
| ORM / 迁移 | SQLAlchemy 2.0 + Alembic | 开发/生产统一 PostgreSQL 16，SQLite 仅作回退；配置见 `config/themis.config.json` |
| 任务队列 | ARQ + Redis | 推理/训练异步化（预留） |
| 对象存储 | MinIO（S3 兼容） | 图片/模型/数据集（预留，开发本地回退） |
| 模型仓库 | MLflow | 模型版本注册与实验追踪（预留） |
| 容器化 | Docker + Compose | 可部署 Windows / Linux（预留） |
| 推理服务 | 独立 GPU 服务 + 客户端 | 主系统异步调用，横向扩展（Phase 3） |
| 训练服务 | 独立 GPU 服务 + 客户端 | 异步训练（Phase 5） |
| 前端框架 | React 18 + TypeScript | 组件化 |
| 构建 | Vite | 快、HMR |
| 路由 | React Router | 左侧边栏 + 主页面布局 |
| 状态 | Zustand | 轻量（预留） |
| 请求 | TanStack Query | 服务端状态（预留） |
| 图表 | ECharts | 缺陷 Pareto、趋势（已引入） |
| 图像查看 | OpenSeadragon + Konva.js | ROI 缩放/标注（预留） |
| 组件库 | Ant Design | 工业后台（模块填充阶段引入） |

---

## 2. Monorepo 目录结构

```
themis/
├── backend/
│   ├── app/
│   │   ├── main.py                 # 应用装配入口
│   │   ├── core/                   # 配置、日志、安全、依赖注入、异常
│   │   ├── api/v1/                 # 路由层：records / inference / review /
│   │   │                           #          training / models / analytics / health
│   │   ├── schemas/                # Pydantic DTO（入参/出参）
│   │   ├── services/               # 应用服务层（编排用例）
│   │   ├── domain/                 # 领域模型 + 领域服务（纯业务，不依赖框架）
│   │   ├── models/                 # SQLAlchemy ORM
│   │   ├── inference/              # 推理引擎（可插拔后端）
│   │   │   ├── engines/            # onnx.py / tensorrt.py / torch.py
│   │   │   ├── preprocess.py
│   │   │   └── postprocess.py
│   │   ├── training/               # 训练引擎 + 数据集构建
│   │   ├── adapters/               # AOI 设备/数据源适配器（connector）
│   │   ├── storage/                # 存储抽象：minio.py / local.py
│   │   ├── analytics/              # 聚合查询、指标计算
│   │   └── workers/                # ARQ 任务定义
│   ├── alembic/                    # 数据库迁移
│   ├── tests/
│   ├── pyproject.toml              # uv 管理
│   └── uv.lock
├── frontend/                       # React 工程
│   └── src/
│       ├── layouts/                # MainLayout / Sidebar / Header
│       ├── components/             # Icon / Switch / ConfirmDialog
│       ├── pages/                  # 各模块页面
│       ├── router/                 # 路由表
│       ├── api/                    # 请求客户端
│       └── styles/                 # 设计系统（CSS 变量）
├── deploy/                         # docker-compose / nginx / k8s
└── docs/                           # 架构、方案、设计图
```

### uv 依赖分组

```
[project.dependencies]     # 运行时：fastapi, uvicorn, pydantic-settings ...
[dependency-groups]
dev    = ["pytest", "ruff", "mypy"]
inference = ["onnxruntime"]   # 推理可选重依赖
training  = ["torch"]         # 训练可选重依赖（GPU 节点）
```

锁文件 `uv.lock` 提交进 Git，保证环境可复现。可选重依赖独立分组，避免轻量推理节点硬拉 PyTorch。

---

## 3. API 契约（REST v1，前缀 `/api/v1`）

统一响应体：

```json
{ "code": 0, "message": "ok", "data": { } }
```

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| POST | `/records` | 上传 NG ROI + 元数据（批量） |
| GET | `/records` | 检索（scenario/line/defect_type 过滤） |
| POST | `/inference/ng` | **对外推理接口**：AOI 上报 NG（字段同数据列表，可带 base64 缺陷图） |
| POST | `/inference/jobs` | 触发推理任务 |
| GET | `/inference/jobs/{id}` | 查询推理任务状态 |
| POST | `/reviews` | 创建复判任务 |
| GET | `/reviews/{id}` | 查看复判任务 |
| POST | `/reviews/{id}/labels` | 提交标注 |
| POST | `/training/jobs` | 触发训练任务 |
| GET | `/training/jobs/{id}` | 查询训练任务 |
| GET | `/models` | 模型版本列表 |
| POST | `/models/{id}/release` | 发布模型版本 |
| POST | `/models/{id}/rollback` | 回滚模型版本 |
| GET | `/analytics/defects` | 缺陷聚合 |
| GET | `/analytics/trend` | 趋势 |
| GET | `/analytics/overkill` | 过杀率 |
| GET | `/analytics/model-metrics` | 模型指标 |

---

## 4. 数据库表结构（预留，MVP 后引入）

```
boards(id, serial_no, ...)
panels(id, board_id, ...)
inspection_records(id, panel_id, scenario, station_id, line_id,
                   detected_at, defect_type, ...)
rois(id, record_id, image_key, x, y, w, h, ...)
inference_results(id, roi_id, model_version_id, category, confidence, bbox, ...)
review_tasks(id, record_id, status, assignee, ...)
review_labels(id, task_id, roi_id, label, corrected_type, labeled_by, ...)
defect_types(id, scenario, code, name, ...)
model_versions(id, scenario, defect_type, framework, metrics, status, ...)
training_jobs(id, dataset_id, config, status, ...)
datasets(id, scenario, name, ...)
```

---

## 5. 推理与训练引擎要点

- **推理链路**：ROI 图 → 预处理（尺寸/归一化，按 scenario 配置）→ 模型前向 → 后处理（NMS、置信度阈值、缺陷类映射）→ 落库。用 ONNX 导出模型，推理侧不依赖训练框架。
- **训练链路**：标注数据 → 按 scenario + 缺陷类型构建数据集 → 训练/微调 → 评估（mAP、P/R、过杀率）→ 产出 ModelVersion → 发布/灰度 → 回滚。
- **模型版本**：MLflow 做注册表 + 实验追踪，版本化、可对比、可回滚、支持 A/B 灰度。

---

## 6. 可观测性

- 结构化日志（JSON）
- OpenTelemetry 链路追踪
- Prometheus + Grafana：推理吞吐、队列积压、训练时长、GPU 利用率
- 统一异常处理 + 错误码

---

## 7. 安全与配置

- 认证：JWT + RBAC（预留）
- 配置：pydantic-settings，`.env` 管理密钥，`scenario` / 缺陷字典 / 模型路由 / 阈值全部配置化

---

## 8. MVP 阶段范围（当前骨架）

- 后端：FastAPI 装配 + 健康检查 + 各模块占位路由 + 统一响应体 + CORS。
- 前端：React + Vite + React Router + 左侧边栏布局 + 各模块占位页面 + 浅色设计系统。
- 暂不引入：数据库、队列、对象存储、真实推理/训练。
