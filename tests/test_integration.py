"""
集成测试

测试完整提取流程
"""

import pytest
from app.core.log_parser import LogParser
from app.core.prefix_filter import PrefixFilter
from app.core.sql_extractor import SQLExtractor
from app.core.param_mapper import ParamMapper


class TestIntegration:
    """集成测试类"""
    
    @pytest.fixture
    def sample_sharding_sphere_log(self):
        """ShardingSphere日志样本"""
        return """2026-04-15 11:01:25.198 [ngpki-ca-management:191b4301] [bizId=750e14b1-4b84-4d37-8b80-a8e8d746f406] [clientIp=] [LogStore-Thread-1] [traceId=0a0464aa0000019d8f161eed010013a0] [spanId=] INFO  ShardingSphere-SQL:73 - Actual SQL: demods0 ::: SELECT  id,admin_info_id,sign_cert_sn  FROM t_admin_cert  WHERE is_delete=0     AND (admin_info_id = ?) ::: [6]
2026-04-15 11:01:25.198 [ngpki-ca-management:191b4301] [bizId=750e14b1-4b84-4d37-8b80-a8e8d746f406] [clientIp=] [LogStore-Thread-1] [traceId=0a0464aa0000019d8f161eed010013a0] [spanId=] INFO  ShardingSphere-SQL:73 - Logic SQL: INSERT INTO t_op_log  ( id, trace_id,  log_who )  VALUES (  ?, ?,  ?  )
2026-04-15 11:01:25.198 [ngpki-ca-management:191b4301] [bizId=750e14b1-4b84-4d37-8b80-a8e8d746f406] [clientIp=] [LogStore-Thread-1] [traceId=0a0464aa0000019d8f161eed010013a0] [spanId=] INFO  ShardingSphere-SQL:73 - Actual SQL: demods0 ::: INSERT INTO t_op_log  ( id, trace_id,  log_who )  VALUES (?, ?, ?) ::: [620017647739797504, 0a0464aa0000019d8f161eed010013a0, 6]"""
    
    def test_complete_extraction_pipeline(self, sample_sharding_sphere_log):
        """测试完整提取流程"""
        # 步骤1：日志解析
        parser = LogParser()
        fragments = parser.parse(sample_sharding_sphere_log, ["Logic SQL:", "Actual SQL:"])
        assert len(fragments) > 0
        
        # 步骤2：前缀过滤
        prefix_filter = PrefixFilter(["Logic SQL:", "Actual SQL:"])
        filtered = prefix_filter.filter_stream(fragments)
        assert len(filtered) >= 2
        
        # 步骤3：SQL提取
        extractor = SQLExtractor(param_prefix=":::")
        extracted = extractor.extract_from_fragments(filtered)
        assert len(extracted) >= 2
        
        # 步骤4：参数替换
        mapper = ParamMapper()
        for sql_result in extracted:
            if sql_result.params:
                replace_result = mapper.smart_replace(
                    sql_result.sql,
                    sql_result.params,
                    sql_result.sql_type.value
                )
                assert replace_result.success
    
    def test_actual_sql_with_params(self, sample_sharding_sphere_log):
        """测试带参数的Actual SQL提取"""
        parser = LogParser()
        fragments = parser.parse(sample_sharding_sphere_log)
        
        extractor = SQLExtractor(param_prefix=":::")
        results = extractor.extract_from_fragments(fragments)
        
        # 找到Actual SQL
        actual_sqls = [r for r in results if r.sql_type.value == "actual"]
        assert len(actual_sqls) >= 1
        
        # 验证参数提取
        for sql in actual_sqls:
            if sql.params:
                assert len(sql.params) > 0
    
    def test_logic_sql_without_params(self, sample_sharding_sphere_log):
        """测试Logic SQL无参数提取"""
        parser = LogParser()
        fragments = parser.parse(sample_sharding_sphere_log)
        
        extractor = SQLExtractor()
        results = extractor.extract_from_fragments(fragments)
        
        # 找到Logic SQL
        logic_sqls = [r for r in results if r.sql_type.value == "logic"]
        assert len(logic_sqls) >= 1
    
    def test_multiline_sql_handling(self):
        """测试跨行SQL处理"""
        log = """Logic SQL: SELECT 
    id, name, email
FROM users
WHERE status = 'active'"""
        
        parser = LogParser()
        fragments = parser.parse(log)
        
        extractor = SQLExtractor()
        results = extractor.extract_from_fragments(fragments)
        
        assert len(results) >= 1
        assert "SELECT" in results[0].sql
        assert "FROM" in results[0].sql
    
    def test_empty_log_handling(self):
        """测试空日志处理"""
        parser = LogParser()
        fragments = parser.parse("")
        assert len(fragments) == 0
        
        extractor = SQLExtractor()
        results = extractor.extract_from_fragments(fragments)
        assert len(results) == 0
    
    def test_no_sql_log_handling(self):
        """测试无SQL日志处理"""
        log = """2024-01-01 12:00:00 INFO Application started
2024-01-01 12:00:01 DEBUG Some debug message"""
        
        parser = LogParser()
        fragments = parser.parse(log)
        
        prefix_filter = PrefixFilter(["Logic SQL:", "Actual SQL:"])
        filtered = prefix_filter.filter_stream(fragments)
        
        assert len(filtered) == 0
    
    def test_complex_param_types(self):
        """测试复杂参数类型"""
        log = """Actual SQL: ds0 ::: INSERT INTO logs (id, data, flag) VALUES (?, ?, ?) ::: [1, {"key": "value"}, true]"""
        
        parser = LogParser()
        fragments = parser.parse(log)
        
        extractor = SQLExtractor(param_prefix=":::")
        results = extractor.extract_from_fragments(fragments)
        
        assert len(results) == 1
        assert results[0].params is not None
        assert len(results[0].params) == 3


class TestPerformance:
    """性能测试"""
    
    def test_large_file_handling(self):
        """测试大文件处理性能"""
        import time
        
        # 生成大量日志
        log_lines = []
        for i in range(1000):
            log_lines.append(
                f"2024-01-01 12:00:{i%60:02d} INFO Actual SQL: ds{i%10} ::: SELECT * FROM table{i} WHERE id = ? ::: [{i}]"
            )
        large_log = "\n".join(log_lines)
        
        start_time = time.time()
        
        parser = LogParser()
        fragments = parser.parse(large_log)
        
        prefix_filter = PrefixFilter(["Actual SQL:"])
        filtered = prefix_filter.filter_stream(fragments)
        
        extractor = SQLExtractor(param_prefix=":::")
        results = extractor.extract_from_fragments(filtered)
        
        elapsed_time = time.time() - start_time
        
        # 1000行日志应在1秒内处理完成
        assert elapsed_time < 1.0
        assert len(results) == 1000
