# launchd 守护服务

Themis 前后端通过 macOS `launchd` 托管为**守护进程**，实现：

- **开机自启动**：`RunAtLoad=true`
- **崩溃自动拉起**：`KeepAlive=true`
- **独立于终端 / WorkBuddy**：进程由 launchd 管理，关闭 WorkBuddy 不影响运行

## 使用方式

在**你自己的终端**（非 WorkBuddy 内部）执行：

```bash
cd /Users/xiaodao/WorkBuddy/Themis

make install   # 生成 plist 并注册到 ~/Library/LaunchAgents（仅首次）
make start     # 构建前端 + 启动服务
make stop      # 停止服务
make reload    # 重启服务
make status    # 查看状态
make logs      # 查看后端日志（make logs-frontend 看前端）
```

> 注意：`launchctl` 注册必须在真实登录会话（你的终端）中执行，WorkBuddy 的 agent 运行环境受隔离限制，无法写入 launchd。

## 服务清单

| 服务 | Label | 端口 | 命令 |
|---|---|---|---|
| 后端 | `com.themis.backend` | 8000 | `backend/.venv/bin/uvicorn app.main:app` |
| 前端 | `com.themis.frontend` | 5173 | `frontend/node_modules/.bin/vite preview` |

## 文件

- `backend.plist` / `frontend.plist`：launchd 配置（绝对路径写死，本机专用）
- 日志输出到 `logs/backend.log` 与 `logs/frontend.log`

## 手动管理（可选）

```bash
# 卸载（禁用开机自启）
launchctl bootout gui/$(id -u)/com.themis.backend
launchctl bootout gui/$(id -u)/com.themis.frontend
```
