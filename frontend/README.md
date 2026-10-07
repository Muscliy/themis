# Themis 前端（React + TypeScript + Vite）

AOI 智能复盘系统前端骨架。

## 技术栈

React 18 · TypeScript · Vite · React Router

## 快速开始

```bash
cd frontend

# 安装依赖
npm install

# 启动开发服务器（默认 5173，/api 代理到后端 8000）
npm run dev
```

## 构建

```bash
npm run build      # 类型检查 + 构建
npm run preview    # 预览构建产物
```

## 目录结构

```
frontend/src/
├── main.tsx            # 入口
├── App.tsx             # 路由表
├── layouts/            # MainLayout / Sidebar / Header（左侧边栏 + 主页面）
├── components/         # Icon / PagePlaceholder（后续：Switch / ConfirmDialog）
├── pages/              # 各模块页面
├── router/             # 导航配置
├── api/                # 请求客户端（对接后端）
└── styles/             # 设计系统（CSS 变量，浅色主题）
```
