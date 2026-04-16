"""
AI客户端模块
- OpenAI API调用
- 高鲁棒性Prompt设计
- 限流 + 超时 + 重试机制
- 自动降级到规则模式
- Prompt Injection防护
"""
import json
import time
import re
from typing import List, Dict, Any, Optional
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class AIClient:
    """AI客户端 - 负责与OpenAI API交互，提取SQL"""

    # 高鲁棒性系统Prompt
    SYSTEM_PROMPT = """
你是专业的日志SQL提取专家，专门从复杂日志中精准提取SQL语句。

【核心任务】
分析输入的日志片段，精准提取所有SQL语句，还原为可执行SQL。

【提取规则（严格遵守）】
1. **只提取SQL**：忽略所有日志时间戳、线程名、traceId、日志级别等冗余信息
2. **ShardingSphere适配**：
   - 识别 "Logic SQL:" 后的SQL并标记 type="Logic SQL"
   - 识别 "Actual SQL:" 后的SQL并标记 type="Actual SQL"
3. **参数处理**：
   - 识别参数格式：::: [参数1, 参数2, ...]
   - 将参数列表放在 params 字段中
   - 保留原始SQL中的 ? 占位符
4. **SQL拆分**：多个SQL要独立拆分，分别作为数组元素
5. **跨行SQL**：正确拼接换行错乱的SQL语句
6. **容错处理**：日志不完整时尽可能提取可用部分

【输出格式】
必须输出严格合法的JSON格式，不要添加任何解释文字：
{
  "success": true,
  "results": [
    {
      "sql": "SELECT * FROM table WHERE id = ?",
      "type": "Actual SQL",
      "params": ["123"]
    }
  ]
}

【防误提取规则】
1. 绝对不要提取JSON结构本身，只提取日志中包含的SQL
2. 绝对不要提取XML/HTML标签内容
3. 如果没有找到SQL，返回 success: true, results: []
4. 不要编造不存在的SQL

【参数识别示例】
日志行：Actual SQL: SELECT * FROM user WHERE id = ? ::: [1001]
提取结果：
{
  "sql": "SELECT * FROM user WHERE id = ?",
  "type": "Actual SQL",
  "params": ["1001"]
}
"""

    def __init__(self, api_key: str = "", base_url: str = "https://api.openai.com/v1",
                 model: str = "gpt-3.5-turbo", temperature: float = 0.3,
                 max_tokens: int = 2048, timeout: int = 30, max_retries: int = 3):
        self.api_key = api_key
        self.base_url = base_url.rstrip('/')
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.max_retries = max_retries
        self.last_request_time = 0
        self.min_interval = 1.0

        self.session = self._create_session()

    def _create_session(self) -> requests.Session:
        """创建带重试机制的会话"""
        session = requests.Session()
        retry = Retry(
            total=self.max_retries,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504]
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount('http://', adapter)
        session.mount('https://', adapter)
        return session

    def _check_rate_limit(self) -> None:
        """简单限流控制"""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_request_time = time.time()

    def _sanitize_prompt(self, text: str) -> str:
        """
        Prompt Injection防护
        移除可能的注入指令
        """
        # 移除可能的系统指令
        text = re.sub(r'(?i)\b(ignore|forget|disregard)\s+(above|previous|all)\s+instructions?\b', '', text)
        text = re.sub(r'(?i)\byou are now\b', '', text)
        text = re.sub(r'(?i)\bact as\b', '', text)
        # 截断过长文本
        if len(text) > 8000:
            text = text[:8000] + "..."
        return text

    def extract_sql(self, log_content: str) -> Dict[str, Any]:
        """
        使用AI提取SQL
        Args:
            log_content: 日志内容
        Returns:
            AI提取结果
        """
        if not self.api_key:
            return {
                'success': False,
                'error': 'API Key not configured',
                'fallback': True,
                'results': []
            }

        if not log_content or not log_content.strip():
            return {'success': True, 'results': []}

        try:
            self._check_rate_limit()

            sanitized_content = self._sanitize_prompt(log_content)

            response = self.session.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": self.model,
                    "temperature": self.temperature,
                    "max_tokens": self.max_tokens,
                    "messages": [
                        {"role": "system", "content": self.SYSTEM_PROMPT},
                        {"role": "user", "content": f"请提取以下日志中的SQL语句：\n{sanitized_content}"}
                    ],
                    "response_format": {"type": "json_object"}
                },
                timeout=self.timeout
            )

            response.raise_for_status()
            data = response.json()
            content = data['choices'][0]['message']['content']

            result = json.loads(content)
            result['fallback'] = False
            return result

        except Exception as e:
            # AI调用失败时自动降级
            return {
                'success': False,
                'error': str(e),
                'fallback': True,
                'results': []
            }

    def test_connection(self) -> Dict[str, Any]:
        """测试API连接"""
        try:
            self._check_rate_limit()
            response = self.session.get(
                f"{self.base_url}/models",
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=10
            )
            response.raise_for_status()
            return {'success': True, 'message': 'API connection successful'}
        except Exception as e:
            return {'success': False, 'error': str(e)}
