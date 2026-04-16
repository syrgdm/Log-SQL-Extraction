"""
结果校验器模块
负责对AI提取结果进行多维度校验：
1. JSON格式合法性校验
2. SQL语法合法性校验
3. 参数匹配校验
4. 完整性校验
"""
import re
import json
from typing import Dict, Any, List, Tuple
import sqlparse


class ResultValidator:
    """
    结果校验器 - 对SQL提取结果进行多层校验
    """

    SQL_KEYWORDS = {
        'SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER', 'DROP',
        'TRUNCATE', 'REPLACE', 'MERGE', 'UPSERT', 'WITH', 'SHOW', 'DESCRIBE',
        'EXPLAIN', 'GRANT', 'REVOKE', 'COMMIT', 'ROLLBACK', 'SET'
    }

    SQL_TYPE_PATTERNS = {
        'SELECT': re.compile(r'\bSELECT\b', re.IGNORECASE),
        'INSERT': re.compile(r'\bINSERT\b', re.IGNORECASE),
        'UPDATE': re.compile(r'\bUPDATE\b', re.IGNORECASE),
        'DELETE': re.compile(r'\bDELETE\b', re.IGNORECASE)
    }

    def __init__(self):
        pass

    def validate_json(self, content: str) -> Tuple[bool, Dict[str, Any], str]:
        """
        校验JSON格式合法性
        Args:
            content: 待校验的JSON字符串
        Returns:
            (是否合法, 解析后的字典, 错误信息)
        """
        try:
            data = json.loads(content)
            return True, data, ""
        except json.JSONDecodeError as e:
            return False, {}, f"JSON解析失败: {str(e)}"
        except Exception as e:
            return False, {}, f"未知错误: {str(e)}"

    def validate_sql_syntax(self, sql: str) -> Tuple[bool, float, List[str]]:
        """
        校验SQL语法合法性
        Args:
            sql: SQL语句
        Returns:
            (是否合法, 置信度得分, 问题列表)
        """
        issues = []
        score = 1.0

        if not sql or len(sql.strip()) < 10:
            issues.append("SQL过短，可能无效")
            score -= 0.5

        sql_upper = sql.upper()

        has_keyword = any(kw in sql_upper for kw in self.SQL_KEYWORDS)
        if not has_keyword:
            issues.append("未检测到SQL关键字")
            score -= 0.3

        select_count = sql_upper.count('SELECT')
        from_count = sql_upper.count('FROM')
        where_count = sql_upper.count('WHERE')

        if select_count > 0 and from_count == 0:
            issues.append("SELECT缺少对应的FROM")
            score -= 0.2

        insert_count = sql_upper.count('INSERT')
        values_count = sql_upper.count('VALUES')
        if insert_count > 0 and 'INTO' not in sql_upper:
            issues.append("INSERT缺少INTO子句")
            score -= 0.2

        update_count = sql_upper.count('UPDATE')
        set_count = sql_upper.count('SET')
        if update_count > 0 and set_count == 0:
            issues.append("UPDATE缺少SET子句")
            score -= 0.2

        if update_count > 0 and where_count == 0:
            issues.append("UPDATE建议添加WHERE条件")

        delete_count = sql_upper.count('DELETE')
        if delete_count > 0 and where_count == 0:
            issues.append("DELETE建议添加WHERE条件")

        bracket_balance = self._check_bracket_balance(sql)
        if not bracket_balance:
            issues.append("括号不匹配")
            score -= 0.2

        score = max(0.0, min(1.0, score))

        return score > 0.5, score, issues

    def _check_bracket_balance(self, sql: str) -> bool:
        """
        检查SQL中括号是否平衡
        """
        stack = []
        brackets = {'(': ')', '[': ']'}

        for char in sql:
            if char in brackets:
                stack.append(brackets[char])
            elif char in brackets.values():
                if not stack or stack.pop() != char:
                    return False

        return len(stack) == 0

    def validate_params(self, sql: str, params: List[Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        校验参数匹配情况
        Args:
            sql: 带占位符的SQL
            params: 参数列表
        Returns:
            (是否完全匹配, 详情字典)
        """
        placeholder_count = sql.count('?')
        param_count = len(params)

        result = {
            'placeholder_count': placeholder_count,
            'param_count': param_count,
            'match': placeholder_count == param_count,
            'issues': []
        }

        if placeholder_count > param_count:
            missing = placeholder_count - param_count
            result['issues'].append(f"参数数量不足，缺失 {missing} 个参数")
        elif placeholder_count < param_count:
            extra = param_count - placeholder_count
            result['issues'].append(f"参数数量过多，多余 {extra} 个参数")

        return result['match'], result

    def validate_result_structure(self, result: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        校验返回结果的结构完整性
        Args:
            result: 解析结果字典
        Returns:
            (结构是否合法, 问题列表)
        """
        issues = []

        if 'success' not in result:
            issues.append("缺少success字段")

        if 'sql_list' not in result:
            issues.append("缺少sql_list字段")
            return False, issues

        for i, sql_item in enumerate(result.get('sql_list', [])):
            required_fields = ['raw_sql', 'final_sql', 'params', 'complete', 'confidence']
            for field in required_fields:
                if field not in sql_item:
                    issues.append(f"sql_list[{i}] 缺少 {field} 字段")

        return len(issues) == 0, issues

    def full_validate(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        对提取结果进行完整校验
        Args:
            result: 提取结果
        Returns:
            校验报告
        """
        validation_report = {
            'valid': True,
            'structure_valid': True,
            'structure_issues': [],
            'sql_items': []
        }

        structure_valid, structure_issues = self.validate_result_structure(result)
        validation_report['structure_valid'] = structure_valid
        validation_report['structure_issues'] = structure_issues

        if not structure_valid:
            validation_report['valid'] = False

        for sql_item in result.get('sql_list', []):
            item_report = {
                'raw_sql': sql_item.get('raw_sql', ''),
                'sql_valid': True,
                'sql_confidence': 1.0,
                'sql_issues': [],
                'param_match': True,
                'param_report': {}
            }

            sql_valid, sql_score, sql_issues = self.validate_sql_syntax(sql_item.get('raw_sql', ''))
            item_report['sql_valid'] = sql_valid
            item_report['sql_confidence'] = sql_score
            item_report['sql_issues'] = sql_issues

            if not sql_valid:
                validation_report['valid'] = False

            param_match, param_report = self.validate_params(
                sql_item.get('raw_sql', ''),
                sql_item.get('params', [])
            )
            item_report['param_match'] = param_match
            item_report['param_report'] = param_report

            if not param_match:
                validation_report['valid'] = False

            validation_report['sql_items'].append(item_report)

        return validation_report

    def auto_repair(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        自动修复校验中发现的问题
        Args:
            result: 原始结果
        Returns:
            修复后的结果
        """
        if 'sql_list' not in result:
            result['sql_list'] = []

        repaired_sqls = []

        for sql_item in result.get('sql_list', []):
            if 'raw_sql' not in sql_item:
                continue

            sql_item.setdefault('final_sql', sql_item.get('raw_sql', ''))
            sql_item.setdefault('params', [])
            sql_item.setdefault('complete', True)
            sql_item.setdefault('confidence', 0.8)

            raw_sql = sql_item['raw_sql']
            params = sql_item['params']
            placeholder_count = raw_sql.count('?')
            param_count = len(params)

            if placeholder_count != param_count:
                sql_item['complete'] = False
                sql_item['confidence'] = max(0.3, sql_item['confidence'] - 0.2)

            if placeholder_count > param_count:
                for i in range(placeholder_count - param_count):
                    params.append('?')

            repaired_sqls.append(sql_item)

        result['sql_list'] = repaired_sqls
        result['success'] = True

        return result
