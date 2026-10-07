# Themis 项目进度清单（TODO）

> 采用「先整体再局部」策略：先搭好前后端骨架、跑通最基础 MVP、看到界面，再逐模块填充。
> 每完成一项，将 `[ ]` 改为 `[x]` 并在行尾标注完成日期。

---

## Phase 0 · 项目初始化与文档

- [x] 初始化 git 仓库与 monorepo 目录结构（backend/frontend/docs/deploy）
- [x] 编写 `.gitignore`（排除 node_modules/.venv/dist/__pycache__/.workbuddy 等）
- [x] 落盘架构设计文档 `docs/architecture.md`
- [x] 落盘技术方案文档 `docs/tech-design.md`
- [x] 导出设计图 `docs/diagrams/architecture.svg`、`data-flow.svg`
- [x] 编写项目说明 `README.md`
- [x] 编写本进度清单 `TODO.md`

---

## Phase 1 · 前后端骨架（MVP 骨架）—— 已完成 ✅

- [x] 后端：FastAPI 应用装配入口 `main.py`
- [x] 后端：core 配置（pydantic-settings）与日志
- [x] 后端：统一响应体 schema（`schemas/common.py`）
- [x] 后端：健康检查 + 各模块占位路由（records/inference/review/training/models/analytics）
- [x] 后端：CORS 中间件
- [x] 后端：`pyproject.toml`（uv）依赖锁定 `uv.lock`
- [x] 前端：Vite + React + TS 工程初始化
- [x] 前端：左侧边栏（SVG 图标 + 中文 tooltip）+ 右侧主页面布局
- [x] 前端：React Router 路由表 + 各模块占位页面
- [x] 前端：浅色主题设计系统（CSS 变量）+ 通用组件（Icon / PagePlaceholder）
- [x] 前端：API 请求客户端（对接后端健康检查）
- [x] 验证：后端可启动、前端可构建/类型检查、健康检查连通
- [x] 分步 git commit（按逻辑粒度提交）

> 遗留（随后续 Phase 引入）：全局异常处理中间件、Switch / ConfirmDialog 组件。

---

## Phase 2 · 数据管理模块 —— 当前阶段

- [ ] 领域模型与数据库表（SQLAlchemy + Alembic 迁移）
- [ ] 设备适配器抽象（Canonical Schema + 至少 1 个 AOI 厂商适配器）
- [ ] ROI 图片对象存储接入（MinIO + 本地开发回退）
- [ ] 记录/ROI 上传、检索 API
- [ ] 前端数据管理页面（列表/筛选/详情）

---

## Phase 3 · 模型推理模块

- [ ] 推理引擎抽象接口 + ONNX Runtime 实现
- [ ] 图像预处理 / 后处理（NMS、阈值、缺陷类映射）
- [ ] 场景路由：炉前 / 炉后 → 不同模型
- [ ] 异步推理任务（ARQ + Redis）
- [ ] 推理结果落库
- [ ] 前端推理任务页面（触发/状态/结果）

---

## Phase 4 · 智能复盘模块（核心）

- [ ] 复盘任务编排服务
- [ ] 缺陷类型注册表（按场景配置）
- [ ] 复盘工作台页面：ROI 图像查看（OpenSeadragon）+ 标注（Konva）
- [ ] 缺陷信息面板 + 快捷键标注（确认/误报/改类）
- [ ] 待复盘队列 + 键盘导航
- [ ] 标注落库 API

---

## Phase 5 · 模型训练优化模块

- [ ] 数据集构建（由标注生成）
- [ ] 训练任务编排 + 评估指标（mAP/P/R/过杀率）
- [ ] 模型版本管理（MLflow 注册表）
- [ ] 发布 / 灰度 / 回滚
- [ ] 前端训练任务与模型版本页面

---

## Phase 6 · 可视化分析模块

- [ ] 缺陷 Pareto 图
- [ ] 缺陷趋势分析
- [ ] 过杀率 / 漏检率看板
- [ ] 模型指标看板
- [ ] 前端分析页面（ECharts）

---

## Phase 7 · 工程化强化

- [ ] 认证鉴权（JWT + RBAC）
- [ ] 多设备适配器扩展
- [ ] TensorRT 加速（GPU 节点）
- [ ] 可观测性：结构化日志 + 链路追踪 + Prometheus/Grafana
- [ ] Docker Compose 一键部署 + Nginx 反向代理
- [ ] 单元测试 / 集成测试 / 引擎冒烟测试

---

## 说明

- **MVP 定义**：跑通「数据接入 → 模型推理 → 人工复盘 → 标注落库」这条主链，先满足"看图复核"高频刚需。
- **依赖顺序**：Phase 2 → 3 → 4 串行；Phase 6 可提前到 Phase 4 之后并行；Phase 7 贯穿全程按需推进。
- 每个 Phase 内仍遵循「先骨架、再填充」：先让对应页面/路由可访问，再补真实逻辑。
