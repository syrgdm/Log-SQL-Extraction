"""
日志解析模块测试用例
测试日志切片、时间戳识别、前缀切分等功能
"""
import pytest
from backend.modules.log_parser import LogParser, LogSegment, parse_log


class TestLogParser:
    """日志解析器测试类"""
    
    def setup_method(self):
        """每个测试方法前的初始化"""
        self.parser = LogParser(match_prefixes=["Logic SQL:", "Actual SQL:"])
    
    def test_parse_empty_content(self):
        """测试空内容解析"""
        result = self.parser.parse("")
        assert result == []
        
        result = self.parser.parse("   ")
        assert result == []
    
    def test_parse_single_line(self):
        """测试单行日志解析"""
        log = "Logic SQL: SELECT * FROM user"
        result = self.parser.parse(log)
        
        assert len(result) == 1
        assert result[0].content == log
        assert result[0].has_sql is True
    
    def test_parse_by_newline(self):
        """测试按换行符切分"""
        log = """Logic SQL: SELECT * FROM user
Actual SQL: SELECT * FROM user_0
Logic SQL: INSERT INTO orders VALUES (?)"""
        
        result = self.parser.parse(log)
        
        assert len(result) >= 1
        assert all(seg.has_sql for seg in result)
    
    def test_parse_by_timestamp(self):
        """测试按时间戳切分"""
        log = """2024-01-15 10:30:45.123 Logic SQL: SELECT * FROM user
2024-01-15 10:30:46.456 Logic SQL: INSERT INTO orders VALUES (?)"""
        
        result = self.parser.parse(log)
        
        assert len(result) >= 1
    
    def test_parse_multiline_sql(self):
        """测试跨行SQL解析"""
        log = """Logic SQL: SELECT *
FROM user
WHERE id = ?
  AND status = 1"""
        
        result = self.parser.parse(log)
        
        assert len(result) >= 1
        assert "SELECT" in result[0].content
    
    def test_parse_with_prefixes(self):
        """测试带前缀的日志解析"""
        log = """Some random log line
Logic SQL: SELECT * FROM user
Another random line
Actual SQL: ds0 ::: SELECT * FROM user_0"""
        
        result = self.parser.parse(log)
        
        assert len(result) >= 1
    
    def test_check_sql_content(self):
        """测试SQL内容检测"""
        assert self.parser._check_sql_content("SELECT * FROM user") is True
        assert self.parser._check_sql_content("INSERT INTO t VALUES (1)") is True
        assert self.parser._check_sql_content("UPDATE user SET name = 'test'") is True
        assert self.parser._check_sql_content("DELETE FROM user") is True
        assert self.parser._check_sql_content("Just a log message") is False
    
    def test_parse_streaming(self):
        """测试流式解析大内容"""
        log = "Logic SQL: SELECT * FROM user\n" * 1000
        
        result = self.parser.parse_streaming(log, chunk_size=1024)
        
        assert len(result) >= 1
    
    def test_find_safe_split_point(self):
        """测试安全分割点查找"""
        content = "Logic SQL: SELECT * FROM user\nActual SQL: SELECT * FROM user_0"
        
        point = self.parser._find_safe_split_point(content, 30)
        
        assert point <= len(content)
        assert content[point - 1] == '\n' or point == len(content)


class TestLogSegment:
    """日志片段数据类测试"""
    
    def test_segment_creation(self):
        """测试片段创建"""
        segment = LogSegment(
            content="Logic SQL: SELECT * FROM user",
            line_number=1,
            has_sql=True
        )
        
        assert segment.content == "Logic SQL: SELECT * FROM user"
        assert segment.line_number == 1
        assert segment.has_sql is True
        assert segment.segment_type == "normal"


class TestParseLogFunction:
    """便捷函数测试"""
    
    def test_parse_log_basic(self):
        """测试基础解析功能"""
        log = "Logic SQL: SELECT * FROM user"
        result = parse_log(log)
        
        assert len(result) >= 1
    
    def test_parse_log_with_prefixes(self):
        """测试带前缀解析"""
        log = "Logic SQL: SELECT * FROM user"
        result = parse_log(log, match_prefixes=["Logic SQL:"])
        
        assert len(result) >= 1


class TestEdgeCases:
    """边界情况测试"""
    
    def setup_method(self):
        self.parser = LogParser(match_prefixes=["Logic SQL:", "Actual SQL:"])
    
    def test_no_newlines_no_timestamps(self):
        """测试无换行无时间戳的情况"""
        log = "Logic SQL: SELECT * FROM user Actual SQL: SELECT * FROM user_0"
        
        result = self.parser.parse(log)
        
        assert len(result) >= 1
    
    def test_mixed_content(self):
        """测试混合内容"""
        log = """2024-01-15 10:30:45.123 [main] INFO - Starting application
Logic SQL: SELECT * FROM user
::: [1]
2024-01-15 10:30:46.456 [main] DEBUG - Processing request
Actual SQL: ds0 ::: SELECT * FROM user_0
::: [1]"""
        
        result = self.parser.parse(log)
        
        assert len(result) >= 1
    
    def test_unicode_content(self):
        """测试Unicode内容"""
        log = "Logic SQL: SELECT * FROM 用户 WHERE 名字 = ?"
        
        result = self.parser.parse(log)
        
        assert len(result) == 1
        assert "用户" in result[0].content
    
    def test_very_long_line(self):
        """测试超长行"""
        log = "Logic SQL: " + "SELECT * FROM user WHERE " + " AND ".join([f"col{i} = ?" for i in range(100)])
        
        result = self.parser.parse(log)
        
        assert len(result) >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
