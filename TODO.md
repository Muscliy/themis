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

## Phase 1.5 · Mock 全流程打通（训练 / 复判后置）—— 已完成 ✅

> 目标：除「模型训练」「智能复判」外，用 mock 数据把「数据接入 → 模型推理 → 可视化分析」主链路完整跑通，界面可见完整效果。
> 数据用 mock 生成，但 API 与页面逻辑为真实实现，为后续替换真实模型 / 存储打底。

### A. 基础设施（mock 支撑）
- [x] 场景与缺陷字典：炉前 / 炉后缺陷类型配置（registry 可扩展）
- [x] 后端 mock 数据层：内存 Store + 启动种子数据（记录 / ROI / 推理结果）
- [x] mock 数据生成器：炉前 / 炉后 NG 记录 + ROI 占位图 + 元数据（料号 / 位号 / 线体 / 时间 / 坐标）
- [x] 前端引入 ECharts + 图表组件封装

### B. 数据管理（mock）
- [x] 记录列表 API：分页 + 筛选（场景 / 缺陷类型 / 线体 / 时间范围 / 料号）+ 排序
- [x] 记录详情 API：ROI 图片 + 完整元数据
- [x] 记录上传 / 导入 API（mock 接收，写入 store）
- [x] ROI 图片服务：mock 占位图生成与返回
- [x] 前端数据管理页：统计卡片 + 筛选栏 + 数据表格 + 详情抽屉

### C. 模型推理（mock）
- [x] 推理引擎策略接口 + MockEngine 实现（规则化生成缺陷类别 + 置信度 + bbox）
- [x] 场景路由：炉前 / 炉后 → 不同 mock 模型配置
- [x] 推理任务 API：创建 → 状态流转（pending / running / done）
- [x] 推理结果 API：按记录 / ROI 查询
- [x] 前端推理页：触发推理 + 任务列表 + 结果展示

### D. 可视化分析（mock）
- [x] 缺陷 Pareto API + 前端图表
- [x] 缺陷趋势 API + 前端图表（按时间 / 线体）
- [x] 过杀率 / 漏检率指标 API + 看板卡片
- [x] 模型指标 API + 看板（mock 精确率 / 召回率 / mAP）
- [x] 前端分析页：指标卡 + 图表

### E. 概览页（Dashboard）改造
- [x] 展示 mock 统计：今日 NG 数、缺陷 Top、过杀率、待处理数
- [x] 模块入口卡片 + 快速跳转 + 后端连接状态（已有）

### F. 联调验收
- [x] 全链路演示：数据 → 推理 → 分析 可点可看
- [x] 前后端接口对齐（OpenAPI）
- [x] 分步 git commit（按模块粒度）

---

## Phase 2 · 数据管理模块 —— 已完成 ✅

- [x] 领域模型与数据库表（SQLAlchemy 2.0 + create_all 建表）
- [x] 数据库接入：开发 SQLite / 生产 PostgreSQL（Docker）
- [x] 设备适配器抽象（Canonical Schema + generic_json 适配器）
- [x] ROI 图片对象存储接入（本地文件回退 / MinIO 预留）
- [x] 记录/ROI 上传、检索 API（真实数据库，替换内存 Store）
- [x] 前端数据管理页面（API 契约兼容，无需改动）
- [x] Docker Compose 基础设施（PostgreSQL + MinIO + 前后端 Dockerfile）

> 遗留：Alembic 迁移（当前用 create_all，生产迁移补充）；MinIO 生产实现（put/get 骨架已备）。

---

## Phase 3 · 模型推理模块（推理服务分离）—— 当前阶段

- [ ] mock 推理服务独立部署（独立 FastAPI 服务 / 多实例模拟 4 台）
- [ ] 主系统推理客户端 + 服务注册表 + 负载均衡（横向扩展）
- [x] 异步任务编排：提交 / 轮询 / 回调 / 结果回收（Phase 4 已落地）
- [x] 场景路由：炉前 / 炉后 → 不同模型
- [x] 推理结果落库（record.ai_* 字段）
- [ ] 前端推理任务页面（触发/状态/结果）

> 注：进程内 mock 推理服务 + 客户端抽象已在 Phase 4 实现，Phase 3 补完「独立部署 + 多实例 + 负载均衡」。

---

## Phase 4 · 智能复判模块（核心）—— 已完成 ✅

- [x] 复判任务编排服务（AOI push → 异步 mock 推理 → 结果回收 → 状态机流转）
- [x] 缺陷类型注册表（按场景配置）
- [x] 复判工作台页面：ROI 图像查看 + 标注（确认/误报/改类）
- [x] 缺陷信息面板 + 标注按钮（AI 结果 + 置信度展示）
- [x] 待复判队列（低置信度流转，场景筛选）
- [x] 标注落库 API（confirmed / overkill / corrected）

> 遗留（增强项）：OpenSeadragon 缩放查看、Konva 框选标注、快捷键标注、键盘导航。

---

## Phase 5 · 模型训练优化模块（训练服务分离）—— 已完成 ✅

- [x] 训练数据集（昨日 AOI / 训练集快照 / 手动上传）
- [x] 训练参数（epochs / batch_size / learning_rate / optimizer / model_arch / augmentation，默认值可改）
- [x] mock 训练服务（进程内异步，曲线符合 ML 特征：对数增长 / 指数衰减 / cosine lr）
- [x] 训练任务编排 + **关联产出模型版本**
- [x] TensorBoard 式训练过程对比（多版本同图多曲线 + 勾选控制，混淆矩阵每版本一图）
- [x] 模型管理（acc / mAP / 精确率 / 召回率 / 过杀率 + 正式线上标记）
- [x] 发布（全部推理机）/ 回滚（回滚到该版本）/ 下发测试（指定机器，不参与发布）
- [x] 前端 4 模块页面（训练数据集 / 训练 / 训练任务 / 模型管理）

> 遗留：训练服务独立部署（当前进程内 mock）；MLflow 注册表替换自建版本表。

---

## Phase 6 · 可视化分析模块

- [ ] 缺陷 Pareto 图
- [ ] 缺陷趋势分析
- [ ] 过杀率 / 漏检率看板
- [ ] 模型指标看板
- [ ] 前端分析页面（ECharts）

---

## Phase 7 · 工程化强化

- [x] 系统设置页 + 系统参数（运行模式：动态负载 / 直连；JSON 文件持久化，`GET/PUT /api/v1/system/config`）
- [ ] 认证鉴权（JWT + RBAC）
- [ ] 多设备适配器扩展
- [ ] TensorRT 加速（GPU 节点）
- [ ] 可观测性：结构化日志 + 链路追踪 + Prometheus/Grafana
- [ ] Docker Compose 一键部署 + Nginx 反向代理
- [ ] 单元测试 / 集成测试 / 引擎冒烟测试

---

## 说明

- **MVP 定义**：跑通「数据接入 → 模型推理 → 人工复判 → 标注落库」这条主链，先满足"看图复核"高频刚需。
- **依赖顺序**：Phase 2 → 3 → 4 串行；Phase 6 可提前到 Phase 4 之后并行；Phase 7 贯穿全程按需推进。
- 每个 Phase 内仍遵循「先骨架、再填充」：先让对应页面/路由可访问，再补真实逻辑。
