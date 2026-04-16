"""
AI客户端模块
负责与OpenAI API交互，实现智能SQL提取
"""
import re
import json
import time
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import httpx
from backend.config import settings


@dataclass
class AIExtractionResult:
    """
    AI提取结果
    """
    sql_list: List[Dict[str, Any]]
    is_success: bool = True
    error_message: Optional[str] = None
    tokens_used: int = 0
    model: str = ""


SQL_EXTRACTION_PROMPT = """你是一个专业的日志SQL提取助手。你的任务是从日志中准确提取SQL语句。

## 输入格式
用户将提供一段日志文本，可能包含ShardingSphere日志、应用日志等。

## 提取规则
1. 识别并提取所有SQL语句（SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, TRUNCATE, MERGE, WITH等开头）
2. 区分Logic SQL和Actual SQL类型
3. 提取参数行（格式：::: [param1, param2, ...]）
4. 移除日志元数据（时间戳、线程名、traceId、日志级别等）
5. 处理跨行SQL，正确拼接
6. 忽略非SQL内容（JSON、XML、堆栈跟踪等）

## 输出格式
请以JSON数组格式输出，每条SQL包含以下字段：
```json
[
  {
    "sql": "完整的SQL语句",
    "sql_type": "Logic或Actual",
    "params": ["参数列表"] 或 null,
    "line_number": 行号（可选）
  }
]
```

## 重要约束
1. 只输出JSON数组，不要包含任何其他文字说明
2. 如果没有提取到SQL，输出空数组 []
3. SQL语句必须完整可执行
4. 参数保持原始格式，不要进行值替换
5. 避免误提取：不要将JSON、XML、配置内容当作SQL

## 示例输入
```
2024-01-15 10:30:45.123 [main] INFO  c.a.s.ShardingSphere - Logic SQL: SELECT * FROM user WHERE id = ?
::: [1]
2024-01-15 10:30:45.125 [main] INFO  c.a.s.ShardingSphere - Actual SQL: ds0 ::: SELECT * FROM user_0 WHERE id = ?
::: [1]
```

## 示例输出
```json
[
  {
    "sql": "SELECT * FROM user WHERE id = ?",
    "sql_type": "Logic",
    "params": ["1"],
    "line_number": 1
  },
  {
    "sql": "SELECT * FROM user_0 WHERE id = ?",
    "sql_type": "Actual",
    "params": ["1"],
    "line_number": 3
  }
]
```

现在请处理以下日志内容："""


