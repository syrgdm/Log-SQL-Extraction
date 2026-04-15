# 部署说明文档

## 一、本地部署（Windows）

### 1. 环境准备
```bash
# 检查Python版本（要求3.8+）
python --version

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置环境变量
复制 `.env.example` 为 `.env` 并修改配置：
```bash
copy .env.example .env
```

关键配置说明：
```env
# OpenAI配置（可选，规则模式不需要）
OPENAI_API_KEY=your_api_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-3.5-turbo

# 服务配置
HOST=127.0.0.1
PORT=8000
MAX_UPLOAD_SIZE=104857600  # 100MB
```

### 3. 运行测试（可选）
```bash
python tests/test_cases.py
```

### 4. 启动服务
```bash
python -m app.main
```

或使用 uvicorn：
```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 5. 访问应用
打开浏览器访问：http://localhost:8000

---

## 二、服务器部署（Linux）

### 1. 安装Python3.8+
```bash
# CentOS
yum install python38 python38-pip

# Ubuntu
apt update
apt install python3.8 python3-pip
```

### 2. 部署项目
```bash
# 上传代码到服务器
cd /opt
unzip Log-SQL-Extraction.zip
cd Log-SQL-Extraction

# 安装依赖
pip3 install -r requirements.txt
```

### 3. 使用systemd管理服务
创建 `/etc/systemd/system/log-sql.service`：
```ini
[Unit]
Description=Log SQL Extraction Service
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/Log-SQL-Extraction
ExecStart=/usr/bin/python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

启动并设置开机自启：
```bash
systemctl daemon-reload
systemctl start log-sql
systemctl enable log-sql
systemctl status log-sql
```

### 4. Nginx反向代理配置
```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_connect_timeout 60s;
        proxy_read_timeout 120s;
    }

    # 上传文件大小限制
    client_max_body_size 100M;
}
```

---

## 三、Docker部署（推荐）

### 创建 `Dockerfile`：
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 构建并运行：
```bash
docker build -t log-sql-extractor .
docker run -d -p 8000:8000 --name log-sql log-sql-extractor
```

---

## 四、API接口定义

### 1. 解析日志提取SQL
**POST** `/api/parse`
```json
{
    "log_content": "日志内容...",
    "mode": "manual | ai",
    "enable_ai_fallback": true,
    "match_prefixes": "Logic SQL:,Actual SQL:,:::",
    "sql_start_prefix": "",
    "param_prefix": "",
    "stop_words": "",
    "enable_param_replace": true,
    "enable_deduplicate": false,
    "openai_api_key": "",
    "openai_base_url": "https://api.openai.com/v1",
    "openai_model": "gpt-3.5-turbo"
}
```

**响应**：
```json
{
    "success": true,
    "count": 2,
    "results": [
        {
            "sql": "SELECT * FROM user WHERE id = '123'",
            "original_sql": "SELECT * FROM user WHERE id = ?",
            "type": "Actual SQL",
            "params": ["123"],
            "formatted": "格式化后的SQL",
            "param_count_match": true
        }
    ]
}
```

### 2. SQL格式化
**POST** `/api/format`
```json
{
    "sql": "select * from user"
}
```

### 3. 文件上传
**POST** `/api/upload`
- 支持批量上传 `.txt/.log` 文件
- multipart/form-data 格式

### 4. 测试AI连接
**POST** `/api/ai/test`
- `api_key`: OpenAI API Key
- `base_url`: OpenAI Base URL

---

## 五、匹配前缀集合功能详细说明

### 核心价值
1. **降噪**：仅保留包含目标前缀的日志片段，排除90%无关内容
2. **提速**：减少AI Token消耗，降低解析时间
3. **准确率**：避免误提取JSON/XML等非SQL结构

### 工作流程
```
原始日志片段(1000条)
      ↓ [匹配前缀过滤]
    包含任一前缀?
      ↓ 是             ↓ 否
  进入SQL提取       直接丢弃
      ↓
  输出结果
```

### 常用配置示例

**ShardingSphere专用**：
```
Logic SQL:,Actual SQL:,:::
```

**通用SQL日志**：
```
SELECT:,INSERT:,UPDATE:,DELETE:,CREATE TABLE:
```

**MyBatis日志**：
```
Preparing:,Parameters:
```

---

## 六、AI Prompt设计说明

### 系统Prompt核心原则
1. **角色明确**：专业日志SQL提取专家
2. **规则严格**：明确什么可以提取、什么不可以
3. **格式强制**：要求输出严格合法JSON
4. **容错机制**：日志不完整时尽可能处理
5. **防误提取**：明确禁止提取JSON/XML本身

### 关键防护措施
1. Prompt Injection检测与过滤
2. 输入长度截断（≤8000字符）
3. 限流机制
4. 超时重试
5. 失败自动降级

---

## 七、常见问题

### Q1: API Key安全吗？
A1: 安全。API Key仅存储在浏览器localStorage和请求内存中，服务端不持久化存储。

### Q2: 大文件支持多大？
A2: 默认支持100MB。可在 `.env` 中修改 `MAX_UPLOAD_SIZE`。

### Q3: AI模式总是失败怎么办？
A3:
1. 检查API Key和网络连接
2. 测试连接状态
3. 启用"AI失败自动降级"使用规则模式

### Q4: 参数替换不准确？
A4:
1. 确认参数前缀配置正确
2. 检查参数与?占位符数量是否匹配
3. 可关闭参数替换手动处理
