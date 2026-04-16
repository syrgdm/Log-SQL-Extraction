"""
SQL提取服务模块
整合所有核心模块，提供完整的SQL提取服务
"""
import time
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field

from backend.modules.log_parser import LogParser, LogSegment
from backend.modules.prefix_filter import PrefixFilter, FilteredSegment
from backend.modules.sql_extractor import SQLExtractor, ExtractedSQL
from backend.modules.param_mapper import ParamMapper
from backend.modules.ai_client import AIClient, AIExtractionResult
from backend.utils.sql_formatter import SQLFormatter
from backend.models.schemas import ExtractionRules, SQLItem


@dataclass
class ExtractionResult:
    """
    提取结果
    """
    success: bool = True
    sql_list: List[SQLItem] = field(default_factory=list)
    total_count: int = 0
    dedup_count: int = 0
    mode_used: str = "rule"
    processing_time: float = 0.0
    errors: List[str] = field(default_factory=list)
    message: str = ""


class SQLExtractionService:
    """
    SQL提取服务
    整合日志解析、前缀过滤、SQL提取、参数替换等功能
    """
    
    def __init__(
        self,
        rules: ExtractionRules = None,
        ai_config: Dict[str, Any] = None
    ):
        """
        初始化SQL提取服务
        
        Args:
            rules: 提取规则配置
            ai_config: AI配置
        """
        self.rules = rules or ExtractionRules()
        self.ai_config = ai_config or {}
        
        self._init_components()
    
    def _init_components(self):
        """
        初始化各组件
        """
        self.log_parser = LogParser(
            match_prefixes=self.rules.match_prefixes
        )
        
        self.prefix_filter = PrefixFilter(
            match_prefixes=self.rules.match_prefixes,
            sql_start_prefix=self.rules.sql_start_prefix,
            param_prefix=self.rules.param_prefix,
            filter_words=self.rules.filter_words
        )
        
        self.sql_extractor = SQLExtractor(
            sql_start_prefix=self.rules.sql_start_prefix,
            sql_end_markers=self.rules.sql_end_markers,
            param_prefix=self.rules.param_prefix
        )
        
        self.param_mapper = ParamMapper(
            enable_replace=self.rules.enable_param_replace
        )
        
        self.formatter = SQLFormatter()
    
    def extract(
        self,
        log_content: str,
        mode: str = "rule",
        fallback_to_rules: bool = True
    ) -> ExtractionResult:
        """
        提取SQL语句
        
        Args:
            log_content: 日志内容
            mode: 提取模式（ai/rule）
            fallback_to_rules: AI失败时是否降级到规则模式
            
        Returns:
            提取结果
        """
        start_time = time.time()
        
        if not log_content or not log_content.strip():
            return ExtractionResult(
                success=False,
                message="日志内容为空",
                processing_time=time.time() - start_time
            )
        
        if mode == "ai":
            result = self._extract_with_ai(log_content, fallback_to_rules)
        else:
            result = self._extract_with_rules(log_content)
        
        result.processing_time = time.time() - start_time
        
        return result
    
    def _extract_with_rules(self, log_content: str) -> ExtractionResult:
        """
        使用规则模式提取SQL
        
        Args:
            log_content: 日志内容
            
        Returns:
            提取结果
        """
        errors = []
        
        try:
            segments = self.log_parser.parse(log_content)
        except Exception as e:
            return ExtractionResult(
                success=False,
                message=f"日志解析失败: {str(e)}",
                errors=[str(e)]
            )
        
        try:
            filtered_segments = self.prefix_filter.filter(segments)
        except Exception as e:
            errors.append(f"前缀过滤失败: {str(e)}")
            filtered_segments = []
        
        if not filtered_segments:
            filtered_segments = self.prefix_filter.filter_by_content(log_content)
        
        try:
            extracted_sqls = self.sql_extractor.extract(filtered_segments)
        except Exception as e:
            return ExtractionResult(
                success=False,
                message=f"SQL提取失败: {str(e)}",
                errors=[str(e)]
            )
        
        sql_items = self._convert_to_sql_items(extracted_sqls)
        
        if self.rules.enable_dedup:
            sql_items, dedup_count = self._deduplicate(sql_items)
        else:
            dedup_count = 0
        
        if self.rules.enable_format:
            sql_items = self._format_sql_items(sql_items)
        
        return ExtractionResult(
            success=True,
            sql_list=sql_items,
            total_count=len(sql_items),
            dedup_count=dedup_count,
            mode_used="rule",
            errors=errors
        )
    
    def _extract_with_ai(
        self,
        log_content: str,
        fallback_to_rules: bool
    ) -> ExtractionResult:
        """
        使用AI模式提取SQL
        
        Args:
            log_content: 日志内容
            fallback_to_rules: 是否降级到规则模式
            
        Returns:
            提取结果
        """
        ai_client = AIClient(
            api_key=self.ai_config.get("api_key"),
            base_url=self.ai_config.get("base_url"),
            model=self.ai_config.get("model"),
            temperature=self.ai_config.get("temperature", 0.3),
            max_tokens=self.ai_config.get("max_tokens", 2048),
            timeout=self.ai_config.get("timeout", 30)
        )
        
        chunk_size = 5000
        if len(log_content) > chunk_size:
            ai_result = ai_client.extract_sql_chunked(log_content, chunk_size)
        else:
            ai_result = ai_client.extract_sql(log_content)
        
        if not ai_result.is_success:
            if fallback_to_rules:
                result = self._extract_with_rules(log_content)
                result.mode_used = "ai_fallback_rule"
                result.errors.append(f"AI提取失败，已降级到规则模式: {ai_result.error_message}")
                return result
            else:
                return ExtractionResult(
                    success=False,
                    message=f"AI提取失败: {ai_result.error_message}",
                    mode_used="ai",
                    errors=[ai_result.error_message]
                )
        
        sql_items = self._convert_ai_result_to_sql_items(ai_result.sql_list)
        
        if self.rules.enable_dedup:
            sql_items, dedup_count = self._deduplicate(sql_items)
        else:
            dedup_count = 0
        
        if self.rules.enable_format:
            sql_items = self._format_sql_items(sql_items)
        
        return ExtractionResult(
            success=True,
            sql_list=sql_items,
            total_count=len(sql_items),
            dedup_count=dedup_count,
            mode_used="ai"
        )
    
    def _convert_to_sql_items(
        self,
        extracted_sqls: List[ExtractedSQL]
    ) -> List[SQLItem]:
        """
        将提取的SQL转换为SQLItem列表
        
        Args:
            extracted_sqls: 提取的SQL列表
            
        Returns:
            SQLItem列表
        """
        items = []
        
        for i, extracted in enumerate(extracted_sqls, start=1):
            sql = extracted.sql
            
            if extracted.params and self.rules.enable_param_replace:
                mapping_result = self.param_mapper.map_params(sql, extracted.params)
                if mapping_result.is_success:
                    sql = mapping_result.sql
            
            items.append(SQLItem(
                id=i,
                sql=sql,
                sql_type=extracted.sql_type,
                original_sql=extracted.original_sql,
                params=extracted.params,
                line_number=extracted.line_number,
                is_formatted=False
            ))
        
        return items
    
    def _convert_ai_result_to_sql_items(
        self,
        ai_sql_list: List[Dict[str, Any]]
    ) -> List[SQLItem]:
        """
        将AI结果转换为SQLItem列表
        
        Args:
            ai_sql_list: AI提取的SQL列表
            
        Returns:
            SQLItem列表
        """
        items = []
        
        for i, item in enumerate(ai_sql_list, start=1):
            sql = item.get("sql", "")
            params = item.get("params")
            
            if params and self.rules.enable_param_replace:
                mapping_result = self.param_mapper.map_params(sql, params)
                if mapping_result.is_success:
                    sql = mapping_result.sql
            
            items.append(SQLItem(
                id=i,
                sql=sql,
                sql_type=item.get("sql_type"),
                original_sql=item.get("sql") if params else None,
                params=params,
                line_number=item.get("line_number"),
                is_formatted=False
            ))
        
        return items
    
    def _deduplicate(
        self,
        sql_items: List[SQLItem]
    ) -> Tuple[List[SQLItem], int]:
        """
        SQL去重
        
        Args:
            sql_items: SQL列表
            
        Returns:
            (去重后的列表, 去重数量)
        """
        seen = set()
        unique_items = []
        dedup_count = 0
        
        for item in sql_items:
            sql_normalized = " ".join(item.sql.lower().split())
            
            if sql_normalized not in seen:
                seen.add(sql_normalized)
                unique_items.append(item)
            else:
                dedup_count += 1
        
        for i, item in enumerate(unique_items, start=1):
            item.id = i
        
        return unique_items, dedup_count
    
    def _format_sql_items(
        self,
        sql_items: List[SQLItem]
    ) -> List[SQLItem]:
        """
        格式化SQL列表
        
        Args:
            sql_items: SQL列表
            
        Returns:
            格式化后的列表
        """
        for item in sql_items:
            try:
                item.sql = self.formatter.format(item.sql)
                item.is_formatted = True
            except Exception:
                pass
        
        return sql_items
    
    def extract_from_file(
        self,
        file_content: str,
        mode: str = "rule",
        fallback_to_rules: bool = True
    ) -> ExtractionResult:
        """
        从文件内容提取SQL（支持大文件流式处理）
        
        Args:
            file_content: 文件内容
            mode: 提取模式
            fallback_to_rules: 是否降级
            
        Returns:
            提取结果
        """
        return self.extract(file_content, mode, fallback_to_rules)


def create_extraction_service(
    rules: ExtractionRules = None,
    ai_config: Dict[str, Any] = None
) -> SQLExtractionService:
    """
    工厂函数：创建SQL提取服务
    
    Args:
        rules: 提取规则
        ai_config: AI配置
        
    Returns:
        SQLExtractionService实例
    """
    return SQLExtractionService(rules=rules, ai_config=ai_config)
