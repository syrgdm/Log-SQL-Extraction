#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
AI模式调试脚本
用于排查大模型调用和SQL提取问题
"""
import sys
import os
import logging

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from app.modules.ai_enhancer import AIEnhancer


def test_ai_extraction():
    """
    测试AI提取功能，查看完整的请求响应日志
    """
    print("\n" + "=" * 80)
    print("🔍 AI模式调试工具")
    print("=" * 80)

    api_key = input("\n请输入OpenAI API Key (回车跳过): ").strip()
    base_url = input("请输入API Base URL (默认 https://api.openai.com/v1): ").strip() or "https://api.openai.com/v1"
    model = input("请输入模型名称 (默认 gpt-3.5-turbo): ").strip() or "gpt-3.5-turbo"

    test_log = """
2024-01-15 10:30:45.123 DEBUG 12345 --- [main] c.e.mapper.UserMapper.selectById         : ==>  Preparing: SELECT id, username, email, create_time FROM sys_user WHERE id = ? AND status = ?
2024-01-15 10:30:45.125 DEBUG 12345 --- [main] c.e.mapper.UserMapper.selectById         : ==> Parameters: 1001(Long), 1(Integer)
2024-01-15 10:30:45.130 DEBUG 12345 --- [main] c.e.mapper.UserMapper.selectById         : <==      Total: 1
    """

    print(f"\n📝 使用测试日志 (MyBatis标准格式):")
    print(test_log)
    print("\n🚀 开始调用AI...")

    ai_enhancer = AIEnhancer(
        api_key=api_key,
        base_url=base_url,
        model=model
    )

    print(f"\n⚙️  配置信息:")
    print(f"   - API地址: {ai_enhancer.base_url}")
    print(f"   - 模型: {ai_enhancer.model}")
    print(f"   - 分块大小: {ai_enhancer.prompts.get('chunk_size')}")
    print(f"   - Temperature: {ai_enhancer.prompts.get('temperature')}")
    print(f"   - JSON Mode: {ai_enhancer.prompts.get('enable_json_mode')}")

    result = ai_enhancer.extract_sql(test_log)

    print("\n📊 最终结果:")
    print(f"   Success: {result.get('success')}")
    print(f"   Fallback: {result.get('fallback')}")
    print(f"   Error: {result.get('error')}")
    print(f"   SQL数量: {len(result.get('sql_list', []))}")

    for i, sql in enumerate(result.get('sql_list', [])):
        print(f"\n   SQL[{i}]:")
        print(f"     - raw_sql: {sql.get('raw_sql')}")
        print(f"     - final_sql: {sql.get('final_sql')}")
        print(f"     - params: {sql.get('params')}")
        print(f"     - complete: {sql.get('complete')}")
        print(f"     - confidence: {sql.get('confidence')}")

    print("\n" + "=" * 80)
    print("💡 调试提示:")
    print("   1. 检查上面的请求payload是否正确")
    print("   2. 检查模型返回的原始内容是否包含有效的SQL")
    print("   3. 检查清洗后的JSON内容是否合法")
    print("   4. 若SQL未提取到，检查System Prompt是否需要调整")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    test_ai_extraction()
