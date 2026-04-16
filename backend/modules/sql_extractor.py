"""
SQL提取模块
负责从过滤后的日志片段中提取SQL语句
"""
import re
from typing import List, Optional, Tuple, Set
from dataclasses import dataclass
from backend.modules.prefix_filter import FilteredSegment
from backend.config import SQL_KEYWORDS, NON_SQL_PATTERNS


@dataclass
class ExtractedSQL:
    """
    提取的SQL数据类
    """
    sql: str
    line_number: int
    sql_type: Optional[str] = None
    original_sql: Optional[str] = None
    params: Optional[List[str]] = None
    is_valid: bool = True
    error_message: Optional[str] = None


class SQLExtractor:
    """
    SQL提取器
    从日志片段中提取SQL语句，支持多种提取策略
    """
    
    SQL_KEYWORDS = set(SQL_KEYWORDS)
    
    def __init__(
        self,
        sql_start_prefix: List[str] = None,
        sql_end_markers: List[str] = None,
        param_prefix: str = ":::"
    ):
        """
        初始化SQL提取器
        
        Args:
            sql_start_prefix: SQL开始前缀
            sql_end_markers: SQL结束标识
            param_prefix: 参数前缀
        """
        self.sql_start_prefix = sql_start_prefix or ["Logic SQL:", "Actual SQL:"]
        self.sql_end_markers = sql_end_markers or [";"]
        self.param_prefix = param_prefix
        
        self._compile_patterns()
    
    def _compile_patterns(self):
        """
        编译正则模式
        """
        self.sql_start_patterns = []
        for prefix in self.sql_start_prefix:
            escaped = re.escape(prefix)
            self.sql_start_patterns.append(re.compile(
                rf"{escaped}\s*(.+?)(?=\n|$)",
                re.IGNORECASE | re.DOTALL
            ))
        
        self.non_sql_patterns = [
            re.compile(pattern, re.IGNORECASE | re.DOTALL)
            for pattern in NON_SQL_PATTERNS
        ]
        
        self.sql_statement_pattern = re.compile(
            r'\b(SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|TRUNCATE|MERGE|WITH)\b',
            re.IGNORECASE
        )
    
    def extract(self, segments: List[FilteredSegment]) -> List[ExtractedSQL]:
        """
        从过滤后的片段中提取SQL
        
        Args:
            segments: 过滤后的日志片段列表
            
        Returns:
            提取的SQL列表
        """
        results = []
        
        for segment in segments:
            extracted_list = self._extract_from_segment(segment)
            results.extend(extracted_list)
        
        return results
    
    def _extract_from_segment(self, segment: FilteredSegment) -> List[ExtractedSQL]:
        """
        从单个片段中提取SQL
        
        Args:
            segment: 过滤后的日志片段
            
        Returns:
            提取的SQL列表
        """
        content = segment.content
        results = []
        
        sql_content = self._extract_sql_content(content)
        
        if not sql_content:
            return []
        
        multi_sqls = self._split_multi_sql(sql_content)
        
        for i, sql in enumerate(multi_sqls):
            sql = self._clean_sql(sql)
            
            if not sql:
                continue
            
            is_valid, error = self._validate_sql(sql)
            
            if is_valid:
                results.append(ExtractedSQL(
                    sql=sql,
                    line_number=segment.line_number + i,
                    sql_type=segment.sql_type,
                    params=self._extract_params(content) if segment.has_params else None
                ))
            else:
                results.append(ExtractedSQL(
                    sql=sql,
                    line_number=segment.line_number + i,
                    sql_type=segment.sql_type,
                    is_valid=False,
                    error_message=error
                ))
        
        return results
    
    def _extract_sql_content(self, content: str) -> str:
        """
        从内容中提取SQL部分
        
        Args:
            content: 日志内容
            
        Returns:
            SQL内容
        """
        lines = content.split("\n")
        sql_lines = []
        capturing = False
        
        for line in lines:
            stripped = line.strip()
            
            is_sql_start = any(
                stripped.upper().startswith(p.upper())
                for p in self.sql_start_prefix
            )
            
            if is_sql_start:
                capturing = True
                for prefix in self.sql_start_prefix:
                    if stripped.upper().startswith(prefix.upper()):
                        sql_part = stripped[len(prefix):].strip()
                        if sql_part:
                            sql_lines.append(sql_part)
                        break
                continue
            
            if capturing:
                if self.param_prefix and stripped.startswith(self.param_prefix):
                    break
                
                if self._is_end_marker(stripped) and sql_lines:
                    if stripped != ";":
                        sql_lines.append(stripped)
                    break
                
                if stripped and not self._is_metadata_line(stripped):
                    sql_lines.append(stripped)
        
        return " ".join(sql_lines)
    
    def _is_end_marker(self, line: str) -> bool:
        """
        检查是否为SQL结束标识
        
        Args:
            line: 日志行
            
        Returns:
            是否为结束标识
        """
        for marker in self.sql_end_markers:
            if line.endswith(marker) or line == marker:
                return True
        return False
    
    def _is_metadata_line(self, line: str) -> bool:
        """
        判断是否为元数据行
        
        Args:
            line: 日志行
            
        Returns:
            是否为元数据行
        """
        metadata_patterns = [
            r"^\d{4}-\d{2}-\d{2}",
            r"^\[.*?\]$",
            r"^(INFO|DEBUG|WARN|ERROR|TRACE)\s",
            r"^at\s+[\w\.$]+",
        ]
        
        for pattern in metadata_patterns:
            if re.match(pattern, line, re.IGNORECASE):
                return True
        
        return False
    
    def _split_multi_sql(self, content: str) -> List[str]:
        """
        分割多条SQL语句
        
        Args:
            content: SQL内容
            
        Returns:
            SQL列表
        """
        if ";" not in content:
            return [content] if content.strip() else []
        
        sqls = []
        current_sql = ""
        in_quotes = False
        quote_char = None
        paren_depth = 0
        
        for char in content:
            if char in ('"', "'"):
                if not in_quotes:
                    in_quotes = True
                    quote_char = char
                elif char == quote_char:
                    in_quotes = False
                    quote_char = None
                current_sql += char
            
            elif char == '(' and not in_quotes:
                paren_depth += 1
                current_sql += char
            
            elif char == ')' and not in_quotes:
                paren_depth -= 1
                current_sql += char
            
            elif char == ';' and not in_quotes and paren_depth == 0:
                sql = current_sql.strip()
                if sql:
                    sqls.append(sql)
                current_sql = ""
            
            else:
                current_sql += char
        
        sql = current_sql.strip()
        if sql:
            sqls.append(sql)
        
        return sqls
    
    def _clean_sql(self, sql: str) -> str:
        """
        清理SQL语句
        
        Args:
            sql: 原始SQL
            
        Returns:
            清理后的SQL
        """
        sql = sql.strip()
        
        while sql.endswith(";"):
            sql = sql[:-1].strip()
        
        sql = re.sub(r'\s+', ' ', sql)
        
        return sql
    
    def _validate_sql(self, sql: str) -> Tuple[bool, Optional[str]]:
        """
        验证SQL是否有效
        
        Args:
            sql: SQL语句
            
        Returns:
            (是否有效, 错误信息)
        """
        if not sql or len(sql) < 5:
            return False, "SQL语句过短"
        
        for pattern in self.non_sql_patterns:
            if pattern.match(sql.strip()):
                return False, "非SQL结构（JSON/XML等）"
        
        if not self.sql_statement_pattern.search(sql):
            return False, "未识别到SQL关键字"
        
        return True, None
    
    def _extract_params(self, content: str) -> Optional[List[str]]:
        """
        从内容中提取参数
        
        Args:
            content: 日志内容
            
        Returns:
            参数列表
        """
        if not self.param_prefix:
            return None
        
        escaped = re.escape(self.param_prefix)
        pattern = re.compile(rf"{escaped}\s*\[(.*?)\]", re.DOTALL)
        
        match = pattern.search(content)
        if not match:
            return None
        
        params_str = match.group(1)
        return self._parse_params(params_str)
    
    def _parse_params(self, params_str: str) -> List[str]:
        """
        解析参数字符串
        
        Args:
            params_str: 参数字符串
            
        Returns:
            参数列表
        """
        params = []
        current_param = ""
        in_quotes = False
        quote_char = None
        bracket_depth = 0
        
        for char in params_str:
            if char in ('"', "'"):
                if not in_quotes:
                    in_quotes = True
                    quote_char = char
                elif char == quote_char:
                    in_quotes = False
                    quote_char = None
                current_param += char
            
            elif char == '[':
                bracket_depth += 1
                current_param += char
            
            elif char == ']':
                bracket_depth -= 1
                current_param += char
            
            elif char == ',' and not in_quotes and bracket_depth == 0:
                param = current_param.strip()
                if param:
                    params.append(param)
                current_param = ""
            
            else:
                current_param += char
        
        param = current_param.strip()
        if param:
            params.append(param)
        
        return params
    
    def extract_from_text(self, text: str) -> List[ExtractedSQL]:
        """
        直接从文本中提取SQL（不经过前缀过滤）
        
        Args:
            text: 原始文本
            
        Returns:
            提取的SQL列表
        """
        results = []
        
        sql_blocks = self._find_sql_blocks(text)
        
        for i, (sql, start_pos) in enumerate(sql_blocks):
            sql = self._clean_sql(sql)
            
            if not sql:
                continue
            
            is_valid, error = self._validate_sql(sql)
            
            line_num = text[:start_pos].count('\n') + 1
            
            if is_valid:
                results.append(ExtractedSQL(
                    sql=sql,
                    line_number=line_num
                ))
        
        return results
    
    def _find_sql_blocks(self, text: str) -> List[Tuple[str, int]]:
        """
        在文本中查找SQL块
        
        Args:
            text: 原始文本
            
        Returns:
            (SQL内容, 起始位置)列表
        """
        blocks = []
        
        for match in self.sql_statement_pattern.finditer(text):
            start_pos = match.start()
            
            sql_start = self._find_sql_start(text, start_pos)
            
            sql_end = self._find_sql_end(text, match.end())
            
            sql_content = text[sql_start:sql_end].strip()
            
            if sql_content:
                blocks.append((sql_content, sql_start))
        
        return blocks
    
    def _find_sql_start(self, text: str, pos: int) -> int:
        """
        找到SQL语句的起始位置
        
        Args:
            text: 文本
            pos: 关键字位置
            
        Returns:
            起始位置
        """
        while pos > 0 and text[pos - 1] in ' \t':
            pos -= 1
        
        if pos > 0 and text[pos - 1] == '\n':
            return pos
        
        while pos > 0:
            if text[pos - 1] == '\n':
                break
            pos -= 1
        
        return pos
    
    def _find_sql_end(self, text: str, pos: int) -> int:
        """
        找到SQL语句的结束位置
        
        Args:
            text: 文本
            pos: 当前位置
            
        Returns:
            结束位置
        """
        in_quotes = False
        quote_char = None
        paren_depth = 0
        
        while pos < len(text):
            char = text[pos]
            
            if char in ('"', "'"):
                if not in_quotes:
                    in_quotes = True
                    quote_char = char
                elif char == quote_char:
                    in_quotes = False
                    quote_char = None
            
            elif char == '(' and not in_quotes:
                paren_depth += 1
            
            elif char == ')' and not in_quotes:
                paren_depth -= 1
            
            elif char == ';' and not in_quotes and paren_depth == 0:
                return pos + 1
            
            elif char == '\n' and not in_quotes and paren_depth == 0:
                next_pos = pos + 1
                while next_pos < len(text) and text[next_pos] in ' \t':
                    next_pos += 1
                
                if next_pos < len(text) and text[next_pos] == '\n':
                    return pos
                
                if next_pos < len(text):
                    next_line = text[next_pos:text.find('\n', next_pos) if '\n' in text[next_pos:] else len(text)]
                    if self.sql_statement_pattern.search(next_line):
                        return pos
            
            pos += 1
        
        return pos


def extract_sql(
    segments: List[FilteredSegment],
    sql_start_prefix: List[str] = None,
    sql_end_markers: List[str] = None,
    param_prefix: str = ":::"
) -> List[ExtractedSQL]:
    """
    便捷函数：提取SQL
    
    Args:
        segments: 过滤后的日志片段
        sql_start_prefix: SQL开始前缀
        sql_end_markers: SQL结束标识
        param_prefix: 参数前缀
        
    Returns:
        提取的SQL列表
    """
    extractor = SQLExtractor(
        sql_start_prefix=sql_start_prefix,
        sql_end_markers=sql_end_markers,
        param_prefix=param_prefix
    )
    return extractor.extract(segments)
