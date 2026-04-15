# 日志SQL提取工具

一个专业的Web工具，用于从复杂日志（特别是ShardingSphere-SQL日志）中精准提取SQL语句。支持AI自动模式和手动规则模式，具备高容错、高性能和可扩展性。

## ✨ 功能特性

### 核心功能
- ✅ **双模式提取**：AI自动模式 + 手动规则模式
- ✅ **多输入方式**：文本粘贴 + 文件上传（支持 .txt/.log，UTF-8/GBK）
- ✅ **SQL输出**：按顺序展示 + 单条/批量复制 + 导出.sql
- ✅ **智能处理**：参数替换 + SQL格式化 + 去重
- ✅ **大文件支持**：流式处理，支持≤100MB文件
- ✅ **历史记录**：localStorage存储配置和结果
- ✅ **AI降级**：AI失败时自动降级为规则模式

### 重点适配
- ShardingSphere Logic SQL / Actual SQL
- MyBatis / Hibernate 日志
- 支持参数格式：::: [xxx, xxx]

## 🚀 快速开始

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 启动服务
```bash
python -m app.main
```

### 3. 访问应用
打开浏览器访问：http://localhost:8000/static/index.html

## 📖 详细文档

完整的部署说明、架构设计、API文档、测试用例请查看：
👉 **[DEPLOY.md](./DEPLOY.md)**

## 📁 项目结构

```
Log-SQL-Extraction/
├── app/
│   ├── __init__.py
│   ├── config.py              # 配置管理
│   ├── main.py              # FastAPI主应用
│   └── modules/
│       ├── log_parser.py       # 日志切片模块
│       ├── prefix_filter.py    # 前缀过滤模块
│       ├── sql_extractor.py    # SQL提取模块
│       ├── param_mapper.py    # 参数替换模块
│       └── ai_client.py      # OpenAI客户端模块
├── static/
│   ├── index.html           # 前端页面
│   └── app.js              # 前端脚本
├── tests/
│   ├── test_log_parser.py
│   ├── test_sql_extractor.py
│   └── test_param_mapper.py
├── requirements.txt         # 依赖包
├── .env.example         # 环境变量示例
├── DEPLOY.md            # 详细文档
└── README.md            # 本文件
```

## 🎯 使用示例

### 示例1：ShardingSphere日志

**输入日志：**
```
2024-01-15 14:30:00.123 [http-nio-8080-exec-1] INFO  ShardingSphere-SQL - Logic SQL: SELECT * FROM t_order WHERE order_id = ? ::: [1001]
2024-01-15 14:30:00.124 [http-nio-8080-exec-1] INFO  ShardingSphere-SQL - Actual SQL: ds0 ::: SELECT * FROM t_order_0 WHERE order_id = ? ::: [1001]
```

**配置：**
- 模式：手动规则
- 匹配前缀集合：`Logic SQL:,Actual SQL:`
- 参数补全：✅

**输出结果：**
```sql
-- SQL #1 (Logic)
SELECT *
FROM t_order
WHERE order_id = 1001;

-- SQL #2 (Actual)
SELECT *
FROM t_order_0
WHERE order_id = 1001;
```

## 🧪 运行测试

```bash
pytest tests/ -v
```

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

---

**享受高效的SQL提取体验！** 🎉
