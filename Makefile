# ============================================================
# Themis 服务管理（macOS launchd 守护进程 + 开机自启）
#
# 用法：
#   make install   生成并注册 launchd 服务（下次开机自动启动）
#   make start     构建前端并启动服务（后端 8000 / 前端 5173）
#   make stop      停止服务
#   make reload    重启服务（= stop + start）
#   make status    查看运行状态
#   make logs      查看日志
#
# 说明：
#   - 服务由 launchd 托管，独立于终端 / WorkBuddy，关闭 WorkBuddy 不影响运行；
#   - KeepAlive=true 实现守护（进程崩溃自动拉起）；
#   - RunAtLoad=true 实现开机自启动。
# ============================================================

SHELL := /bin/bash

# ---- 路径 ----
PROJECT_DIR  := /Users/xiaodao/WorkBuddy/Themis
BACKEND_DIR  := $(PROJECT_DIR)/backend
FRONTEND_DIR := $(PROJECT_DIR)/frontend
LOG_DIR      := $(PROJECT_DIR)/logs
PLIST_DIR    := $(PROJECT_DIR)/deploy/launchd

UVICORN := $(BACKEND_DIR)/.venv/bin/uvicorn
VITE    := $(FRONTEND_DIR)/node_modules/.bin/vite
NPM     := /Users/xiaodao/.workbuddy/binaries/node/versions/22.22.2/bin/npm

# ---- launchd ----
AGENT_DIR      := $(HOME)/Library/LaunchAgents
BACKEND_LABEL  := com.themis.backend
FRONTEND_LABEL := com.themis.frontend
UID            := $(shell id -u)

.PHONY: install build start stop reload status logs

## install: 生成 plist 并注册到 LaunchAgents（开机自启）
install:
	@mkdir -p $(LOG_DIR) $(AGENT_DIR)
	@cp $(PLIST_DIR)/backend.plist  $(AGENT_DIR)/$(BACKEND_LABEL).plist
	@cp $(PLIST_DIR)/frontend.plist $(AGENT_DIR)/$(FRONTEND_LABEL).plist
	@echo "✓ plist 已安装到 $(AGENT_DIR)"

## build: 构建前端生产产物
build:
	@cd $(FRONTEND_DIR) && $(NPM) run build

## start: 构建前端并启动服务（守护进程）
start: install build
	@launchctl bootout gui/$(UID)/$(BACKEND_LABEL)  2>/dev/null || true
	@launchctl bootout gui/$(UID)/$(FRONTEND_LABEL) 2>/dev/null || true
	@launchctl bootstrap gui/$(UID) $(AGENT_DIR)/$(BACKEND_LABEL).plist
	@launchctl bootstrap gui/$(UID) $(AGENT_DIR)/$(FRONTEND_LABEL).plist
	@echo "✓ 服务已启动：后端 http://localhost:8000，前端 http://localhost:5173"
	@sleep 2
	@$(MAKE) status

## stop: 停止服务
stop:
	@launchctl bootout gui/$(UID)/$(BACKEND_LABEL)  2>/dev/null && echo "✓ 已停止 backend"  || echo "backend 未在运行"
	@launchctl bootout gui/$(UID)/$(FRONTEND_LABEL) 2>/dev/null && echo "✓ 已停止 frontend" || echo "frontend 未在运行"

## reload: 重启服务
reload: stop start

## status: 查看服务状态
status:
	@echo "--- launchd 服务 ---"
	@launchctl list | grep -E "themis" || echo "（无 themis 服务在运行）"
	@echo "--- 端口监听 ---"
	@lsof -iTCP:8000 -sTCP:LISTEN -nP 2>/dev/null | tail -n +2 || echo "8000 未监听"
	@lsof -iTCP:5173 -sTCP:LISTEN -nP 2>/dev/null | tail -n +2 || echo "5173 未监听"

## logs: 查看日志（默认后端，可 make logs-frontend）
logs:
	@tail -n 50 $(LOG_DIR)/backend.log 2>/dev/null || echo "无后端日志"

logs-frontend:
	@tail -n 50 $(LOG_DIR)/frontend.log 2>/dev/null || echo "无前端日志"
