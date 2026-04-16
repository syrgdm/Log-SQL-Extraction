"""
FastAPI主服务
整合所有模块，提供REST接口
"""
import os
import uuid
import time
import logging
from dotenv import load_dotenv
from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import io

from .modules.log_parser import LogParser
from .modules.prefix_filter import PrefixFilter
from .modules.sql_extractor import SQLExtractor
from .modules.param_mapper import ParamMapper
from .modules.ai_client import AIClient
from .modules.ai_enhancer import AIEnhancer
from .modules.result_validator import ResultValidator
from .modules.file_processor import FileProcessor
from .core.logger import setup_logging, get_ai_logger

# 加载环境变量并设置日志
load_dotenv()
setup_logging()
logger = logging.getLogger(__name__)
ai_logger = get_ai_logger()

app = FastAPI(title="日志SQL提取工具")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

log_parser = LogParser()
file_processor = FileProcessor()


class ParseRequest(BaseModel):
    log_content: str
    mode: str = "manual"
    enable_ai_fallback: bool = True
    match_prefixes: str = "Logic SQL:,Actual SQL:,:::"
    sql_start_prefix: str = ""
    param_prefix: str = ""
    stop_words: str = ""
    end_markers: str = ";"
    enable_param_replace: bool = True
    enable_deduplicate: bool = False
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-3.5-turbo"


class FormatRequest(BaseModel):
    sql: str


@app.get("/")
async def index():
    """首页"""
    return FileResponse("app/templates/index.html")


