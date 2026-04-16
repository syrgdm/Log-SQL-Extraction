"""
参数映射模块测试

测试SQL参数替换功能
"""

import pytest
from datetime import datetime
from app.core.param_mapper import ParamMapper, ParamReplaceResult


class TestParamMapper:
    """参数映射器测试类"""
    
    @pytest.fixture
    def mapper(self):
        """创建映射器实例"""
        return ParamMapper()
    
    def test_replace_single_placeholder(self, mapper):
        """测试替换单个占位符"""
        sql = "SELECT * FROM users WHERE id = ?"
        params = [123]
        result = mapper.replace_params(sql, params)
        
        assert result.success == True
        assert "123" in result.replaced_sql
        assert "?" not in result.replaced_sql
    
    def test_replace_multiple_placeholders(self, mapper):
        """测试替换多个占位符"""
        sql = "SELECT * FROM users WHERE id = ? AND name = ?"
        params = [123, "test"]
        result = mapper.replace_params(sql, params)
        
        assert result.success == True
        assert "123" in result.replaced_sql
        assert "'test'" in result.replaced_sql
    
    def test_replace_string_with_quotes(self, mapper):
        """测试字符串参数加引号"""
        sql = "SELECT * FROM users WHERE name = ?"
        params = ["John"]
        result = mapper.replace_params(sql, params)
        
        assert "'John'" in result.replaced_sql
    
    def test_replace_number_without_quotes(self, mapper):
        """测试数字参数不加引号"""
        sql = "SELECT * FROM users WHERE id = ?"
        params = [42]
        result = mapper.replace_params(sql, params)
        
        assert "42" in result.replaced_sql
        assert "'42'" not in result.replaced_sql
    
    def test_replace_null_value(self, mapper):
        """测试NULL值替换"""
        sql = "INSERT INTO users (name) VALUES (?)"
        params = [None]
        result = mapper.replace_params(sql, params)
        
        assert "NULL" in result.replaced_sql
        assert "'NULL'" not in result.replaced_sql
    
    def test_replace_boolean_values(self, mapper):
        """测试布尔值替换"""
        sql = "UPDATE users SET active = ? WHERE id = ?"
        params = [True, 1]
        result = mapper.replace_params(sql, params)
        
        assert "TRUE" in result.replaced_sql.upper()
    
    def test_replace_datetime(self, mapper):
        """测试日期时间替换"""
        sql = "INSERT INTO logs (created_at) VALUES (?)"
        dt = datetime(2024, 1, 1, 12, 0, 0)
        params = [dt]
        result = mapper.replace_params(sql, params)
        
        assert "2024-01-01" in result.replaced_sql
    
    def test_no_params(self, mapper):
        """测试无参数情况"""
        sql = "SELECT * FROM users"
        result = mapper.replace_params(sql, [])
        
        assert result.success == True
        assert result.replaced_sql == sql
    
    def test_no_placeholders(self, mapper):
        """测试无占位符情况"""
        sql = "SELECT * FROM users WHERE id = 1"
        params = [999]  # 参数被忽略
        result = mapper.replace_params(sql, params)
        
        assert result.success == True
        assert result.replaced_sql == sql
    
    def test_strict_mode_mismatch(self, mapper):
        """测试严格模式参数数量不匹配"""
        sql = "SELECT * FROM users WHERE id = ? AND name = ?"
        params = [123]  # 缺少一个参数
        result = mapper.replace_params(sql, params, strict_mode=True)
        
        assert result.success == False
        assert "不匹配" in result.error_message
    
    def test_parse_param_string(self, mapper):
        """测试参数字符串解析"""
        param_str = "[123, 'test', null, true]"
        params = mapper._parse_param_string(param_str)
        
        assert params == [123, "test", None, True]
    
    def test_convert_value_types(self, mapper):
        """测试参数值类型转换"""
        assert mapper._convert_value("123") == 123
        assert mapper._convert_value("12.34") == 12.34
        assert mapper._convert_value("'string'") == "string"
        assert mapper._convert_value("null") is None
        assert mapper._convert_value("true") is True
        assert mapper._convert_value("false") is False
    
    def test_string_escape(self, mapper):
        """测试字符串转义"""
        sql = "SELECT * FROM users WHERE name = ?"
        params = ["O'Brien"]
        result = mapper.replace_params(sql, params)
        
        assert "O''Brien" in result.replaced_sql
    
    def test_batch_replace(self, mapper):
        """测试批量替换"""
        sql_params_list = [
            ("SELECT * FROM users WHERE id = ?", [1]),
            ("SELECT * FROM users WHERE id = ?", [2]),
            ("SELECT * FROM users WHERE id = ?", [3])
        ]
        results = mapper.batch_replace(sql_params_list)
        
        assert len(results) == 3
        assert all(r.success for r in results)
    
    def test_smart_replace_logic_sql(self, mapper):
        """测试Logic SQL智能替换"""
        sql = "SELECT * FROM users WHERE id = ?"
        params = [123]
        result = mapper.smart_replace(sql, params, sql_type="logic")
        
        # Logic SQL不应该替换参数
        assert result.replaced_sql == sql
    
    def test_smart_replace_actual_sql(self, mapper):
        """测试Actual SQL智能替换"""
        sql = "SELECT * FROM users WHERE id = ?"
        params = [123]
        result = mapper.smart_replace(sql, params, sql_type="actual")
        
        # Actual SQL应该替换参数
        assert "123" in result.replaced_sql
