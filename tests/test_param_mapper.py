"""
参数替换模块测试用例
测试参数映射、类型转换、格式化等功能
"""
import pytest
from backend.modules.param_mapper import ParamMapper, ParamMappingResult, map_params_to_sql, format_param_value


class TestParamMapper:
    """参数映射器测试类"""
    
    def setup_method(self):
        """每个测试方法前的初始化"""
        self.mapper = ParamMapper(enable_replace=True)
    
    def test_map_empty_params(self):
        """测试空参数映射"""
        result = self.mapper.map_params("SELECT * FROM user", [])
        
        assert result.is_success is True
        assert result.replaced_count == 0
    
    def test_map_single_param(self):
        """测试单参数映射"""
        result = self.mapper.map_params("SELECT * FROM user WHERE id = ?", ["1"])
        
        assert result.is_success is True
        assert result.replaced_count == 1
        assert result.sql == "SELECT * FROM user WHERE id = 1"
    
    def test_map_multiple_params(self):
        """测试多参数映射"""
        result = self.mapper.map_params(
            "SELECT * FROM user WHERE id = ? AND name = ?",
            ["1", "'test'"]
        )
        
        assert result.is_success is True
        assert result.replaced_count == 2
    
    def test_map_string_param(self):
        """测试字符串参数"""
        result = self.mapper.map_params("SELECT * FROM user WHERE name = ?", ["test"])
        
        assert result.is_success is True
        assert "'test'" in result.sql
    
    def test_map_number_param(self):
        """测试数字参数"""
        result = self.mapper.map_params("SELECT * FROM user WHERE id = ?", ["123"])
        
        assert result.is_success is True
        assert "123" in result.sql
        assert "'123'" not in result.sql
    
    def test_map_null_param(self):
        """测试NULL参数"""
        result = self.mapper.map_params("SELECT * FROM user WHERE id = ?", ["null"])
        
        assert result.is_success is True
        assert "NULL" in result.sql
    
    def test_map_boolean_param(self):
        """测试布尔参数"""
        result_true = self.mapper.map_params("SELECT * FROM user WHERE active = ?", ["true"])
        result_false = self.mapper.map_params("SELECT * FROM user WHERE active = ?", ["false"])
        
        assert "TRUE" in result_true.sql
        assert "FALSE" in result_false.sql
    
    def test_map_datetime_param(self):
        """测试日期时间参数"""
        result = self.mapper.map_params(
            "SELECT * FROM user WHERE created_at > ?",
            ["2024-01-15 10:30:00"]
        )
        
        assert result.is_success is True
        assert "'2024" in result.sql
    
    def test_map_params_insufficient(self):
        """测试参数数量不足"""
        result = self.mapper.map_params(
            "SELECT * FROM user WHERE id = ? AND name = ?",
            ["1"]
        )
        
        assert result.is_success is False
        assert "参数数量不足" in result.error_message
    
    def test_map_params_disabled(self):
        """测试禁用参数替换"""
        mapper = ParamMapper(enable_replace=False)
        result = mapper.map_params("SELECT * FROM user WHERE id = ?", ["1"])
        
        assert result.is_success is True
        assert result.replaced_count == 0
        assert "?" in result.sql
    
    def test_is_number(self):
        """测试数字判断"""
        assert self.mapper._is_number("123") is True
        assert self.mapper._is_number("123.45") is True
        assert self.mapper._is_number("-123") is True
        assert self.mapper._is_number("abc") is False
        assert self.mapper._is_number("123abc") is False
    
    def test_is_datetime(self):
        """测试日期时间判断"""
        assert self.mapper._is_datetime("2024-01-15") is True
        assert self.mapper._is_datetime("2024-01-15 10:30:00") is True
        assert self.mapper._is_datetime("2024/01/15") is True
        assert self.mapper._is_datetime("not a date") is False
    
    def test_is_already_quoted(self):
        """测试已加引号判断"""
        assert self.mapper._is_already_quoted("'test'") is True
        assert self.mapper._is_already_quoted('"test"') is True
        assert self.mapper._is_already_quoted("test") is False
        assert self.mapper._is_already_quoted("'test") is False
    
    def test_quote_string(self):
        """测试字符串加引号"""
        result = self.mapper._quote_string("test")
        assert result == "'test'"
        
        result = self.mapper._quote_string("it's me")
        assert result == "'it''s me'"
    
    def test_parse_params_string(self):
        """测试参数字符串解析"""
        params = self.mapper._parse_params_string("[1, 'test', null]")
        
        assert len(params) == 3
        assert params[0] == "1"
        assert params[1] == "'test'"
        assert params[2] == "null"
    
    def test_extract_and_map(self):
        """测试提取并映射参数"""
        result = self.mapper.extract_and_map(
            "SELECT * FROM user WHERE id = ?",
            "[1, 'test']"
        )
        
        assert result.is_success is True
        assert result.replaced_count == 1


class TestParamMappingResult:
    """参数映射结果测试"""
    
    def test_result_creation(self):
        """测试结果创建"""
        result = ParamMappingResult(
            sql="SELECT * FROM user WHERE id = 1",
            original_sql="SELECT * FROM user WHERE id = ?",
            params=["1"],
            replaced_count=1,
            is_success=True
        )
        
        assert result.sql == "SELECT * FROM user WHERE id = 1"
        assert result.replaced_count == 1


class TestMapParamsToSQLFunction:
    """便捷函数测试"""
    
    def test_map_params_to_sql_basic(self):
        """测试基础映射"""
        result = map_params_to_sql("SELECT * FROM user WHERE id = ?", ["1"])
        
        assert result.is_success is True
        assert "1" in result.sql


class TestFormatParamValueFunction:
    """格式化参数值函数测试"""
    
    def test_format_string(self):
        """测试字符串格式化"""
        result = format_param_value("test")
        assert result == "'test'"
    
    def test_format_number(self):
        """测试数字格式化"""
        result = format_param_value("123", quote_strings=True)
        assert result == "123"
    
    def test_format_null(self):
        """测试NULL格式化"""
        result = format_param_value("null")
        assert result == "NULL"


class TestEdgeCases:
    """边界情况测试"""
    
    def setup_method(self):
        self.mapper = ParamMapper(enable_replace=True)
    
    def test_empty_param_value(self):
        """测试空参数值"""
        result = self.mapper._format_param("")
        assert result == "''"
    
    def test_param_with_special_chars(self):
        """测试特殊字符参数"""
        result = self.mapper._format_param("test\nvalue")
        assert "'" in result
    
    def test_param_with_comma(self):
        """测试包含逗号的参数"""
        params = self.mapper._parse_params_string("['hello, world', 'test']")
        
        assert len(params) == 2
    
    def test_nested_array_param(self):
        """测试嵌套数组参数"""
        params = self.mapper._parse_params_string("[[1, 2], [3, 4]]")
        
        assert len(params) == 2
    
    def test_json_param(self):
        """测试JSON参数"""
        params = self.mapper._parse_params_string("[{'key': 'value'}]")
        
        assert len(params) == 1
    
    def test_no_placeholders(self):
        """测试无占位符SQL"""
        result = self.mapper.map_params("SELECT * FROM user", ["1"])
        
        assert result.is_success is True
        assert result.replaced_count == 0
    
    def test_extra_params(self):
        """测试多余参数"""
        result = self.mapper.map_params("SELECT * FROM user WHERE id = ?", ["1", "2", "3"])
        
        assert result.is_success is True
        assert result.replaced_count == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
