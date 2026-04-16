#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
不同框架日志提取对比测试
用于排查为什么只能提取到ShardingSphere SQL的问题
"""
import sys
import os
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from app.modules.ai_enhancer import AIEnhancer


def test_framework_logs():
    """
    测试不同框架的日志提取
    """
    print("\n" + "=" * 80)
    print("🔍 不同框架日志提取对比测试")
    print("=" * 80)

    test_cases = [
        {
            "name": "1. MyBatis标准日志",
            "log": """
2024-01-15 10:30:45.123 DEBUG 12345 --- [main] c.e.mapper.UserMapper.selectById         : ==>  Preparing: SELECT id, username, email FROM sys_user WHERE id = ? AND status = ?
2024-01-15 10:30:45.125 DEBUG 12345 --- [main] c.e.mapper.UserMapper.selectById         : ==> Parameters: 1001(Long), 1(Integer)
2024-01-15 10:30:45.130 DEBUG 12345 --- [main] c.e.mapper.UserMapper.selectById         : <==      Total: 1
            """
        },
        {
            "name": "2. ShardingSphere日志",
            "log": """
2024-01-15 14:00:00.000 INFO  ShardingSphere-SQL -- : Logic SQL: SELECT o.* FROM t_order o WHERE o.user_id = ?
2024-01-15 14:00:00.001 INFO  ShardingSphere-SQL -- : Actual SQL: ds0 ::: SELECT o.* FROM t_order_0 o WHERE o.user_id = ? ::: [1001]
            """
        },
        {
            "name": "3. JDBC日志",
            "log": """
2024-01-15 11:00:00.000 INFO  [main] com.example.dao.UserDao: Executing SQL: SELECT * FROM sys_role WHERE role_id IN (?, ?, ?)
2024-01-15 11:00:00.001 INFO  [main] com.example.dao.UserDao: Parameters: [1, 2, 3]
            """
        },
        {
            "name": "4. Hibernate日志",
            "log": """
Hibernate: select user0_.id as id1_0_, user0_.username as username2_0_ from sys_user user0_ where user0_.username=?
binding parameter [1] as [VARCHAR] - [admin]
            """
        }
    ]

    ai_enhancer = AIEnhancer(
        api_key="test",  # 不实际调用，只看校验逻辑
        base_url="https://api.openai.com/v1",
        model="gpt-3.5-turbo"
    )

    print("\n📊 【模拟大模型返回结果的校验测试】")
    print("测试：直接给校验器喂不同框架的SQL，看是否会被过滤")

    mock_results = {
        "sql_list": [
            {
                "raw_sql": "SELECT id, username, email FROM sys_user WHERE id = ? AND status = ?",
                "final_sql": "SELECT id, username, email FROM sys_user WHERE id = 1001 AND status = 1",
                "params": ["1001", "1"],
                "complete": True,
                "confidence": 0.9
            },
            {
                "raw_sql": "SELECT o.* FROM t_order o WHERE o.user_id = ?",
                "final_sql": "SELECT o.* FROM t_order o WHERE o.user_id = 1001",
                "params": ["1001"],
                "complete": True,
                "confidence": 0.95
            },
            {
                "raw_sql": "SELECT * FROM sys_role WHERE role_id IN (?, ?, ?)",
                "final_sql": "SELECT * FROM sys_role WHERE role_id IN (1, 2, 3)",
                "params": ["1", "2", "3"],
                "complete": True,
                "confidence": 0.85
            },
            {
                "raw_sql": "select user0_.id as id1_0_, user0_.username as username2_0_ from sys_user user0_ where user0_.username=?",
                "final_sql": "select user0_.id as id1_0_, user0_.username as username2_0_ from sys_user user0_ where user0_.username='admin'",
                "params": ["admin"],
                "complete": True,
                "confidence": 0.8
            }
        ]
    }

    print("\n📋 输入到校验器的SQL列表:")
    for i, sql in enumerate(mock_results["sql_list"]):
        print(f"  [{i}] {sql['raw_sql'][:60]}... (置信度: {sql['confidence']})")

    validated = ai_enhancer._validate_result(mock_results)

    print(f"\n✅ 校验后保留的SQL数量: {len(validated.get('sql_list', []))}")
    for i, sql in enumerate(validated.get('sql_list', [])):
        print(f"  [{i}] {sql['raw_sql'][:60]}... (置信度: {sql['confidence']}, 完整: {sql['complete']})")

    print("\n" + "-" * 60)
    print("🔍 结论: 校验器是否过滤了非Sharding的SQL?")
    print(f"    输入: {len(mock_results['sql_list'])} 条")
    print(f"    输出: {len(validated.get('sql_list', []))} 条")
    print(f"    校验器问题: {'❌ 有过滤！' if len(validated.get('sql_list', [])) < len(mock_results['sql_list']) else '✅ 校验器正常'}")

    print("\n" + "=" * 80)
    print("💡 问题分析:")
    print("1. 如果校验器没有过滤SQL，那问题出在大模型本身没有返回非Sharding的SQL")
    print("   -> 需要加强Prompt，强制模型提取所有框架的SQL")
    print("2. 如果校验器过滤了，那就是校验逻辑问题")
    print("   -> 需要进一步放宽校验条件")
    print("=" * 80)


if __name__ == "__main__":
    test_framework_logs()
