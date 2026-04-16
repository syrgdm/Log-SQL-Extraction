"""
API路由模块

定义FastAPI路由和端点处理函数
"""

import time
import tempfile
import os
from typing import List, Optional

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import PlainTextResponse
import sqlparse

from app.models import (
    ExtractRequest, ExtractResponse, SQLResult, HealthResponse,
    ExtractMode, ManualRuleConfig, AIConfig, SQLType
)
from app.core.log_parser import LogParser
from app.core.prefix_filter import PrefixFilter
from app.core.sql_extractor import SQLExtractor, ExtractedSQL
from app.core.param_mapper import ParamMapper
from app.core.ai_client import AIExtractor
from app.config import settings


# 创建路由
router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查端点
    
    返回服务状态和可用功能
    """
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        features={
            "manual_extraction": True,
            "ai_extraction": True,
            "file_upload": True,
            "sql_format": True,
            "param_replace": True
        }
    )


@router.post("/extract", response_model=ExtractResponse)
async def extract_sql(request: ExtractRequest):
    """SQL提取端点
    
    从文本中提取SQL语句，支持AI自动模式和手动规则模式
    """
    start_time = time.time()
    
    # 验证输入
    if not request.text:
        raise HTTPException(status_code=400, detail="输入文本不能为空")
    
    try:
        # 执行提取
        results, used_mode, errors = await _process_extraction(request)
        
        # 去重
        if request.enable_deduplication:
            results = _deduplicate_results(results)
        
        # 格式化
        if request.enable_format:
            results = _format_sql_results(results)
        
        # 构建响应
        processing_time = int((time.time() - start_time) * 1000)
        
        return ExtractResponse(
            success=True,
            message=f"成功提取 {len(results)} 条SQL",
            total_count=len(results),
            unique_count=len(results) if request.enable_deduplication else len(results),
            results=results,
            used_mode=used_mode,
            processing_time_ms=processing_time,
            errors=errors
        )
        
    except Exception as e:
        processing_time = int((time.time() - start_time) * 1000)
        return ExtractResponse(
            success=False,
            message=f"提取失败: {str(e)}",
            total_count=0,
            unique_count=0,
            results=[],
            used_mode=request.mode,
            processing_time_ms=processing_time,
            errors=[str(e)]
        )


@router.post("/extract/file", response_model=ExtractResponse)
async def extract_sql_from_file(
    file: UploadFile = File(...),
    mode: ExtractMode = Form(ExtractMode.MANUAL),
    match_prefixes: str = Form("Logic SQL:,Actual SQL:"),
    sql_start_prefix: Optional[str] = Form(None),
    param_prefix: str = Form(":::"),
    redundant_filters: str = Form(""),
    sql_end_markers: str = Form(";"),
    enable_param_replace: bool = Form(True),
    enable_deduplication: bool = Form(False),
    enable_format: bool = Form(True),
    ai_api_key: Optional[str] = Form(None),
    ai_model: str = Form("gpt-3.5-turbo"),
    ai_auto_fallback: bool = Form(True)
):
    """从文件提取SQL端点
    
    支持上传日志文件进行SQL提取
    """
    start_time = time.time()
    errors = []
    
    try:
        # 验证文件
        if not file.filename:
            raise HTTPException(status_code=400, detail="未选择文件")
        
        # 检查文件大小
        file.file.seek(0, 2)
        file_size = file.file.tell()
        file.file.seek(0)
        
        if file_size > settings.max_file_size:
            raise HTTPException(
                status_code=400, 
                detail=f"文件过大，最大支持 {settings.max_file_size / 1024 / 1024}MB"
            )
        
        # 读取文件内容
        content = await file.read()
        
        # 解析编码
        parser = LogParser()
        text = parser.decode_content(content)
        
        # 构建请求
        manual_config = ManualRuleConfig(
            match_prefixes=[p.strip() for p in match_prefixes.split(",") if p.strip()],
            sql_start_prefix=sql_start_prefix,
            param_prefix=param_prefix,
            redundant_filters=[f.strip() for f in redundant_filters.split(",") if f.strip()],
            sql_end_markers=[m.strip() for m in sql_end_markers.split(",") if m.strip()],
            enable_param_replace=enable_param_replace
        )
        
        ai_config = None
        if mode == ExtractMode.AUTO and ai_api_key:
            ai_config = AIConfig(
                api_key=ai_api_key,
                model=ai_model,
                auto_fallback=ai_auto_fallback
            )
        
        request = ExtractRequest(
            mode=mode,
            text=text,
            manual_config=manual_config,
            ai_config=ai_config,
            enable_deduplication=enable_deduplication,
            enable_format=enable_format
        )
        
        # 执行提取
        results, used_mode, extract_errors = await _process_extraction(request)
        errors.extend(extract_errors)
        
        # 去重和格式化
        if enable_deduplication:
            results = _deduplicate_results(results)
        if enable_format:
            results = _format_sql_results(results)
        
        processing_time = int((time.time() - start_time) * 1000)
        
        return ExtractResponse(
            success=True,
            message=f"成功从文件提取 {len(results)} 条SQL",
            total_count=len(results),
            unique_count=len(results),
            results=results,
            used_mode=used_mode,
            processing_time_ms=processing_time,
            errors=errors
        )
        
    except HTTPException:
        raise
    except Exception as e:
        processing_time = int((time.time() - start_time) * 1000)
        return ExtractResponse(
            success=False,
            message=f"文件处理失败: {str(e)}",
            total_count=0,
            unique_count=0,
            results=[],
            used_mode=mode,
            processing_time_ms=processing_time,
            errors=[str(e)]
        )


@router.post("/format")
async def format_sql(sql: str = Form(...)):
    """SQL格式化端点
    
    使用sqlparse格式化SQL语句
    """
    try:
        formatted = sqlparse.format(
            sql,
            keyword_case='upper',
            identifier_case='lower',
            reindent=True,
            indent_width=4
        )
        return {"success": True, "formatted_sql": formatted}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/export/sql")
async def export_sql(results: List[SQLResult]):
    """导出SQL文件端点
    
    将提取结果导出为.sql文件格式
    """
    lines = []
    lines.append("-- SQL导出文件")
    lines.append(f"-- 共 {len(results)} 条SQL")
    lines.append("")
    
    for i, result in enumerate(results, 1):
        lines.append(f"-- SQL {i} [{result.sql_type}]")
        
        if result.replaced_sql:
            lines.append(result.replaced_sql)
        elif result.formatted_sql:
            lines.append(result.formatted_sql)
        else:
            lines.append(result.original_sql)
        
        lines.append("")
    
    content = "\n".join(lines)
    return PlainTextResponse(
        content=content,
        media_type="text/plain",
        headers={"Content-Disposition": "attachment; filename=extracted.sql"}
    )


# ============ 内部函数 ============

async def _process_extraction(request: ExtractRequest) -> tuple:
    """处理提取逻辑
    
    Args:
        request: 提取请求
        
    Returns:
        (结果列表, 实际使用的模式, 错误列表)
    """
    errors = []
    
    # 步骤1：日志切片
    parser = LogParser()
    match_prefixes = request.manual_config.match_prefixes if request.manual_config else ["Logic SQL:", "Actual SQL:"]
    fragments = parser.parse(request.text, match_prefixes)
    
    if not fragments:
        return [], request.mode, ["未找到可处理的日志片段"]
    
    # 步骤2：前缀过滤
    if request.manual_config:
        prefix_filter = PrefixFilter(request.manual_config.match_prefixes)
        fragments = prefix_filter.filter_stream(fragments)
    
    if not fragments:
        return [], request.mode, ["前缀过滤后无匹配片段"]
    
    # 步骤3：SQL提取
    extracted_sqls = []
    used_mode = request.mode
    
    if request.mode == ExtractMode.AUTO and request.ai_config:
        # AI模式
        try:
            ai_extractor = AIExtractor(request.ai_config)
            ai_results, used_ai, ai_errors = ai_extractor.extract(
                fragments,
                fallback_extractor=_create_rule_extractor(request.manual_config)
            )
            errors.extend(ai_errors)
            
            for result in ai_results:
                extracted_sqls.append(ExtractedSQL(
                    sql=result["sql"],
                    sql_type=result["sql_type"],
                    params=result.get("params"),
                    raw_fragment="",
                    extract_method=result.get("extract_method", "ai")
                ))
            
            if not used_ai:
                used_mode = ExtractMode.MANUAL
                
        except Exception as e:
            errors.append(f"AI提取失败: {str(e)}")
            # 降级到规则模式
            if request.ai_config and request.ai_config.auto_fallback:
                used_mode = ExtractMode.MANUAL
                extractor = _create_rule_extractor(request.manual_config)
                extracted_sqls = extractor.extract_from_fragments(fragments)
    
    if used_mode == ExtractMode.MANUAL or not extracted_sqls:
        # 手动规则模式
        extractor = _create_rule_extractor(request.manual_config)
        extracted_sqls = extractor.extract_from_fragments(fragments)
        used_mode = ExtractMode.MANUAL
    
    # 步骤4：参数替换
    results = []
    param_mapper = ParamMapper()
    
    for i, extracted in enumerate(extracted_sqls):
        replaced_sql = None
        
        if extracted.params and request.manual_config and request.manual_config.enable_param_replace:
            replace_result = param_mapper.smart_replace(
                extracted.sql,
                extracted.params,
                extracted.sql_type.value
            )
            if replace_result.success:
                replaced_sql = replace_result.replaced_sql
        
        results.append(SQLResult(
            index=i + 1,
            sql_type=extracted.sql_type,
            original_sql=extracted.sql,
            formatted_sql=None,
            params=extracted.params,
            replaced_sql=replaced_sql,
            source_fragment=extracted.raw_fragment[:200] if extracted.raw_fragment else "",
            extract_method=extracted.extract_method
        ))
    
    return results, used_mode, errors


def _create_rule_extractor(config: ManualRuleConfig) -> SQLExtractor:
    """创建规则提取器
    
    Args:
        config: 手动规则配置
        
    Returns:
        SQL提取器实例
    """
    if not config:
        return SQLExtractor()
    
    return SQLExtractor(
        sql_start_prefix=config.sql_start_prefix,
        param_prefix=config.param_prefix,
        sql_end_markers=config.sql_end_markers,
        redundant_filters=config.redundant_filters
    )


def _deduplicate_results(results: List[SQLResult]) -> List[SQLResult]:
    """去重结果
    
    Args:
        results: 原始结果列表
        
    Returns:
        去重后的结果列表
    """
    seen = set()
    unique_results = []
    
    for result in results:
        # 使用原始SQL作为去重键
        key = result.original_sql.strip().lower()
        if key not in seen:
            seen.add(key)
            unique_results.append(result)
    
    # 重新编号
    for i, result in enumerate(unique_results, 1):
        result.index = i
    
    return unique_results


def _format_sql_results(results: List[SQLResult]) -> List[SQLResult]:
    """格式化SQL结果
    
    Args:
        results: 原始结果列表
        
    Returns:
        格式化后的结果列表
    """
    for result in results:
        try:
            # 格式化原始SQL
            result.formatted_sql = sqlparse.format(
                result.original_sql,
                keyword_case='upper',
                identifier_case='lower',
                reindent=True,
                indent_width=4
            )
            
            # 格式化替换后的SQL
            if result.replaced_sql:
                result.replaced_sql = sqlparse.format(
                    result.replaced_sql,
                    keyword_case='upper',
                    identifier_case='lower',
                    reindent=True,
                    indent_width=4
                )
        except Exception:
            # 格式化失败，保留原样
            pass
    
    return results
