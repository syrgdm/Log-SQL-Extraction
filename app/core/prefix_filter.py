"""
前缀过滤模块

实现匹配前缀集合过滤功能，用于筛选包含SQL的日志片段
"""

import re
from typing import List, Set
from dataclasses import dataclass

from app.core.log_parser import LogFragment


@dataclass
class FilterResult:
    """过滤结果数据类"""
    fragment: LogFragment
    matched_prefix: str
    is_match: bool


class PrefixFilter:
    """前缀过滤器类
    
    核心功能：根据匹配前缀集合筛选日志片段
    
    工作原理：
    1. 接收用户配置的匹配前缀集合（如 ["Logic SQL:", "Actual SQL:"]）
    2. 对每个日志片段进行检查，判断是否包含任一前缀
    3. 仅保留匹配的片段，丢弃不相关的日志行
    """
    
    def __init__(self, match_prefixes: List[str]):
        """初始化前缀过滤器
        
        Args:
            match_prefixes: 匹配前缀集合，多个前缀用列表表示
        """
        self.match_prefixes = [p.strip() for p in match_prefixes if p.strip()]
        self._compile_patterns()
    
    def _compile_patterns(self):
        """编译前缀匹配正则表达式
        
        将前缀列表编译为正则表达式模式，提高匹配效率
        """
        self.patterns = []
        
        for prefix in self.match_prefixes:
            # 转义特殊字符，确保前缀作为字面量匹配
            escaped = re.escape(prefix)
            # 编译为正则，支持在任意位置匹配
            pattern = re.compile(escaped, re.IGNORECASE)
            self.patterns.append((prefix, pattern))
    
    def filter_fragments(self, fragments: List[LogFragment]) -> List[FilterResult]:
        """过滤日志片段列表
        
        仅保留包含任一匹配前缀的片段
        
        Args:
            fragments: 原始日志片段列表
            
        Returns:
            过滤后的结果列表（包含匹配信息）
        """
        results = []
        
        for fragment in fragments:
            matched_prefix = self._check_match(fragment.content)
            
            if matched_prefix:
                results.append(FilterResult(
                    fragment=fragment,
                    matched_prefix=matched_prefix,
                    is_match=True
                ))
        
        return results
    
    def _check_match(self, text: str) -> str:
        """检查文本是否包含任一匹配前缀
        
        Args:
            text: 待检查的文本
            
        Returns:
            匹配到的前缀字符串，未匹配返回空字符串
        """
        if not text:
            return ""
        
        for prefix, pattern in self.patterns:
            if pattern.search(text):
                return prefix
        
        return ""
    
    def filter_stream(self, fragments: List[LogFragment]) -> List[LogFragment]:
        """流式过滤，仅返回匹配的片段
        
        简化版本，直接返回匹配的LogFragment列表
        
        Args:
            fragments: 原始日志片段列表
            
        Returns:
            过滤后的LogFragment列表
        """
        results = self.filter_fragments(fragments)
        return [r.fragment for r in results]
    
    def get_match_statistics(self, fragments: List[LogFragment]) -> dict:
        """获取匹配统计信息
        
        用于调试和分析过滤效果
        
        Args:
            fragments: 原始日志片段列表
            
        Returns:
            统计信息字典
        """
        total = len(fragments)
        matched = 0
        prefix_counts = {prefix: 0 for prefix in self.match_prefixes}
        
        for fragment in fragments:
            matched_prefix = self._check_match(fragment.content)
            if matched_prefix:
                matched += 1
                prefix_counts[matched_prefix] = prefix_counts.get(matched_prefix, 0) + 1
        
        return {
            "total_fragments": total,
            "matched_fragments": matched,
            "match_rate": round(matched / total * 100, 2) if total > 0 else 0,
            "prefix_distribution": prefix_counts
        }


class SmartPrefixFilter(PrefixFilter):
    """智能前缀过滤器
    
    在基础前缀过滤之上，增加智能识别功能：
    1. 自动识别常见的SQL日志前缀
    2. 支持模糊匹配
    3. 提供前缀建议
    """
    
    # 常见SQL日志前缀库
    COMMON_SQL_PREFIXES = [
        "Logic SQL:",
        "Actual SQL:",
        "SQL:",
        "Executing SQL:",
        "Query:",
        "Statement:",
        "JDBC SQL:",
        "Hibernate:",
        "MyBatis:",
        "Preparing:",
        "Parameters:",
    ]
    
    def __init__(self, match_prefixes: List[str] = None, auto_detect: bool = True):
        """初始化智能前缀过滤器
        
        Args:
            match_prefixes: 用户指定的前缀集合
            auto_detect: 是否启用自动检测
        """
        self.auto_detect = auto_detect
        
        if auto_detect and match_prefixes:
            # 合并用户前缀和常见前缀
            combined = list(set(match_prefixes + self.COMMON_SQL_PREFIXES))
        elif auto_detect and not match_prefixes:
            combined = self.COMMON_SQL_PREFIXES
        else:
            combined = match_prefixes or []
        
        super().__init__(combined)
    
    def suggest_prefixes(self, sample_text: str) -> List[str]:
        """根据样本文本建议可能的前缀
        
        分析样本文本，识别潜在的SQL前缀
        
        Args:
            sample_text: 样本文本
            
        Returns:
            建议的前缀列表
        """
        suggestions = []
        lines = sample_text.split('\n')
        
        for line in lines[:20]:  # 只分析前20行
            line = line.strip()
            # 查找包含SQL关键词的行
            if any(keyword in line.upper() for keyword in ['SELECT', 'INSERT', 'UPDATE', 'DELETE']):
                # 尝试提取前缀
                for keyword in ['SQL:', 'Query:', 'Statement:', 'Executing', 'Logic SQL:', 'Actual SQL:']:
                    if keyword in line:
                        idx = line.find(keyword)
                        if idx > 0:
                            prefix = line[:idx + len(keyword)].strip()
                            if prefix and prefix not in suggestions:
                                suggestions.append(prefix)
        
        return suggestions
