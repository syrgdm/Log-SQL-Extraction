"""
AI客户端模块
- OpenAI API调用
- 高鲁棒性Prompt设计
- 限流 + 超时 + 重试机制
- 自动降级到规则模式
- Prompt Injection防护
- 完整请求响应日志记录
"""
import json
import time
import re
import logging
import uuid
from typing import List, Dict, Any, Optional
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ai_logger = logging.getLogger("ai_request")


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
        request_id = str(uuid.uuid4())[:8]
        start_time = time.time()

        ai_logger.info(f"[{request_id}] 开始AI提取请求")
        ai_logger.info(f"[{request_id}] 模型配置: model={self.model}, base_url={self.base_url}, temperature={self.temperature}")

        if not self.api_key:
            error_msg = 'API Key not configured'
            ai_logger.error(f"[{request_id}] 请求失败: {error_msg}")
            return {
                'success': False,
                'error': error_msg,
                'fallback': True,
                'results': []
            }

        if not log_content or not log_content.strip():
            ai_logger.info(f"[{request_id}] 日志内容为空，直接返回")
            return {'success': True, 'results': []}

        ai_logger.info(f"[{request_id}] 输入日志长度: {len(log_content)} 字符")

        try:
            self._check_rate_limit()

            sanitized_content = self._sanitize_prompt(log_content)

            request_payload = {
                "model": self.model,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
                "messages": [
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": f"请提取以下日志中的SQL语句：\n{sanitized_content}"}
                ],
                "response_format": {"type": "json_object"}
            }

            ai_logger.debug(f"[{request_id}] 请求Payload: {json.dumps(request_payload, ensure_ascii=False)}")

            api_start_time = time.time()
            response = self.session.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json=request_payload,
                timeout=self.timeout
            )

            api_elapsed = round(time.time() - api_start_time, 3)
            ai_logger.info(f"[{request_id}] API响应状态码: {response.status_code}, 耗时: {api_elapsed}s")

            response.raise_for_status()
            data = response.json()

            usage = data.get('usage', {})
            ai_logger.info(f"[{request_id}] Token用量: {json.dumps(usage, ensure_ascii=False)}")

            content = data['choices'][0]['message']['content']
            ai_logger.debug(f"[{request_id}] 原始响应内容: {content}")

            result = json.loads(content)
            result['fallback'] = False

            sql_count = len(result.get('results', [])) if result.get('success') else 0
            total_elapsed = round(time.time() - start_time, 3)

            ai_logger.info(f"[{request_id}] 请求成功! 提取到 {sql_count} 条SQL，总耗时: {total_elapsed}s")

            return result

        except Exception as e:
            error_msg = str(e)
            total_elapsed = round(time.time() - start_time, 3)
            ai_logger.error(f"[{request_id}] 请求异常: {error_msg}, 总耗时: {total_elapsed}s", exc_info=True)

            return {
                'success': False,
                'error': error_msg,
                'fallback': True,
                'results': []
            }

    def test_connection(self) -> Dict[str, Any]:
        """测试API连接"""
        request_id = str(uuid.uuid4())[:8]
        ai_logger.info(f"[{request_id}] 开始测试API连接，base_url={self.base_url}")

        try:
            self._check_rate_limit()
            start_time = time.time()

            response = self.session.get(
                f"{self.base_url}/models",
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=10
            )

            elapsed = round(time.time() - start_time, 3)
            ai_logger.info(f"[{request_id}] 连接测试响应状态码: {response.status_code}, 耗时: {elapsed}s")

            response.raise_for_status()
            ai_logger.info(f"[{request_id}] API连接测试成功!")
            return {'success': True, 'message': 'API connection successful'}
        except Exception as e:
            error_msg = str(e)
            ai_logger.error(f"[{request_id}] API连接测试失败: {error_msg}", exc_info=True)
            return {'success': False, 'error': str(e)}
