"""
AI增强解析模块
实现规则优先 + AI增强 + AI兜底的双引擎体系
核心职责：
1. 配置化Prompt加载与渲染
2. 日志智能分块策略
3. 大模型调用与结果后处理
4. 结果校验与容错处理
5. 完整的请求/响应日志记录
"""
import os
import re
import json
import time
import logging
import uuid
import traceback
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
import yaml
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import sqlparse

from app.modules.ai_logger import ai_logger

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


class AIEnhancer:
    """
    AI增强解析器 - 作为规则模式的增强与兜底
    """

    def __init__(self, api_key: str = "", base_url: str = "https://api.openai.com/v1",
                 model: str = "gpt-3.5-turbo", config_path: Optional[str] = None):
        """
        初始化AI增强器
        Args:
            api_key: 大模型API密钥
            base_url: API基础地址
            model: 使用的模型名称
            config_path: Prompt配置文件路径
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip('/')
        self.model = model
        self.last_request_time = 0
        self.min_interval = 1.0
        self.config_path = config_path

        self.reload_config()
        self.session = self._create_session()

    def reload_config(self) -> None:
        """
        重新加载配置文件（热重载）
        修改YAML后无需重启，调用此方法即可生效
        """
        logger.info("🔄 重新加载Prompt配置文件")
        self.config = self._load_config(self.config_path)
        self.prompts = self.config.get('ai_prompts', {})
        self.validation_config = self.config.get('ai_validation', {})
        logger.info(f"   - System Prompt 长度: {len(self.prompts.get('system', ''))}")
        logger.info(f"   - User Prompt 长度: {len(self.prompts.get('user', ''))}")
        logger.info(f"   - 分块大小: {self.prompts.get('chunk_size', 100)}行")

    def _load_config(self, config_path: Optional[str] = None) -> Dict[str, Any]:
        """
        加载Prompt配置文件
        Args:
            config_path: 配置文件路径
        Returns:
            配置字典
        """
        if not config_path:
            config_path = Path(__file__).parent.parent / 'config' / 'ai_prompts.yaml'

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            return self._get_default_config()

    def _get_default_config(self) -> Dict[str, Any]:
        """
        获取默认配置（配置加载失败时的降级）
        """
        return {
            'ai_prompts': {
                'system': '你是SQL日志解析引擎，只提取SQL并返回合法JSON',
                'user': '从日志中提取SQL: {{log_content}}',
                'chunk_size': 300,
                'chunk_overlap': 20,
                'temperature': 0.1,
                'max_tokens': 4096,
                'timeout': 60
            },
            'ai_validation': {
                'min_confidence': 0.5,
                'sql_keywords': ['SELECT', 'INSERT', 'UPDATE', 'DELETE'],
                'max_sql_length': 10000,
                'min_sql_length': 10
            }
        }

    def _create_session(self) -> requests.Session:
        """
        创建带重试机制的HTTP会话
        """
        session = requests.Session()
        retry = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504]
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount('http://', adapter)
        session.mount('https://', adapter)
        return session

    def _check_rate_limit(self) -> None:
        """
        限流控制，避免API请求过于频繁
        """
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_request_time = time.time()

    def _split_chunks(self, log_content: str) -> List[str]:
        """
        日志智能分块策略
        按行分块，保证SQL完整性，重叠上下文避免参数分离
        Args:
            log_content: 原始日志内容
        Returns:
            分块后的日志列表
        """
        lines = [line for line in log_content.split('\n') if line.strip()]

        if not lines:
            logger.info("📝 日志内容为空")
            return []

        chunk_size = self.prompts.get('chunk_size', 300)
        chunk_overlap = self.prompts.get('chunk_overlap', 20)

        logger.info(f"📦 开始分块: 总行数={len(lines)}, 分块大小={chunk_size}, 重叠行数={chunk_overlap}")

        chunks = []
        i = 0
        while i < len(lines):
            chunk_lines = lines[i:i + chunk_size]
            chunk = '\n'.join(chunk_lines)
            chunks.append(chunk)
            logger.info(f"  分块[{len(chunks)}]: {len(chunk_lines)}行, {len(chunk)}字符")
            i += (chunk_size - chunk_overlap)

        logger.info(f"✅ 分块完成，共 {len(chunks)} 个块")
        return chunks

    def _render_prompt(self, log_content: str) -> Tuple[str, str]:
        """
        渲染Prompt模板，注入日志内容
        Args:
            log_content: 日志内容
        Returns:
            (system_prompt, user_prompt)
        """
        system_prompt = self.prompts.get('system', '')
        user_prompt_template = self.prompts.get('user', '')

        user_prompt = user_prompt_template.replace('{{log_content}}', log_content)

        return system_prompt, user_prompt

    def _sanitize_response(self, content: str) -> str:
        """
        清洗大模型返回内容，提取纯JSON
        处理：markdown标记、解释文字、多余空白等
        Args:
            content: 原始返回内容
        Returns:
            清洗后的JSON字符串
        """
        content = content.strip()

        content = re.sub(r'^```json\s*', '', content)
        content = re.sub(r'^```\s*', '', content)
        content = re.sub(r'\s*```$', '', content)

        json_start = content.find('{')
        json_end = content.rfind('}')

        if json_start >= 0 and json_end >= 0 and json_end > json_start:
            content = content[json_start:json_end + 1]

        return content.strip()

    def _call_llm(self, log_content: str) -> Dict[str, Any]:
        """
        调用大模型API
        Args:
            log_content: 日志内容
        Returns:
            模型返回结果
        """
        request_id = str(uuid.uuid4())[:8]

        if not self.api_key:
            logger.warning("⚠️ API Key 未配置")
            return {
                'success': False,
                'error': 'API Key not configured',
                'fallback': True,
                'sql_list': [],
                'request_id': request_id
            }

        logger.info("=" * 80)
        logger.info("🚀 开始调用大模型提取SQL")
        logger.info(f"📝 输入日志长度: {len(log_content)} 字符")
        logger.info(f"📋 请求ID: {request_id}")

        start_time = time.time()

        try:
            self._check_rate_limit()

            system_prompt, user_prompt = self._render_prompt(log_content)

            logger.info(f"📋 System Prompt 长度: {len(system_prompt)} 字符")
            logger.info(f"📋 User Prompt 长度: {len(user_prompt)} 字符")

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]

            request_payload = {
                "model": self.model,
                "temperature": self.prompts.get('temperature', 0.1),
                "max_tokens": self.prompts.get('max_tokens', 4096),
                "messages": messages
            }

            if self.prompts.get('enable_json_mode', True):
                request_payload["response_format"] = {"type": "json_object"}

            logger.info(f"📤 请求地址: {self.base_url}/chat/completions")
            logger.info(f"📤 请求模型: {self.model}")
            logger.debug(f"📤 完整请求 payload:\n{json.dumps(request_payload, ensure_ascii=False, indent=2)}")

            ai_logger.log_request(
                request_id=request_id,
                model=self.model,
                base_url=self.base_url,
                messages=messages,
                temperature=self.prompts.get('temperature', 0.1),
                max_tokens=self.prompts.get('max_tokens', 4096),
                extra={
                    'log_content_length': len(log_content),
                    'chunk_index': getattr(self, '_current_chunk_index', 0),
                    'total_chunks': getattr(self, '_total_chunks', 1)
                }
            )

            response = self.session.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json=request_payload,
                timeout=self.prompts.get('timeout', 60)
            )

            latency_ms = (time.time() - start_time) * 1000
            status_code = response.status_code

            logger.info(f"📥 响应状态码: {status_code}")

            response.raise_for_status()
            data = response.json()

            logger.debug(f"📥 完整响应数据:\n{json.dumps(data, ensure_ascii=False, indent=2)}")

            content = data['choices'][0]['message']['content']
            logger.info(f"📥 模型原始返回内容 (长度: {len(content)}):")
            logger.info("-" * 60)
            logger.info(f"\n{content}\n")
            logger.info("-" * 60)

            usage = data.get('usage', {})
            if usage:
                usage = {
                    'prompt_tokens': usage.get('prompt_tokens', 0),
                    'completion_tokens': usage.get('completion_tokens', 0),
                    'total_tokens': usage.get('total_tokens', 0)
                }

            ai_logger.log_response(
                request_id=request_id,
                model=self.model,
                status_code=status_code,
                response_data=data,
                content=content,
                usage=usage,
                latency_ms=latency_ms
            )

            sanitized_content = self._sanitize_response(content)
            logger.info(f"🧹 清洗后内容:\n{sanitized_content}\n")

            try:
                result = json.loads(sanitized_content)
                logger.info(f"✅ JSON解析成功")
                logger.debug(f"解析结果:\n{json.dumps(result, ensure_ascii=False, indent=2)}")
            except json.JSONDecodeError as e:
                logger.error(f"❌ JSON解析失败: {str(e)}")
                logger.error(f"解析失败的内容: {sanitized_content}")
                ai_logger.log_error(
                    request_id=request_id,
                    error_type='JSONDecodeError',
                    error_message=str(e),
                    stack_trace=traceback.format_exc()
                )
                raise

            validated_result = self._validate_result(result)
            validated_result['request_id'] = request_id
            logger.info(f"✅ 校验完成，提取到 {len(validated_result.get('sql_list', []))} 条SQL")
            for i, sql in enumerate(validated_result.get('sql_list', [])):
                logger.info(f"  SQL[{i}]: {sql.get('raw_sql', '')[:80]}... (置信度: {sql.get('confidence', 0)})")

            logger.info("=" * 80)
            return validated_result

        except json.JSONDecodeError as e:
            latency_ms = (time.time() - start_time) * 1000
            error_msg = f'JSON parse error: {str(e)}'
            logger.error(f"❌ JSON解析异常: {str(e)}", exc_info=True)
            ai_logger.log_response(
                request_id=request_id,
                model=self.model,
                status_code=500,
                error=error_msg,
                latency_ms=latency_ms
            )
            return {
                'success': False,
                'error': error_msg,
                'fallback': True,
                'sql_list': [],
                'request_id': request_id
            }
        except requests.exceptions.HTTPError as e:
            latency_ms = (time.time() - start_time) * 1000
            error_msg = f'HTTP error: {str(e)}'
            logger.error(f"❌ HTTP异常: {str(e)}", exc_info=True)
            ai_logger.log_error(
                request_id=request_id,
                error_type='HTTPError',
                error_message=error_msg,
                stack_trace=traceback.format_exc()
            )
            ai_logger.log_response(
                request_id=request_id,
                model=self.model,
                status_code=getattr(e.response, 'status_code', 500) if hasattr(e, 'response') else 500,
                error=error_msg,
                latency_ms=latency_ms
            )
            return {
                'success': False,
                'error': error_msg,
                'fallback': True,
                'sql_list': [],
                'request_id': request_id
            }
        except requests.exceptions.Timeout as e:
            latency_ms = (time.time() - start_time) * 1000
            error_msg = f'Request timeout: {str(e)}'
            logger.error(f"❌ 请求超时: {str(e)}", exc_info=True)
            ai_logger.log_error(
                request_id=request_id,
                error_type='Timeout',
                error_message=error_msg,
                stack_trace=traceback.format_exc()
            )
            ai_logger.log_response(
                request_id=request_id,
                model=self.model,
                status_code=408,
                error=error_msg,
                latency_ms=latency_ms
            )
            return {
                'success': False,
                'error': error_msg,
                'fallback': True,
                'sql_list': [],
                'request_id': request_id
            }
        except Exception as e:
            latency_ms = (time.time() - start_time) * 1000
            error_msg = f'Unknown error: {str(e)}'
            logger.error(f"❌ 大模型调用异常: {str(e)}", exc_info=True)
            ai_logger.log_error(
                request_id=request_id,
                error_type=type(e).__name__,
                error_message=error_msg,
                stack_trace=traceback.format_exc()
            )
            ai_logger.log_response(
                request_id=request_id,
                model=self.model,
                status_code=500,
                error=error_msg,
                latency_ms=latency_ms
            )
            return {
                'success': False,
                'error': error_msg,
                'fallback': True,
                'sql_list': [],
                'request_id': request_id
            }

    def _validate_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        校验大模型返回结果的合法性
        采用宽松策略：尽可能保留SQL，通过标记而不是过滤来处理问题
        Args:
            result: 原始解析结果
        Returns:
            校验并修正后的结果
        """
        logger.info("🔍 开始校验大模型返回结果")

        if not isinstance(result, dict):
            logger.warning("⚠️ 返回结果不是字典类型")
            return {
                'success': False,
                'error': 'Result is not a dictionary',
                'fallback': True,
                'sql_list': []
            }

        sql_list = result.get('sql_list', [])
        logger.info(f"📋 待校验SQL数量: {len(sql_list)}")

        validated_sqls = []
        min_confidence = self.validation_config.get('min_confidence', 0.3)
        sql_keywords = set(self.validation_config.get('sql_keywords', []))

        for i, sql_item in enumerate(sql_list):
            if not isinstance(sql_item, dict):
                logger.warning(f"⚠️ SQL[{i}] 不是字典类型，跳过")
                continue

            raw_sql = sql_item.get('raw_sql', '').strip()
            final_sql = sql_item.get('final_sql', '').strip()
            params = sql_item.get('params', [])
            confidence = float(sql_item.get('confidence', 0.8))
            complete = bool(sql_item.get('complete', True))

            logger.info(f"📋 SQL[{i}] 原始信息:")
            logger.info(f"  - raw_sql长度: {len(raw_sql)}")
            logger.info(f"  - 置信度: {confidence}")
            logger.info(f"  - 参数数量: {len(params)}")
            logger.info(f"  - 占位符数量: {raw_sql.count('?')}")

            if len(raw_sql) < self.validation_config.get('min_sql_length', 5):
                logger.warning(f"⚠️ SQL[{i}] 过短，长度={len(raw_sql)}，标记为不完整但保留")
                complete = False
                confidence = max(0.1, confidence - 0.3)

            if len(raw_sql) > self.validation_config.get('max_sql_length', 50000):
                logger.warning(f"⚠️ SQL[{i}] 过长，长度={len(raw_sql)}，截断处理")
                raw_sql = raw_sql[:50000]

            has_keyword = any(kw in raw_sql.upper() for kw in sql_keywords)
            if not has_keyword:
                logger.warning(f"⚠️ SQL[{i}] 未检测到SQL关键字，但仍保留结果")
                confidence = max(0.1, confidence - 0.2)

            if confidence < min_confidence:
                logger.info(f"ℹ️ SQL[{i}] 置信度较低({confidence})，标记为不完整但仍保留")
                complete = False

            placeholder_count = raw_sql.count('?')
            param_count = len(params)
            if placeholder_count != param_count:
                logger.info(f"ℹ️ SQL[{i}] 参数数量不匹配: 占位符={placeholder_count}, 参数={param_count}")
                complete = False

            if not final_sql:
                final_sql = raw_sql
                logger.info(f"ℹ️ SQL[{i}] final_sql为空，使用raw_sql填充")

            validated_sqls.append({
                'raw_sql': raw_sql,
                'final_sql': final_sql,
                'params': params,
                'complete': complete,
                'confidence': confidence
            })

            logger.info(f"✅ SQL[{i}] 校验完成，已保留")

        logger.info(f"🎯 最终保留SQL数量: {len(validated_sqls)}")
        return {
            'success': True,
            'sql_list': validated_sqls,
            'fallback': False,
            'error': result.get('error')
        }

    def _merge_results(self, chunk_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        合并多块解析结果，去重
        Args:
            chunk_results: 各分块的结果列表
        Returns:
            合并后的最终结果
        """
        logger.info(f"🔗 开始合并 {len(chunk_results)} 个分块的结果")

        all_sqls = []
        seen_sqls = set()
        errors = []

        for i, result in enumerate(chunk_results):
            logger.info(f"  处理分块[{i}]结果: success={result.get('success')}, sql_count={len(result.get('sql_list', []))}")

            if not result.get('success'):
                error_msg = result.get('error', 'Unknown error')
                errors.append(error_msg)
                logger.warning(f"  分块[{i}] 失败: {error_msg}")
                continue

            for sql_item in result.get('sql_list', []):
                sql_norm = ' '.join(sql_item['raw_sql'].lower().split())
                if sql_norm and sql_norm not in seen_sqls:
                    seen_sqls.add(sql_norm)
                    all_sqls.append(sql_item)
                    logger.debug(f"  添加SQL: {sql_item.get('raw_sql', '')[:60]}...")
                elif sql_norm in seen_sqls:
                    logger.debug(f"  跳过重复SQL: {sql_item.get('raw_sql', '')[:60]}...")

        all_sqls.sort(key=lambda x: x['confidence'], reverse=True)

        logger.info(f"✅ 合并完成: 共 {len(all_sqls)} 条唯一SQL")
        if errors:
            logger.warning(f"⚠️  合并过程中存在 {len(errors)} 个错误: {'; '.join(errors)}")

        return {
            'success': True,
            'sql_list': all_sqls,
            'fallback': False,
            'error': '; '.join(errors) if errors else None
        }

    def extract_sql(self, log_content: str) -> Dict[str, Any]:
        """
        主入口：使用AI增强模式提取SQL
        Args:
            log_content: 原始日志内容
        Returns:
            提取结果
        """
        logger.info("\n" + "=" * 80)
        logger.info("🎯 AI增强SQL提取 - 开始执行")
        logger.info(f"📝 总日志长度: {len(log_content)} 字符")

        if not log_content or not log_content.strip():
            logger.warning("⚠️ 日志内容为空")
            return {'success': True, 'sql_list': [], 'fallback': False, 'error': None}

        chunks = self._split_chunks(log_content)
        self._total_chunks = len(chunks)

        chunk_results = []
        for i, chunk in enumerate(chunks):
            logger.info(f"\n🔄 处理分块 {i+1}/{len(chunks)}")
            self._current_chunk_index = i
            result = self._call_llm(chunk)
            chunk_results.append(result)

        final_result = self._merge_results(chunk_results)

        logger.info(f"\n🎉 AI增强SQL提取完成")
        logger.info(f"   总计提取SQL: {len(final_result.get('sql_list', []))} 条")
        logger.info("=" * 80 + "\n")

        return final_result

    def should_trigger_ai(self, manual_results: List[Dict], log_content: str) -> bool:
        """
        判断是否需要触发AI兜底模式
        触发条件：
        1. 规则模式未识别到SQL
        2. SQL不完整（有?但参数不匹配）
        3. 可能还有未识别的SQL（日志量远大于识别结果）
        Args:
            manual_results: 规则模式解析结果
            log_content: 原始日志内容
        Returns:
            是否需要触发AI模式
        """
        logger.info("\n" + "-" * 60)
        logger.info("🤖 AI触发条件检查")
        logger.info(f"   规则模式识别SQL数量: {len(manual_results)}")

        if not manual_results:
            logger.info("   ✅ 触发AI: 规则模式未识别到SQL")
            logger.info("-" * 60)
            return True

        incomplete_count = sum(1 for r in manual_results if not r.get('param_count_match', True))
        logger.info(f"   参数不匹配SQL数量: {incomplete_count}")

        if incomplete_count > 0:
            logger.info(f"   ✅ 触发AI: 存在 {incomplete_count} 条SQL参数不匹配")
            logger.info("-" * 60)
            return True

        sql_count = len(manual_results)
        line_count = len(log_content.split('\n'))
        logger.info(f"   日志行数: {line_count}, SQL数量: {sql_count}")

        if line_count > 50 and sql_count < line_count / 20:
            logger.info(f"   ✅ 触发AI: 日志量较大但识别SQL较少，疑似漏检")
            logger.info("-" * 60)
            return True

        logger.info("   ❌ 不触发AI: 规则模式结果完整")
        logger.info("-" * 60)
        return False
