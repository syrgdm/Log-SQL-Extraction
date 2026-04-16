"""
应用配置模块
从环境变量和.env文件加载配置
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 项目根目录
BASE_DIR = Path(__file__).parent.parent.parent


class Settings:
    """应用配置类"""

    # OpenAI 配置
    OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')
    OPENAI_BASE_URL = os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
    OPENAI_MODEL = os.getenv('OPENAI_MODEL', 'gpt-3.5-turbo')
    OPENAI_TEMPERATURE = float(os.getenv('OPENAI_TEMPERATURE', '0.3'))
    OPENAI_MAX_TOKENS = int(os.getenv('OPENAI_MAX_TOKENS', '2048'))
    OPENAI_TIMEOUT = int(os.getenv('OPENAI_TIMEOUT', '30'))
    OPENAI_MAX_RETRIES = int(os.getenv('OPENAI_MAX_RETRIES', '3'))

    # 服务器配置
    HOST = os.getenv('HOST', '0.0.0.0')
    PORT = int(os.getenv('PORT', '8000'))
    MAX_UPLOAD_SIZE = int(os.getenv('MAX_UPLOAD_SIZE', '104857600'))
    CHUNK_SIZE = int(os.getenv('CHUNK_SIZE', '1048576'))

    # 日志配置
    LOG_FILE_PATH = os.getenv('LOG_FILE_PATH', 'logs/app.log')
    AI_LOG_FILE_PATH = os.getenv('AI_LOG_FILE_PATH', 'logs/ai_requests.log')
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')

    @classmethod
    def get_log_file_path(cls) -> Path:
        """获取主日志文件绝对路径"""
        path = Path(cls.LOG_FILE_PATH)
        if not path.is_absolute():
            path = BASE_DIR / path
        # 确保日志目录存在
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    @classmethod
    def get_ai_log_file_path(cls) -> Path:
        """获取AI请求日志文件绝对路径"""
        path = Path(cls.AI_LOG_FILE_PATH)
        if not path.is_absolute():
            path = BASE_DIR / path
        # 确保日志目录存在
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    @classmethod
    def get_log_level(cls) -> str:
        """获取日志级别"""
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        level = cls.LOG_LEVEL.upper()
        return level if level in valid_levels else 'INFO'


# 全局配置实例
settings = Settings()
