# 日志SQL提取工具 (Log SQL Extraction Tool)

从复杂日志中精准提取SQL语句的Web工具，支持AI自动模式与手动规则模式。

## ✨ 核心功能

- **双模式提取**：AI自动提取 + 手动规则提取
- **智能切片**：支持换行/时间戳/前缀多策略日志切片
- **前缀过滤**：匹配前缀集合精准筛选SQL日志片段
- **参数替换**：自动识别并替换SQL参数占位符
- **SQL格式化**：使用sqlparse美化输出
- **大文件支持**：流式处理最大100MB日志文件
- **ShardingSphere适配**：完美支持Logic SQL和Actual SQL提取

## 🚀 快速开始

### 安装依赖

```bash
# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac

# 安装依赖
pip install -r requirements.txt
```

### 启动服务

```bash
python run.py
```

访问 http://localhost:8000 使用工具

## 📖 使用说明

### 1. 文本粘贴模式

1. 在左侧输入区粘贴日志内容
2. 在中间配置区选择提取模式
3. 点击"开始提取"按钮
4. 在右侧输出区查看结果

### 2. 文件上传模式

1. 切换到"文件上传"标签
2. 拖拽或选择日志文件（.txt/.log）
3. 配置提取参数
4. 点击"开始提取"

### 3. 手动规则配置

**匹配前缀集合**（核心配置）：
```
Logic SQL:,Actual SQL:
```

**参数前缀**：
```
:::
```

**SQL结束标识**：
```
;
```

### 4. AI模式配置

1. 选择"AI自动模式"
2. 输入OpenAI API Key
3. 选择模型（GPT-3.5/GPT-4）
4. 启用自动降级（推荐）

## 🏗️ 系统架构

```
前端 (HTML/CSS/JS)  ←→  FastAPI后端  ←→  核心处理模块
                                           ├── 日志解析器
                                           ├── 前缀过滤器
                                           ├── SQL提取器
                                           ├── 参数映射器
                                           └── AI客户端
```

## 📁 项目结构

```
Log-SQL-Extraction/
├── app/
│   ├── api/
│   │   └── routes.py          # API路由
│   ├── core/
│   │   ├── log_parser.py      # 日志解析
│   │   ├── prefix_filter.py   # 前缀过滤
│   │   ├── sql_extractor.py   # SQL提取
│   │   ├── param_mapper.py    # 参数替换
│   │   └── ai_client.py       # AI客户端
│   ├── static/
│   │   ├── index.html         # 前端页面
│   │   ├── style.css          # 样式文件
│   │   └── app.js             # 前端脚本
│   ├── config.py              # 配置管理
│   ├── main.py                # 应用入口
│   └── models.py              # 数据模型
├── tests/                     # 测试用例
├── requirements.txt           # 依赖清单
├── run.py                     # 启动脚本
├── ARCHITECTURE.md            # 架构设计文档
└── DEPLOYMENT.md              # 部署说明文档
```

## 🔧 API接口

### 健康检查
```bash
GET /api/health
```

### SQL提取
```bash
POST /api/extract
Content-Type: application/json

{
  "mode": "manual",
  "text": "日志内容...",
  "manual_config": {
    "match_prefixes": ["Logic SQL:", "Actual SQL:"]
  }
}
```

### 文件上传提取
```bash
POST /api/extract/file
Content-Type: multipart/form-data

file: <日志文件>
mode: manual
match_prefixes: Logic SQL:,Actual SQL:
```

## 🧪 测试

```bash
# 运行所有测试
pytest

# 运行特定测试
pytest tests/test_log_parser.py
pytest tests/test_sql_extractor.py

# 生成覆盖率报告
pytest --cov=app --cov-report=html
```

## 📦 部署

### Docker部署

```bash
# 构建镜像
docker build -t log-sql-extractor .

# 运行容器
docker run -d -p 8000:8000 -e OPENAI_API_KEY=your_key log-sql-extractor
```

### Docker Compose

```bash
docker-compose up -d
```

详细部署说明请参考 [DEPLOYMENT.md](DEPLOYMENT.md)

## 📝 示例

### 输入日志
```
2026-04-15 11:01:25.198 [ShardingSphere-SQL] INFO - Actual SQL: demods0 ::: 
SELECT id, name FROM users WHERE status = ? ::: ['active']
```

### 提取结果
```sql
-- Logic SQL
SELECT id, name FROM users WHERE status = ?

-- Actual SQL（参数替换后）
SELECT id, name FROM users WHERE status = 'active'
```

## ⚙️ 配置说明

### 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `OPENAI_API_KEY` | OpenAI API Key | - |
| `OPENAI_MODEL` | AI模型 | gpt-3.5-turbo |
| `APP_HOST` | 监听地址 | 0.0.0.0 |
| `APP_PORT` | 监听端口 | 8000 |
| `MAX_FILE_SIZE` | 最大文件大小 | 100MB |

### 手动规则配置

```python
{
    "match_prefixes": ["Logic SQL:", "Actual SQL:"],  # 匹配前缀集合
    "sql_start_prefix": "Logic SQL:",                  # SQL开始前缀
    "param_prefix": ":::",                             # 参数前缀
    "redundant_filters": ["INFO", "DEBUG"],           # 冗余过滤词
    "sql_end_markers": [";"],                         # SQL结束标识
    "enable_param_replace": true                       # 启用参数替换
}
```

## 🔒 安全说明

1. **API Key安全**：仅存储在浏览器localStorage，后端不存储
2. **输入验证**：防止Prompt Injection攻击
3. **文件限制**：限制文件类型和大小
4. **限流保护**：API调用频率限制

## 📊 性能指标

- 1000行日志：秒级处理
- 100MB文件：≤10秒
- AI响应：≤5秒

## 🤝 贡献

欢迎提交Issue和Pull Request！

## 📄 许可证

MIT License

---

**注意**：AI模式需要OpenAI API Key，请自行申请并妥善保管。
