"""
SQL提取模块测试用例
测试SQL提取、多SQL分割、验证等功能
"""
import pytest
from backend.modules.sql_extractor import SQLExtractor, ExtractedSQL, extract_sql
from backend.modules.prefix_filter import FilteredSegment


class TestSQLExtractor:
    """SQL提取器测试类"""
    
    def setup_method(self):
        """每个测试方法前的初始化"""
        self.extractor = SQLExtractor(
            sql_start_prefix=["Logic SQL:", "Actual SQL:"],
            sql_end_markers=[";"],
            param_prefix=":::"
        )
    
    def test_extract_empty_segments(self):
        """测试空片段列表"""
        result = self.extractor.extract([])
        assert result == []
    
    def test_extract_single_sql(self):
        """测试单条SQL提取"""
        segment = FilteredSegment(
            content="Logic SQL: SELECT * FROM user",
            line_number=1,
            matched_prefix="Logic SQL:",
            sql_type="Logic"
        )
        
        result = self.extractor.extract([segment])
        
        assert len(result) == 1
        assert "SELECT" in result[0].sql
        assert result[0].sql_type == "Logic"
    
    def test_extract_multiple_sql(self):
        """测试多条SQL提取"""
        segments = [
            FilteredSegment(
                content="Logic SQL: SELECT * FROM user",
                line_number=1,
                matched_prefix="Logic SQL:",
                sql_type="Logic"
            ),
            FilteredSegment(
                content="Actual SQL: ds0 ::: SELECT * FROM user_0",
                line_number=2,
                matched_prefix="Actual SQL:",
                sql_type="Actual"
            )
        ]
        
        result = self.extractor.extract(segments)
        
        assert len(result) == 2
    
    def test_extract_sql_with_semicolon(self):
        """测试带分号的SQL"""
        segment = FilteredSegment(
            content="Logic SQL: SELECT * FROM user;",
            line_number=1,
            matched_prefix="Logic SQL:",
            sql_type="Logic"
        )
        
        result = self.extractor.extract([segment])
        
        assert len(result) == 1
        assert not result[0].sql.endswith(";")
    
    def test_extract_multiline_sql(self):
        """测试多行SQL"""
        segment = FilteredSegment(
            content="""Logic SQL: SELECT *
FROM user
WHERE id = ?
  AND status = 1""",
            line_number=1,
            matched_prefix="Logic SQL:",
            sql_type="Logic"
        )
        
        result = self.extractor.extract([segment])
        
        assert len(result) == 1
        assert "SELECT" in result[0].sql
        assert "FROM" in result[0].sql
        assert "WHERE" in result[0].sql
    
    def test_split_multi_sql(self):
        """测试多SQL分割"""
        content = "SELECT * FROM user; INSERT INTO log VALUES (1); DELETE FROM temp"
        
        sqls = self.extractor._split_multi_sql(content)
        
        assert len(sqls) == 3
    
    def test_split_sql_with_string_semicolon(self):
        """测试字符串中包含分号的SQL"""
        content = "SELECT * FROM user WHERE name = 'test;value'"
        
        sqls = self.extractor._split_multi_sql(content)
        
        assert len(sqls) == 1
        assert "test;value" in sqls[0]
    
    def test_clean_sql(self):
        """测试SQL清理"""
        sql = "  SELECT * FROM user;  "
        
        cleaned = self.extractor._clean_sql(sql)
        
        assert cleaned == "SELECT * FROM user"
    
    def test_validate_sql_valid(self):
        """测试有效SQL验证"""
        is_valid, error = self.extractor._validate_sql("SELECT * FROM user")
        
        assert is_valid is True
        assert error is None
    
    def test_validate_sql_invalid_json(self):
        """测试JSON内容验证"""
        is_valid, error = self.extractor._validate_sql('{"key": "value"}')
        
        assert is_valid is False
        assert "JSON" in error or "非SQL" in error
    
    def test_validate_sql_too_short(self):
        """测试过短SQL验证"""
        is_valid, error = self.extractor._validate_sql("SEL")
        
        assert is_valid is False
    
    def test_extract_params(self):
        """测试参数提取"""
        content = "Logic SQL: SELECT * FROM user WHERE id = ?\n::: [1, 'test']"
        
        params = self.extractor._extract_params(content)
        
        assert params is not None
        assert len(params) == 2
    
    def test_extract_from_text(self):
        """测试直接从文本提取"""
        text = "Some log content SELECT * FROM user WHERE id = 1; more content"
        
        result = self.extractor.extract_from_text(text)
        
        assert len(result) >= 1
        assert "SELECT" in result[0].sql
    
    def test_extract_with_params(self):
        """测试带参数的SQL提取"""
        segment = FilteredSegment(
            content="Logic SQL: SELECT * FROM user WHERE id = ?\n::: [1]",
            line_number=1,
            matched_prefix="Logic SQL:",
            sql_type="Logic",
            has_params=True
        )
        
        result = self.extractor.extract([segment])
        
        assert len(result) == 1
        assert result[0].params is not None