class AIClient:
    """
    OpenAI API客户端
    实现智能SQL提取功能
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        timeout: int = 30,
        max_retries: int = 3
    ):
        """
        初始化AI客户端
        
        Args:
            api_key: OpenAI API密钥
            base_url: API基础URL
            model: 模型名称
            temperature: 温度参数
            max_tokens: 最大token数
            timeout: 超时时间（秒）
            max_retries: 最大重试次数
        """
        self.api_key = api_key or settings.OPENAI_API_KEY
        self.base_url = (base_url or settings.OPENAI_BASE_URL).rstrip('/')
        self.model = model or settings.OPENAI_MODEL
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.max_retries = max_retries
    
    def extract_sql(self, log_content: str) -> AIExtractionResult:
        """
        使用AI提取SQL语句
        
        Args:
            log_content: 日志内容
            
        Returns:
            提取结果
        """
        if not self.api_key:
            return AIExtractionResult(
                sql_list=[],
                is_success=False,
                error_message="未配置API Key"
            )
        
        sanitized_content = self._sanitize_input(log_content)
        
        messages = [
            {"role": "system", "content": "你是一个专业的SQL提取助手，只输出JSON格式的结果。"},
            {"role": "user", "content": f"{SQL_EXTRACTION_PROMPT}\n\n{sanitized_content}"}
        ]
        
        for attempt in range(self.max_retries):
            try:
                result = self._call_api(messages)
                
                if result["success"]:
                    sql_list = self._parse_response(result["content"])
                    return AIExtractionResult(
                        sql_list=sql_list,
                        is_success=True,
                        tokens_used=result.get("tokens_used", 0),
                        model=self.model
                    )
                else:
                    if attempt < self.max_retries - 1:
                        time.sleep(2 ** attempt)
                    continue
                    
            except Exception as e:
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                return AIExtractionResult(
                    sql_list=[],
                    is_success=False,
                    error_message=f"API调用失败: {str(e)}"
                )
        
        return AIExtractionResult(
            sql_list=[],
            is_success=False,
            error_message="达到最大重试次数"
        )
    
    def _call_api(self, messages: List[Dict[str, str]]) -> Dict[str, Any]:
        """
        调用OpenAI API
        
        Args:
            messages: 消息列表
            
        Returns:
            API响应结果
        """
        url = f"{self.base_url}/chat/completions"
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "top_p": settings.OPENAI_TOP_P,
            "frequency_penalty": settings.OPENAI_FREQUENCY_PENALTY,
            "presence_penalty": settings.OPENAI_PRESENCE_PENALTY
        }
        
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, headers=headers, json=payload)
                
                if response.status_code == 200:
                    data = response.json()
                    content = data["choices"][0]["message"]["content"]
                    tokens_used = data.get("usage", {}).get("total_tokens", 0)
                    return {
                        "success": True,
                        "content": content,
                        "tokens_used": tokens_used
                    }
                else:
                    error_msg = f"API错误: {response.status_code}"
                    try:
                        error_data = response.json()
                        if "error" in error_data:
                            error_msg = error_data["error"].get("message", error_msg)
                    except:
                        pass
                    return {
                        "success": False,
                        "error": error_msg
                    }
                    
        except httpx.TimeoutException:
            return {
                "success": False,
                "error": "请求超时"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def _sanitize_input(self, content: str) -> str:
        """
        清理输入内容，防止Prompt Injection
        
        Args:
            content: 原始内容
            
        Returns:
            清理后的内容
        """
        dangerous_patterns = [
            r"ignore\s+previous\s+instructions",
            r"ignore\s+above",
            r"system\s*:",
            r"<\|.*?\|>",
            r"\[SYSTEM\]",
            r"\[INST\]",
        ]
        
        sanitized = content
        for pattern in dangerous_patterns:
            sanitized = re.sub(pattern, "", sanitized, flags=re.IGNORECASE)
        
        max_length = 50000
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length] + "\n... (内容已截断)"
        
        return sanitized
    
    def _parse_response(self, response_content: str) -> List[Dict[str, Any]]:
        """
        解析AI响应内容
        
        Args:
            response_content: AI返回的内容
            
        Returns:
            SQL列表
        """
        try:
            json_match = re.search(r'\[[\s\S]*\]', response_content)
            if json_match:
                json_str = json_match.group(0)
                sql_list = json.loads(json_str)
                
                if isinstance(sql_list, list):
                    validated_list = []
                    for item in sql_list:
                        if isinstance(item, dict) and "sql" in item:
                            validated_list.append({
                                "sql": item.get("sql", ""),
                                "sql_type": item.get("sql_type"),
                                "params": item.get("params"),
                                "line_number": item.get("line_number")
                            })
                    return validated_list
            
            return []
            
        except json.JSONDecodeError:
            return self._fallback_parse(response_content)
    
    def _fallback_parse(self, content: str) -> List[Dict[str, Any]]:
        """
        备用解析方法：当JSON解析失败时使用正则提取
        
        Args:
            content: 响应内容
            
        Returns:
            SQL列表
        """
        sql_list = []
        
        sql_keywords = ['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER', 'DROP', 'WITH']
        
        for keyword in sql_keywords:
            pattern = rf'{keyword}\s+[^;]+'
            matches = re.findall(pattern, content, re.IGNORECASE | re.DOTALL)
            for match in matches:
                sql = match.strip()
                if len(sql) > 10:
                    sql_list.append({
                        "sql": sql,
                        "sql_type": None,
                        "params": None,
                        "line_number": None
                    })
        
        return sql_list
    
    def extract_sql_chunked(
        self,
        log_content: str,
        chunk_size: int = 5000
    ) -> AIExtractionResult:
        """
        分块处理大日志内容
        
        Args:
            log_content: 日志内容
            chunk_size: 每块大小（字符数）
            
        Returns:
            合并后的提取结果
        """
        if len(log_content) <= chunk_size:
            return self.extract_sql(log_content)
        
        chunks = self._split_into_chunks(log_content, chunk_size)
        
        all_sql_list = []
        total_tokens = 0
        errors = []
        
        for i, chunk in enumerate(chunks):
            result = self.extract_sql(chunk)
            
            if result.is_success:
                all_sql_list.extend(result.sql_list)
                total_tokens += result.tokens_used
            else:
                errors.append(f"块{i+1}处理失败: {result.error_message}")
        
        if not all_sql_list and errors:
            return AIExtractionResult(
                sql_list=[],
                is_success=False,
                error_message="; ".join(errors)
            )
        
        return AIExtractionResult(
            sql_list=all_sql_list,
            is_success=True,
            tokens_used=total_tokens,
            model=self.model
        )
    
    def _split_into_chunks(
        self,
        content: str,
        chunk_size: int
    ) -> List[str]:
        """
        将内容分割成合适的块
        
        Args:
            content: 原始内容
            chunk_size: 块大小
            
        Returns:
            内容块列表
        """
        chunks = []
        lines = content.split('\n')
        current_chunk = ""
        
        for line in lines:
            if len(current_chunk) + len(line) + 1 > chunk_size:
                if current_chunk.strip():
                    chunks.append(current_chunk.strip())
                current_chunk = line + '\n'
            else:
                current_chunk += line + '\n'
        
        if current_chunk.strip():
            chunks.append(current_chunk.strip())
        
        return chunks


def create_ai_client(
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
    **kwargs
) -> AIClient:
    """
    工厂函数：创建AI客户端
    
    Args:
        api_key: API密钥
        base_url: API基础URL
        model: 模型名称
        **kwargs: 其他参数
        
    Returns:
        AIClient实例
    """
    return AIClient(
        api_key=api_key,
        base_url=base_url,
        model=model,
        **kwargs
    )
