"""
日志切片模块
优先级策略：
1. 按换行符分割
2. 若无有效换行，按时间戳正则分割
3. 若仍无法识别，按前缀集合切分
"""
import re
from typing import List, Optional


class LogParser:
    """日志解析器 - 负责将原始日志切分为独立片段"""

    # 常用时间戳正则模式
    TIMESTAMP_PATTERNS = [
        r'\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:[.,]\d{3})?',
        r'\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2}',
        r'\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\]',
        r'\d{2}:\d{2}:\d{2}(?:[.,]\d{3})?',
    ]

    def __init__(self):
        self.timestamp_regex = re.compile('|'.join(f'({p})' for p in self.TIMESTAMP_PATTERNS))

    def parse(self, log_content: str, prefixes: Optional[List[str]] = None) -> List[str]:
        """
        主入口：将日志内容切分为片段列表
        Args:
            log_content: 原始日志文本
            prefixes: 匹配前缀集合（用于第3优先级切分）
        Returns:
            切分后的日志片段列表
        """
        if not log_content or not log_content.strip():
            return []

        # 第1优先级：按换行分割
        slices = self._split_by_newline(log_content)
        if self._is_valid_slices(slices):
            return self._clean_slices(slices)

        # 第2优先级：按时间戳正则切分
        slices = self._split_by_timestamp(log_content)
        if self._is_valid_slices(slices):
            return self._clean_slices(slices)

        # 第3优先级：按前缀集合切分
        if prefixes:
            slices = self._split_by_prefixes(log_content, prefixes)
            return self._clean_slices(slices)

        # 兜底：返回整个文本作为单个片段
        return [log_content.strip()]

    def _split_by_newline(self, content: str) -> List[str]:
        """按换行符分割"""
        return [line for line in content.split('\n') if line.strip()]

    def _split_by_timestamp(self, content: str) -> List[str]:
        """按时间戳位置分割日志"""
        matches = list(self.timestamp_regex.finditer(content))
        if len(matches) <= 1:
            return []

        slices = []
        for i in range(len(matches)):
            start = matches[i].start()
            end = matches[i + 1].start() if i < len(matches) - 1 else len(content)
            slices.append(content[start:end])

        return slices

    def _split_by_prefixes(self, content: str, prefixes: List[str]) -> List[str]:
        """按前缀集合中的任意前缀出现位置分割"""
        escaped_prefixes = [re.escape(p) for p in prefixes if p.strip()]
        if not escaped_prefixes:
            return [content]

        pattern = re.compile('|'.join(f'({p})' for p in escaped_prefixes))
        matches = list(pattern.finditer(content))

        if len(matches) <= 1:
            return [content]

        slices = []
        for i in range(len(matches)):
            start = matches[i].start()
            end = matches[i + 1].start() if i < len(matches) - 1 else len(content)
            slices.append(content[start:end])

        return slices

    def _is_valid_slices(self, slices: List[str]) -> bool:
        """判断切片是否有效（需要有一定数量的有效切片）"""
        if not slices:
            return False
        valid_count = sum(1 for s in slices if len(s.strip()) > 10)
        return valid_count >= 1

    def _clean_slices(self, slices: List[str]) -> List[str]:
        """清理空切片和去除首尾空白"""
        return [s.strip() for s in slices if s.strip()]
