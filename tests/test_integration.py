"""
集成测试用例
测试完整的SQL提取流程
"""
import pytest
from backend.models.schemas import ExtractionRules
from backend.services.extraction_service import SQLExtractionService, create_extraction_service


class TestIntegration:
    """集成测试类"""
    
    def setup_method(self):
        """每个测试方法前的初始化"""
        self.rules = ExtractionRules(
            match_prefixes=["Logic SQL:", "Actual SQL:"],
            sql_start_prefix=["Logic SQL:", "Actual SQL:"],
            param_prefix=":::",
            filter_words=[],
            enable_param_replace=True,
            enable_dedup=False,
            enable_format=False
        )
        self.service = create_extraction_service(rules=self.rules)
    
    def test_extract_simple_shardingsphere_log(self):
        """测试简单ShardingSphere日志提取"""
        log = """2024-01-15 10:30:45.123 [main] INFO  c.a.s.ShardingSphere - Logic SQL: SELECT * FROM user WHERE id = ?
::: [1]
2024-01-15 10:30:45.125 [main] INFO  c.a.s.ShardingSphere - Actual SQL: ds0 ::: SELECT * FROM user_0 WHERE id = ?
::: [1]"""
        
        result = self.service.extract(log, mode="rule")
        
        assert result.success is True
        assert result.total_count >= 1
        assert any("SELECT" in item.sql for item in result.sql_list)
    
    def test_extract_multiple_sqls(self):
        """测试多条SQL提取"""
        log = """Logic SQL: SELECT * FROM user
Logic SQL: INSERT INTO orders VALUES (?, ?)
::: [1, 'order1']
Logic SQL: UPDATE user SET name = ? WHERE id = ?
::: ['test', 1]"""
        
        result = self.service.extract(log, mode="rule")
        
        assert result.success is True
        assert result.total_count >= 2
    
    def test_extract_with_param_replace(self):
        """测试参数替换"""
        log = """Logic SQL: SELECT * FROM user WHERE id = ? AND name = ?
::: [1, 'test']"""
        
        result = self.service.extract(log, mode="rule")
        
        assert result.success is True
        assert result.total_count >= 1
    
    def test_extract_with_dedup(self):
        """测试去重功能"""
        rules = ExtractionRules(
            match_prefixes=["Logic SQL:"],
            sql_start_prefix=["Logic SQL:"],
            param_prefix=":::",
            enable_dedup=True
        )
        service = create_extraction_service(rules=rules)
        
        log = """Logic SQL: SELECT * FROM user
Logic SQL: SELECT * FROM user
Logic SQL: SELECT * FROM orders"""
        
        result = service.extract(log, mode="rule")
        
        assert result.success is True
        assert result.dedup_count >= 1
    
    def test_extract_multiline_sql(self):
        """测试多行SQL提取"""
        log = """Logic SQL: SELECT *
FROM user
WHERE id = ?
  AND status = 1
ORDER BY created_at DESC
LIMIT 10"""
        
        result = self.service.extract(log, mode="rule")
        
        assert result.success is True
        assert result.total_count >= 1
        sql = result.sql_list[0].sql
        assert "SELECT" in sql
        assert "FROM" in sql
    
    def test_extract_empty_log(self):
        """测试空日志"""
        result = self.service.extract("", mode="rule")
        
        assert result.success is False
    
    def test_extract_no_sql(self):
        """测试无SQL日志"""
        log = """2024-01-15 10:30:45.123 [main] INFO - Starting application
2024-01-15 10:30:46.456 [main] DEBUG - Processing request"""
        
        result = self.service.extract(log, mode="rule")
        
        assert result.total_count == 0
    
    def test_extract_complex_log(self):
        """测试复杂日志"""
        log = """2024-01-15 10:30:45.123 [main] INFO  c.a.s.ShardingSphere - Rule Type: SQL
Logic SQL: SELECT u.*, o.order_no 
FROM user u 
LEFT JOIN orders o ON u.id = o.user_id 
WHERE u.status = ? 
  AND o.created_at > ?
::: [1, '2024-01-01']
Actual SQL: ds0 ::: SELECT u.*, o.order_no 
FROM user_0 u 
LEFT JOIN orders_0 o ON u.id = o.user_id 
WHERE u.status = ? 
  AND o.created_at > ?
::: [1, '2024-01-01']"""
        
        result = self.service.extract(log, mode="rule")
        
        assert result.success is True
        assert result.total_count >= 1
    
    def test_extract_with_custom_prefixes(self):
        """测试自定义前缀"""
        rules = ExtractionRules(
            match_prefixes=["SQL:", "EXEC:"],
            sql_start_prefix=["SQL:", "EXEC:"],
            param_prefix="PARAMS:"
        )
        service = create_extraction_service(rules=rules)
        
        log = """SQL: SELECT * FROM user
PARAMS: [1]
EXEC: CALL my_procedure(?)"""
        
        result = service.extract(log, mode="rule")
        
        assert result.success is True
    
    def test_extract_with_filter_words(self):
        """测试过滤词"""
        rules = ExtractionRules(
            match_prefixes=["Logic SQL:"],
            sql_start_prefix=["Logic SQL:"],
            filter_words=["DEBUG", "TRACE"]
        )
        service = create_extraction_service(rules=rules)
        
        log = "Logic SQL: DEBUG SELECT * FROM user TRACE"
        
        result = service.extract(log, mode="rule")
        
        assert result.success is True


