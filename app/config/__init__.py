"""
配置模块
支持从环境变量和配置文件加载配置
"""
import os
import logging
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
import yaml

load_dotenv()


class Settings:
    """
    应用配置类
    支持从环境变量和配置文件加载配置
    """

    _instance: Optional['Settings'] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._load_config()

    def _load_config(self):
        """
        加载配置文件和环境变量
        """
        self._config_file_path = self._find_config_file()
        self._config_from_file = self._load_yaml_config()

        self.OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')
        self.OPENAI_BASE_URL = os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
        self.OPENAI_MODEL = os.getenv('OPENAI_MODEL', 'gpt-3.5-turbo')
        self.OPENAI_TEMPERATURE = float(os.getenv('OPENAI_TEMPERATURE', '0.3'))
        self.OPENAI_MAX_TOKENS = int(os.getenv('OPENAI_MAX_TOKENS', '2048'))
        self.OPENAI_TIMEOUT = int(os.getenv('OPENAI_TIMEOUT', '30'))
        self.OPENAI_MAX_RETRIES = int(os.getenv('OPENAI_MAX_RETRIES', '3'))

        self.HOST = os.getenv('HOST', '127.0.0.1')
        self.PORT = int(os.getenv('PORT', '8000'))
        self.MAX_UPLOAD_SIZE = int(os.getenv('MAX_UPLOAD_SIZE', '104857600'))

        self._load_log_config()

    def _find_config_file(self) -> Optional[Path]:
        """
        查找配置文件
        优先级：settings.yaml > settings.yml > config.yaml
        """
        config_dir = Path(__file__).parent
        config_names = ['settings.yaml', 'settings.yml', 'config.yaml']

        for name in config_names:
            config_path = config_dir / name
            if config_path.exists():
                return config_path

        return None

    def _load_yaml_config(self) -> dict:
        """
        加载YAML配置文件
        """
        if self._config_file_path and self._config_file_path.exists():
            try:
                with open(self._config_file_path, 'r', encoding='utf-8') as f:
                    return yaml.safe_load(f) or {}
            except Exception as e:
                logging.warning(f'加载配置文件失败: {e}')
        return {}

    def _load_log_config(self):
        """
        加载日志配置
        支持从配置文件指定日志文件路径
        """
        log_config = self._config_from_file.get('logging', {})

        default_log_dir = Path(__file__).parent.parent.parent / 'logs'
        self.LOG_DIR = Path(log_config.get('log_dir', str(default_log_dir)))
        self.LOG_DIR.mkdir(parents=True, exist_ok=True)

        self.APP_LOG_FILE = self.LOG_DIR / log_config.get('app_log_file', 'app.log')
        self.AI_REQUEST_LOG_FILE = self.LOG_DIR / log_config.get('ai_request_log_file', 'ai_requests.log')
        self.AI_RESPONSE_LOG_FILE = self.LOG_DIR / log_config.get('ai_response_log_file', 'ai_responses.log')

        self.LOG_LEVEL = log_config.get('log_level', 'INFO').upper()
        self.LOG_FORMAT = log_config.get(
            'log_format',
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.LOG_MAX_BYTES = int(log_config.get('log_max_bytes', 10485760))
        self.LOG_BACKUP_COUNT = int(log_config.get('log_backup_count', 5))

        self.AI_LOG_ENABLED = log_config.get('ai_log_enabled', True)
        self.AI_LOG_REQUEST_BODY = log_config.get('ai_log_request_body', True)
        self.AI_LOG_RESPONSE_BODY = log_config.get('ai_log_response_body', True)

    def get_ai_request_log_path(self) -> Path:
        """
        获取AI请求日志文件路径
        """
        return self.AI_REQUEST_LOG_FILE

    def get_ai_response_log_path(self) -> Path:
        """
        获取AI响应日志文件路径
        """
        return self.AI_RESPONSE_LOG_FILE

    def get_app_log_path(self) -> Path:
        """
        获取应用日志文件路径
        """
        return self.APP_LOG_FILE

    def reload(self):
        """
        重新加载配置
        """
        self._initialized = False
        self.__init__()


settings = Settings()
