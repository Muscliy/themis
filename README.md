# Themis — AI 智能复判系统

面向 AOI（自动光学检测）场景的 AI 智能复判平台。通过接入 AOI 设备检测出的 NG ROI 图片与元数据，完成缺陷的 AI 二次确认、人工复核标注、模型训练优化与可视化分析，形成「推理 → 复判 → 训练」的自进化闭环。

## 支持场景

- **PCB 炉前（pre-reflow）**：锡膏 / 贴片类缺陷（漏件、偏位、错件、极性反、立碑等）
- **PCB 炉后（post-reflow）**：焊接类缺陷（桥连、少锡、虚焊、锡珠、浮起等）

## 技术栈

| 层 | 技术 |
|---|---|
| 前端 | React + TypeScript + Vite + React Router |
| 后端 | FastAPI + Pydantic v2 + uv |
| 任务队列 | ARQ + Redis（预留） |
| 数据库 | PostgreSQL 16（本地 Docker，数据落 `deploy/data/postgres`） |
| 存储 | MinIO + MLflow（预留） |

## 目录结构

```
themis/
├── config/          # 统一配置（数据库 / 存储 / 前后端端口）
├── docs/            # 架构设计、技术方案、设计图
├── backend/         # FastAPI 后端
├── frontend/        # React 前端
├── deploy/          # 部署配置（PostgreSQL compose、launchd）
├── scripts/         # 运维脚本（数据库启停）
└── TODO.md          # 项目进度清单
```

## 快速开始

```bash
make db-up         # 启动 PostgreSQL（首次会创建 deploy/data/postgres）
make db-migrate    # 把旧 SQLite 数据迁到 PostgreSQL（新库可跳过）
make start         # 构建前端 + 启动前后端
```

配置只有一份：`config/themis.config.json`，详见 [数据库与统一配置](docs/database.md)。

## 文档索引

- [架构设计](docs/architecture.md)
- [技术方案](docs/tech-design.md)
- [数据库与统一配置](docs/database.md)
- [项目进度](TODO.md)
