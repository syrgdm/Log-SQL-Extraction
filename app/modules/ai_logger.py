"""
AI日志记录器模块
专门用于记录大模型的请求和响应日志
"""
import json
import logging
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Dict, Optional

from app.config import settings


class AILogger:
    """
    AI请求/响应日志记录器
    支持分别记录请求和响应到不同文件
    """

    _instance: Optional['AILogger'] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = False
        self._setup_loggers()

    def _setup_loggers(self):
        """
        设置日志记录器
        """
        self.enabled = settings.AI_LOG_ENABLED
        self.log_request_body = settings.AI_LOG_REQUEST_BODY
        self.log_response_body = settings.AI_LOG_RESPONSE_BODY

        self.request_logger = logging.getLogger('ai_request')
        self.response_logger = logging.getLogger('ai_response')

        self.request_logger.setLevel(logging.DEBUG)
        self.response_logger.setLevel(logging.DEBUG)

        self.request_logger.handlers = []
        self.response_logger.handlers = []

        request_handler = RotatingFileHandler(
            settings.get_ai_request_log_path(),
            maxBytes=settings.LOG_MAX_BYTES,
            backupCount=settings.LOG_BACKUP_COUNT,
            encoding='utf-8'
        )
        request_handler.setFormatter(logging.Formatter('%(message)s'))
        self.request_logger.addHandler(request_handler)

        response_handler = RotatingFileHandler(
            settings.get_ai_response_log_path(),
            maxBytes=settings.LOG_MAX_BYTES,
            backupCount=settings.LOG_BACKUP_COUNT,
            encoding='utf-8'
        )
        response_handler.setFormatter(logging.Formatter('%(message)s'))
        self.response_logger.addHandler(response_handler)

        self._initialized = True

    def log_request(
        self,
        request_id: str,
        model: str,
        base_url: str,
        messages: list,
        temperature: float,
        max_tokens: int,
        extra: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        记录AI请求日志
        Args:
            request_id: 请求唯一标识
            model: 使用的模型
            base_url: API基础URL
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大token数
            extra: 额外信息
        """
        if not self.enabled:
            return

        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'request_id': request_id,
            'type': 'REQUEST',
            'model': model,
            'base_url': base_url,
            'temperature': temperature,
            'max_tokens': max_tokens,
        }

        if self.log_request_body:
            log_entry['messages'] = messages
            log_entry['message_count'] = len(messages)

        if extra:
            log_entry['extra'] = extra

        self.request_logger.info(json.dumps(log_entry, ensure_ascii=False, indent=2))

    def log_response(
        self,
        request_id: str,
        model: str,
        status_code: int,
        response_data: Optional[Dict[str, Any]] = None,
        content: Optional[str] = None,
        usage: Optional[Dict[str, int]] = None,
        latency_ms: Optional[float] = None,
        error: Optional[str] = None
    ) -> None:
        """
        记录AI响应日志
        Args:
            request_id: 请求唯一标识
            model: 使用的模型
            status_code: HTTP状态码
            response_data: 完整响应数据
            content: 响应内容
            usage: token使用情况
            latency_ms: 响应延迟(毫秒)
            error: 错误信息
        """
        if not self.enabled:
            return

        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'request_id': request_id,
            'type': 'RESPONSE',
            'model': model,
            'status_code': status_code,
            'latency_ms': latency_ms,
        }

        if self.log_response_body:
            if response_data:
                log_entry['response_data'] = response_data
            if content:
                log_entry['content'] = content

        if usage:
            log_entry['usage'] = usage

        if error:
            log_entry['error'] = error
            log_entry['success'] = False
        else:
            log_entry['success'] = True

        self.response_logger.info(json.dumps(log_entry, ensure_ascii=False, indent=2))

    def log_error(
        self,
        request_id: str,
        error_type: str,
        error_message: str,
        stack_trace: Optional[str] = None
    ) -> None:
        """
        记录AI错误日志
        Args:
            request_id: 请求唯一标识
            error_type: 错误类型
            error_message: 错误消息
            stack_trace: 堆栈跟踪
        """
        if not self.enabled:
            return

        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'request_id': request_id,
            'type': 'ERROR',
            'error_type': error_type,
            'error_message': error_message,
        }

        if stack_trace:
            log_entry['stack_trace'] = stack_trace

        self.response_logger.error(json.dumps(log_entry, ensure_ascii=False, indent=2))


ai_logger = AILogger()
