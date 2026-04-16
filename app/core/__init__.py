"""
核心模块
包含日志配置等核心功能
"""
from .logger import setup_logging, get_ai_logger, AIRequestLogger

__all__ = ['setup_logging', 'get_ai_logger', 'AIRequestLogger']
