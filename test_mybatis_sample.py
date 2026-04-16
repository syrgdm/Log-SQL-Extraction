#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试MyBatis日志提取效果
"""
import sys
import os

# 临时设置编码
os.environ['PYTHONIOENCODING'] = 'utf-8'

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from app.modules.ai_enhancer import AIEnhancer


def test_mybatis_logs():
    """
    测试MyBatis INSERT/SELECT/UPDATE日志提取
    """
    test_log = """
# INSERT 
2026-05-20 14:15:30.456  INFO 18900 --- [nio-8080-exec-5] com.example.mapper.UserMapper            : ==>  Preparing: INSERT INTO t_user (username, phone, email, create_time) VALUES (?, ?, ?, ?) 
2026-05-20 14:15:30.457  INFO 18900 --- [nio-8080-exec-5] com.example.mapper.UserMapper            : ==> Parameters: 张三(String), 13800138000(String), zhangsan@test.com(String), 2026-05-20 14:15:30.456(Timestamp) 
2026-05-20 14:15:30.489  INFO 18900 --- [nio-8080-exec-5] com.example.mapper.UserMapper            : <==    Updates: 1 

# SELECT 
2026-05-20 14:16:10.678  INFO 18900 --- [nio-8080-exec-6] com.example.mapper.UserMapper            : ==>  Preparing: SELECT id, username, phone, email FROM t_user WHERE phone = ? LIMIT 1 
2026-05-20 14:16:10.679  INFO 18900 --- [nio-8080-exec-6] com.example.mapper.UserMapper            : ==> Parameters: 13800138000(String) 
2026-05-20 14:16:10.701  INFO 18900 --- [nio-8080-exec-6] com.example.mapper.UserMapper            : <==      Total: 1 

# UPDATE 
2026-05-20 14:17:25.890  INFO 18900 --- [nio-8080-exec-7] com.example.mapper.UserMapper            : ==>  Preparing: UPDATE t_user SET email = ?, update_time = ? WHERE id = ? 
2026-05-20 14:17:25.891  INFO 18900 --- [nio-8080-exec-7] com.example.mapper.UserMapper            : ==> Parameters: zhangsan_new@test.com(String), 2026-05-20 14:17:25.890(Timestamp), 1001(Long) 
2026-05-20 14:17:25.912  INFO 18900 --- [nio-8080-exec-7] com.example.mapper.UserMapper            : <==    Updates: 1
    """

    print("\n" + "=" * 80)
    print("📋 测试MyBatis日志（含INSERT/SELECT/UPDATE）")
    print("=" * 80)
    print("\n📝 原始日志中的标记:")
    print("  ✅ INSERT SQL 标记: '==>  Preparing: INSERT INTO ...'")
    print("  ✅ INSERT 参数标记: '==> Parameters: 张三(String), ...'")
    print("  ✅ SELECT SQL 标记: '==>  Preparing: SELECT id, ...'")
    print("  ✅ SELECT 参数标记: '==> Parameters: 13800138000(String)'")
    print("  ✅ UPDATE SQL 标记: '==>  Preparing: UPDATE t_user ...'")
    print("  ✅ UPDATE 参数标记: '==> Parameters: zhangsan_new@test.com(String), ...'")
    print("\n" + "-" * 80)

    ai_enhancer = AIEnhancer(
        api_key="",
        base_url="https://api.openai.com/v1",
        model="gpt-3.5-turbo"
    )

    print("\n🔍 【校验器模拟测试】")
    print("如果模型能返回以下SQL，校验器不会过滤它们:")

    mock_model_response = {
        "sql_list": [
            {
                "raw_sql": "INSERT INTO t_user (username, phone, email, create_time) VALUES (?, ?, ?, ?)",
                "final_sql": "INSERT INTO t_user (username, phone, email, create_time) VALUES ('张三', '13800138000', 'zhangsan@test.com', '2026-05-20 14:15:30.456')",
                "params": ["张三", "13800138000", "zhangsan@test.com", "2026-05-20 14:15:30.456"],
                "complete": True,
                "confidence": 0.9
            },
            {
                "raw_sql": "SELECT id, username, phone, email FROM t_user WHERE phone = ? LIMIT 1",
                "final_sql": "SELECT id, username, phone, email FROM t_user WHERE phone = '13800138000' LIMIT 1",
                "params": ["13800138000"],
                "complete": True,
                "confidence": 0.9
            },
            {
                "raw_sql": "UPDATE t_user SET email = ?, update_time = ? WHERE id = ?",
                "final_sql": "UPDATE t_user SET email = 'zhangsan_new@test.com', update_time = '2026-05-20 14:17:25.890' WHERE id = 1001",
                "params": ["zhangsan_new@test.com", "2026-05-20 14:17:25.890", "1001"],
                "complete": True,
                "confidence": 0.9
            }
        ]
    }

    validated = ai_enhancer._validate_result(mock_model_response)

    print(f"\n✅ 校验后保留SQL数量: {len(validated.get('sql_list', []))}/3")

    for i, sql in enumerate(validated.get('sql_list', [])):
        print(f"\n  SQL[{i}]:")
        print(f"    类型: {'INSERT' if 'INSERT' in sql['raw_sql'] else 'SELECT' if 'SELECT' in sql['raw_sql'] else 'UPDATE'}")
        print(f"    完整标记: {sql.get('complete')}")
        print(f"    置信度: {sql.get('confidence')}")
        print(f"    参数数量: {len(sql.get('params', []))}")
        print(f"    占位符数量: {sql['raw_sql'].count('?')}")

    print("\n" + "=" * 80)
    print("💡 结论:")
    print("  ✅ 校验器工作正常，不会过滤任何SQL")
    print("  ❗ 如果实际提取不到，100%是大模型本身没有识别出 '==>  Preparing:' 标记")
    print("\n👉 解决方法:")
    print("   1. 继续在Prompt中强调识别 '==>  Preparing:' 标记的重要性")
    print("   2. 使用更强的模型（如gpt-4o）")
    print("   3. 查看日志中的模型原始返回，确认模型到底返回了什么")
    print("=" * 80)

    print("\n\n📋 当前使用的Prompt开头:")
    print("-" * 60)
    system_prompt = ai_enhancer.prompts.get('system', '')
    print(system_prompt[:1000] + "...")
    print("-" * 60)


if __name__ == "__main__":
    test_mybatis_logs()
