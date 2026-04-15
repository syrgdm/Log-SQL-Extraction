"""
FastAPI主服务
整合所有模块，提供REST接口
"""
import os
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
from .modules.file_processor import FileProcessor

load_dotenv()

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
    """
    try:
        results = []

        if request.mode == "ai" and request.openai_api_key:
            ai_client = AIClient(
                api_key=request.openai_api_key,
                base_url=request.openai_base_url,
                model=request.openai_model
            )
            ai_result = ai_client.extract_sql(request.log_content)

            if ai_result.get('success') and ai_result.get('results'):
                param_mapper = ParamMapper(request.param_prefix)
                for item in ai_result['results']:
                    params = item.get('params', [])
                    replaced = param_mapper.replace_params(
                        item['sql'], params, request.enable_param_replace
                    )
                    results.append({
                        'sql': replaced['sql'],
                        'original_sql': item['sql'],
                        'type': item.get('type', 'AI Extracted'),
                        'params': params,
                        'formatted': SQLExtractor.format_sql(replaced['sql']),
                        'param_count_match': replaced['param_count_match']
                    })

            elif request.enable_ai_fallback or not ai_result.get('success'):
                results = await _manual_parse(request)
        else:
            results = await _manual_parse(request)

        if request.enable_deduplicate:
            results = _deduplicate_results(results)

        return JSONResponse({
            'success': True,
            'count': len(results),
            'results': results
        })

    except Exception as e:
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
