"""
日志切片模块
负责将原始日志内容按照不同策略切分为独立的日志片段
"""
import re
from typing import List, Tuple, Optional
from dataclasses import dataclass
from backend.config import SHARDINGSPHERE_PATTERNS


@dataclass
class LogSegment:
    """
    日志片段数据类
    存储单个日志片段的内容和元信息
    """
    content: str
    line_number: int
    original_line: str = ""
    has_sql: bool = False
    segment_type: str = "normal"


class LogParser:
    """
    日志切片器
    按照优先级策略对日志进行切片处理：
    1. 按换行分割
    2. 按时间戳正则切分
    3. 按前缀集合切分
    """
    
    TIMESTAMP_PATTERN = re.compile(
        r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[.,]\d+"
    )
    
    MULTI_LINE_TIMESTAMP = re.compile(
        r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[.,]\d+"
    )
    
    def __init__(self, match_prefixes: List[str] = None):
        """
        初始化日志切片器
        
        Args:
            match_prefixes: 匹配前缀集合，用于按前缀切分
        """
        self.match_prefixes = match_prefixes or []
        self._compile_prefix_patterns()
    
    def _compile_prefix_patterns(self):
        """
        编译前缀正则模式
        提前编译以提高性能
        """
        self.prefix_patterns = []
        for prefix in self.match_prefixes:
            escaped = re.escape(prefix)
            self.prefix_patterns.append(re.compile(escaped, re.IGNORECASE))
    
    def parse(self, log_content: str) -> List[LogSegment]:
        """
        解析日志内容，返回日志片段列表
        
        Args:
            log_content: 原始日志内容
            
        Returns:
            日志片段列表
        """
        if not log_content or not log_content.strip():
            return []
        
        has_newlines = "\n" in log_content
        
        if has_newlines:
            return self._parse_by_newline(log_content)
        
        has_timestamps = bool(self.MULTI_LINE_TIMESTAMP.search(log_content))
        
        if has_timestamps:
            return self._parse_by_timestamp(log_content)
        
        if self.match_prefixes:
            return self._parse_by_prefix(log_content)
        
        return [LogSegment(
            content=log_content.strip(),
            line_number=1,
            has_sql=self._check_sql_content(log_content)
        )]
    
    def _parse_by_newline(self, log_content: str) -> List[LogSegment]:
        """
        按换行符切分日志
        
        Args:
            log_content: 原始日志内容
            
        Returns:
            日志片段列表
        """
        segments = []
        lines = log_content.split("\n")
        
        current_segment_lines = []
        segment_start_line = 1
        
        for i, line in enumerate(lines, start=1):
            is_new_log_start = self._is_new_log_start(line)
            
            if is_new_log_start and current_segment_lines:
                segment_content = "\n".join(current_segment_lines)
                segments.append(LogSegment(
                    content=segment_content,
                    line_number=segment_start_line,
                    has_sql=self._check_sql_content(segment_content)
                ))
                current_segment_lines = []
                segment_start_line = i
            
            current_segment_lines.append(line)
        
        if current_segment_lines:
            segment_content = "\n".join(current_segment_lines)
            segments.append(LogSegment(
                content=segment_content,
                line_number=segment_start_line,
                has_sql=self._check_sql_content(segment_content)
            ))
        
        return segments
    
    def _parse_by_timestamp(self, log_content: str) -> List[LogSegment]:
        """
        按时间戳正则切分日志
        
        Args:
            log_content: 原始日志内容
            
        Returns:
            日志片段列表
        """
        segments = []
        
        matches = list(self.MULTI_LINE_TIMESTAMP.finditer(log_content))
        
        if not matches:
            return [LogSegment(
                content=log_content.strip(),
                line_number=1,
                has_sql=self._check_sql_content(log_content)
            )]
        
        for i, match in enumerate(matches):
            start_pos = match.start()
            end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(log_content)
            
            segment_content = log_content[start_pos:end_pos].strip()
            
            if segment_content:
                segments.append(LogSegment(
                    content=segment_content,
                    line_number=i + 1,
                    has_sql=self._check_sql_content(segment_content)
                ))
        
        return segments
    
    def _parse_by_prefix(self, log_content: str) -> List[LogSegment]:
        """
        按前缀集合切分日志
        
        Args:
            log_content: 原始日志内容
            
        Returns:
            日志片段列表
        """
        segments = []
        
        positions = []
        for pattern in self.prefix_patterns:
            for match in pattern.finditer(log_content):
                positions.append(match.start())
        
        if not positions:
            return [LogSegment(
                content=log_content.strip(),
                line_number=1,
                has_sql=self._check_sql_content(log_content)
            )]
        
        positions = sorted(set(positions))
        
        for i, pos in enumerate(positions):
            end_pos = positions[i + 1] if i + 1 < len(positions) else len(log_content)
            
            segment_content = log_content[pos:end_pos].strip()
            
            if segment_content:
                segments.append(LogSegment(
                    content=segment_content,
                    line_number=i + 1,
                    has_sql=True,
                    segment_type="sql_related"
                ))
        
        return segments
    
    def _is_new_log_start(self, line: str) -> bool:
        """
        判断是否为新日志条目的开始
        
        Args:
            line: 日志行内容
            
        Returns:
            是否为新日志开始
        """
        stripped = line.strip()
        
        if not stripped:
            return False
        
        if self.TIMESTAMP_PATTERN.match(stripped):
            return True
        
        for prefix in self.match_prefixes:
            if stripped.startswith(prefix):
                return True
        
        return False
    
    def _check_sql_content(self, content: str) -> bool:
        """
        检查内容是否包含SQL
        
        Args:
            content: 日志内容
            
        Returns:
            是否包含SQL
        """
        sql_keywords = [
            "SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER",
            "DROP", "TRUNCATE", "MERGE", "WITH"
        ]
        
        content_upper = content.upper()
        return any(keyword in content_upper for keyword in sql_keywords)
    
    def parse_streaming(self, log_content: str, chunk_size: int = 65536) -> List[LogSegment]:
        """
        流式解析大日志内容
        
        Args:
            log_content: 原始日志内容
            chunk_size: 分块大小（字节）
            
        Returns:
            日志片段列表
        """
        if len(log_content) <= chunk_size:
            return self.parse(log_content)
        
        all_segments = []
        offset = 0
        chunk_number = 0
        
        while offset < len(log_content):
            end_offset = min(offset + chunk_size, len(log_content))
            
            safe_end = self._find_safe_split_point(log_content, end_offset)
            
            chunk = log_content[offset:safe_end]
            
            if chunk.strip():
                segments = self.parse(chunk)
                for seg in segments:
                    seg.line_number += chunk_number
                all_segments.extend(segments)
            
            offset = safe_end
            chunk_number += 1
        
        return all_segments
    
    def _find_safe_split_point(self, content: str, suggested_pos: int) -> int:
        """
        找到安全的分割点，避免在SQL语句中间切分
        
        Args:
            content: 日志内容
            suggested_pos: 建议的分割位置
            
        Returns:
            安全的分割位置
        """
        if suggested_pos >= len(content):
            return len(content)
        
        newline_pos = content.rfind("\n", 0, suggested_pos)
        
        if newline_pos > 0:
            return newline_pos + 1
        
        return suggested_pos


def parse_log(log_content: str, match_prefixes: List[str] = None, 
              chunk_size: int = None) -> List[LogSegment]:
    """
    便捷函数：解析日志内容
    
    Args:
        log_content: 原始日志内容
        match_prefixes: 匹配前缀集合
        chunk_size: 分块大小（用于大文件）
        
    Returns:
        日志片段列表
    """
    parser = LogParser(match_prefixes)
    
    if chunk_size and len(log_content) > chunk_size:
        return parser.parse_streaming(log_content, chunk_size)
    
    return parser.parse(log_content)
