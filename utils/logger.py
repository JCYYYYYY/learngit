"""
日志工具模块
- 双输出: 控制台 (INFO) + 文件 (DEBUG)
- 自动按日期轮转
- 彩色控制台输出
"""

import os
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime

try:
    import colorlog
    HAS_COLORLOG = True
except ImportError:
    HAS_COLORLOG = False

_loggers: dict[str, logging.Logger] = {}


def setup_logger(
    name: str = "api_test",
    log_dir: str = "logs",
    console_level: int = logging.INFO,
    file_level: int = logging.DEBUG,
) -> logging.Logger:
    """
    配置并返回 logger 实例。

    Args:
        name: logger 名称
        log_dir: 日志文件目录
        console_level: 控制台日志级别
        file_level: 文件日志级别

    Returns:
        配置好的 logging.Logger 实例
    """
    if name in _loggers:
        return _loggers[name]

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    # 避免重复添加 handler
    if logger.handlers:
        _loggers[name] = logger
        return logger

    # 确保日志目录存在
    os.makedirs(log_dir, exist_ok=True)

    # 文件 Handler (DEBUG 级别，按大小轮转)
    log_file = os.path.join(
        log_dir, f"{name}_{datetime.now().strftime('%Y%m%d')}.log"
    )
    file_handler = RotatingFileHandler(
        log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setLevel(file_level)
    file_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(module)s.%(funcName)s:%(lineno)d | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    # 控制台 Handler (INFO 级别，彩色输出)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(console_level)
    if HAS_COLORLOG:
        console_formatter = colorlog.ColoredFormatter(
            "%(log_color)s%(asctime)s | %(levelname)-8s | %(message)s%(reset)s",
            datefmt="%H:%M:%S",
            log_colors={
                "DEBUG": "cyan",
                "INFO": "green",
                "WARNING": "yellow",
                "ERROR": "red",
                "CRITICAL": "red,bg_white",
            },
        )
    else:
        console_formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(message)s",
            datefmt="%H:%M:%S",
        )
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

    _loggers[name] = logger
    return logger


def get_logger(name: str = "api_test") -> logging.Logger:
    """获取已注册的 logger，若不存在则创建一个默认配置的。"""
    if name in _loggers:
        return _loggers[name]
    return setup_logger(name)
