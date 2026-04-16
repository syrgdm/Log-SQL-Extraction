"""
AI客户端模块

实现OpenAI API调用，用于智能SQL提取
"""

import json
import time
import re
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
import requests

from app.models import SQLType, AIConfig


@dataclass
class AIExtractResult:
    """AI提取结果"""
    sql: str
    sql_type: SQLType
    params: Optional[List[Any]]
    confidence: float


class AIClientError(Exception):
    """AI客户端异常"""
    pass


class AIClient:
    """AI客户端类
    
    封装OpenAI API调用，提供：
    1. SQL智能提取
    2. 限流和超时控制
    3. 重试机制
    4. 降级处理
    """
    
    # SQL提取专用Prompt
    SQL_EXTRACTION_PROMPT = """你是一个专业的日志SQL提取专家。你的任务是从日志文本中提取SQL语句。

## 任务要求

1. **识别SQL语句**：
   - 提取所有SQL语句（SELECT, INSERT, UPDATE, DELETE等）
   - 区分 Logic SQL 和 Actual SQL
   - 识别SQL类型并标注

2. **参数提取**：
   - 提取SQL参数（通常在 ::: [xxx, xxx] 格式中）
   - 保持参数原始格式

3. **清理冗余**：
   - 移除时间戳、traceId、spanId等元数据
   - 移除日志级别（INFO/DEBUG/WARN/ERROR）
   - 保留纯净的SQL语句

4. **避免误提取**：
   - 不要提取JSON、XML内容作为SQL
   - 不要提取非SQL的文本内容
   - 只提取有效的SQL语句

## 输出格式

必须以JSON格式输出，结构如下：
{
    "sql_list": [
        {
            "sql": "提取的SQL语句",
            "sql_type": "logic|actual|unknown",
            "params": [参数1, 参数2, ...],
            "confidence": 0.95
        }
    ],
    "has_sql": true|false,
    "error": "错误信息（如有）"
}

## 注意事项

- 如果日志中没有SQL，返回 has_sql: false
- confidence 表示提取置信度（0-1）
- params 如果没有参数，返回空数组 []
- SQL必须完整，不要截断

## 待处理日志

{log_content}

请提取SQL并以JSON格式返回："""
    
    def __init__(self, config: AIConfig):
        """初始化AI客户端
        
        Args:
            config: AI配置对象
        """
        self.config = config
        self.api_key = config.api_key
        self.api_base = config.api_base or "https://api.openai.com/v1"
        self.model = config.model
        self.timeout = 30
        self.max_retries = 3
        self.retry_delay = 1.0
        
        # 请求统计
        self.request_count = 0
        self.last_request_time = 0
    
    def extract_sql(self, log_content: str) -> List[AIExtractResult]:
        """从日志内容中提取SQL
        
        Args:
            log_content: 日志内容
            
        Returns:
            提取结果列表
        """
        # 限流检查
        self._rate_limit_check()
        
        # 截断过长的内容
        truncated_content = self._truncate_content(log_content, 4000)
        
        # 构建Prompt
        prompt = self.SQL_EXTRACTION_PROMPT.format(
            log_content=truncated_content
        )
        
        # 调用API
        response = self._call_api_with_retry(prompt)
        
        # 解析结果
        return self._parse_response(response)
    
    def _call_api_with_retry(self, prompt: str) -> str:
        """带重试机制的API调用
        
        Args:
            prompt: 提示词
            
        Returns:
            API响应内容
            
        Raises:
            AIClientError: 调用失败
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "top_p": self.config.top_p,
            "frequency_penalty": self.config.frequency_penalty,
            "presence_penalty": self.config.presence_penalty
        }
        
        last_error = None
        
        for attempt in range(self.max_retries):
            try:
                response = requests.post(
                    f"{self.api_base}/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=self.timeout
                )
                
                self.request_count += 1
                self.last_request_time = time.time()
                
                if response.status_code == 200:
                    data = response.json()
                    return data["choices"][0]["message"]["content"]
                elif response.status_code == 429:
                    # 限流，等待后重试
                    time.sleep(self.retry_delay * (attempt + 1))
                else:
                    last_error = f"API错误: {response.status_code} - {response.text}"
                    
            except requests.exceptions.Timeout:
                last_error = "请求超时"
            except requests.exceptions.RequestException as e:
                last_error = f"请求异常: {str(e)}"
            except Exception as e:
                last_error = f"未知错误: {str(e)}"
            
            if attempt < self.max_retries - 1:
                time.sleep(self.retry_delay)
        
        raise AIClientError(f"API调用失败（重试{self.max_retries}次）: {last_error}")
    
    def _parse_response(self, response: str) -> List[AIExtractResult]:
        """解析API响应
        
        Args:
            response: API返回的文本
            
        Returns:
            提取结果列表
        """
        results = []
        
        try:
            # 提取JSON部分
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if not json_match:
                return results
            
            data = json.loads(json_match.group())
            
            if not data.get("has_sql", False):
                return results
            
            sql_list = data.get("sql_list", [])
            
            for item in sql_list:
                sql = item.get("sql", "").strip()
                if not sql:
                    continue
                
                # 解析SQL类型
                sql_type_str = item.get("sql_type", "unknown").lower()
                if sql_type_str == "logic":
                    sql_type = SQLType.LOGIC
                elif sql_type_str == "actual":
                    sql_type = SQLType.ACTUAL
                else:
                    sql_type = SQLType.UNKNOWN
                
                # 解析参数
                params = item.get("params", [])
                
                # 置信度
                confidence = item.get("confidence", 0.5)
                
                results.append(AIExtractResult(
                    sql=sql,
                    sql_type=sql_type,
                    params=params if params else None,
                    confidence=confidence
                ))
        
        except json.JSONDecodeError as e:
            raise AIClientError(f"JSON解析失败: {str(e)}")
        except Exception as e:
            raise AIClientError(f"响应解析失败: {str(e)}")
        
        return results
    
    def _truncate_content(self, content: str, max_length: int) -> str:
        """截断过长的内容
        
        Args:
            content: 原始内容
            max_length: 最大长度
            
        Returns:
            截断后的内容
        """
        if len(content) <= max_length:
            return content
        
        # 保留开头和结尾，中间用省略号
        half = max_length // 2
        return content[:half] + "\n... [内容截断] ...\n" + content[-half:]
    
    def _rate_limit_check(self):
        """限流检查
        
        简单的客户端限流，避免请求过于频繁
        """
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        # 如果距离上次请求不到100ms，等待
        if time_since_last < 0.1:
            time.sleep(0.1 - time_since_last)


class AIExtractor:
    """AI提取器
    
    封装AI提取逻辑，提供统一的提取接口
    """
    
    def __init__(self, config: AIConfig):
        """初始化AI提取器
        
        Args:
            config: AI配置
        """
        self.client = AIClient(config)
        self.config = config
    
    def extract(
        self,
        fragments: List[Any],
        fallback_extractor=None
    ) -> tuple:
        """提取SQL
        
        Args:
            fragments: 日志片段列表
            fallback_extractor: 降级提取器（AI失败时使用）
            
        Returns:
            (提取结果列表, 是否使用AI, 错误信息)
        """
        all_results = []
        used_ai = False
        errors = []
        
        # 合并片段（AI每次调用有token限制）
        batch_size = 5  # 每批处理5个片段
        
        for i in range(0, len(fragments), batch_size):
            batch = fragments[i:i + batch_size]
            batch_content = "\n\n".join(f.content for f in batch)
            
            try:
                ai_results = self.client.extract_sql(batch_content)
                used_ai = True
                
                for result in ai_results:
                    all_results.append({
                        "sql": result.sql,
                        "sql_type": result.sql_type,
                        "params": result.params,
                        "confidence": result.confidence,
                        "extract_method": "ai"
                    })
                    
            except AIClientError as e:
                errors.append(str(e))
                
                # 如果配置了自动降级，使用备用提取器
                if self.config.auto_fallback and fallback_extractor:
                    try:
                        fallback_results = fallback_extractor.extract_from_fragments(batch)
                        for r in fallback_results:
                            all_results.append({
                                "sql": r.sql,
                                "sql_type": r.sql_type,
                                "params": r.params,
                                "confidence": 0.5,
                                "extract_method": "rule"
                            })
                    except Exception as fallback_error:
                        errors.append(f"降级提取失败: {str(fallback_error)}")
        
        return all_results, used_ai, errors
    
    def health_check(self) -> Dict[str, Any]:
        """健康检查
        
        Returns:
            健康状态信息
        """
        return {
            "available": bool(self.config.api_key),
            "model": self.config.model,
            "request_count": self.client.request_count,
            "last_request_time": self.client.last_request_time
        }
