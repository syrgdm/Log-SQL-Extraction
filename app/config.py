"""
应用配置模块

提供全局配置管理和环境变量加载功能
"""

import os
from functools import lru_cache
from typing import List, Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """应用配置类
    
    集中管理所有应用配置项，支持从环境变量加载
    """
    
    # OpenAI配置
    openai_api_key: Optional[str] = None
    openai_api_base: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-3.5-turbo"
    openai_temperature: float = 0.3
    openai_max_tokens: int = 2048
    openai_top_p: float = 1.0
    openai_frequency_penalty: float = 0.0
    openai_presence_penalty: float = 0.0
    
    # 应用配置
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_debug: bool = False
    
    # 文件处理配置
    max_file_size: int = 104857600  # 100MB
    chunk_size: int = 8192  # 8KB
    
    # 限流配置
    rate_limit_requests: int = 10
    rate_limit_window: int = 60  # 秒
    
    # AI调用配置
    ai_timeout: int = 30  # 秒
    ai_max_retries: int = 3
    ai_retry_delay: float = 1.0  # 秒
    
    # 默认规则配置
    default_sql_prefixes: List[str] = ["Logic SQL:", "Actual SQL:"]
    default_param_prefix: str = ":::"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """获取配置实例（单例模式）"""
    return Settings()


# 全局配置实例
settings = get_settings()
