"""
FastAPI主应用
日志SQL提取工具后端服务
"""
import os
import time
import asyncio
from datetime import datetime
from typing import Optional
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import settings, DEFAULT_RULES
from backend.models.schemas import (
    ExtractRequest,
    ExtractResponse,
    SQLItem,
    FileUploadResponse,
    FormatRequest,
    FormatResponse,
    HealthResponse,
    ConfigResponse,
    ExtractionRules
)
from backend.services.extraction_service import SQLExtractionService, create_extraction_service
from backend.utils.sql_formatter import format_sql


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="从日志中提取SQL语句的Web工具",
    docs_url="/docs",
    redoc_url="/redoc"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", response_class=JSONResponse)
async def root():
    """
    根路径，返回API信息
    """
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "endpoints": {
            "extract": "/api/extract",
            "upload": "/api/upload",
            "format": "/api/format",
            "config": "/api/config",
            "health": "/api/health"
        }
    }


@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    """
    健康检查接口
    """
    return HealthResponse(
        status="ok",
        version=settings.APP_VERSION,
        timestamp=datetime.now().isoformat()
    )


@app.get("/api/config", response_model=ConfigResponse)
async def get_config():
    """
    获取默认配置
    """
    return ConfigResponse(
        default_rules=ExtractionRules(**DEFAULT_RULES),
        max_file_size_mb=settings.MAX_FILE_SIZE_MB,
        supported_encodings=["utf-8", "gbk"]
    )


@app.post("/api/extract", response_model=ExtractResponse)
async def extract_sql(request: ExtractRequest):
    """
    SQL提取接口
    
    从日志内容中提取SQL语句，支持AI模式和规则模式
    
    Args:
        request: 提取请求，包含日志内容、模式和规则配置
        
    Returns:
        提取结果，包含SQL列表和处理信息
    """
    start_time = time.time()
    errors = []
    
    if not request.log_content or not request.log_content.strip():
        return ExtractResponse(
            success=False,
            message="日志内容为空",
            sql_list=[],
            total_count=0,
            processing_time=time.time() - start_time,
            errors=["日志内容为空"]
        )
    
    rules = request.rules or ExtractionRules(**DEFAULT_RULES)
    
    ai_config = None
    if request.mode == "ai" and request.ai_config:
        ai_config = {
            "api_key": request.ai_config.api_key,
            "base_url": request.ai_config.base_url,
            "model": request.ai_config.model,
            "temperature": request.ai_config.temperature,
            "max_tokens": request.ai_config.max_tokens,
            "timeout": settings.AI_TIMEOUT_SECONDS
        }
    
    service = create_extraction_service(rules=rules, ai_config=ai_config)
    
    result = service.extract(
        log_content=request.log_content,
        mode=request.mode,
        fallback_to_rules=request.fallback_to_rules
    )
    
    return ExtractResponse(
        success=result.success,
        message=result.message or f"成功提取 {result.total_count} 条SQL",
        sql_list=result.sql_list,
        total_count=result.total_count,
        dedup_count=result.dedup_count,
        mode_used=result.mode_used,
        processing_time=result.processing_time,
        errors=result.errors
    )


