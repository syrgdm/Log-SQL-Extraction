"""
AI模式测试用例
覆盖所有主流ORM框架日志场景
包含：SpringBoot/MyBatis/JDBC/Hibernate/Druid/ShardingSphere/Seata/自定义日志
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import unittest
from typing import Dict, List

from app.modules.ai_enhancer import AIEnhancer
from app.modules.result_validator import ResultValidator


class TestAIMode(unittest.TestCase):
    """
    AI模式测试类
    """

    def setUp(self):
        """测试初始化"""
        self.validator = ResultValidator()
        self.ai_enhancer = AIEnhancer(api_key="", base_url="", model="")

    def test_01_mybatis_log(self):
        """测试用例1: MyBatis标准日志"""
        log_content = """
2024-01-15 10:30:45.123 DEBUG 12345 --- [main] c.e.mapper.UserMapper.selectById         : ==>  Preparing: SELECT id, username, email, create_time FROM sys_user WHERE id = ? AND status = ?
2024-01-15 10:30:45.125 DEBUG 12345 --- [main] c.e.mapper.UserMapper.selectById         : ==> Parameters: 1001(Long), 1(Integer)
2024-01-15 10:30:45.130 DEBUG 12345 --- [main] c.e.mapper.UserMapper.selectById         : <==      Total: 1
        """

        print("\n【测试用例1: MyBatis标准日志】")
        print(f"日志预览: {log_content.strip()[:100]}...")

        should_trigger = self.ai_enhancer.should_trigger_ai([], log_content)
        print(f"AI触发判断: {should_trigger}")
        self.assertTrue(should_trigger)

    def test_02_jdbc_log(self):
        """测试用例2: JDBC日志"""
        log_content = """
2024-01-15 11:00:00.000 INFO  [main] com.example.dao.UserDao: Executing SQL: SELECT * FROM sys_role WHERE role_id IN (?, ?, ?)
2024-01-15 11:00:00.001 INFO  [main] com.example.dao.UserDao: Parameters: [1, 2, 3]
        """

        print("\n【测试用例2: JDBC日志】")
        print(f"日志预览: {log_content.strip()[:100]}...")

        chunks = self.ai_enhancer._split_chunks(log_content)
        print(f"日志分块数量: {len(chunks)}")
        self.assertGreaterEqual(len(chunks), 1)

    def test_03_hibernate_log(self):
        """测试用例3: Hibernate/JPA日志"""
        log_content = """
Hibernate: select user0_.id as id1_0_, user0_.username as username2_0_, user0_.password as password3_0_ from sys_user user0_ where user0_.username=?
binding parameter [1] as [VARCHAR] - [admin]
        """

        print("\n【测试用例3: Hibernate/JPA日志】")
        print(f"日志预览: {log_content.strip()[:100]}...")

        should_trigger = self.ai_enhancer.should_trigger_ai([], log_content)
        self.assertTrue(should_trigger)

    def test_04_druid_log(self):
        """测试用例4: Druid连接池日志"""
        log_content = """
2024-01-15 12:00:00.000 ERROR com.alibaba.druid.pool.DruidPooledPreparedStatement: {conn-10001, pstmt-20001} execute error. SELECT * FROM sys_user WHERE create_time > ? AND department_id = ?
java.sql.SQLException: Parameter index out of range
        """

        print("\n【测试用例4: Druid异常日志】")
        print(f"日志预览: {log_content.strip()[:100]}...")

    def test_05_shardingsphere_log(self):
        """测试用例5: ShardingSphere日志"""
        log_content = """
2024-01-15 14:00:00.000 INFO  ShardingSphere-SQL -- : Logic SQL: SELECT o.* FROM t_order o WHERE o.user_id = ? AND o.create_time BETWEEN ? AND ?
2024-01-15 14:00:00.001 INFO  ShardingSphere-SQL -- : Actual SQL: ds0 ::: SELECT o.* FROM t_order_0 o WHERE o.user_id = ? AND o.create_time BETWEEN ? AND ? ::: [1001, 2024-01-01 00:00:00, 2024-01-31 23:59:59]
        """

        print("\n【测试用例5: ShardingSphere日志】")
        print(f"日志预览: {log_content.strip()[:100]}...")

    def test_06_seata_log(self):
        """测试用例6: Seata分布式事务日志"""
        log_content = """
2024-01-15 15:00:00.000 INFO  io.seata.rm.datasource.exec.ExecuteTemplate: xid 192.168.1.100:8091:123456789, branchId 987654321, mode BRANCH, execute SQL : UPDATE product SET stock = stock - 1 WHERE id = ?
2024-01-15 15:00:00.001 INFO  io.seata.rm.datasource.exec.ExecuteTemplate: Parameters: [100]
        """

        print("\n【测试用例6: Seata分布式事务日志】")
        print(f"日志预览: {log_content.strip()[:100]}...")

    def test_07_multiline_sql_log(self):
        """测试用例7: 跨行SQL日志"""
        log_content = """
2024-01-15 16:00:00.000 DEBUG com.example.mapper.OrderMapper: ==> Preparing: SELECT
    o.id,
    o.order_no,
    o.user_id,
    o.amount,
    u.username,
    (SELECT COUNT(*) FROM order_item oi WHERE oi.order_id = o.id) as item_count
