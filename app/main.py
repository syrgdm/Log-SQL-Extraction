"""
FastAPI主服务
整合所有模块，提供REST接口
"""
import os
import sys
import time
import uuid
import logging
from datetime import datetime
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

load_dotenv()


def setup_logging():
    """
    配置日志系统
    支持文件路径配置、日志级别配置、大模型请求响应完整记录
    """
    log_file_path = os.getenv("LOG_FILE_PATH", "logs/app.log")
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    ai_log_enabled = os.getenv("AI_REQUEST_LOG_ENABLED", "true").lower() == "true"

    os.makedirs(os.path.dirname(log_file_path), exist_ok=True)

    level_map = {
        "DEBUG": logging.DEBUG,
        "INFO": logging.INFO,
        "WARNING": logging.WARNING,
        "ERROR": logging.ERROR
    }
    level = level_map.get(log_level, logging.INFO)

    log_format = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    root_logger.handlers.clear()

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(log_format)
    console_handler.setLevel(level)
    root_logger.addHandler(console_handler)

    file_handler = logging.FileHandler(log_file_path, encoding="utf-8")
    file_handler.setFormatter(log_format)
    file_handler.setLevel(level)
    root_logger.addHandler(file_handler)

    ai_logger = logging.getLogger("ai_request")
    ai_logger.setLevel(logging.INFO)
    ai_logger.propagate = False

    if ai_log_enabled:
        ai_file_path = os.path.join(os.path.dirname(log_file_path), "ai_requests.log")
        ai_file_handler = logging.FileHandler(ai_file_path, encoding="utf-8")
        ai_file_handler.setFormatter(log_format)
        ai_file_handler.setLevel(logging.INFO)
        ai_logger.addHandler(ai_file_handler)
        ai_logger.addHandler(console_handler)

        logging.info(f"AI请求日志已启用，文件路径: {ai_file_path}")

    logging.info(f"日志系统初始化完成，主日志文件: {log_file_path}, 级别: {log_level}")


setup_logging()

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

    logging.info(f"[{request_id}] 收到解析请求，模式: {request.mode}, 日志长度: {len(request.log_content)} 字符")
    logging.debug(f"[{request_id}] 请求配置: match_prefixes={request.match_prefixes}, enable_ai_fallback={request.enable_ai_fallback}")

    try:
        validator = ResultValidator()

        manual_results = await _manual_parse(request)

        trigger_ai = False
        ai_results = []

        if request.enable_ai_fallback and request.openai_api_key:
            ai_enhancer = AIEnhancer(
                api_key=request.openai_api_key,
                base_url=request.openai_base_url,
                model=request.openai_model
            )

            trigger_ai = ai_enhancer.should_trigger_ai(manual_results, request.log_content)

            if trigger_ai or request.mode == "ai":
                ai_result = ai_enhancer.extract_sql(request.log_content)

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

        total_elapsed = round(time.time() - start_time, 3)
        logging.info(f"[{request_id}] 解析成功! 提取SQL: {len(results)} 条, AI触发: {trigger_ai}, AI提取: {len(ai_results)} 条, 总耗时: {total_elapsed}s")

        return JSONResponse({
            'success': True,
            'count': len(results),
            'results': results,
            'ai_triggered': trigger_ai,
            'ai_count': len(ai_results),
            'validation': validation_report
        })

    except Exception as e:
        total_elapsed = round(time.time() - start_time, 3)
        error_msg = str(e)
        logging.error(f"[{request_id}] 解析失败! 错误: {error_msg}, 总耗时: {total_elapsed}s", exc_info=True)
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
