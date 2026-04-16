"""
日志解析模块测试

测试日志切片、编码检测等核心功能
"""

import pytest
from app.core.log_parser import LogParser, LogFragment


class TestLogParser:
    """日志解析器测试类"""
    
    @pytest.fixture
    def parser(self):
        """创建解析器实例"""
        return LogParser()
    
    def test_detect_encoding_utf8(self, parser):
        """测试UTF-8编码检测"""
        content = "测试日志内容".encode('utf-8')
        encoding = parser.detect_encoding(content)
        assert encoding.lower() in ['utf-8', 'utf-8-sig']
    
    def test_detect_encoding_gbk(self, parser):
        """测试GBK编码检测"""
        content = "测试日志内容".encode('gbk')
        encoding = parser.detect_encoding(content)
        assert encoding.lower() in ['gb2312', 'gbk', 'gb18030']
    
    def test_decode_content(self, parser):
        """测试内容解码"""
        content = "Logic SQL: SELECT * FROM users".encode('utf-8')
        decoded = parser.decode_content(content)
        assert "Logic SQL" in decoded
    
    def test_split_by_newline(self, parser):
        """测试按换行分割"""
        text = "Line 1\nLine 2\nLine 3"
        lines = parser.split_by_newline(text)
        assert len(lines) == 3
        assert lines[0] == "Line 1"
    
    def test_split_by_newline_windows(self, parser):
        """测试Windows换行符分割"""
        text = "Line 1\r\nLine 2\r\nLine 3"
        lines = parser.split_by_newline(text)
        assert len(lines) == 3
    
    def test_split_by_timestamp(self, parser):
        """测试按时间戳分割"""
        text = "2024-01-01 12:00:00 INFO Message 1 2024-01-01 12:01:00 INFO Message 2"
        fragments = parser.split_by_timestamp(text)
        assert len(fragments) == 2
    
    def test_split_by_prefixes(self, parser):
        """测试按前缀分割"""
        text = "Logic SQL: SELECT 1 Actual SQL: SELECT 2"
        prefixes = ["Logic SQL:", "Actual SQL:"]
        fragments = parser.split_by_prefixes(text, prefixes)
        assert len(fragments) == 2
    
    def test_parse_with_newlines(self, parser):
        """测试解析含换行的日志"""
        text = """2024-01-01 12:00:00 INFO Logic SQL: SELECT * FROM users
2024-01-01 12:00:01 INFO Actual SQL: ds0 ::: SELECT * FROM users ::: [1]"""
        
        fragments = parser.parse(text)
        assert len(fragments) == 2
        assert all(isinstance(f, LogFragment) for f in fragments)
    
    def test_parse_empty_text(self, parser):
        """测试解析空文本"""
        fragments = parser.parse("")
        assert len(fragments) == 0
    
    def test_parse_whitespace_only(self, parser):
        """测试解析仅空白字符"""
        fragments = parser.parse("   \n\n   ")
        assert len(fragments) == 0
    
    def test_extract_timestamp(self, parser):
        """测试提取时间戳"""
        text = "2024-01-01 12:00:00.123 INFO Message"
        timestamp = parser._extract_timestamp(text)
        assert "2024-01-01" in timestamp


class TestLogFragment:
    """日志片段数据类测试"""
    
    def test_fragment_creation(self):
        """测试片段创建"""
        fragment = LogFragment(
            index=0,
            content="Test content",
            timestamp="2024-01-01 12:00:00",
            level="INFO"
        )
        assert fragment.index == 0
        assert fragment.content == "Test content"
        assert fragment.timestamp == "2024-01-01 12:00:00"
        assert fragment.level == "INFO"
