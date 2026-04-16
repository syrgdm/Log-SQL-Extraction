"""
SQL格式化工具模块
使用sqlparse库对SQL语句进行格式化
"""
import sqlparse
from typing import Optional, Tuple


class SQLFormatter:
    """
    SQL格式化器
    提供SQL语句的格式化功能
    """
    
    def __init__(
        self,
        keyword_case: str = 'upper',
        identifier_case: str = 'lower',
        indent_width: int = 2,
        wrap_after: int = 80
    ):
        """
        初始化SQL格式化器
        
        Args:
            keyword_case: 关键字大小写（upper/lower）
            identifier_case: 标识符大小写（upper/lower）
            indent_width: 缩进宽度
            wrap_after: 换行阈值
        """
        self.keyword_case = keyword_case
        self.identifier_case = identifier_case
        self.indent_width = indent_width
        self.wrap_after = wrap_after
    
    def format(self, sql: str) -> str:
        """
        格式化SQL语句
        
        Args:
            sql: 原始SQL语句
            
        Returns:
            格式化后的SQL语句
        """
        if not sql or not sql.strip():
            return sql
        
        formatted = sqlparse.format(
            sql,
            keyword_case=self.keyword_case,
            identifier_case=self.identifier_case,
            reindent=True,
            indent_width=self.indent_width,
            wrap_after=self.wrap_after,
            use_space_around_operators=True,
            strip_comments=False
        )
        
        return formatted.strip()
    
    def format_compact(self, sql: str) -> str:
        """
        紧凑格式化（单行）
        
        Args:
            sql: 原始SQL语句
            
        Returns:
            紧凑格式的SQL语句
        """
        if not sql or not sql.strip():
            return sql
        
        formatted = sqlparse.format(
            sql,
            keyword_case=self.keyword_case,
            strip_whitespace=True
        )
        
        return formatted.strip()
    
    def split_statements(self, sql: str) -> list:
        """
        分割多条SQL语句
        
        Args:
            sql: 包含多条SQL的字符串
            
        Returns:
            SQL语句列表
        """
        if not sql or not sql.strip():
            return []
        
        statements = sqlparse.split(sql)
        
        return [s.strip() for s in statements if s.strip()]
    
    def get_statement_type(self, sql: str) -> Optional[str]:
        """
        获取SQL语句类型
        
        Args:
            sql: SQL语句
            
        Returns:
            语句类型（SELECT/INSERT/UPDATE/DELETE等）
        """
        if not sql or not sql.strip():
            return None
        
        parsed = sqlparse.parse(sql)
        if not parsed:
            return None
        
        first_token = parsed[0].token_first(skip_ws=True, skip_cm=True)
        if first_token:
            return first_token.value.upper()
        
        return None
    
    def validate_syntax(self, sql: str) -> Tuple[bool, Optional[str]]:
        """
        验证SQL语法
        
        Args:
            sql: SQL语句
            
        Returns:
            (是否有效, 错误信息)
        """
        if not sql or not sql.strip():
            return False, "SQL语句为空"
        
        try:
            parsed = sqlparse.parse(sql)
            
            if not parsed:
                return False, "无法解析SQL语句"
            
            for stmt in parsed:
                if not stmt.token_first(skip_ws=True, skip_cm=True):
                    return False, "SQL语句格式无效"
            
            return True, None
            
        except Exception as e:
            return False, str(e)


def format_sql(
    sql: str,
    keyword_case: str = 'upper'
) -> str:
    """
    便捷函数：格式化SQL
    
    Args:
        sql: SQL语句
        keyword_case: 关键字大小写
        
    Returns:
        格式化后的SQL
    """
    formatter = SQLFormatter(keyword_case=keyword_case)
    return formatter.format(sql)


def format_sql_compact(sql: str) -> str:
    """
    便捷函数：紧凑格式化SQL
    
    Args:
        sql: SQL语句
        
    Returns:
        紧凑格式的SQL
    """
    formatter = SQLFormatter()
    return formatter.format_compact(sql)