FROM t_order o
LEFT JOIN sys_user u ON o.user_id = u.id
WHERE o.status = ?
AND o.create_time >= ?
        """

        print("\n【测试用例7: 跨行SQL日志】")
        print(f"日志预览: {log_content.strip()[:100]}...")

        chunks = self.ai_enhancer._split_chunks(log_content)
        print(f"跨行日志分块: {len(chunks)}")

    def test_08_multiple_sql_log(self):
        """测试用例8: 多SQL混合日志"""
        log_content = """
2024-01-15 17:00:00.000 INFO  --- [main] : INSERT INTO sys_log (user_id, operation, time) VALUES (?, ?, ?)
2024-01-15 17:00:00.001 INFO  --- [main] : UPDATE sys_user SET last_login_time = NOW() WHERE id = ?
2024-01-15 17:00:00.002 INFO  --- [main] : DELETE FROM temp_data WHERE expire_time < NOW()
2024-01-15 17:00:00.003 INFO  --- [main] : SELECT COUNT(*) FROM sys_user WHERE status = 1
        """

        print("\n【测试用例8: 多SQL混合日志】")
        print(f"日志预览: {log_content.strip()[:100]}...")

    def test_09_truncated_log(self):
        """测试用例9: 截断异常日志"""
        log_content = """
2024-01-15 18:00:00.000 ERROR --- [http-nio-8080-exec-1] : SELECT id, name, parent_id FROM sys_departme
java.lang.OutOfMemoryError: Java heap space
        """

        print("\n【测试用例9: 截断异常日志】")
        print(f"日志预览: {log_content.strip()[:100]}...")

    def test_10_custom_log(self):
        """测试用例10: 自定义格式日志"""
        log_content = """
[INFO][2024-01-15 19:00:00][TID:abc123][sql-logger] SQL="UPDATE config SET value = ? WHERE key = ?", PARAMS=["debug", "true"]
[WARN][2024-01-15 19:00:01][TID:abc123][sql-logger] Slow SQL detected: SELECT * FROM big_table WHERE created > '2024-01-01' took 5000ms
        """

        print("\n【测试用例10: 自定义格式日志】")
        print(f"日志预览: {log_content.strip()[:100]}...")

    def test_11_sql_validation(self):
        """测试用例11: SQL语法校验功能"""
        print("\n【测试用例11: SQL语法校验功能】")

        valid_sql = "SELECT id, username FROM sys_user WHERE id = 1"
        is_valid, score, issues = self.validator.validate_sql_syntax(valid_sql)
        print(f"有效SQL - 合法: {is_valid}, 得分: {score}, 问题: {issues}")
        self.assertTrue(is_valid)
        self.assertGreater(score, 0.8)

        invalid_sql = "SELECT id username FROM sys_user WHERE"
        is_valid, score, issues = self.validator.validate_sql_syntax(invalid_sql)
        print(f"无效SQL - 合法: {is_valid}, 得分: {score}, 问题: {issues}")

    def test_12_param_validation(self):
        """测试用例12: 参数匹配校验"""
        print("\n【测试用例12: 参数匹配校验】")

        sql = "SELECT * FROM user WHERE id = ? AND name = ?"
        params = [1, "test"]
        match, report = self.validator.validate_params(sql, params)
        print(f"参数匹配: {match}, 报告: {report}")
        self.assertTrue(match)

        params_missing = [1]
        match, report = self.validator.validate_params(sql, params_missing)
        print(f"参数缺失: {match}, 报告: {report}")
        self.assertFalse(match)

    def test_13_json_validation(self):
        """测试用例13: JSON校验"""
        print("\n【测试用例13: JSON校验】")

        valid_json = '{"success": true, "sql_list": []}'
        is_valid, data, error = self.validator.validate_json(valid_json)
        print(f"有效JSON: {is_valid}, 错误: {error}")
        self.assertTrue(is_valid)

        invalid_json = '{"success": true, sql_list: invalid}'
        is_valid, data, error = self.validator.validate_json(invalid_json)
        print(f"无效JSON: {is_valid}, 错误: {error}")
        self.assertFalse(is_valid)

    def test_14_prompt_rendering(self):
        """测试用例14: Prompt模板渲染"""
        print("\n【测试用例14: Prompt模板渲染】")

        system_prompt, user_prompt = self.ai_enhancer._render_prompt("测试日志内容")
        print(f"System Prompt长度: {len(system_prompt)} 字符")
        print(f"User Prompt包含日志: {'测试日志内容' in user_prompt}")
        self.assertIn("测试日志内容", user_prompt)

    def test_15_config_loading(self):
        """测试用例15: 配置加载"""
        print("\n【测试用例15: 配置加载】")

        config = self.ai_enhancer.config
        print(f"配置加载成功: 'ai_prompts' in config: {'ai_prompts' in config}")
        self.assertIn('ai_prompts', config)


def run_tests():
    """运行所有测试"""
    print("=" * 60)
    print("AI模式测试套件")
    print("=" * 60)

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestAIMode)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    print("\n" + "=" * 60)
    print(f"测试结果: 运行 {result.testsRun} 个用例")
    print(f"成功: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"失败: {len(result.failures)}")
    print(f"错误: {len(result.errors)}")
    print("=" * 60)


if __name__ == "__main__":
    run_tests()
