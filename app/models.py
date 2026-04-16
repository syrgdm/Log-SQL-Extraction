"""
数据模型定义模块

定义API请求和响应的数据结构
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class ExtractMode(str, Enum):
    """提取模式枚举"""
    AUTO = "auto"      # AI自动模式
    MANUAL = "manual"  # 手动规则模式


class SQLType(str, Enum):
    """SQL类型枚举"""
    LOGIC = "logic"    # 逻辑SQL
    ACTUAL = "actual"  # 实际SQL
    UNKNOWN = "unknown"


class ManualRuleConfig(BaseModel):
    """手动规则配置模型"""
    
    match_prefixes: List[str] = Field(
        default=["Logic SQL:", "Actual SQL:"],
        description="匹配前缀集合，用于筛选包含SQL的日志片段"
    )
    sql_start_prefix: Optional[str] = Field(
        default=None,
        description="SQL开始前缀，用于定位SQL起始位置"
    )
    param_prefix: str = Field(
        default=":::",
        description="参数前缀标识"
    )
    redundant_filters: List[str] = Field(
        default_factory=list,
        description="冗余过滤词列表"
    )
    sql_end_markers: List[str] = Field(
        default=[";"],
        description="SQL结束标识符列表"
    )
    enable_param_replace: bool = Field(
        default=True,
        description="是否启用参数替换"
    )


class AIConfig(BaseModel):
    """AI配置模型"""
    
    api_key: str = Field(..., description="OpenAI API Key")
    api_base: Optional[str] = Field(
        default=None,
        description="自定义API基础URL"
    )
    model: str = Field(default="gpt-3.5-turbo", description="模型名称")
    temperature: float = Field(default=0.3, ge=0, le=2)
    max_tokens: int = Field(default=2048, ge=1, le=4096)
    top_p: float = Field(default=1.0, ge=0, le=1)
    frequency_penalty: float = Field(default=0.0, ge=-2, le=2)
    presence_penalty: float = Field(default=0.0, ge=-2, le=2)
    auto_fallback: bool = Field(
        default=True,
        description="AI失败时是否自动降级到规则模式"
    )


class ExtractRequest(BaseModel):
    """SQL提取请求模型"""
    
    mode: ExtractMode = Field(default=ExtractMode.MANUAL)
    text: Optional[str] = Field(
        default=None,
        description="直接输入的日志文本"
    )
    manual_config: Optional[ManualRuleConfig] = Field(
        default=None,
        description="手动规则配置"
    )
    ai_config: Optional[AIConfig] = Field(
        default=None,
        description="AI配置（AI模式时使用）"
    )
    enable_deduplication: bool = Field(
        default=False,
        description="是否启用去重"
    )
    enable_format: bool = Field(
        default=True,
        description="是否格式化SQL"
    )


class SQLResult(BaseModel):
    """单条SQL提取结果模型"""
    
    index: int = Field(description="提取顺序序号")
    sql_type: SQLType = Field(description="SQL类型")
    original_sql: str = Field(description="原始提取的SQL")
    formatted_sql: Optional[str] = Field(
        default=None,
        description="格式化后的SQL"
    )
    params: Optional[List[Any]] = Field(
        default=None,
        description="提取的参数列表"
    )
    replaced_sql: Optional[str] = Field(
        default=None,
        description="参数替换后的SQL"
    )
    source_fragment: str = Field(
        description="来源日志片段"
    )
    extract_method: str = Field(
        description="提取方法：ai/rule"
    )


class ExtractResponse(BaseModel):
    """SQL提取响应模型"""
    
    success: bool = Field(description="是否成功")
    message: str = Field(description="状态消息")
    total_count: int = Field(description="提取的SQL总数")
    unique_count: int = Field(description="去重后的SQL数量")
    results: List[SQLResult] = Field(description="提取结果列表")
    used_mode: ExtractMode = Field(description="实际使用的提取模式")
    processing_time_ms: int = Field(description="处理耗时（毫秒）")
    errors: List[str] = Field(
        default_factory=list,
        description="处理过程中的错误信息"
    )


class HealthResponse(BaseModel):
    """健康检查响应模型"""
    
    status: str
    version: str = "1.0.0"
    features: Dict[str, bool]
