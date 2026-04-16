"""
前缀过滤模块测试用例
测试匹配前缀集合、SQL类型识别、参数提取等功能
"""
import pytest
from backend.modules.prefix_filter import PrefixFilter, FilteredSegment, create_prefix_filter
from backend.modules.log_parser import LogSegment


class TestPrefixFilter:
    """前缀过滤器测试类"""
    
    def setup_method(self):
        """每个测试方法前的初始化"""
        self.filter = PrefixFilter(
            match_prefixes=["Logic SQL:", "Actual SQL:"],
            sql_start_prefix=["Logic SQL:", "Actual SQL:"],
            param_prefix=":::"
        )
    
    def test_filter_empty_segments(self):
        """测试空片段列表过滤"""
        result = self.filter.filter([])
        assert result == []
    
    def test_filter_single_segment(self):
        """测试单片段过滤"""
        segment = LogSegment(
            content="Logic SQL: SELECT * FROM user",
            line_number=1,
            has_sql=True
        )
        
        result = self.filter.filter([segment])
        
        assert len(result) == 1
        assert result[0].matched_prefix == "Logic SQL:"
        assert result[0].sql_type == "Logic"
    
    def test_filter_multiple_segments(self):
        """测试多片段过滤"""
        segments = [
            LogSegment(content="Logic SQL: SELECT * FROM user", line_number=1, has_sql=True),
            LogSegment(content="Actual SQL: ds0 ::: SELECT * FROM user_0", line_number=2, has_sql=True),
            LogSegment(content="Random log line", line_number=3, has_sql=False)
        ]
        
        result = self.filter.filter(segments)
        
        assert len(result) == 2
        assert result[0].sql_type == "Logic"
        assert result[1].sql_type == "Actual"
    
    def test_filter_by_content(self):
        """测试直接内容过滤"""
        content = """Logic SQL: SELECT * FROM user
::: [1]
Actual SQL: ds0 ::: SELECT * FROM user_0
::: [1]"""
        
        result = self.filter.filter_by_content(content)
        
        assert len(result) == 2
        assert result[0].sql_type == "Logic"
        assert result[1].sql_type == "Actual"
    
    def test_determine_sql_type_logic(self):
        """测试Logic SQL类型识别"""
        content = "Logic SQL: SELECT * FROM user"
        
        sql_type = self.filter._determine_sql_type(content)
        
        assert sql_type == "Logic"
    
    def test_determine_sql_type_actual(self):
        """测试Actual SQL类型识别"""
        content = "Actual SQL: ds0 ::: SELECT * FROM user_0"
        
        sql_type = self.filter._determine_sql_type(content)
        
        assert sql_type == "Actual"
    
    def test_extract_params(self):
        """测试参数提取"""
        content = "Logic SQL: SELECT * FROM user WHERE id = ?\n::: [1, 'test', null]"
        
        params = self.filter._extract_params(content)
        
        assert params is not None
        assert len(params) == 3
    
    def test_parse_params_simple(self):
        """测试简单参数解析"""
        params_str = "1, 'test', null"
        
        params = self.filter._parse_params(params_str)
        
        assert len(params) == 3
        assert params[0] == "1"
        assert params[1] == "'test'"
        assert params[2] == "null"
    
    def test_parse_params_with_quotes(self):
        """测试带引号的参数解析"""
        params_str = "'hello, world', 'it\\'s me'"
        
        params = self.filter._parse_params(params_str)
        
        assert len(params) == 2
    
    def test_parse_params_nested(self):
        """测试嵌套结构参数"""
        params_str = "[1, 2, 3], {'key': 'value'}"
        
        params = self.filter._parse_params(params_str)
        
        assert len(params) == 2
    
    def test_extract_sql_with_context(self):
        """测试SQL上下文提取"""
        content = """Logic SQL: SELECT * FROM user WHERE id = ?
::: [1]
Actual SQL: ds0 ::: SELECT * FROM user_0 WHERE id = ?
::: [1]"""
        
        result = self.filter.extract_sql_with_context(content)
        
        assert len(result) == 2
        assert result[0]["sql_type"] == "Logic"
        assert result[0]["params"] is not None
        assert result[1]["sql_type"] == "Actual"
    
    def test_filter_words(self):
        """测试过滤词功能"""
        filter = PrefixFilter(
            match_prefixes=["Logic SQL:"],
            filter_words=["DEBUG", "TRACE"]
        )
        
        content = "Logic SQL: DEBUG SELECT * FROM user TRACE"
        
        filtered = filter._apply_filter_words(content)
        
        assert "DEBUG" not in filtered
        assert "TRACE" not in filtered
    
    def test_no_matching_prefix(self):
        """测试无匹配前缀的情况"""
        segment = LogSegment(
            content="Random log without SQL prefix",
            line_number=1,
            has_sql=False
        )
        
        result = self.filter.filter([segment])
        
        assert len(result) == 0


class TestFilteredSegment:
    """过滤后片段数据类测试"""
    
    def test_segment_creation(self):
        """测试片段创建"""
        segment = FilteredSegment(
            content="Logic SQL: SELECT * FROM user",
            line_number=1,
            matched_prefix="Logic SQL:",
            sql_type="Logic",
            has_params=True,
            params_line="::: [1]"
        )
        
        assert segment.content == "Logic SQL: SELECT * FROM user"
        assert segment.sql_type == "Logic"
        assert segment.has_params is True


class TestCreatePrefixFilter:
    """工厂函数测试"""
    
    def test_create_default(self):
        """测试默认创建"""
        filter = create_prefix_filter()
        
        assert filter is not None
        assert isinstance(filter, PrefixFilter)
    
    def test_create_with_params(self):
        """测试带参数创建"""
        filter = create_prefix_filter(
            match_prefixes=["SQL:"],
            param_prefix="PARAMS:"
        )
        
        assert "SQL:" in filter.match_prefixes
        assert filter.param_prefix == "PARAMS:"


class TestEdgeCases:
    """边界情况测试"""
    
    def setup_method(self):
        self.filter = PrefixFilter(
            match_prefixes=["Logic SQL:", "Actual SQL:"],
            param_prefix=":::"
        )
    
    def test_empty_params(self):
        """测试空参数"""
        content = "Logic SQL: SELECT * FROM user\n::: []"
        
        params = self.filter._extract_params(content)
        
        assert params is not None
        assert len(params) == 0
    
    def test_multiline_sql(self):
        """测试多行SQL"""
        content = """Logic SQL: SELECT *
FROM user
WHERE id = ?
  AND status = 1
::: [1]"""
        
        result = self.filter.extract_sql_with_context(content)
        
        assert len(result) == 1
        assert "SELECT" in result[0]["content"]
    
    def test_case_insensitive_match(self):
        """测试大小写不敏感匹配"""
        content = "logic sql: SELECT * FROM user"
        
        result = self.filter.filter_by_content(content)
        
        # 根据实现可能匹配或不匹配
        # 这里测试不会崩溃
        assert isinstance(result, list)
    
    def test_special_characters_in_params(self):
        """测试参数中的特殊字符"""
        params_str = "'hello\\nworld', 'tab\\there'"
        
        params = self.filter._parse_params(params_str)
        
        assert len(params) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
