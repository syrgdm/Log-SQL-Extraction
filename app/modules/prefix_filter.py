"""
前缀过滤模块（核心重点）
功能：根据"匹配前缀集合"筛选日志片段，仅保留包含任一前缀的内容
大幅提高准确率并减少AI Token消耗
"""
from typing import List, Set


class PrefixFilter:
    """
    前缀过滤器
    执行流程：
        日志切片 → 匹配前缀集合过滤 → SQL提取
    """

    def __init__(self, prefixes_str: str = ""):
        """
        初始化过滤器
        Args:
            prefixes_str: 逗号分隔的前缀字符串，如 "Logic SQL:,Actual SQL:,:::"
        """
        self.prefixes = self._parse_prefixes(prefixes_str)
        self.enabled = len(self.prefixes) > 0

    def _parse_prefixes(self, prefixes_str: str) -> Set[str]:
        """解析逗号分隔的前缀字符串为集合"""
        if not prefixes_str or not prefixes_str.strip():
            return set()

        prefixes = set()
        for p in prefixes_str.split(','):
            cleaned = p.strip()
            if cleaned:
                prefixes.add(cleaned)

        return prefixes

    def update_prefixes(self, prefixes_str: str) -> None:
        """更新前缀集合"""
        self.prefixes = self._parse_prefixes(prefixes_str)
        self.enabled = len(self.prefixes) > 0

    def add_prefix(self, prefix: str) -> None:
        """添加单个前缀"""
        cleaned = prefix.strip()
        if cleaned:
            self.prefixes.add(cleaned)
            self.enabled = True

    def remove_prefix(self, prefix: str) -> None:
        """移除单个前缀"""
        cleaned = prefix.strip()
        if cleaned in self.prefixes:
            self.prefixes.remove(cleaned)
            self.enabled = len(self.prefixes) > 0

    def filter(self, log_slices: List[str]) -> List[str]:
        """
        过滤日志片段
        Args:
            log_slices: 日志切片列表
        Returns:
            过滤后的日志片段列表（仅保留包含任一前缀的片段）
        """
        if not self.enabled:
            return log_slices

        if not log_slices:
            return []

        filtered = []
        for slice_text in log_slices:
            if self._matches_any_prefix(slice_text):
                filtered.append(slice_text)

        return filtered

    def _matches_any_prefix(self, slice_text: str) -> bool:
        """检查单个片段是否包含任一匹配前缀"""
        slice_upper = slice_text.upper()
        for prefix in self.prefixes:
            if prefix.upper() in slice_upper:
                return True
        return False

    def get_prefixes_list(self) -> List[str]:
        """获取当前前缀列表"""
        return sorted(list(self.prefixes))

    def __repr__(self) -> str:
        return f"PrefixFilter(prefixes={list(self.prefixes)})"
