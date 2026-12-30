"""根据 `LOG__*` 配置初始化日志。"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import PROJECT_ROOT, LogSettings


class JsonFormatter(logging.Formatter):
    """适用于本地和容器日志的极简 JSON 格式化器。"""

    def format(self, record: logging.LogRecord) -> str:
        """把日志记录序列化为单行 JSON。

        参数:
            record: 日志记录对象。

        返回值:
            单行 JSON 日志文本。
        """
        # 1. 组装日志基础字段。
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "line": record.lineno,
        }
        # 2. 有异常堆栈时一并写入。
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(settings: LogSettings) -> None:
    """根据 `.env` 的日志配置初始化根日志记录器。

    参数:
        settings: 日志配置对象。

    返回值:
        无返回值。
    """
    # 1. 解析日志级别。
    level_name = settings.level.upper()
    level = getattr(logging, level_name, logging.INFO)

    # 2. 按需创建控制台和文件 handler。
    handlers: list[logging.Handler] = []
    if settings.console:
        handlers.append(logging.StreamHandler(sys.stdout))
    if settings.file:
        log_path = Path(settings.file)
        if not log_path.is_absolute():
            log_path = PROJECT_ROOT / log_path
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_path, encoding="utf-8"))
    if not handlers:
        handlers.append(logging.StreamHandler(sys.stdout))

    # 3. 根据格式配置选择 JSON 或普通文本 formatter。
    formatter: logging.Formatter
    if settings.format == "json":
        formatter = JsonFormatter()
    else:
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

    # 4. 应用 formatter 并重新配置根日志记录器。
    for handler in handlers:
        handler.setFormatter(formatter)
    logging.basicConfig(level=level, handlers=handlers, force=True)

    # 5. 降低第三方 HTTP/OSS SDK 日志级别，避免对象不存在探测把 Bucket 地址和对象 key 写入业务日志。
    logging.getLogger("oss2").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    logging.getLogger(__name__).debug(
        "日志配置完成：级别=%s 格式=%s 文件=%s",
        level_name,
        settings.format,
        settings.file,
    )
