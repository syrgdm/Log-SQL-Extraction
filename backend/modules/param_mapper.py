"""
参数替换模块
负责将SQL中的占位符替换为实际参数值
"""
import re
from typing import List, Optional, Tuple, Any
from datetime import datetime
from dataclasses import dataclass


@dataclass
class ParamMappingResult:
    """
    参数映射结果
    """
    sql: str
    original_sql: str
    params: List[str]
    replaced_count: int
    is_success: bool = True
    error_message: Optional[str] = None


class ParamMapper:
    """
    参数映射器
    将SQL中的占位符（?）替换为实际参数值
    """
    
    PLACEHOLDER_PATTERN = re.compile(r'\?')
    
    DATETIME_PATTERNS = [
        (r'^\d{4}-\d{2}-\d{2}$', '%Y-%m-%d'),
        (r'^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}$', '%Y-%m-%d %H:%M:%S'),
        (r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}', '%Y-%m-%dT%H:%M:%S'),
        (r'^\d{4}/\d{2}/\d{2}$', '%Y/%m/%d'),
        (r'^\d{2}/\d{2}/\d{4}$', '%m/%d/%Y'),
    ]
    
    def __init__(
        self,
        enable_replace: bool = True,
        quote_strings: bool = True,
        format_datetime: bool = True
    ):
        """
        初始化参数映射器
        
        Args:
            enable_replace: 是否启用参数替换
            quote_strings: 是否为字符串加引号
            format_datetime: 是否格式化日期时间
        """
        self.enable_replace = enable_replace
        self.quote_strings = quote_strings
        self.format_datetime = format_datetime
    
    def map_params(
        self,
        sql: str,
        params: List[str]
    ) -> ParamMappingResult:
        """
        将参数映射到SQL中的占位符
        
        Args:
            sql: SQL语句（包含?占位符）
            params: 参数列表
            
        Returns:
            映射结果
        """
        if not self.enable_replace:
            return ParamMappingResult(
                sql=sql,
                original_sql=sql,
                params=params,
                replaced_count=0,
                is_success=True
            )
        
        if not params:
            return ParamMappingResult(
                sql=sql,
                original_sql=sql,
                params=[],
                replaced_count=0,
                is_success=True
            )
        
        placeholder_count = len(self.PLACEHOLDER_PATTERN.findall(sql))
        
        if placeholder_count == 0:
            return ParamMappingResult(
                sql=sql,
                original_sql=sql,
                params=params,
                replaced_count=0,
                is_success=True
            )
        
        if len(params) < placeholder_count:
            return ParamMappingResult(
                sql=sql,
                original_sql=sql,
                params=params,
                replaced_count=0,
                is_success=False,
                error_message=f"参数数量不足：需要{placeholder_count}个，实际{len(params)}个"
            )
        
        try:
            result_sql = self._replace_placeholders(sql, params[:placeholder_count])
            
            return ParamMappingResult(
                sql=result_sql,
                original_sql=sql,
                params=params,
                replaced_count=placeholder_count,
                is_success=True
            )
        
        except Exception as e:
            return ParamMappingResult(
                sql=sql,
                original_sql=sql,
                params=params,
                replaced_count=0,
                is_success=False,
                error_message=str(e)
            )
    
    def _replace_placeholders(self, sql: str, params: List[str]) -> str:
        """
        替换SQL中的占位符
        
        Args:
            sql: SQL语句
            params: 参数列表
            
        Returns:
            替换后的SQL
        """
        result = sql
        param_index = 0
        
        def replace_one(match):
            nonlocal param_index
            if param_index >= len(params):
                return match.group(0)
            
            param = params[param_index]
            param_index += 1
            
            return self._format_param(param)
        
        result = self.PLACEHOLDER_PATTERN.sub(replace_one, result)
        
        return result
    
    def _format_param(self, param: str) -> str:
        """
        格式化参数值
        
        Args:
            param: 参数值字符串
            
        Returns:
            格式化后的参数值
        """
        param = param.strip()
        
        if param.lower() == 'null':
            return 'NULL'
        
        if param.lower() == 'true':
            return 'TRUE'
        
        if param.lower() == 'false':
            return 'FALSE'
        
        if self._is_number(param):
            return param
        
        if self._is_datetime(param) and self.format_datetime:
            return self._format_datetime_param(param)
        
        if self._is_already_quoted(param):
            return param
        
        if self.quote_strings:
            return self._quote_string(param)
        
        return param
    
    def _is_number(self, value: str) -> bool:
        """
        判断是否为数字
        
        Args:
            value: 字符串值
            
        Returns:
            是否为数字
        """
        try:
            float(value)
            return True
        except ValueError:
            return False
    
    def _is_datetime(self, value: str) -> bool:
        """
        判断是否为日期时间格式
        
        Args:
            value: 字符串值
            
        Returns:
            是否为日期时间
        """
        for pattern, _ in self.DATETIME_PATTERNS:
            if re.match(pattern, value):
                return True
        return False
    
    def _format_datetime_param(self, value: str) -> str:
        """
        格式化日期时间参数
        
        Args:
            value: 日期时间字符串
            
        Returns:
            格式化后的SQL日期时间
        """
        for pattern, fmt in self.DATETIME_PATTERNS:
            if re.match(pattern, value):
                try:
                    dt = datetime.strptime(value[:19], fmt[:19] if len(fmt) >= 19 else fmt)
                    formatted = dt.strftime('%Y-%m-%d %H:%M:%S')
                    return f"'{formatted}'"
                except ValueError:
                    pass
        
        return self._quote_string(value)
    
    def _is_already_quoted(self, value: str) -> bool:
        """
        判断字符串是否已经被引号包围
        
        Args:
            value: 字符串值
            
        Returns:
            是否已加引号
        """
        if len(value) >= 2:
            first_char = value[0]
            last_char = value[-1]
            if first_char in ('"', "'") and first_char == last_char:
                return True
        return False
    
    def _quote_string(self, value: str) -> str:
        """
        为字符串添加单引号，并处理内部引号
        
        Args:
            value: 字符串值
            
        Returns:
            加引号后的字符串
        """
        escaped = value.replace("'", "''")
        return f"'{escaped}'"
    
    def map_params_batch(
        self,
        sql_list: List[Tuple[str, List[str]]]
    ) -> List[ParamMappingResult]:
        """
        批量映射参数
        
        Args:
            sql_list: (SQL, 参数列表) 元组列表
            
        Returns:
            映射结果列表
        """
        results = []
        
        for sql, params in sql_list:
            result = self.map_params(sql, params or [])
            results.append(result)
        
        return results
    
    def extract_and_map(
        self,
        sql: str,
        params_str: str
    ) -> ParamMappingResult:
        """
        从参数字符串中提取参数并映射到SQL
        
        Args:
            sql: SQL语句
            params_str: 参数字符串（如 "[1, 'test', null]"）
            
        Returns:
            映射结果
        """
        params = self._parse_params_string(params_str)
        return self.map_params(sql, params)
    
    def _parse_params_string(self, params_str: str) -> List[str]:
        """
        解析参数字符串
        
        Args:
            params_str: 参数字符串
            
        Returns:
            参数列表
        """
        params_str = params_str.strip()
        
        if params_str.startswith('[') and params_str.endswith(']'):
            params_str = params_str[1:-1]
        
        params = []
        current_param = ""
        in_quotes = False
        quote_char = None
        bracket_depth = 0
        brace_depth = 0
        
        for char in params_str:
            if char in ('"', "'"):
                if not in_quotes:
                    in_quotes = True
                    quote_char = char
                elif char == quote_char:
                    in_quotes = False
                    quote_char = None
                current_param += char
            
            elif char == '[' and not in_quotes:
                bracket_depth += 1
                current_param += char
            
            elif char == ']' and not in_quotes:
                bracket_depth -= 1
                current_param += char
            
            elif char == '{' and not in_quotes:
                brace_depth += 1
                current_param += char
            
            elif char == '}' and not in_quotes:
                brace_depth -= 1
                current_param += char
            
            elif char == ',' and not in_quotes and bracket_depth == 0 and brace_depth == 0:
                param = current_param.strip()
                if param:
                    params.append(param)
                current_param = ""
            
            else:
                current_param += char
        
        param = current_param.strip()
        if param:
            params.append(param)
        
        return params


def map_params_to_sql(
    sql: str,
    params: List[str],
    enable_replace: bool = True
) -> ParamMappingResult:
    """
    便捷函数：将参数映射到SQL
    
    Args:
        sql: SQL语句
        params: 参数列表
        enable_replace: 是否启用替换
        
    Returns:
        映射结果
    """
    mapper = ParamMapper(enable_replace=enable_replace)
    return mapper.map_params(sql, params)


def format_param_value(value: str, quote_strings: bool = True) -> str:
    """
    便捷函数：格式化单个参数值
    
    Args:
        value: 参数值
        quote_strings: 是否为字符串加引号
        
    Returns:
        格式化后的值
    """
    mapper = ParamMapper(quote_strings=quote_strings)
    return mapper._format_param(value)
