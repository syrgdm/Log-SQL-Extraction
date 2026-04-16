"""
配置管理模块
管理应用程序的所有配置项，支持环境变量覆盖
"""
import os
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """
    应用配置类
    使用pydantic-settings管理配置，支持环境变量覆盖
    """
    
    APP_NAME: str = "Log SQL Extraction Tool"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-3.5-turbo"
    OPENAI_TEMPERATURE: float = Field(default=0.3, ge=0.0, le=2.0)
    OPENAI_MAX_TOKENS: int = Field(default=2048, ge=1, le=8192)
    OPENAI_TOP_P: float = Field(default=1.0, ge=0.0, le=1.0)
    OPENAI_FREQUENCY_PENALTY: float = Field(default=0.0, ge=-2.0, le=2.0)
    OPENAI_PRESENCE_PENALTY: float = Field(default=0.0, ge=-2.0, le=2.0)
    
    MAX_FILE_SIZE_MB: int = Field(default=100, ge=1, le=500)
    CHUNK_SIZE_KB: int = Field(default=64, ge=1, le=1024)
    AI_TIMEOUT_SECONDS: int = Field(default=30, ge=5, le=120)
    AI_MAX_RETRIES: int = Field(default=3, ge=1, le=10)
    AI_FALLBACK_TO_RULES: bool = True
    
    MAX_UPLOAD_SIZE: int = Field(default=100 * 1024 * 1024)
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.MAX_UPLOAD_SIZE = self.MAX_FILE_SIZE_MB * 1024 * 1024


settings = Settings()


DEFAULT_RULES = {
    "match_prefixes": ["Logic SQL:", "Actual SQL:"],
    "sql_start_prefix": ["Logic SQL:", "Actual SQL:"],
    "param_prefix": ":::",
    "filter_words": [],
    "sql_end_markers": [";", "\n\n"],
    "enable_param_replace": True,
    "enable_dedup": False,
    "enable_format": True,
}


SHARDINGSPHERE_PATTERNS = {
    "timestamp": r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[.,]\d+",
    "thread": r"\[.*?\]",
    "trace_id": r"\[[a-fA-F0-9\-]+\]",
    "log_level": r"(INFO|DEBUG|WARN|ERROR|TRACE)",
    "logic_sql": r"Logic SQL:\s*",
    "actual_sql": r"Actual SQL:\s*",
    "param_pattern": r":::\s*\[(.*?)\]",
}


SQL_KEYWORDS = [
    "SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP",
    "TRUNCATE", "MERGE", "CALL", "EXEC", "EXECUTE", "WITH", "REPLACE"
]


NON_SQL_PATTERNS = [
    r"^\s*\{.*\}\s*$",
    r"^\s*\[.*\]\s*$",
    r"^\s*<.*>\s*$",
    r"^\s*<!DOCTYPE",
    r"^\s*<\?xml",
]