@app.post("/api/upload", response_model=FileUploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    encoding: Optional[str] = Form(default="utf-8")
):
    """
    文件上传接口
    
    支持上传.txt和.log文件，返回文件内容预览
    
    Args:
        file: 上传的文件
        encoding: 文件编码（utf-8或gbk）
        
    Returns:
        文件信息，包含内容预览
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名为空")
    
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in [".txt", ".log"]:
        raise HTTPException(status_code=400, detail="仅支持.txt和.log文件")
    
    content = await file.read()
    file_size = len(content)
    
    if file_size > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"文件大小超过限制（最大{settings.MAX_FILE_SIZE_MB}MB）"
        )
    
    encodings_to_try = [encoding] if encoding else ["utf-8", "gbk"]
    decoded_content = None
    used_encoding = None
    
    for enc in encodings_to_try:
        try:
            decoded_content = content.decode(enc)
            used_encoding = enc
            break
        except UnicodeDecodeError:
            continue
    
    if decoded_content is None:
        raise HTTPException(
            status_code=400,
            detail="无法解码文件，请检查文件编码"
        )
    
    lines = decoded_content.split("\n")
    line_count = len(lines)
    
    preview_lines = lines[:50]
    content_preview = "\n".join(preview_lines)
    if line_count > 50:
        content_preview += f"\n... (共{line_count}行)"
    
    return FileUploadResponse(
        success=True,
        message="文件上传成功",
        file_name=file.filename,
        file_size=file_size,
        line_count=line_count,
        content_preview=content_preview
    )


@app.post("/api/upload/extract", response_model=ExtractResponse)
async def upload_and_extract(
    file: UploadFile = File(...),
    mode: str = Form(default="rule"),
    encoding: Optional[str] = Form(default="utf-8"),
    match_prefixes: Optional[str] = Form(default=None),
    sql_start_prefix: Optional[str] = Form(default=None),
    param_prefix: Optional[str] = Form(default=":::"),
    filter_words: Optional[str] = Form(default=None),
    enable_param_replace: bool = Form(default=True),
    enable_dedup: bool = Form(default=False),
    enable_format: bool = Form(default=True),
    fallback_to_rules: bool = Form(default=True),
    api_key: Optional[str] = Form(default=None),
    base_url: Optional[str] = Form(default=None),
    model: Optional[str] = Form(default=None)
):
    """
    文件上传并提取SQL接口
    
    上传文件后直接提取SQL，适用于大文件处理
    
    Args:
        file: 上传的文件
        mode: 提取模式（ai/rule）
        encoding: 文件编码
        其他参数: 提取规则配置
        
    Returns:
        提取结果
    """
    start_time = time.time()
    
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名为空")
    
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in [".txt", ".log"]:
        raise HTTPException(status_code=400, detail="仅支持.txt和.log文件")
    
    content = await file.read()
    file_size = len(content)
    
    if file_size > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"文件大小超过限制（最大{settings.MAX_FILE_SIZE_MB}MB）"
        )
    
    encodings_to_try = [encoding] if encoding else ["utf-8", "gbk"]
    log_content = None
    
    for enc in encodings_to_try:
        try:
            log_content = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    
    if log_content is None:
        raise HTTPException(
            status_code=400,
            detail="无法解码文件，请检查文件编码"
        )
    
    rules = ExtractionRules(
        match_prefixes=match_prefixes.split(",") if match_prefixes else DEFAULT_RULES["match_prefixes"],
        sql_start_prefix=sql_start_prefix.split(",") if sql_start_prefix else DEFAULT_RULES["sql_start_prefix"],
        param_prefix=param_prefix or DEFAULT_RULES["param_prefix"],
        filter_words=filter_words.split(",") if filter_words else [],
        enable_param_replace=enable_param_replace,
        enable_dedup=enable_dedup,
        enable_format=enable_format
    )
    
    ai_config = None
    if mode == "ai":
        ai_config = {
            "api_key": api_key,
            "base_url": base_url or settings.OPENAI_BASE_URL,
            "model": model or settings.OPENAI_MODEL,
            "temperature": settings.OPENAI_TEMPERATURE,
            "max_tokens": settings.OPENAI_MAX_TOKENS,
            "timeout": settings.AI_TIMEOUT_SECONDS
        }
    
    service = create_extraction_service(rules=rules, ai_config=ai_config)
    
    result = service.extract_from_file(
        file_content=log_content,
        mode=mode,
        fallback_to_rules=fallback_to_rules
    )
    
    return ExtractResponse(
        success=result.success,
        message=result.message or f"成功提取 {result.total_count} 条SQL",
        sql_list=result.sql_list,
        total_count=result.total_count,
        dedup_count=result.dedup_count,
        mode_used=result.mode_used,
        processing_time=result.processing_time,
        errors=result.errors
    )


@app.post("/api/format", response_model=FormatResponse)
async def format_sql_endpoint(request: FormatRequest):
    """
    SQL格式化接口
    
    对SQL语句进行格式化处理
    
    Args:
        request: 格式化请求，包含SQL和关键字大小写设置
        
    Returns:
        格式化后的SQL
    """
    if not request.sql or not request.sql.strip():
        raise HTTPException(status_code=400, detail="SQL内容为空")
    
    try:
        formatted = format_sql(request.sql, keyword_case=request.keyword_case)
        
        return FormatResponse(
            success=True,
            original_sql=request.sql,
            formatted_sql=formatted
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"格式化失败: {str(e)}")


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """
    HTTP异常处理器
    """
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "message": exc.detail,
            "sql_list": [],
            "total_count": 0,
            "processing_time": 0,
            "errors": [exc.detail]
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """
    通用异常处理器
    """
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": f"服务器内部错误: {str(exc)}",
            "sql_list": [],
            "total_count": 0,
            "processing_time": 0,
            "errors": [str(exc)]
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