class TestShardingSphereScenarios:
    """ShardingSphere特定场景测试"""
    
    def setup_method(self):
        self.rules = ExtractionRules(
            match_prefixes=["Logic SQL:", "Actual SQL:"],
            sql_start_prefix=["Logic SQL:", "Actual SQL:"],
            param_prefix=":::",
            enable_param_replace=True
        )
        self.service = create_extraction_service(rules=self.rules)
    
    def test_insert_scenario(self):
        """测试INSERT场景"""
        log = """Logic SQL: INSERT INTO user (id, name, email) VALUES (?, ?, ?)
::: [1, '张三', 'zhangsan@example.com']
Actual SQL: ds0 ::: INSERT INTO user_0 (id, name, email) VALUES (?, ?, ?)
::: [1, '张三', 'zhangsan@example.com']"""
        
        result = self.service.extract(log, mode="rule")
        
        assert result.success is True
        assert any("INSERT" in item.sql for item in result.sql_list)
    
    def test_update_scenario(self):
        """测试UPDATE场景"""
        log = """Logic SQL: UPDATE user SET name = ?, email = ? WHERE id = ?
::: ['李四', 'lisi@example.com', 1]
Actual SQL: ds0 ::: UPDATE user_0 SET name = ?, email = ? WHERE id = ?
::: ['李四', 'lisi@example.com', 1]"""
        
        result = self.service.extract(log, mode="rule")
        
        assert result.success is True
        assert any("UPDATE" in item.sql for item in result.sql_list)
    
    def test_delete_scenario(self):
        """测试DELETE场景"""
        log = """Logic SQL: DELETE FROM user WHERE id = ?
::: [1]
Actual SQL: ds0 ::: DELETE FROM user_0 WHERE id = ?
::: [1]"""
        
        result = self.service.extract(log, mode="rule")
        
        assert result.success is True
        assert any("DELETE" in item.sql for item in result.sql_list)
    
    def test_subquery_scenario(self):
        """测试子查询场景"""
        log = """Logic SQL: SELECT * FROM user WHERE id IN (SELECT user_id FROM orders WHERE status = ?)
::: [1]"""
        
        result = self.service.extract(log, mode="rule")
        
        assert result.success is True
    
    def test_transaction_scenario(self):
        """测试事务场景"""
        log = """Logic SQL: BEGIN
Logic SQL: INSERT INTO orders (id, user_id) VALUES (?, ?)
::: [1, 100]
Logic SQL: UPDATE user SET order_count = order_count + 1 WHERE id = ?
::: [100]
Logic SQL: COMMIT"""
        
        result = self.service.extract(log, mode="rule")
        
        assert result.success is True
        assert result.total_count >= 3


class TestPerformance:
    """性能测试"""
    
    def setup_method(self):
        self.rules = ExtractionRules(
            match_prefixes=["Logic SQL:", "Actual SQL:"],
            sql_start_prefix=["Logic SQL:", "Actual SQL:"],
            param_prefix=":::"
        )
        self.service = create_extraction_service(rules=self.rules)
    
    def test_large_log_performance(self):
        """测试大日志性能"""
        log_lines = []
        for i in range(1000):
            log_lines.append(f"Logic SQL: SELECT * FROM user_{i % 10} WHERE id = ?")
            log_lines.append(f"::: [{i}]")
        
        log = "\n".join(log_lines)
        
        result = self.service.extract(log, mode="rule")
        
        assert result.success is True
        assert result.processing_time < 5.0  # 应该在5秒内完成


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
