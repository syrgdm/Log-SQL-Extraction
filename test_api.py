"""
API测试脚本

测试日志SQL提取工具的各项API功能
"""

import requests
import json

BASE_URL = "http://localhost:8000"

def test_health():
    """测试健康检查端点"""
    print("=== 测试1: 健康检查 ===")
    r = requests.get(f"{BASE_URL}/api/health")
    result = r.json()
    print(f"状态: {result.get('status')}")
    print(f"版本: {result.get('version')}")
    print(f"功能: {result.get('features')}")
    print()

def test_extract_manual():
    """测试手动模式SQL提取"""
    print("=== 测试2: 手动模式提取SQL ===")
    log_text = """2026-04-15 10:30:45 INFO ShardingSphere-SQL:73 - Logic SQL: SELECT id, name FROM users WHERE status = ?
2026-04-15 10:30:45 INFO ShardingSphere-SQL:73 - Actual SQL: ds0 ::: SELECT id, name FROM users WHERE status = ? ::: [1]"""
    
    r = requests.post(f"{BASE_URL}/api/extract", json={
        "mode": "manual",
        "text": log_text,
        "enable_format": True
    })
    result = r.json()
    print(f"成功: {result.get('success')}")
    print(f"消息: {result.get('message')}")
    print(f"提取SQL数量: {result.get('total_count')}")
    print(f"使用模式: {result.get('used_mode')}")
    print(f"处理时间: {result.get('processing_time_ms')}ms")
    
    for sql in result.get("results", []):
        print(f"\n  SQL #{sql.get('index')} [{sql.get('sql_type')}]:")
        print(f"    原始SQL: {sql.get('original_sql')}")
        print(f"    格式化SQL:\n{sql.get('formatted_sql')}")
    print()

def test_format_sql():
    """测试SQL格式化端点"""
    print("=== 测试3: SQL格式化 ===")
    r = requests.post(f"{BASE_URL}/api/format", data={
        "sql": "select id,name from users where id=1 and status='active'"
    })
    result = r.json()
    print(f"成功: {result.get('success')}")
    print(f"格式化结果:")
    print(result.get("formatted_sql"))
    print()

def test_extract_with_params():
    """测试参数替换功能"""
    print("=== 测试4: 参数替换 ===")
    log_text = "Logic SQL: SELECT * FROM t_admin_cert WHERE admin_info_id = ? ::: [6]"
    
    r = requests.post(f"{BASE_URL}/api/extract", json={
        "mode": "manual",
        "text": log_text,
        "enable_format": True,
        "manual_config": {
            "match_prefixes": ["Logic SQL:", "Actual SQL:"],
            "param_prefix": ":::",
            "enable_param_replace": True
        }
    })
    result = r.json()
    print(f"成功: {result.get('success')}")
    print(f"提取SQL数量: {result.get('total_count')}")
    
    for sql in result.get("results", []):
        print(f"\n  原始SQL: {sql.get('original_sql')}")
        print(f"  参数: {sql.get('params')}")
        print(f"  替换后SQL: {sql.get('replaced_sql')}")
    print()

if __name__ == "__main__":
    print("日志SQL提取工具 - API测试\n")
    print("=" * 50)
    
    try:
        test_health()
        test_extract_manual()
        test_format_sql()
        test_extract_with_params()
        
        print("=" * 50)
        print("所有测试完成!")
        
    except Exception as e:
        print(f"测试失败: {e}")
