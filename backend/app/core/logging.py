"""结构化日志配置。"""

import logging
import sys


def setup_logging(debug: bool = False) -> None:
    """初始化根日志器：统一输出到 stdout，级别随 debug 开关调整。"""
    level = logging.DEBUG if debug else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s %(levelname)s %(name)s %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
        )
    )

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers = [handler]
