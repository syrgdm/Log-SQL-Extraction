"""
SQL提取模块

实现从日志片段中提取SQL语句的核心功能
支持分号终止、无分号SQL、跨行SQL、多SQL连续提取
"""

import re
from typing import List, Optional, Tuple, Dict, Any
from dataclasses import dataclass
from enum import Enum

from app.models import SQLType
from app.core.log_parser import LogFragment


class SQLExtractorError(Exception):
    """SQL提取异常"""
    pass


@dataclass
class ExtractedSQL:
    """提取的SQL数据类"""
    sql: str
    sql_type: SQLType
    params: Optional[List[Any]]
    raw_fragment: str
    extract_method: str


class SQLExtractor:
    """SQL提取器类
    
    核心功能：
    1. 从日志片段中提取SQL语句
    2. 支持分号终止和无分号SQL
    3. 处理跨行SQL拼接
    4. 避免误提取JSON/XML等非SQL结构
    """
    
    # SQL关键字（用于识别SQL开始）
    SQL_KEYWORDS = [
        'SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP',
        'ALTER', 'TRUNCATE', 'MERGE', 'REPLACE', 'WITH', 'EXPLAIN'
    ]
    
    # 非SQL结构标记（用于排除误提取）
    NON_SQL_PATTERNS = [
        r'^\s*[\{\[]',  # JSON/XML开始
        r'^\s*<[\?\!\w]',  # XML标签
        r'^\s*\{\s*"',  # JSON对象
        r'^\s*\[\s*\{',  # JSON数组
    ]
    
    def __init__(
        self,
        sql_start_prefix: Optional[str] = None,
        param_prefix: str = ":::",
        sql_end_markers: List[str] = None,
        redundant_filters: List[str] = None
    ):
        """初始化SQL提取器
        
        Args:
            sql_start_prefix: SQL开始前缀（如 "Logic SQL:"）
            param_prefix: 参数前缀标识（如 ":::"）
            sql_end_markers: SQL结束标识符列表（如 [";", ":::"]）
            redundant_filters: 冗余过滤词列表
        """
        self.sql_start_prefix = sql_start_prefix
        self.param_prefix = param_prefix
        self.sql_end_markers = sql_end_markers or [";"]
        self.redundant_filters = redundant_filters or []
        
        # 编译正则表达式
        self._compile_patterns()
    
    def _compile_patterns(self):
        """编译正则表达式模式"""
        # SQL关键字匹配
        keywords_pattern = '|'.join(self.SQL_KEYWORDS)
        self.sql_start_pattern = re.compile(
            rf'\b({keywords_pattern})\b',
            re.IGNORECASE
        )
        
        # 非SQL结构排除
        self.non_sql_patterns = [
            re.compile(p) for p in self.NON_SQL_PATTERNS
        ]
        
        # 参数提取模式
        self.param_pattern = re.compile(
            rf'{re.escape(self.param_prefix)}\s*\[(.*?)\]',
            re.DOTALL
        )
        
        # SQL类型识别
        self.logic_sql_pattern = re.compile(r'Logic\s*SQL', re.IGNORECASE)
        self.actual_sql_pattern = re.compile(r'Actual\s*SQL', re.IGNORECASE)
    
    def extract_from_fragment(self, fragment: LogFragment) -> List[ExtractedSQL]:
        """从单个日志片段中提取SQL
        
        Args:
            fragment: 日志片段对象
            
        Returns:
            提取的SQL列表（一个片段可能包含多条SQL）
        """
        results = []
        content = fragment.content
        
        # 清理冗余信息
        content = self._clean_redundant(content)
        
        # 提取参数
        params, content_without_params = self._extract_params(content)
        
        # 查找所有SQL
        sqls = self._find_sqls(content_without_params)
        
        for sql, sql_type in sqls:
            if self._is_valid_sql(sql):
                results.append(ExtractedSQL(
                    sql=sql,
                    sql_type=sql_type,
                    params=params,
                    raw_fragment=fragment.content,
                    extract_method="rule"
                ))
        
        return results
    
    def extract_from_fragments(self, fragments: List[LogFragment]) -> List[ExtractedSQL]:
        """从多个日志片段中提取SQL
        
        Args:
            fragments: 日志片段列表
            
        Returns:
            提取的SQL列表
        """
        results = []
        
        for fragment in fragments:
            try:
                sqls = self.extract_from_fragment(fragment)
                results.extend(sqls)
            except Exception as e:
                # 记录错误但继续处理其他片段
                continue
        
        return results
    
    def _clean_redundant(self, text: str) -> str:
        """清理冗余信息
        
        移除日志中的时间戳、线程名、traceId等元数据
        
        Args:
            text: 原始日志文本
            
        Returns:
            清理后的文本
        """
        # 移除常见的日志前缀模式
        patterns = [
            r'\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[.,]?\d*\s*',  # 时间戳
            r'\[.*?\]\s*',  # 方括号内容
            r'\b(?:INFO|DEBUG|WARN|ERROR|TRACE)\b\s*',  # 日志级别
            r'\b(?:ShardingSphere-SQL|SQL):\d+\s*-\s*',  # 日志来源
        ]
        
        # 添加用户自定义过滤词
        for filter_word in self.redundant_filters:
            patterns.append(rf'{re.escape(filter_word)}\s*')
        
        result = text
        for pattern in patterns:
            result = re.sub(pattern, ' ', result)
        
        return result.strip()
    
    def _extract_params(self, text: str) -> Tuple[Optional[List[Any]], str]:
        """提取参数并返回清理后的文本
        
        Args:
            text: 日志文本
            
        Returns:
            (参数列表, 移除参数后的文本)
        """
        params = None
        content = text
        
        # 查找参数部分
        match = self.param_pattern.search(text)
        if match:
            param_str = match.group(1)
            params = self._parse_params(param_str)
            # 移除参数部分
            content = text[:match.start()] + text[match.end():]
        
        return params, content
    
    def _parse_params(self, param_str: str) -> List[Any]:
        """解析参数字符串为列表
        
        支持格式：[value1, value2, value3]
        
        Args:
            param_str: 参数字符串
            
        Returns:
            参数值列表
        """
        params = []
        
        if not param_str.strip():
            return params
        
        # 尝试作为JSON数组解析
        try:
            import json
            parsed = json.loads(f'[{param_str}]')
            return parsed
        except:
            pass
        
        # 手动解析（处理非标准格式）
        current = ""
        in_quotes = False
        quote_char = None
        
        for char in param_str:
            if char in '"\'':
                if not in_quotes:
                    in_quotes = True
                    quote_char = char
                elif char == quote_char:
                    in_quotes = False
                    quote_char = None
                current += char
            elif char == ',' and not in_quotes:
                param = current.strip()
                if param:
                    params.append(self._convert_param_value(param))
                current = ""
            else:
                current += char
        
        # 处理最后一个参数
        if current.strip():
            params.append(self._convert_param_value(current.strip()))
        
        return params
    
    def _convert_param_value(self, value: str) -> Any:
        """转换参数值为适当类型
        
        Args:
            value: 参数字符串
            
        Returns:
            转换后的值
        """
        value = value.strip()
        
        # 处理null
        if value.lower() == 'null':
            return None
        
        # 处理布尔值
        if value.lower() == 'true':
            return True
        if value.lower() == 'false':
            return False
        
        # 处理带引号的字符串
        if (value.startswith('"') and value.endswith('"')) or \
           (value.startswith("'") and value.endswith("'")):
            return value[1:-1]
        
        # 尝试转换为数字
        try:
            if '.' in value:
                return float(value)
            return int(value)
        except ValueError:
            pass
        
        return value
    
    def _find_sqls(self, text: str) -> List[Tuple[str, SQLType]]:
        """查找文本中的所有SQL语句
        
        Args:
            text: 清理后的文本
            
        Returns:
            SQL语句和类型列表
        """
        sqls = []
        
        # 识别SQL类型
        sql_type = self._detect_sql_type(text)
        
        # 策略1：按分号分割
        if ';' in text:
            parts = text.split(';')
            for part in parts:
                part = part.strip()
                if part and self._contains_sql_keyword(part):
                    # 重新添加分号
                    sql = part + ';'
                    sqls.append((sql, sql_type))
        else:
            # 策略2：按前缀边界分割
            sql = self._extract_by_prefix_boundary(text)
            if sql:
                sqls.append((sql, sql_type))
        
        return sqls
    
    def _detect_sql_type(self, text: str) -> SQLType:
        """检测SQL类型
        
        Args:
            text: 日志文本
            
        Returns:
            SQL类型枚举
        """
        if self.logic_sql_pattern.search(text):
            return SQLType.LOGIC
        elif self.actual_sql_pattern.search(text):
            return SQLType.ACTUAL
        return SQLType.UNKNOWN
    
    def _contains_sql_keyword(self, text: str) -> bool:
        """检查文本是否包含SQL关键字
        
        Args:
            text: 待检查文本
            
        Returns:
            是否包含SQL关键字
        """
        return bool(self.sql_start_pattern.search(text))
    
    def _extract_by_prefix_boundary(self, text: str) -> Optional[str]:
        """按前缀边界提取SQL
        
        当没有分号时，通过SQL关键字定位SQL开始位置
        
        Args:
            text: 日志文本
            
        Returns:
            提取的SQL语句
        """
        # 查找第一个SQL关键字位置
        match = self.sql_start_pattern.search(text)
        
        if not match:
            return None
        
        # 从SQL关键字开始到文本结束（或下一个非SQL内容）
        start = match.start()
        sql = text[start:].strip()
        
        # 清理可能的尾随内容
        sql = self._clean_trailing_content(sql)
        
        return sql if sql else None
    
    def _clean_trailing_content(self, sql: str) -> str:
        """清理SQL语句的尾随非SQL内容
        
        Args:
            sql: SQL语句
            
        Returns:
            清理后的SQL
        """
        # 查找常见的SQL结束标记
        end_markers = [
            r'\s+at\s+',  # at 关键字（通常表示堆栈跟踪开始）
            r'\n\s*\n',   # 空行
            r'\s*:::.*$',  # 参数标记
        ]
        
        for marker in end_markers:
            match = re.search(marker, sql, re.IGNORECASE)
            if match:
                sql = sql[:match.start()]
        
        return sql.strip()
    
    def _is_valid_sql(self, sql: str) -> bool:
        """验证是否为有效的SQL语句
        
        排除JSON、XML等非SQL结构
        
        Args:
            sql: 待验证的SQL
            
        Returns:
            是否为有效SQL
        """
        if not sql or len(sql) < 10:
            return False
        
        # 检查是否包含SQL关键字
        if not self._contains_sql_keyword(sql):
            return False
        
        # 排除非SQL结构
        for pattern in self.non_sql_patterns:
            if pattern.match(sql):
                return False
        
        # 检查SQL结构合理性
        open_parens = sql.count('(')
        close_parens = sql.count(')')
        if open_parens != close_parens:
            # 括号不匹配，可能是片段
            pass  # 仍然接受，因为可能是复杂SQL的一部分
        
        return True
    
    def merge_multiline_sql(self, fragments: List[LogFragment]) -> List[LogFragment]:
        """合并跨行的SQL片段
        
        处理被换行分割的SQL语句
        
        Args:
            fragments: 原始片段列表
            
        Returns:
            合并后的片段列表
        """
        if not fragments:
            return []
        
        merged = []
        current_buffer = ""
        current_index = 0
        
        for fragment in fragments:
            content = fragment.content.strip()
            
            # 检查是否是SQL的开始
            is_sql_start = self._contains_sql_keyword(content)
            
            # 检查是否是SQL的结束（有分号或完整结构）
            is_sql_end = ';' in content or self._is_complete_sql(content)
            
            if is_sql_start and not current_buffer:
                # 新的SQL开始
                current_buffer = content
                current_index = fragment.index
            elif current_buffer and not is_sql_start:
                # 可能是当前SQL的延续
                current_buffer += " " + content
                
                if is_sql_end:
                    # SQL结束
                    merged.append(LogFragment(
                        index=current_index,
                        content=current_buffer
                    ))
                    current_buffer = ""
            else:
                # 保存之前的缓冲区
                if current_buffer:
                    merged.append(LogFragment(
                        index=current_index,
                        content=current_buffer
                    ))
                
                # 开始新的
                if is_sql_start:
                    current_buffer = content
                    current_index = fragment.index
                else:
                    merged.append(fragment)
        
        # 处理剩余的缓冲区
        if current_buffer:
            merged.append(LogFragment(
                index=current_index,
                content=current_buffer
            ))
        
        return merged
    
    def _is_complete_sql(self, text: str) -> bool:
        """检查SQL是否完整
        
        Args:
            text: SQL文本
            
        Returns:
            是否完整
        """
        text = text.strip().upper()
        
        # 检查基本的SQL完整性
        if text.startswith('SELECT') and 'FROM' in text:
            return True
        if text.startswith('INSERT') and 'INTO' in text and 'VALUES' in text:
            return True
        if text.startswith('UPDATE') and 'SET' in text:
            return True
        if text.startswith('DELETE') and 'FROM' in text:
            return True
        
        return False
