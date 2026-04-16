"""
前缀过滤模块
负责根据配置的前缀集合筛选日志片段
"""
import re
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from backend.modules.log_parser import LogSegment


@dataclass
class FilteredSegment:
    """
    过滤后的日志片段
    包含原始片段和提取的信息
    """
    content: str
    line_number: int
    matched_prefix: str
    sql_type: Optional[str] = None
    has_params: bool = False
    params_line: Optional[str] = None


class PrefixFilter:
    """
    前缀过滤器
    根据配置的前缀集合筛选日志片段，识别SQL类型和参数
    """
    
    def __init__(
        self,
        match_prefixes: List[str] = None,
        sql_start_prefix: List[str] = None,
        param_prefix: str = ":::",
        filter_words: List[str] = None
    ):
        """
        初始化前缀过滤器
        
        Args:
            match_prefixes: 匹配前缀集合（用于筛选日志片段）
            sql_start_prefix: SQL开始前缀（用于识别SQL类型）
            param_prefix: 参数前缀
            filter_words: 冗余过滤词
        """
        self.match_prefixes = match_prefixes or ["Logic SQL:", "Actual SQL:"]
        self.sql_start_prefix = sql_start_prefix or ["Logic SQL:", "Actual SQL:"]
        self.param_prefix = param_prefix
        self.filter_words = filter_words or []
        
        self._compile_patterns()
    
    def _compile_patterns(self):
        """
        编译正则模式
        提前编译以提高匹配性能
        """
        self.match_patterns = []
        for prefix in self.match_prefixes:
            escaped = re.escape(prefix)
            self.match_patterns.append((prefix, re.compile(escaped, re.IGNORECASE)))
        
        self.sql_start_patterns = []
        for prefix in self.sql_start_prefix:
            escaped = re.escape(prefix)
            self.sql_start_patterns.append((prefix, re.compile(escaped, re.IGNORECASE)))
        
        if self.param_prefix:
            escaped_param = re.escape(self.param_prefix)
            self.param_pattern = re.compile(
                rf"{escaped_param}\s*\[(.*?)\]",
                re.DOTALL
            )
        else:
            self.param_pattern = None
        
        self.filter_patterns = []
        for word in self.filter_words:
            escaped = re.escape(word)
            self.filter_patterns.append(re.compile(escaped, re.IGNORECASE))
    
    def filter(self, segments: List[LogSegment]) -> List[FilteredSegment]:
        """
        过滤日志片段，返回包含匹配前缀的片段
        
        Args:
            segments: 日志片段列表
            
        Returns:
            过滤后的片段列表
        """
        filtered = []
        
        for segment in segments:
            match_result = self._match_segment(segment)
            
            if match_result:
                filtered.append(match_result)
        
        return filtered
    
    def _match_segment(self, segment: LogSegment) -> Optional[FilteredSegment]:
        """
        匹配单个日志片段
        
        Args:
            segment: 日志片段
            
        Returns:
            过滤后的片段，如果不匹配则返回None
        """
        content = segment.content
        
        matched_prefix = None
        for prefix, pattern in self.match_patterns:
            if pattern.search(content):
                matched_prefix = prefix
                break
        
        if not matched_prefix:
            return None
        
        sql_type = self._determine_sql_type(content)
        
        params_line = None
        has_params = False
        if self.param_pattern:
            param_match = self.param_pattern.search(content)
            if param_match:
                has_params = True
                params_line = param_match.group(0)
        
        filtered_content = self._apply_filter_words(content)
        
        return FilteredSegment(
            content=filtered_content,
            line_number=segment.line_number,
            matched_prefix=matched_prefix,
            sql_type=sql_type,
            has_params=has_params,
            params_line=params_line
        )
    
    def _determine_sql_type(self, content: str) -> Optional[str]:
        """
        确定SQL类型（Logic/Actual）
        
        Args:
            content: 日志内容
            
        Returns:
            SQL类型字符串
        """
        for prefix, pattern in self.sql_start_patterns:
            if pattern.search(content):
                if "logic" in prefix.lower():
                    return "Logic"
                elif "actual" in prefix.lower():
                    return "Actual"
                else:
                    return prefix.replace(":", "").strip()
        
        return None
    
    def _apply_filter_words(self, content: str) -> str:
        """
        应用过滤词，移除冗余内容
        
        Args:
            content: 原始内容
            
        Returns:
            过滤后的内容
        """
        result = content
        for pattern in self.filter_patterns:
            result = pattern.sub("", result)
        return result
    
    def filter_by_content(self, content: str) -> List[FilteredSegment]:
        """
        直接过滤原始内容（不经过切片）
        
        Args:
            content: 原始日志内容
            
        Returns:
            过滤后的片段列表
        """
        segments = []
        
        positions = []
        for prefix, pattern in self.match_patterns:
            for match in pattern.finditer(content):
                positions.append((match.start(), prefix))
        
        if not positions:
            return []
        
        positions.sort(key=lambda x: x[0])
        
        for i, (pos, prefix) in enumerate(positions):
            end_pos = positions[i + 1][0] if i + 1 < len(positions) else len(content)
            
            segment_content = content[pos:end_pos].strip()
            
            if segment_content:
                sql_type = self._determine_sql_type(segment_content)
                
                params_line = None
                has_params = False
                if self.param_pattern:
                    param_match = self.param_pattern.search(segment_content)
                    if param_match:
                        has_params = True
                        params_line = param_match.group(0)
                
                filtered_content = self._apply_filter_words(segment_content)
                
                segments.append(FilteredSegment(
                    content=filtered_content,
                    line_number=i + 1,
                    matched_prefix=prefix,
                    sql_type=sql_type,
                    has_params=has_params,
                    params_line=params_line
                ))
        
        return segments
    
    def extract_sql_with_context(
        self, 
        content: str
    ) -> List[Dict[str, Any]]:
        """
        提取SQL及其上下文信息
        
        Args:
            content: 日志内容
            
        Returns:
            包含SQL和上下文信息的字典列表
        """
        results = []
        
        filtered_segments = self.filter_by_content(content)
        
        for seg in filtered_segments:
            sql_content = self._extract_sql_from_segment(seg.content)
            
            params = None
            if seg.has_params and seg.params_line:
                params = self._parse_params(seg.params_line)
            
            results.append({
                "content": sql_content,
                "line_number": seg.line_number,
                "sql_type": seg.sql_type,
                "matched_prefix": seg.matched_prefix,
                "params": params,
                "has_params": seg.has_params
            })
        
        return results
    
    def _extract_sql_from_segment(self, content: str) -> str:
        """
        从片段中提取SQL内容
        
        Args:
            content: 片段内容
            
        Returns:
            SQL内容
        """
        lines = content.split("\n")
        sql_lines = []
        capturing = False
        
        for line in lines:
            stripped = line.strip()
            
            is_prefix_line = any(
                stripped.upper().startswith(p.upper())
                for p in self.sql_start_prefix
            )
            
            if is_prefix_line:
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
                
                if stripped and not self._is_metadata_line(stripped):
                    sql_lines.append(stripped)
        
        return " ".join(sql_lines)
    
    def _is_metadata_line(self, line: str) -> bool:
        """
        判断是否为元数据行（非SQL内容）
        
        Args:
            line: 日志行
            
        Returns:
            是否为元数据行
        """
        metadata_patterns = [
            r"^\d{4}-\d{2}-\d{2}",
            r"^\[.*?\]",
            r"^(INFO|DEBUG|WARN|ERROR|TRACE)",
        ]
        
        for pattern in metadata_patterns:
            if re.match(pattern, line):
                return True
        
        return False
    
    def _parse_params(self, params_line: str) -> List[str]:
        """
        解析参数行，提取参数列表
        
        Args:
            params_line: 参数行内容
            
        Returns:
            参数列表
        """
        if not self.param_pattern:
            return []
        
        match = self.param_pattern.search(params_line)
        if not match:
            return []
        
        params_str = match.group(1)
        
        params = self._split_params(params_str)
        
        return params
    
    def _split_params(self, params_str: str) -> List[str]:
        """
        智能分割参数字符串
        处理嵌套引号和逗号
        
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
            if char in ('"', "'") and bracket_depth == 0:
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


def create_prefix_filter(
    match_prefixes: List[str] = None,
    sql_start_prefix: List[str] = None,
    param_prefix: str = ":::",
    filter_words: List[str] = None
) -> PrefixFilter:
    """
    工厂函数：创建前缀过滤器
    
    Args:
        match_prefixes: 匹配前缀集合
        sql_start_prefix: SQL开始前缀
        param_prefix: 参数前缀
        filter_words: 冗余过滤词
        
    Returns:
        PrefixFilter实例
    """
    return PrefixFilter(
        match_prefixes=match_prefixes,
        sql_start_prefix=sql_start_prefix,
        param_prefix=param_prefix,
        filter_words=filter_words
    )