class TestExtractedSQL:
    """提取的SQL数据类测试"""
    
    def test_sql_creation(self):
        """测试SQL创建"""
        sql = ExtractedSQL(
            sql="SELECT * FROM user",
            line_number=1,
            sql_type="Logic",
            is_valid=True
        )
        
        assert sql.sql == "SELECT * FROM user"
        assert sql.sql_type == "Logic"
        assert sql.is_valid is True


class TestExtractSQLFunction:
    """便捷函数测试"""
    
    def test_extract_sql_basic(self):
        """测试基础提取"""
        segments = [
            FilteredSegment(
                content="Logic SQL: SELECT * FROM user",
                line_number=1,
                matched_prefix="Logic SQL:",
                sql_type="Logic"
            )
        ]
        
        result = extract_sql(segments)
        
        assert len(result) >= 1


class TestEdgeCases:
    """边界情况测试"""
    
    def setup_method(self):
        self.extractor = SQLExtractor(
            sql_start_prefix=["Logic SQL:", "Actual SQL:"],
            param_prefix=":::"
        )
    
    def test_empty_sql_content(self):
        """测试空SQL内容"""
        segment = FilteredSegment(
            content="Logic SQL:",
            line_number=1,
            matched_prefix="Logic SQL:",
            sql_type="Logic"
        )
        
        result = self.extractor.extract([segment])
        
        assert len(result) == 0
    
    def test_sql_with_nested_parentheses(self):
        """测试嵌套括号SQL"""
        content = "SELECT * FROM (SELECT * FROM (SELECT id FROM user) AS t1) AS t2"
        
        sqls = self.extractor._split_multi_sql(content)
        
        assert len(sqls) == 1
    
    def test_sql_with_string_quotes(self):
        """测试带引号字符串的SQL"""
        content = "INSERT INTO user VALUES ('O\\'Brien', \"test\\\"value\")"
        
        sqls = self.extractor._split_multi_sql(content)
        
        assert len(sqls) == 1
    
    def test_complex_where_clause(self):
        """测试复杂WHERE子句"""
        segment = FilteredSegment(
            content="""Logic SQL: SELECT * FROM user 
WHERE (id = ? OR name = ?) 
  AND status IN (?, ?, ?)
  AND created_at > ?""",
            line_number=1,
            matched_prefix="Logic SQL:",
            sql_type="Logic"
        )
        
        result = self.extractor.extract([segment])
        
        assert len(result) == 1
        assert "WHERE" in result[0].sql
    
    def test_sql_with_comments(self):
        """测试带注释的SQL"""
        segment = FilteredSegment(
            content="Logic SQL: SELECT * FROM user -- this is a comment",
            line_number=1,
            matched_prefix="Logic SQL:",
            sql_type="Logic"
        )
        
        result = self.extractor.extract([segment])
        
        assert len(result) == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
