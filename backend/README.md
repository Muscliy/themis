# Themis 后端（FastAPI + uv）

AOI 智能复判系统后端骨架。

## 技术栈

FastAPI · Pydantic v2 · pydantic-settings · uv

## 快速开始

```bash
cd backend

# 安装依赖（自动创建 .venv）
uv sync

# 启动开发服务器
uv run uvicorn app.main:app --reload
```

启动后访问：

- API 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/api/v1/health

## 目录结构

```
backend/
├── app/
│   ├── main.py            # 应用装配入口
│   ├── core/              # 配置、日志（后续：安全、依赖注入、异常）
│   ├── api/v1/            # 路由层（各模块占位路由）
│   └── schemas/           # Pydantic DTO（统一响应体）
├── pyproject.toml         # uv 依赖管理
└── uv.lock                # 锁文件
```

## 环境变量

复制 `.env.example` 为 `.env`，按需修改。前缀 `THEMIS_`。
