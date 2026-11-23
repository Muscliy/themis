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
# 数据库（PostgreSQL，见 docs/database.md）：
#   make db-up     启动容器（数据落 deploy/data/postgres）
#   make db-migrate 把 SQLite 老数据迁移到 PostgreSQL
#   make db-down   停止容器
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
PYTHON  := $(BACKEND_DIR)/.venv/bin/python
VITE    := $(FRONTEND_DIR)/node_modules/.bin/vite
NPM     := /Users/xiaodao/.workbuddy/binaries/node/versions/22.22.2/bin/npm

# ---- PostgreSQL ----
COMPOSE := docker compose -f $(PROJECT_DIR)/deploy/docker-compose.postgres.yml

# ---- launchd ----
AGENT_DIR      := $(HOME)/Library/LaunchAgents
BACKEND_LABEL  := com.themis.backend
FRONTEND_LABEL := com.themis.frontend
UID            := $(shell id -u)

.PHONY: install build start stop reload status logs logs-frontend \
        db-up db-down db-status db-logs db-env db-tools db-shell db-backup db-migrate db-reset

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

# ============================================================
# PostgreSQL（统一配置：config/themis.config.json）
# ============================================================

## db-up: 启动 PostgreSQL（数据持久化到 deploy/data/postgres）
db-up:
	@python3 $(PROJECT_DIR)/scripts/db.py up

## db-tools: 启动 PostgreSQL + Adminer（http://localhost:8080）
db-tools:
	@python3 $(PROJECT_DIR)/scripts/db.py up --tools

## db-down: 停止容器（数据保留）
db-down:
	@python3 $(PROJECT_DIR)/scripts/db.py down

## db-status: 容器状态 + pg_isready
db-status:
	@python3 $(PROJECT_DIR)/scripts/db.py status

## db-logs: 跟踪数据库日志
db-logs:
	@python3 $(PROJECT_DIR)/scripts/db.py logs

## db-env: 从统一配置重新生成 deploy/.env
db-env:
	@python3 $(PROJECT_DIR)/scripts/db.py env

## db-shell: 进入 psql
db-shell:
	@cd $(PROJECT_DIR) && $(COMPOSE) exec postgres sh -lc 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

## db-backup: 备份到 deploy/backups/（pg_dump 自定义格式）
db-backup:
	@mkdir -p $(PROJECT_DIR)/deploy/backups
	@cd $(PROJECT_DIR) && $(COMPOSE) exec -T postgres sh -lc \
		'pg_dump -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -Fc' \
		> $(PROJECT_DIR)/deploy/backups/themis-$$(date +%Y%m%d-%H%M%S).dump
	@echo "✓ 备份完成：deploy/backups/"

## db-migrate: SQLite → PostgreSQL（先看统计：make db-migrate ARGS="--dry-run"）
db-migrate:
	@cd $(BACKEND_DIR) && $(PYTHON) scripts/migrate_sqlite_to_pg.py $(ARGS)

## db-reset: ⚠ 删除本地 PG 数据并重建（需二次确认）
db-reset:
	@read -p "将删除 deploy/data/postgres 全部数据，确认？[y/N] " ans; \
		[ "$$ans" = "y" ] || { echo "已取消"; exit 1; }
	@python3 $(PROJECT_DIR)/scripts/db.py reset --yes
