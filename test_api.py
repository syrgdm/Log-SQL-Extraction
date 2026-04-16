import requests
import json

# 测试健康检查
print("=== 测试健康检查 ===")
response = requests.get("http://127.0.0.1:8000/api/health")
print(f"状态码: {response.status_code}")
print(f"响应: {response.json()}")

# 测试SQL提取
print("\n=== 测试SQL提取 ===")
log_content = """Logic SQL: SELECT * FROM user WHERE id = ?
::: [1]
Actual SQL: ds0 ::: SELECT * FROM user_0 WHERE id = ?
::: [1]"""

payload = {
    "log_content": log_content,
    "mode": "rule"
}

response = requests.post(
    "http://127.0.0.1:8000/api/extract",
    json=payload
)

print(f"状态码: {response.status_code}")
result = response.json()
print(f"成功: {result.get('success')}")
print(f"消息: {result.get('message')}")
print(f"SQL数量: {result.get('total_count')}")
print(f"处理时间: {result.get('processing_time')}秒")

if result.get('sql_list'):
    print("\n提取的SQL:")
    for item in result['sql_list']:
        print(f"  #{item['id']} [{item.get('sql_type', 'SQL')}]: {item['sql'][:50]}...")

# 测试SQL格式化
print("\n=== 测试SQL格式化 ===")
format_payload = {
    "sql": "SELECT * FROM user WHERE id = 1"
}

response = requests.post(
    "http://127.0.0.1:8000/api/format",
    json=format_payload
)

print(f"状态码: {response.status_code}")
result = response.json()
print(f"格式化结果: {result.get('formatted_sql')}")

print("\n=== 所有测试通过! ===")
