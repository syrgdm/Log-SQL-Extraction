"""
日志配置模块
配置应用日志和AI请求日志
"""
import logging
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from app.config.settings import settings


class AIRequestLogger:
    """
    AI请求日志记录器
    专门用于记录AI模型的请求和响应，便于问题排查
    """

    _instance = None
    _logger = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init_logger()
        return cls._instance

    def _init_logger(self):
        """初始化AI请求日志记录器"""
        self._logger = logging.getLogger('ai_requests')
        self._logger.setLevel(logging.DEBUG)

        # 清除现有处理器
        self._logger.handlers = []

        # 文件处理器
        log_path = settings.get_ai_log_file_path()
        file_handler = logging.FileHandler(log_path, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)

        # 格式化器
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)

        self._logger.addHandler(file_handler)

        # 记录初始化信息
        self._logger.info(f"AI请求日志已启用，文件路径: {log_path}")

    def log_request(
        self,
        request_id: str,
        model: str,
        prompt: str,
        temperature: float,
        max_tokens: int,
        **kwargs
    ) -> None:
        """
        记录AI请求

        Args:
            request_id: 请求唯一标识
            model: 使用的模型
            prompt: 请求的prompt内容
            temperature: 温度参数
            max_tokens: 最大token数
            **kwargs: 其他参数
        """
        log_data = {
            'type': 'REQUEST',
            'request_id': request_id,
            'timestamp': datetime.now().isoformat(),
            'model': model,
            'temperature': temperature,
            'max_tokens': max_tokens,
            'prompt_length': len(prompt),
            'prompt': prompt[:2000] + '...' if len(prompt) > 2000 else prompt,
            'extra_params': kwargs
        }

        self._logger.info(json.dumps(log_data, ensure_ascii=False, default=str))

    def log_response(
        self,
        request_id: str,
        success: bool,
        response_content: str,
        usage: Optional[Dict] = None,
        latency_ms: float = 0,
        error: Optional[str] = None,
        **kwargs
    ) -> None:
        """
        记录AI响应

        Args:
            request_id: 请求唯一标识
            success: 是否成功
            response_content: 响应内容
            usage: token使用情况
            latency_ms: 请求耗时(毫秒)
            error: 错误信息
            **kwargs: 其他参数
        """
        log_data = {
            'type': 'RESPONSE',
            'request_id': request_id,
            'timestamp': datetime.now().isoformat(),
            'success': success,
            'latency_ms': latency_ms,
            'response_length': len(response_content),
            'response': response_content[:2000] + '...' if len(response_content) > 2000 else response_content,
            'usage': usage,
            'error': error,
            'extra_params': kwargs
        }

        if success:
            self._logger.info(json.dumps(log_data, ensure_ascii=False, default=str))
        else:
            self._logger.error(json.dumps(log_data, ensure_ascii=False, default=str))

    def log_parsed_result(
        self,
        request_id: str,
        sql_count: int,
        sql_list: list,
        validation_errors: Optional[list] = None
    ) -> None:
        """
        记录解析后的SQL结果

        Args:
            request_id: 请求唯一标识
            sql_count: 提取的SQL数量
            sql_list: SQL列表
            validation_errors: 验证错误列表
        """
        log_data = {
            'type': 'PARSED_RESULT',
            'request_id': request_id,
            'timestamp': datetime.now().isoformat(),
            'sql_count': sql_count,
            'sql_list': [
                {
                    'raw_sql': item.get('raw_sql', '')[:200],
                    'final_sql': item.get('final_sql', '')[:200],
                    'params': item.get('params', []),
                    'complete': item.get('complete', True),
                    'confidence': item.get('confidence', 0.0)
                }
                for item in sql_list
            ],
            'validation_errors': validation_errors or []
        }

        self._logger.info(json.dumps(log_data, ensure_ascii=False, default=str))


def setup_logging() -> None:
    """
    设置应用主日志
    配置日志级别、格式和输出位置
    """
    log_path = settings.get_log_file_path()
    log_level = settings.get_log_level()

    # 配置根日志记录器
    logging.basicConfig(
        level=getattr(logging, log_level),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_path, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )

    # 初始化AI请求日志记录器
    ai_logger = AIRequestLogger()

    logging.info(f"日志系统初始化完成，主日志文件: {log_path}, 级别: {log_level}")


def get_ai_logger() -> AIRequestLogger:
    """获取AI请求日志记录器实例"""
    return AIRequestLogger()
