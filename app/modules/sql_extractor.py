"""
SQL提取模块
核心规则：
1. 分号终止SQL
2. 无分号SQL（通过前缀边界判断）
3. 跨行SQL拼接
4. 避免误提取JSON/XML等非SQL结构
"""
import re
import sqlparse
from typing import List, Dict, Optional, Tuple, Set


class SQLExtractor:
    """SQL提取器 - 从日志片段中提取SQL语句"""

    # SQL关键字（用于判断是否为SQL）
    SQL_KEYWORDS = {
        'SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER', 'DROP',
        'TRUNCATE', 'REPLACE', 'MERGE', 'UPSERT', 'WITH', 'SHOW', 'DESCRIBE',
        'EXPLAIN', 'GRANT', 'REVOKE', 'COMMIT', 'ROLLBACK', 'SET'
    }

    # ShardingSphere特殊标记
    SQL_TYPE_PATTERNS = {
        'Logic SQL': re.compile(r'Logic\s*SQL\s*:', re.IGNORECASE),
        'Actual SQL': re.compile(r'Actual\s*SQL\s*:', re.IGNORECASE),
    }

    def __init__(self, sql_start_prefix: str = "", end_markers: Optional[List[str]] = None):
        self.sql_start_prefix = sql_start_prefix.strip()
        self.end_markers = end_markers or [';']
        self.stop_words: Set[str] = set()

    def set_stop_words(self, words_str: str) -> None:
        """设置冗余过滤词"""
        self.stop_words = set(w.strip().upper() for w in words_str.split(',') if w.strip())

    def extract(self, log_slices: List[str]) -> List[Dict]:
        """
        从日志片段中提取所有SQL
        Args:
            log_slices: 过滤后的日志片段列表
        Returns:
            [
                {
                    'sql': 'SELECT * FROM ...',
                    'type': 'Logic SQL' / 'Actual SQL' / 'Unknown',
                    'raw': '原始日志片段(含参数)',
                    'has_params': True/False
                }
            ]
        """
        results = []
        sql_buffer = []  # 存储清理后的SQL文本
        raw_buffer = []  # 存储原始日志文本(含参数)
        current_type = 'Unknown'

        for slice_text in log_slices:
            if not slice_text.strip():
                continue

            # 检测SQL类型
            detected_type = self._detect_sql_type(slice_text)
            if detected_type:
                if sql_buffer:
                    self._add_sql_result(sql_buffer, raw_buffer, current_type, results)
                    sql_buffer = []
                    raw_buffer = []
                current_type = detected_type

            # 清理日志前缀
            cleaned = self._remove_log_prefix(slice_text)

            # 防误提取：排除JSON/XML
            if self._is_non_sql_structure(cleaned):
                continue

            # 检查是否包含SQL
            if self._contains_sql(cleaned) or sql_buffer:
                sql_buffer.append(cleaned)
                raw_buffer.append(slice_text)  # 保留原始日志用于参数提取

                # 检查是否到达SQL结束
                if self._is_sql_end(cleaned):
                    self._add_sql_result(sql_buffer, raw_buffer, current_type, results)
                    sql_buffer = []
                    raw_buffer = []
                    current_type = 'Unknown'

        # 处理剩余buffer
        if sql_buffer:
            self._add_sql_result(sql_buffer, raw_buffer, current_type, results)

        return results

    def _detect_sql_type(self, text: str) -> Optional[str]:
        """检测SQL类型（Logic/Actual）"""
        for type_name, pattern in self.SQL_TYPE_PATTERNS.items():
            if pattern.search(text):
                return type_name
        return None

    def _remove_log_prefix(self, text: str) -> str:
        """移除日志前缀（时间戳、线程、日志级别等）"""
        result = text

        # 1. 优先找到SQL关键字的起始位置（最可靠的清理方式）
        #    这样可以跳过前面所有的日志垃圾信息
        sql_start_result = self._trim_to_sql_start(result)

        # 2. 如果找到了SQL起始位置，就只处理SQL部分到下一个:::之前的内容
        if sql_start_result != result:
            result = sql_start_result
            # 只保留到参数分隔符:::之前的SQL内容
            if ':::' in result:
                result = result.split(':::', 1)[0]
        else:
            # 3. 没直接找到SQL，先移除标记和分隔符
            # 移除ShardingSphere标记前缀
            for pattern in self.SQL_TYPE_PATTERNS.values():
                result = pattern.sub('', result)

            # 移除数据源前缀格式: demods0 :::
            result = re.sub(r'\w+\s*:::\s*', '', result)

            # 再次尝试找SQL起始位置
            result = self._trim_to_sql_start(result)

            # 截断到参数分隔符之前
            if ':::' in result:
                result = result.split(':::', 1)[0]

        # 移除配置的SQL开始前缀
        if self.sql_start_prefix:
            idx = result.find(self.sql_start_prefix)
            if idx >= 0:
                result = result[idx + len(self.sql_start_prefix):]

        # 移除冗余过滤词
        for word in self.stop_words:
            result = re.sub(re.escape(word), '', result, flags=re.IGNORECASE)

        return result.strip()

    def _trim_to_sql_start(self, text: str) -> str:
        """找到文本中第一个SQL关键字的位置，从该位置开始截取"""
        text_upper = text.upper()
        min_pos = len(text)

        for keyword in self.SQL_KEYWORDS:
            pattern = re.compile(r'\b' + re.escape(keyword) + r'\b')
            match = pattern.search(text_upper)
            if match:
                min_pos = min(min_pos, match.start())

        if min_pos < len(text):
            return text[min_pos:]
        return text

    def _is_non_sql_structure(self, text: str) -> bool:
        """判断是否为非SQL结构（JSON/XML）"""
        text_stripped = text.strip()

        # JSON检测: 以{开头且包含: "key"模式
        if text_stripped.startswith('{') and re.search(r'["\']\w+["\']\s*:', text):
            return True

        # XML/HTML检测
        if re.search(r'<\w+>.*</\w+>', text, re.DOTALL):
            return True

        return False

    def _contains_sql(self, text: str) -> bool:
        """判断文本是否包含SQL关键字"""
        text_upper = text.upper()
        for keyword in self.SQL_KEYWORDS:
            if re.search(r'\b' + re.escape(keyword) + r'\b', text_upper):
                return True
        return False

    def _is_sql_end(self, text: str) -> bool:
        """判断是否到达SQL结束位置"""
        for marker in self.end_markers:
            if marker in text:
                return True
        return False

    def _add_sql_result(self, sql_buffer: List[str], raw_buffer: List[str], sql_type: str, results: List[Dict]) -> None:
        """合并buffer并添加到结果中"""
        if not sql_buffer:
            return

        sql_text = ' '.join(sql_buffer)
        sql_text = sql_text.strip()

        # 清理末尾分号
        if sql_text.endswith(';'):
            sql_text = sql_text[:-1].strip()

        # 二次验证是否为有效SQL
        if not self._contains_sql(sql_text):
            return

        # 检查是否包含参数占位符
        has_params = '?' in sql_text

        results.append({
            'sql': sql_text,
            'type': sql_type,
            'raw': '\n'.join(raw_buffer),  # 使用原始日志(含参数)
            'has_params': has_params
        })

    @staticmethod
    def format_sql(sql: str) -> str:
        """使用sqlparse格式化SQL"""
        if not sql:
            return ''
        return sqlparse.format(
            sql,
            reindent=True,
            keyword_case='upper',
            identifier_case='lower'
        )
