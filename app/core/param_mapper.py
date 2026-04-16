"""
参数映射模块

实现SQL参数替换功能，将占位符替换为实际参数值
"""

import re
from typing import List, Any, Optional
from datetime import datetime
from dataclasses import dataclass


@dataclass
class ParamReplaceResult:
    """参数替换结果"""
    original_sql: str
    replaced_sql: str
    params: List[Any]
    success: bool
    error_message: Optional[str] = None


class ParamMapper:
    """参数映射器类
    
    核心功能：
    1. 识别SQL中的占位符（?、:name、${name}等）
    2. 将占位符替换为实际参数值
    3. 根据参数类型进行格式化（字符串加引号、数字不加等）
    4. 处理参数数量不匹配的情况
    """
    
    # 占位符正则模式
    PLACEHOLDER_PATTERNS = [
        r'\?',  # JDBC风格 ?
        r':\w+',  # 命名参数 :name
        r'\$\{\w+\}',  # MyBatis风格 ${name}
        r'#\{\w+\}',  # MyBatis风格 #{name}
    ]
    
    def __init__(self, enable_escape: bool = True):
        """初始化参数映射器
        
        Args:
            enable_escape: 是否对字符串进行转义
        """
        self.enable_escape = enable_escape
        self.placeholder_regex = re.compile(
            '|'.join(self.PLACEHOLDER_PATTERNS)
        )
    
    def replace_params(
        self,
        sql: str,
        params: List[Any],
        strict_mode: bool = False
    ) -> ParamReplaceResult:
        """替换SQL中的参数占位符
        
        Args:
            sql: 原始SQL（含占位符）
            params: 参数值列表
            strict_mode: 严格模式（参数数量必须匹配）
            
        Returns:
            替换结果对象
        """
        if not params:
            return ParamReplaceResult(
                original_sql=sql,
                replaced_sql=sql,
                params=[],
                success=True
            )
        
        try:
            # 查找所有占位符
            placeholders = self.placeholder_regex.findall(sql)
            
            if not placeholders:
                # 没有占位符，直接返回
                return ParamReplaceResult(
                    original_sql=sql,
                    replaced_sql=sql,
                    params=params,
                    success=True
                )
            
            # 检查参数数量
            if strict_mode and len(placeholders) != len(params):
                return ParamReplaceResult(
                    original_sql=sql,
                    replaced_sql=sql,
                    params=params,
                    success=False,
                    error_message=f"参数数量不匹配: 需要{len(placeholders)}个，提供了{len(params)}个"
                )
            
            # 执行替换
            replaced_sql = self._do_replace(sql, params, placeholders)
            
            return ParamReplaceResult(
                original_sql=sql,
                replaced_sql=replaced_sql,
                params=params,
                success=True
            )
            
        except Exception as e:
            return ParamReplaceResult(
                original_sql=sql,
                replaced_sql=sql,
                params=params,
                success=False,
                error_message=str(e)
            )
    
    def _do_replace(
        self,
        sql: str,
        params: List[Any],
        placeholders: List[str]
    ) -> str:
        """执行实际的参数替换
        
        Args:
            sql: 原始SQL
            params: 参数值列表
            placeholders: 占位符列表
            
        Returns:
            替换后的SQL
        """
        result = sql
        param_index = 0
        
        def replace_match(match) -> str:
            nonlocal param_index
            
            if param_index >= len(params):
                # 参数不足，保留原占位符
                return match.group(0)
            
            param_value = params[param_index]
            param_index += 1
            
            return self._format_value(param_value)
        
        # 替换所有占位符
        replaced = self.placeholder_regex.sub(replace_match, result)
        
        return replaced
    
    def _format_value(self, value: Any) -> str:
        """将参数值格式化为SQL兼容的字符串
        
        规则：
        - None -> NULL（不加引号）
        - 数字 -> 直接输出（不加引号）
        - 布尔 -> TRUE/FALSE
        - 字符串 -> 加单引号，转义特殊字符
        - 日期时间 -> 标准SQL格式
        - 列表/数组 -> 逗号分隔
        
        Args:
            value: 参数值
            
        Returns:
            格式化后的字符串
        """
        if value is None:
            return "NULL"
        
        if isinstance(value, bool):
            return "TRUE" if value else "FALSE"
        
        if isinstance(value, (int, float)):
            return str(value)
        
        if isinstance(value, (list, tuple)):
            formatted_items = [self._format_value(item) for item in value]
            return "(" + ", ".join(formatted_items) + ")"
        
        if isinstance(value, datetime):
            return f"'{value.strftime('%Y-%m-%d %H:%M:%S')}'"
        
        # 字符串处理
        str_value = str(value)
        
        if self.enable_escape:
            # 转义单引号
            str_value = str_value.replace("'", "''")
        
        return f"'{str_value}'"
    
    def smart_replace(
        self,
        sql: str,
        params: List[Any],
        sql_type: str = "actual"
    ) -> ParamReplaceResult:
        """智能参数替换
        
        根据SQL类型（Logic/Actual）采用不同策略
        
        Args:
            sql: 原始SQL
            params: 参数值列表
            sql_type: SQL类型（logic/actual）
            
        Returns:
            替换结果
        """
        # Logic SQL通常没有占位符，直接返回
        if sql_type.lower() == "logic":
            return ParamReplaceResult(
                original_sql=sql,
                replaced_sql=sql,
                params=params,
                success=True
            )
        
        # Actual SQL进行参数替换
        return self.replace_params(sql, params, strict_mode=False)
    
    def batch_replace(
        self,
        sql_params_list: List[tuple],
        strict_mode: bool = False
    ) -> List[ParamReplaceResult]:
        """批量参数替换
        
        Args:
            sql_params_list: (sql, params)元组列表
            strict_mode: 是否使用严格模式
            
        Returns:
            替换结果列表
        """
        results = []
        
        for sql, params in sql_params_list:
            result = self.replace_params(sql, params, strict_mode)
            results.append(result)
        
        return results
    
    def extract_and_replace(
        self,
        sql: str,
        param_str: str
    ) -> ParamReplaceResult:
        """从字符串提取参数并替换
        
        用于处理ShardingSphere格式的参数
        
        Args:
            sql: 原始SQL
            param_str: 参数字符串（如 "[1, 'test', null]"）
            
        Returns:
            替换结果
        """
        params = self._parse_param_string(param_str)
        return self.replace_params(sql, params)
    
    def _parse_param_string(self, param_str: str) -> List[Any]:
        """解析参数字符串
        
        Args:
            param_str: 参数字符串
            
        Returns:
            参数值列表
        """
        params = []
        
        if not param_str or not param_str.strip():
            return params
        
        # 移除方括号
        param_str = param_str.strip()
        if param_str.startswith('[') and param_str.endswith(']'):
            param_str = param_str[1:-1]
        
        # 解析参数
        current = ""
        in_quotes = False
        quote_char = None
        
        for char in param_str:
            if char in '"\'':
                if not in_quotes:
                    in_quotes = True
                    quote_char = char
                elif char == quote_char:
                    in_quotes = False
                    quote_char = None
                current += char
            elif char == ',' and not in_quotes:
                param = current.strip()
                if param:
                    params.append(self._convert_value(param))
                current = ""
            else:
                current += char
        
        # 处理最后一个参数
        if current.strip():
            params.append(self._convert_value(current.strip()))
        
        return params
    
    def _convert_value(self, value: str) -> Any:
        """转换字符串值为适当类型
        
        Args:
            value: 字符串值
            
        Returns:
            转换后的值
        """
        value = value.strip()
        
        # null
        if value.lower() == 'null':
            return None
        
        # 布尔值
        if value.lower() == 'true':
            return True
        if value.lower() == 'false':
            return False
        
        # 带引号的字符串
        if (value.startswith('"') and value.endswith('"')) or \
           (value.startswith("'") and value.endswith("'")):
            return value[1:-1]
        
        # 数字
        try:
            if '.' in value:
                return float(value)
            return int(value)
        except ValueError:
            pass
        
        # 尝试解析为日期时间
        try:
            # ISO格式
            if 'T' in value:
                return datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError:
            pass
        
        return value


class ParamMapperFactory:
    """参数映射器工厂类
    
    提供不同数据库方言的参数映射器
    """
    
    @staticmethod
    def create(dialect: str = "standard") -> ParamMapper:
        """创建参数映射器
        
        Args:
            dialect: 数据库方言（standard/mysql/postgresql/oracle）
            
        Returns:
            参数映射器实例
        """
        # 目前所有方言使用相同的实现
        # 未来可以扩展支持特定方言的特性
        return ParamMapper()
