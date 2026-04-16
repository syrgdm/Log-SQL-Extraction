"""
数据模型定义
定义API请求和响应的Pydantic模型
"""
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field
from datetime import datetime


class ExtractionRules(BaseModel):
    """
    提取规则配置模型
    """
    match_prefixes: List[str] = Field(
        default=["Logic SQL:", "Actual SQL:"],
        description="匹配前缀集合，用于筛选包含这些前缀的日志片段"
    )
    sql_start_prefix: List[str] = Field(
        default=["Logic SQL:", "Actual SQL:"],
        description="SQL开始前缀，标识SQL语句的开始位置"
    )
    param_prefix: str = Field(
        default=":::",
        description="参数前缀，用于识别参数行"
    )
    filter_words: List[str] = Field(
        default=[],
        description="冗余过滤词，需要从SQL中移除的关键词"
    )
    sql_end_markers: List[str] = Field(
        default=[";", "\n\n"],
        description="SQL结束标识，用于判断SQL语句的结束"
    )
    enable_param_replace: bool = Field(
        default=True,
        description="是否启用参数替换"
    )
    enable_dedup: bool = Field(
        default=False,
        description="是否启用去重"
    )
    enable_format: bool = Field(
        default=True,
        description="是否启用SQL格式化"
    )


class AIConfig(BaseModel):
    """
    AI配置模型
    """
    api_key: Optional[str] = Field(default=None, description="OpenAI API密钥")
    base_url: str = Field(default="https://api.openai.com/v1", description="API基础URL")
    model: str = Field(default="gpt-3.5-turbo", description="模型名称")
    temperature: float = Field(default=0.3, ge=0.0, le=2.0, description="温度参数")
    max_tokens: int = Field(default=2048, ge=1, le=8192, description="最大token数")
    top_p: float = Field(default=1.0, ge=0.0, le=1.0, description="Top-p采样")
    frequency_penalty: float = Field(default=0.0, ge=-2.0, le=2.0, description="频率惩罚")
    presence_penalty: float = Field(default=0.0, ge=-2.0, le=2.0, description="存在惩罚")


class ExtractRequest(BaseModel):
    """
    提取请求模型
    """
    log_content: str = Field(..., description="日志内容")
    mode: Literal["ai", "rule"] = Field(default="rule", description="提取模式：ai或rule")
    rules: Optional[ExtractionRules] = Field(default=None, description="提取规则配置")
    ai_config: Optional[AIConfig] = Field(default=None, description="AI配置")
    fallback_to_rules: bool = Field(default=True, description="AI失败时是否降级到规则模式")


class SQLItem(BaseModel):
    """
    单条SQL结果模型
    """
    id: int = Field(..., description="SQL序号")
    sql: str = Field(..., description="SQL语句")
    sql_type: Optional[str] = Field(default=None, description="SQL类型（Logic/Actual）")
    original_sql: Optional[str] = Field(default=None, description="原始SQL（参数替换前）")
    params: Optional[List[str]] = Field(default=None, description="参数列表")
    line_number: Optional[int] = Field(default=None, description="所在行号")
    is_formatted: bool = Field(default=False, description="是否已格式化")


class ExtractResponse(BaseModel):
    """
    提取响应模型
    """
    success: bool = Field(..., description="是否成功")
    message: str = Field(default="", description="消息")
    sql_list: List[SQLItem] = Field(default=[], description="SQL列表")
    total_count: int = Field(default=0, description="SQL总数")
    dedup_count: int = Field(default=0, description="去重数量")
    mode_used: str = Field(default="rule", description="实际使用的模式")
    processing_time: float = Field(default=0.0, description="处理耗时（秒）")
    errors: List[str] = Field(default=[], description="错误列表")


class FileUploadResponse(BaseModel):
    """
    文件上传响应模型
    """
    success: bool = Field(..., description="是否成功")
    message: str = Field(default="", description="消息")
    file_name: str = Field(default="", description="文件名")
    file_size: int = Field(default=0, description="文件大小（字节）")
    line_count: int = Field(default=0, description="行数")
    content_preview: str = Field(default="", description="内容预览")


class FormatRequest(BaseModel):
    """
    SQL格式化请求模型
    """
    sql: str = Field(..., description="待格式化的SQL")
    keyword_case: str = Field(default="upper", description="关键字大小写：upper/lower")


class FormatResponse(BaseModel):
    """
    SQL格式化响应模型
    """
    success: bool = Field(..., description="是否成功")
    original_sql: str = Field(..., description="原始SQL")
    formatted_sql: str = Field(..., description="格式化后的SQL")


class HealthResponse(BaseModel):
    """
    健康检查响应模型
    """
    status: str = Field(default="ok", description="状态")
    version: str = Field(default="1.0.0", description="版本")
    timestamp: str = Field(default="", description="时间戳")


class ConfigResponse(BaseModel):
    """
    配置响应模型
    """
    default_rules: ExtractionRules = Field(..., description="默认规则")
    max_file_size_mb: int = Field(..., description="最大文件大小（MB）")
    supported_encodings: List[str] = Field(default=["utf-8", "gbk"], description="支持的编码")
