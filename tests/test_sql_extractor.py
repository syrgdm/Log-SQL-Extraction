"""
SQL提取模块测试

测试SQL提取、参数解析等核心功能
"""

import pytest
from app.core.sql_extractor import SQLExtractor, ExtractedSQL
from app.core.log_parser import LogFragment
from app.models import SQLType


class TestSQLExtractor:
    """SQL提取器测试类"""
    
    @pytest.fixture
    def extractor(self):
        """创建提取器实例"""
        return SQLExtractor()
    
    def test_extract_simple_select(self, extractor):
        """测试提取简单SELECT语句"""
        fragment = LogFragment(0, "Logic SQL: SELECT * FROM users WHERE id = 1")
        results = extractor.extract_from_fragment(fragment)
        assert len(results) == 1
        assert "SELECT" in results[0].sql
    
    def test_extract_with_params(self, extractor):
        """测试提取带参数的SQL"""
        fragment = LogFragment(0, "Actual SQL: ds0 ::: SELECT * FROM users WHERE id = ? ::: [123]")
        results = extractor.extract_from_fragment(fragment)
        assert len(results) == 1
        assert results[0].params is not None
        assert 123 in results[0].params
    
    def test_extract_logic_sql_type(self, extractor):
        """测试识别Logic SQL类型"""
        fragment = LogFragment(0, "Logic SQL: SELECT * FROM users")
        results = extractor.extract_from_fragment(fragment)
        assert len(results) == 1
        assert results[0].sql_type == SQLType.LOGIC
    
    def test_extract_actual_sql_type(self, extractor):
        """测试识别Actual SQL类型"""
        fragment = LogFragment(0, "Actual SQL: ds0 ::: SELECT * FROM users ::: [1]")
        results = extractor.extract_from_fragment(fragment)
        assert len(results) == 1
        assert results[0].sql_type == SQLType.ACTUAL
    
    def test_extract_multiple_sqls(self, extractor):
        """测试提取多条SQL"""
        fragment = LogFragment(0, "Logic SQL: SELECT 1; SELECT 2;")
        results = extractor.extract_from_fragment(fragment)
        assert len(results) == 2
    
    def test_clean_redundant_info(self, extractor):
        """测试清理冗余信息"""
        text = "2024-01-01 12:00:00 INFO ShardingSphere-SQL Logic SQL: SELECT 1"
        cleaned = extractor._clean_redundant(text)
        assert "2024-01-01" not in cleaned
        assert "INFO" not in cleaned
        assert "SELECT" in cleaned
    
    def test_parse_params(self, extractor):
        """测试参数解析"""
        param_str = "123, 'test', null, true"
        params = extractor._parse_params(param_str)
        assert params == [123, "test", None, True]
    
    def test_parse_params_json_format(self, extractor):
        """测试JSON格式参数解析"""
        param_str = '123, "string", null'
        params = extractor._parse_params(param_str)
        assert 123 in params
        assert "string" in params
    
    def test_is_valid_sql_valid(self, extractor):
        """测试有效SQL验证"""
        assert extractor._is_valid_sql("SELECT * FROM users") == True
        assert extractor._is_valid_sql("INSERT INTO users VALUES (1)") == True
    
    def test_is_valid_sql_invalid(self, extractor):
        """测试无效SQL验证"""
        assert extractor._is_valid_sql("{\"key\": \"value\"}") == False
        assert extractor._is_valid_sql("<xml>data</xml>") == False
        assert extractor._is_valid_sql("Too short") == False
    
    def test_contains_sql_keyword(self, extractor):
        """测试SQL关键字检测"""
        assert extractor._contains_sql_keyword("SELECT * FROM users") == True
        assert extractor._contains_sql_keyword("INSERT INTO users") == True
        assert extractor._contains_sql_keyword("Just a message") == False
    
    def test_extract_from_fragments(self, extractor):
        """测试批量提取"""
        fragments = [
            LogFragment(0, "Logic SQL: SELECT 1"),
            LogFragment(1, "Actual SQL: SELECT 2 ::: [1]")
        ]
        results = extractor.extract_from_fragments(fragments)
        assert len(results) == 2
    
    def test_merge_multiline_sql(self, extractor):
        """测试跨行SQL合并"""
        fragments = [
            LogFragment(0, "Logic SQL: SELECT *"),
            LogFragment(1, "FROM users WHERE id = 1")
        ]
        merged = extractor.merge_multiline_sql(fragments)
        assert len(merged) >= 1


class TestShardingSphereLogs:
    """ShardingSphere日志专用测试"""
    
    @pytest.fixture
    def extractor(self):
        return SQLExtractor(
            param_prefix=":::",
            sql_end_markers=[";", ":::"]
        )
    
    def test_sharding_sphere_actual_sql(self, extractor):
        """测试Actual SQL提取"""
        log = """2026-04-15 11:01:25.198 [ngpki-ca-management:191b4301] [bizId=750e14b1-4b84-4d37-8b80-a8e8d746f406] [clientIp=] [LogStore-Thread-1] [traceId=0a0464aa0000019d8f161eed010013a0] [spanId=] INFO  ShardingSphere-SQL:73 - Actual SQL: demods0 ::: SELECT  id,admin_info_id  FROM t_admin_cert  WHERE is_delete=0     AND (admin_info_id = ?) ::: [6]"""
        
        fragment = LogFragment(0, log)
        results = extractor.extract_from_fragment(fragment)
        
        assert len(results) >= 1
        assert results[0].sql_type == SQLType.ACTUAL
        assert results[0].params is not None
    
    def test_sharding_sphere_logic_sql(self, extractor):
        """测试Logic SQL提取"""
        log = """2026-04-15 11:01:25.198 [ngpki-ca-management:191b4301] [bizId=750e14b1-4b84-4d37-8b80-a8e8d746f406] [clientIp=] [LogStore-Thread-1] [traceId=0a0464aa0000019d8f161eed010013a0] [spanId=] INFO  ShardingSphere-SQL:73 - Logic SQL: INSERT INTO t_op_log  ( id, trace_id )  VALUES (  ?, ?  )"""
        
        fragment = LogFragment(0, log)
        results = extractor.extract_from_fragment(fragment)
        
        assert len(results) >= 1
        assert results[0].sql_type == SQLType.LOGIC
