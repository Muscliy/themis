#!/usr/bin/env python3
"""PostgreSQL 容器管理（纯标准库，不依赖后端虚拟环境）。

用法：
    python3 scripts/db.py up            # 生成 deploy/.env 并启动（等待健康检查）
    python3 scripts/db.py up --tools    # 同时启动 Adminer（http://localhost:8080）
    python3 scripts/db.py down          # 停止容器（保留数据）
    python3 scripts/db.py status        # 容器状态 + pg_isready
    python3 scripts/db.py logs          # 跟踪数据库日志
    python3 scripts/db.py env           # 只重新生成 deploy/.env
    python3 scripts/db.py reset --yes   # ⚠ 删除容器与本地数据目录后重建

配置来源：config/themis.config.json（database 段）。
Docker 只认环境变量，所以这里把统一配置「翻译」成 deploy/.env，
保证 compose 和前后端用的是同一份库名/账号/端口。
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "themis.config.json"
COMPOSE_FILE = ROOT / "deploy" / "docker-compose.postgres.yml"
ENV_FILE = ROOT / "deploy" / ".env"

DEFAULT_DB = {
    "host": "127.0.0.1",
    "port": 5432,
    "name": "themis",
    "user": "themis",
    "password": "themis",
    "data_dir": "deploy/data/postgres",
}


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        raise SystemExit(f"找不到统一配置文件：{CONFIG_PATH}")
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"配置文件不是合法 JSON：{exc}") from exc


def db_config() -> dict:
    cfg = dict(DEFAULT_DB)
    section = (load_config().get("database") or {})
    if section.get("driver", "postgresql") not in {"postgresql", "postgres", "pg"}:
        print(
            "! 当前 config 里 database.driver 不是 postgresql，"
            "compose 仍会启动 PG，但后端不会连它。",
            file=sys.stderr,
        )
    for key in DEFAULT_DB:
        if section.get(key) not in (None, ""):
            cfg[key] = section[key]
    return cfg


def env_value(value: object) -> str:
    text = str(value)
    if any(ch in text for ch in ' #$"\'\\'):
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return text


def write_env(cfg: dict) -> bool:
    """把统一配置写成 compose 能读的 deploy/.env，内容不变则跳过。"""
    data_dir = Path(str(cfg["data_dir"]))
    if not data_dir.is_absolute():
        data_dir = (ROOT / data_dir).resolve()
    lines = [
        "# 由 scripts/db.py 从 config/themis.config.json 生成，请勿手改",
        f"POSTGRES_DB={env_value(cfg['name'])}",
        f"POSTGRES_USER={env_value(cfg['user'])}",
        f"POSTGRES_PASSWORD={env_value(cfg['password'])}",
        f"POSTGRES_PORT={env_value(cfg['port'])}",
        f"THEMIS_PG_DATA={env_value(data_dir)}",
        "ADMINER_PORT=8080",
        "",
    ]
    content = "\n".join(lines)
    if ENV_FILE.exists() and ENV_FILE.read_text(encoding="utf-8") == content:
        return False
    ENV_FILE.parent.mkdir(parents=True, exist_ok=True)
    ENV_FILE.write_text(content, encoding="utf-8")
    return True


def compose_cmd() -> list[str]:
    if shutil.which("docker") is None:
        raise SystemExit("未找到 docker，请先安装并启动 Docker Desktop")
    try:
        subprocess.run(
            ["docker", "compose", "version"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        if shutil.which("docker-compose"):
            return ["docker-compose"]
        raise SystemExit("未找到 docker compose（v2），请升级 Docker") from None
    return ["docker", "compose"]


def run(args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    cmd = [*compose_cmd(), "-f", str(COMPOSE_FILE), *args]
    return subprocess.run(cmd, cwd=ROOT, check=check)


def cmd_up(args: argparse.Namespace) -> int:
    cfg = db_config()
    if write_env(cfg):
        print(f"✓ 已生成 {ENV_FILE.relative_to(ROOT)}（来自统一配置）")
    services = ["postgres", "adminer"] if args.tools else ["postgres"]
    print(f"→ 启动 {', '.join(services)} …")
    run(["up", "-d", "--wait", *services])
    host = cfg["host"]
    print(
        f"✓ PostgreSQL 就绪：{host}:{cfg['port']}/{cfg['name']}"
        f"（用户 {cfg['user']}，密码见 config/themis.config.json）"
    )
    print("  下一步：make db-migrate  # 把 SQLite 老数据迁移过来")
    if args.tools:
        print("  Adminer：http://localhost:8080")
    return 0


def cmd_down(_: argparse.Namespace) -> int:
    run(["down"])
    print("✓ 容器已停止（数据目录保留）")
    return 0


def cmd_status(_: argparse.Namespace) -> int:
    run(["ps"], check=False)
    cfg = db_config()
    probe = subprocess.run(
        [
            *compose_cmd(),
            "-f",
            str(COMPOSE_FILE),
            "exec",
            "-T",
            "postgres",
            "pg_isready",
            "-U",
            str(cfg["user"]),
            "-d",
            str(cfg["name"]),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    detail = (probe.stdout or probe.stderr).strip()
    print(f"{'✓' if probe.returncode == 0 else '✗'} {detail or 'pg_isready 无输出'}")
    return 0 if probe.returncode == 0 else 1


def cmd_logs(_: argparse.Namespace) -> int:
    run(["logs", "-f", "--tail", "80", "postgres"])
    return 0


def cmd_env(_: argparse.Namespace) -> int:
    cfg = db_config()
    changed = write_env(cfg)
    print(("✓ 已更新 " if changed else "· 无变化 ") + str(ENV_FILE.relative_to(ROOT)))
    return 0


def cmd_reset(args: argparse.Namespace) -> int:
    cfg = db_config()
    data_dir = Path(str(cfg["data_dir"]))
    if not data_dir.is_absolute():
        data_dir = (ROOT / data_dir).resolve()
    if not args.yes:
        raise SystemExit(
            f"这会删除容器与数据目录 {data_dir}，确认请加 --yes"
        )
    run(["down"], check=False)
    if data_dir.exists():
        shutil.rmtree(data_dir)
        print(f"✓ 已删除 {data_dir}")
    print("→ 重新创建空库 …")
    run(["up", "-d", "--wait", "postgres"])
    print("✓ 空库就绪（业务表由后端启动时创建）")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Themis PostgreSQL 容器管理",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_up = sub.add_parser("up", help="启动 PostgreSQL")
    p_up.add_argument("--tools", action="store_true", help="同时启动 Adminer")
    p_up.set_defaults(func=cmd_up)

    sub.add_parser("down", help="停止容器").set_defaults(func=cmd_down)
    sub.add_parser("status", help="查看状态").set_defaults(func=cmd_status)
    sub.add_parser("logs", help="跟踪日志").set_defaults(func=cmd_logs)
    sub.add_parser("env", help="重新生成 deploy/.env").set_defaults(func=cmd_env)

    p_reset = sub.add_parser("reset", help="删除数据后重建（危险）")
    p_reset.add_argument("--yes", action="store_true", help="确认删除")
    p_reset.set_defaults(func=cmd_reset)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
