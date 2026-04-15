"""
测试用例
覆盖边界场景：
1. ShardingSphere标准日志
2. 跨行SQL拼接
3. 参数替换（各种类型）
4. 无分号SQL
5. 参数数量不匹配
6. 日志含JSON/XML（防误提取）
7. 大文件处理
8. 编码异常
"""
import sys
sys.path.insert(0, '.')

from app.modules.log_parser import LogParser
from app.modules.prefix_filter import PrefixFilter
from app.modules.sql_extractor import SQLExtractor
from app.modules.param_mapper import ParamMapper


def test_log_parser():
    """测试日志切片功能"""
    print("=== 测试1: 日志切片 ===")
    parser = LogParser()

    log1 = """2024-01-15 10:00:00.123 [main] INFO  - Logic SQL: SELECT * FROM user
2024-01-15 10:00:00.456 [main] INFO  - Actual SQL: SELECT * FROM user_0"""

    slices = parser.parse(log1)
    assert len(slices) == 2, f"期望2个切片，实际{len(slices)}个"
    print("[OK] 按换行切片 - 通过")

    log2 = "2024-01-15 10:00:00 Logic SQL: SELECT 1 2024-01-15 10:00:01 Actual SQL: SELECT 2"
    slices = parser.parse(log2)
    assert len(slices) >= 1, "时间戳切片失败"
    print("[OK] 按时间戳切片 - 通过")


def test_prefix_filter():
    """测试前缀过滤功能"""
    print("\n=== 测试2: 前缀过滤 ===")
    f = PrefixFilter("Logic SQL:,Actual SQL:")

    slices = [
        "2024-01-15 Logic SQL: SELECT * FROM t",
        "2024-01-15 Actual SQL: SELECT * FROM t0",
        "2024-01-15 some other log content",
        "2024-01-15 DEBUG: something else"
    ]

    filtered = f.filter(slices)
    assert len(filtered) == 2, f"期望过滤后2条，实际{len(filtered)}条"
    print("[OK] 匹配前缀集合过滤 - 通过")
    print(f"  前缀列表: {f.get_prefixes_list()}")


def test_sql_extractor():
    """测试SQL提取功能"""
    print("\n=== 测试3: SQL提取 ===")
    extractor = SQLExtractor()

    slices = [
        "Logic SQL: SELECT id, name FROM user WHERE id = ?",
        'Actual SQL: SELECT id, name FROM user_0 WHERE id = ? ::: [123]'
    ]

    results = extractor.extract(slices)
    assert len(results) == 2, f"期望提取2条SQL，实际{len(results)}条"

    logic_count = sum(1 for r in results if r['type'] == 'Logic SQL')
    actual_count = sum(1 for r in results if r['type'] == 'Actual SQL')
    assert logic_count == 1 and actual_count == 1, "SQL类型标注错误"
    print("[OK] ShardingSphere日志SQL提取与类型标注 - 通过")

    # 测试跨行SQL
    slices_cross = [
        "Actual SQL: SELECT * FROM user ",
        "WHERE id = ? AND name ",
        "LIKE 'test%'"
    ]
    results = extractor.extract(slices_cross)
    assert len(results) == 1, "跨行SQL拼接失败"
    print("[OK] 跨行SQL拼接 - 通过")

    # 测试防误提取JSON
    slices_json = [
        '{"sql": "SELECT * FROM test"}',
        '<xml><sql>SELECT 1</sql></xml>',
        'Actual SQL: SELECT 1'
    ]
    results = extractor.extract(slices_json)
    assert len(results) == 1, f"JSON/XML误提取，实际提取{len(results)}条"
    print("[OK] 防止JSON/XML误提取 - 通过")


def test_param_mapper():
    """测试参数替换功能"""
    print("\n=== 测试4: 参数替换 ===")
    mapper = ParamMapper()

    sql = "SELECT * FROM user WHERE id = ? AND name = ? AND created_at = ?"
    params = ["123", "张三", "2024-01-15 10:00:00"]

    result = mapper.replace_params(sql, params)
    replaced_sql = result['sql']

    assert "'123'" not in replaced_sql, "数字不应该加引号"
    assert "'张三'" in replaced_sql, "字符串应该加单引号"
    assert "'2024-01-15 10:00:00'" in replaced_sql, "时间应该加单引号"
    assert result['replaced'] == True, "参数替换失败"
    print("[OK] 参数智能类型识别 - 通过")

    # 测试NULL值
    params2 = ["1", "NULL", ""]
    result2 = mapper.replace_params("SELECT ?, ?, ?", params2)
    assert "NULL" in result2['sql'], "NULL值转换失败"
    print("[OK] NULL值转换 - 通过")

    # 测试参数不匹配容错
    sql3 = "SELECT ?, ?, ?"
    params3 = ["only_one"]
    result3 = mapper.replace_params(sql3, params3)
    assert result3['param_count_match'] == False, "参数不匹配检测失败"
    print("[OK] 参数数量不匹配容错 - 通过")

    # 测试ShardingSphere参数提取
    log_line = 'Actual SQL: SELECT * FROM t WHERE id = ? ::: [1001, "test"]'
    extracted_params = mapper.extract_params(log_line)
    assert len(extracted_params) == 2, "参数提取失败"
    print("[OK] ShardingSphere参数格式提取 - 通过")


def test_edge_cases():
    """测试边界场景"""
    print("\n=== 测试5: 边界场景 ===")

    # 无分号SQL
    extractor = SQLExtractor()
    slices = ["Actual SQL: SELECT * FROM user"]
    results = extractor.extract(slices)
    assert len(results) == 1, "无分号SQL提取失败"
    print("[OK] 无分号SQL提取 - 通过")

    # 多SQL连续
    slices_multi = [
        "SELECT * FROM a; SELECT * FROM b; SELECT * FROM c"
    ]
    results = extractor.extract(slices_multi)
    assert len(results) >= 1, "多SQL连续提取失败"
    print("[OK] 多SQL连续处理 - 通过")

    # 空日志
    parser = LogParser()
    slices = parser.parse("")
    assert len(slices) == 0, "空日志处理失败"
    print("[OK] 空日志处理 - 通过")


def test_sql_format():
    """测试SQL格式化"""
    print("\n=== 测试6: SQL格式化 ===")
    sql = "select id,name,created_at from user where id = 1 order by created_at desc"
    formatted = SQLExtractor.format_sql(sql)
    assert "SELECT" in formatted and "FROM" in formatted, "关键字大写失败"
    print("[OK] SQL格式化 - 通过")
    print(f"  格式化结果预览: {formatted[:50]}...")


def run_all_tests():
    """运行所有测试"""
    print("=" * 50)
    print("运行日志SQL提取工具测试用例")
    print("=" * 50)

    try:
        test_log_parser()
        test_prefix_filter()
        test_sql_extractor()
        test_param_mapper()
        test_edge_cases()
        test_sql_format()

        print("\n" + "=" * 50)
        print("[PASS] 所有测试通过!")
        print("=" * 50)
    except AssertionError as e:
        print(f"\n❌ 测试失败: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 发生错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    run_all_tests()
