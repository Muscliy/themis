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
| 存储 | PostgreSQL + MinIO + MLflow（预留） |

## 目录结构

```
themis/
├── docs/            # 架构设计、技术方案、设计图
├── backend/         # FastAPI 后端
├── frontend/        # React 前端
├── deploy/          # 部署配置（预留）
└── TODO.md          # 项目进度清单
```

## 快速开始

见 `backend/README.md` 与 `frontend/README.md`。

## 文档索引

- [架构设计](docs/architecture.md)
- [技术方案](docs/tech-design.md)
- [项目进度](TODO.md)