@app.post("/api/parse")
async def parse_log(request: ParseRequest):
    """
    核心接口：解析日志提取SQL
    双引擎策略：规则优先 + AI增强 + AI兜底
    """
    request_id = str(uuid.uuid4())[:8]
    start_time = time.time()

    logger.info(f"[{request_id}] 收到解析请求，模式: {request.mode}, 日志长度: {len(request.log_content)} 字符")

    try:
        validator = ResultValidator()

        manual_results = await _manual_parse(request)
        logger.info(f"[{request_id}] 手动规则提取完成: {len(manual_results)} 条")

        trigger_ai = False
        ai_results = []
        ai_raw_response = None

        if request.enable_ai_fallback and request.openai_api_key:
            ai_enhancer = AIEnhancer(
                api_key=request.openai_api_key,
                base_url=request.openai_base_url,
                model=request.openai_model
            )

            trigger_ai = ai_enhancer.should_trigger_ai(manual_results, request.log_content)
            logger.info(f"[{request_id}] AI触发判断: {trigger_ai}")

            if trigger_ai or request.mode == "ai":
                # 记录AI请求
                ai_logger.log_request(
                    request_id=request_id,
                    model=request.openai_model,
                    prompt=request.log_content[:5000],
                    temperature=0.3,
                    max_tokens=2048,
                    mode=request.mode,
                    trigger_reason="manual_mode" if request.mode == "ai" else "fallback"
                )

                ai_start_time = time.time()
                ai_result = ai_enhancer.extract_sql(request.log_content)
                ai_latency_ms = (time.time() - ai_start_time) * 1000

                ai_raw_response = str(ai_result)

                # 记录AI响应
                ai_logger.log_response(
                    request_id=request_id,
                    success=ai_result.get('success', False),
                    response_content=ai_raw_response[:2000],
                    usage=ai_result.get('usage'),
                    latency_ms=ai_latency_ms,
                    error=ai_result.get('error')
                )

                logger.info(f"[{request_id}] AI提取完成: {len(ai_result.get('sql_list', []))} 条, 耗时: {ai_latency_ms:.2f}ms")

                if ai_result.get('success') and ai_result.get('sql_list'):
                    param_mapper = ParamMapper(request.param_prefix)

                    for item in ai_result['sql_list']:
                        params = item.get('params', [])
                        raw_sql = item.get('raw_sql', '')

                        replaced = param_mapper.replace_params(
                            raw_sql, params, request.enable_param_replace
                        )

                        ai_results.append({
                            'sql': item.get('final_sql', replaced['sql']),
                            'original_sql': raw_sql,
                            'type': 'AI Enhanced',
                            'params': params,
                            'formatted': SQLExtractor.format_sql(replaced['sql']),
                            'param_count_match': replaced['param_count_match'],
                            'complete': item.get('complete', True),
                            'confidence': item.get('confidence', 0.0)
                        })

                    # 记录解析后的结果
                    ai_logger.log_parsed_result(
                        request_id=request_id,
                        sql_count=len(ai_results),
                        sql_list=ai_result.get('sql_list', [])
                    )

        if request.mode == "ai":
            results = ai_results if ai_results else manual_results
        else:
            results = _merge_manual_ai_results(manual_results, ai_results)

        if request.enable_deduplicate:
            results = _deduplicate_results(results)

        validation_report = validator.full_validate({
            'success': True,
            'sql_list': [{'raw_sql': r['original_sql'], 'final_sql': r['sql'],
                         'params': r['params'], 'complete': r.get('complete', True),
                         'confidence': r.get('confidence', 1.0)} for r in results]
        })

        total_time = time.time() - start_time
        logger.info(f"[{request_id}] 解析成功! 提取SQL: {len(results)} 条, AI触发: {trigger_ai}, AI提取: {len(ai_results)} 条, 总耗时: {total_time:.3f}s")

        return JSONResponse({
            'success': True,
            'count': len(results),
            'results': results,
            'ai_triggered': trigger_ai,
            'ai_count': len(ai_results),
            'validation': validation_report,
            'request_id': request_id
        })

    except Exception as e:
        logger.error(f"[{request_id}] 解析失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


async def _manual_parse(request: ParseRequest) -> List[Dict]:
    """手动规则模式解析"""
    prefix_filter = PrefixFilter(request.match_prefixes)
    sql_extractor = SQLExtractor(request.sql_start_prefix, request.end_markers.split(','))
    param_mapper = ParamMapper(request.param_prefix)

    if request.stop_words:
        sql_extractor.set_stop_words(request.stop_words)

    prefixes_list = prefix_filter.get_prefixes_list()
    slices = log_parser.parse(request.log_content, prefixes_list)
    filtered_slices = prefix_filter.filter(slices)

    raw_results = sql_extractor.extract(filtered_slices)
    results = []

    for item in raw_results:
        params = []
        if item.get('has_params'):
            params = param_mapper.extract_params(item['raw'])

        replaced = param_mapper.replace_params(
            item['sql'], params, request.enable_param_replace
        )

        results.append({
            'sql': replaced['sql'],
            'original_sql': item['sql'],
            'type': item['type'],
            'params': params,
            'formatted': SQLExtractor.format_sql(replaced['sql']),
            'param_count_match': replaced['param_count_match']
        })

    return results


def _merge_manual_ai_results(manual_results: List[Dict], ai_results: List[Dict]) -> List[Dict]:
    """
    合并规则模式和AI模式的结果
    优先使用规则模式的完整SQL，AI模式补充规则未识别的SQL
    """
    seen_sqls = set()
    merged = []

    for r in manual_results:
        sql_norm = ' '.join(r['sql'].lower().split())
        if sql_norm and sql_norm not in seen_sqls:
            seen_sqls.add(sql_norm)
            merged.append(r)

    for r in ai_results:
        sql_norm = ' '.join(r['sql'].lower().split())
        if sql_norm and sql_norm not in seen_sqls:
            seen_sqls.add(sql_norm)
            merged.append(r)

    return merged


def _deduplicate_results(results: List[Dict]) -> List[Dict]:
    """SQL结果去重"""
    seen = set()
    unique = []
    for r in results:
        sql_norm = ' '.join(r['sql'].lower().split())
        if sql_norm not in seen:
            seen.add(sql_norm)
            unique.append(r)
    return unique


@app.post("/api/format")
async def format_sql(request: FormatRequest):
    """SQL格式化接口"""
    try:
        formatted = SQLExtractor.format_sql(request.sql)
        return {
            'success': True,
            'formatted': formatted
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/upload")
async def upload_files(files: List[UploadFile] = File(...)):
    """文件上传接口"""
    try:
        processed_files = []
        for file in files:
            content = await file.read()
            file_obj = io.BytesIO(content)
            result = file_processor.process_file_stream(file_obj, file.filename)
            processed_files.append(result)

        merged_content = '\n'.join(f['content'] for f in processed_files if f['success'])

        return {
            'success': True,
            'merged_content': merged_content,
            'files': processed_files
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/ai/test")
async def test_ai_connection(
    api_key: str = Form(...),
    base_url: str = Form("https://api.openai.com/v1")
):
    """测试OpenAI连接"""
    ai_client = AIClient(api_key=api_key, base_url=base_url)
    return ai_client.test_connection()


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
