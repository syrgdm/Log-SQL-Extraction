"""
参数替换模块
替换规则：
- 字符串 → 自动加单引号
- 时间 → 标准SQL格式
- 数字 → 不加引号
- null → 转换为 NULL（不加引号）
支持开关控制和参数数量不匹配时的容错处理
"""
import re
from typing import List, Any, Optional, Dict


class ParamMapper:
    """参数映射器 - 负责将SQL中的?占位符替换为实际参数值"""

    # 参数前缀模式
    PARAM_PREFIX_PATTERNS = [
        re.compile(r':::\s*\[([^\]]+)\]'),
        re.compile(r'parameters?\s*:\s*\[([^\]]+)\]', re.IGNORECASE),
        re.compile(r'params\s*:\s*\[([^\]]+)\]', re.IGNORECASE),
    ]

    def __init__(self, param_prefix: str = ""):
        self.param_prefix = param_prefix.strip()
        self.enabled = True

    def extract_params(self, log_text: str) -> List[str]:
        """
        从日志片段中提取参数列表
        支持 ShardingSphere 的 ::: [param1, param2] 格式
        """
        if not log_text:
            return []

        # 优先使用自定义参数前缀
        if self.param_prefix:
            idx = log_text.find(self.param_prefix)
            if idx >= 0:
                params_str = log_text[idx + len(self.param_prefix):]
                return self._parse_param_list(params_str)

        # 使用内置模式匹配
        for pattern in self.PARAM_PREFIX_PATTERNS:
            match = pattern.search(log_text)
            if match:
                return self._parse_param_list(match.group(1))

        return []

    def _parse_param_list(self, params_str: str) -> List[str]:
        """解析逗号分隔的参数列表字符串"""
        if not params_str:
            return []

        # 提取最内层括号内容
        match = re.search(r'\[([^\[\]]+)\]', params_str)
        if match:
            params_str = match.group(1)

        params = []
        current = []
        in_quote = False
        quote_char = None

        for char in params_str:
            if char in ['"', "'"]:
                if not in_quote:
                    in_quote = True
                    quote_char = char
                elif char == quote_char:
                    in_quote = False
                current.append(char)
            elif char == ',' and not in_quote:
                params.append(''.join(current).strip())
                current = []
            else:
                current.append(char)

        if current:
            params.append(''.join(current).strip())

        # 清理每个参数的引号
        return [p.strip('"\' ') for p in params if p.strip()]

    def replace_params(self, sql: str, params: List[str],
                       enable_replace: bool = True) -> Dict[str, Any]:
        """
        将SQL中的?占位符替换为实际参数值
        Args:
            sql: 原始SQL（含?占位符）
            params: 参数值列表
            enable_replace: 是否启用参数替换
        Returns:
            {
                'sql': '替换后的SQL',
                'original_sql': '原始SQL',
                'params': ['参数列表'],
                'param_count_match': True/False,
                'replaced': True/False
            }
        """
        result = {
            'sql': sql,
            'original_sql': sql,
            'params': params,
            'param_count_match': True,
            'replaced': False
        }

        if not enable_replace or not params:
            return result

        placeholder_count = sql.count('?')

        # 参数数量不匹配时的容错处理
        if placeholder_count != len(params):
            result['param_count_match'] = False
            if placeholder_count == 0:
                return result
            # 只取前N个或补空字符串
            params = params[:placeholder_count] + [''] * max(0, placeholder_count - len(params))

        # 执行参数替换
        replaced_sql = sql
        param_index = 0

        def replace_one(match):
            nonlocal param_index
            if param_index < len(params):
                value = self._format_param_value(params[param_index])
                param_index += 1
                return value
            return '?'

        replaced_sql = re.sub(r'\?', replace_one, replaced_sql)

        result['sql'] = replaced_sql
        result['replaced'] = True

        return result

    def _format_param_value(self, value: str) -> str:
        """
        根据参数类型格式化参数值
        - 字符串 → 自动加单引号
        - 数字 → 不加引号
        - null → 转换为 NULL
        - 时间 → 标准SQL格式
        """
        value = value.strip()

        # NULL值处理
        if value.upper() in ('NULL', 'NONE', ''):
            return 'NULL'

        # 布尔值处理
        if value.upper() in ('TRUE', 'FALSE'):
            return value.upper()

        # 数字处理（整数和浮点数）
        if re.match(r'^-?\d+$', value):
            return value
        if re.match(r'^-?\d+\.\d+$', value):
            return value

        # 时间格式识别（自动加引号）
        if re.match(r'^\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2}:\d{2})?$', value):
            return f"'{value}'"

        # 默认作为字符串处理，加单引号
        # 先转义SQL单引号
        escaped_value = value.replace("'", "''")
        return f"'{escaped_value}'"
