"""
前缀过滤模块测试

测试匹配前缀集合过滤功能
"""

import pytest
from app.core.prefix_filter import PrefixFilter, SmartPrefixFilter
from app.core.log_parser import LogFragment


class TestPrefixFilter:
    """前缀过滤器测试类"""
    
    @pytest.fixture
    def filter(self):
        """创建过滤器实例"""
        return PrefixFilter(["Logic SQL:", "Actual SQL:"])
    
    def test_single_prefix_match(self, filter):
        """测试单前缀匹配"""
        fragment = LogFragment(0, "Logic SQL: SELECT * FROM users")
        results = filter.filter_fragments([fragment])
        assert len(results) == 1
        assert results[0].matched_prefix == "Logic SQL:"
    
    def test_multiple_prefix_match(self, filter):
        """测试多前缀匹配"""
        fragments = [
            LogFragment(0, "Logic SQL: SELECT 1"),
            LogFragment(1, "Actual SQL: SELECT 2"),
            LogFragment(2, "Other log message")
        ]
        results = filter.filter_fragments(fragments)
        assert len(results) == 2
    
    def test_no_match(self, filter):
        """测试无匹配情况"""
        fragment = LogFragment(0, "This is not a SQL log")
        results = filter.filter_fragments([fragment])
        assert len(results) == 0
    
    def test_case_insensitive_match(self, filter):
        """测试大小写不敏感匹配"""
        fragment = LogFragment(0, "logic sql: SELECT * FROM users")
        results = filter.filter_fragments([fragment])
        assert len(results) == 1
    
    def test_empty_prefix_list(self):
        """测试空前缀列表"""
        filter = PrefixFilter([])
        fragment = LogFragment(0, "Any content")
        results = filter.filter_fragments([fragment])
        assert len(results) == 0
    
    def test_filter_stream(self, filter):
        """测试流式过滤"""
        fragments = [
            LogFragment(0, "Logic SQL: SELECT 1"),
            LogFragment(1, "Other message"),
            LogFragment(2, "Actual SQL: SELECT 2")
        ]
        results = filter.filter_stream(fragments)
        assert len(results) == 2
        assert all(isinstance(f, LogFragment) for f in results)
    
    def test_get_match_statistics(self, filter):
        """测试统计信息"""
        fragments = [
            LogFragment(0, "Logic SQL: SELECT 1"),
            LogFragment(1, "Logic SQL: SELECT 2"),
            LogFragment(2, "Actual SQL: SELECT 3"),
            LogFragment(3, "Other message")
        ]
        stats = filter.get_match_statistics(fragments)
        assert stats["total_fragments"] == 4
        assert stats["matched_fragments"] == 3
        assert stats["match_rate"] == 75.0
        assert stats["prefix_distribution"]["Logic SQL:"] == 2
        assert stats["prefix_distribution"]["Actual SQL:"] == 1


class TestSmartPrefixFilter:
    """智能前缀过滤器测试类"""
    
    def test_auto_detect_enabled(self):
        """测试自动检测启用"""
        filter = SmartPrefixFilter(["Custom:"], auto_detect=True)
        # 应该包含常见前缀
        assert len(filter.match_prefixes) > 1
    
    def test_auto_detect_disabled(self):
        """测试自动检测禁用"""
        filter = SmartPrefixFilter(["Custom:"], auto_detect=False)
        assert filter.match_prefixes == ["Custom:"]
    
    def test_suggest_prefixes(self):
        """测试前缀建议"""
        filter = SmartPrefixFilter(auto_detect=True)
        sample = """2024-01-01 Logic SQL: SELECT * FROM users
2024-01-01 Actual SQL: ds0 ::: SELECT * FROM users"""
        suggestions = filter.suggest_prefixes(sample)
        assert len(suggestions) > 0
    
    def test_suggest_prefixes_no_sql(self):
        """测试无非SQL内容时的建议"""
        filter = SmartPrefixFilter(auto_detect=True)
        sample = "This is just a regular log message"
        suggestions = filter.suggest_prefixes(sample)
        assert len(suggestions) == 0
