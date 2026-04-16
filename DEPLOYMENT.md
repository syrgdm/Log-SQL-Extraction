# 日志SQL提取工具 - 部署说明

## 目录

1. [环境要求](#环境要求)
2. [本地部署](#本地部署)
3. [Docker部署](#docker部署)
4. [服务器部署](#服务器部署)
5. [配置说明](#配置说明)
6. [API接口文档](#api接口文档)
7. [常见问题](#常见问题)

---

## 环境要求

### 系统要求
- 操作系统：Windows / Linux / macOS
- Python：3.8+（推荐3.10+）
- 内存：至少512MB
- 磁盘：至少100MB

### 依赖库
```
fastapi==0.104.1
uvicorn[standard]==0.24.0
python-multipart==0.0.6
requests==2.31.0
sqlparse==0.4.4
python-dotenv==1.0.0
pydantic==2.5.2
pydantic-settings==2.1.0
aiofiles==23.2.1
httpx==0.25.2
```

---

## 本地部署

### 方式一：直接运行

#### 1. 克隆项目
```bash
git clone <repository_url>
cd Log-SQL-Extraction
```

#### 2. 创建虚拟环境（推荐）
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/macOS
python3 -m venv venv
source venv/bin/activate
```

#### 3. 安装依赖
```bash
pip install -r requirements.txt
```

#### 4. 配置环境变量（可选）
```bash
# 复制环境变量模板
cp .env.example .env

# 编辑.env文件，配置OpenAI API等
```

#### 5. 启动服务
```bash
python run.py
```

或者使用uvicorn直接启动：
```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

#### 6. 访问应用
- 前端页面：http://localhost:8000
- API文档：http://localhost:8000/docs
- ReDoc文档：http://localhost:8000/redoc

### 方式二：开发模式

```bash
# 安装开发依赖
pip install -r requirements.txt

# 启动开发服务器（支持热重载）
uvicorn backend.main:app --reload --log-level debug
```

---

## Docker部署

### 方式一：使用Docker Compose（推荐）

#### 1. 构建并启动
```bash
# 构建镜像并启动容器
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

#### 2. 配置环境变量
创建`.env`文件或在`docker-compose.yml`中修改环境变量：
```yaml
environment:
  - OPENAI_API_KEY=your_api_key_here
  - OPENAI_BASE_URL=https://api.openai.com/v1
  - MAX_FILE_SIZE_MB=100
```

### 方式二：手动构建Docker镜像

#### 1. 构建镜像
```bash
docker build -t log-sql-extraction:latest .
```

#### 2. 运行容器
```bash
docker run -d \
  --name log-sql-extraction \
  -p 8000:8000 \
  -e OPENAI_API_KEY=your_api_key_here \
  log-sql-extraction:latest
```

---

## 服务器部署

### 使用Nginx反向代理

#### 1. 安装Nginx
```bash
# Ubuntu/Debian
sudo apt update
sudo apt install nginx

# CentOS
sudo yum install nginx
```

#### 2. 配置Nginx
创建配置文件 `/etc/nginx/sites-available/log-sql-extraction`：
```nginx
server {
    listen 80;
    server_name your-domain.com;

    client_max_body_size 100M;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket支持
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

#### 3. 启用配置
```bash
sudo ln -s /etc/nginx/sites-available/log-sql-extraction /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### 使用Systemd管理服务

#### 1. 创建服务文件
创建 `/etc/systemd/system/log-sql-extraction.service`：
```ini
[Unit]
Description=Log SQL Extraction Tool
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/opt/log-sql-extraction
Environment="PATH=/opt/log-sql-extraction/venv/bin"
ExecStart=/opt/log-sql-extraction/venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

#### 2. 启动服务
```bash
sudo systemctl daemon-reload
sudo systemctl enable log-sql-extraction
sudo systemctl start log-sql-extraction
sudo systemctl status log-sql-extraction
```

### 使用Supervisor管理进程

#### 1. 安装Supervisor
```bash
sudo apt install supervisor
```

#### 2. 创建配置文件
创建 `/etc/supervisor/conf.d/log-sql-extraction.conf`：
```ini
[program:log-sql-extraction]
directory=/opt/log-sql-extraction
command=/opt/log-sql-extraction/venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
user=www-data
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/log-sql-extraction.log
```

#### 3. 启动服务
```bash
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start log-sql-extraction
```

---

## 配置说明

### 环境变量配置

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `OPENAI_API_KEY` | OpenAI API密钥 | - |
| `OPENAI_BASE_URL` | API基础URL | https://api.openai.com/v1 |
| `OPENAI_MODEL` | 模型名称 | gpt-3.5-turbo |
| `OPENAI_TEMPERATURE` | 温度参数 | 0.3 |
| `OPENAI_MAX_TOKENS` | 最大Token数 | 2048 |
| `MAX_FILE_SIZE_MB` | 最大文件大小(MB) | 100 |
| `AI_TIMEOUT_SECONDS` | AI超时时间(秒) | 30 |
| `AI_MAX_RETRIES` | AI最大重试次数 | 3 |
| `AI_FALLBACK_TO_RULES` | AI失败时降级 | true |

### 规则配置说明

| 配置项 | 说明 | 示例 |
|--------|------|------|
| `match_prefixes` | 匹配前缀集合 | `Logic SQL:, Actual SQL:` |
| `sql_start_prefix` | SQL开始前缀 | `Logic SQL:, Actual SQL:` |
| `param_prefix` | 参数前缀 | `:::` |
| `filter_words` | 冗余过滤词 | `DEBUG, TRACE` |
| `enable_param_replace` | 启用参数替换 | true |
| `enable_dedup` | 启用去重 | false |
| `enable_format` | 启用格式化 | true |

---

## API接口文档

### 1. 健康检查
```
GET /api/health
```

响应示例：
```json
{
  "status": "ok",
  "version": "1.0.0",
  "timestamp": "2024-01-15T10:30:00"
}
```

### 2. 获取配置
```
GET /api/config
```

### 3. 提取SQL
```
POST /api/extract
```

请求体：
```json
{
  "log_content": "日志内容",
  "mode": "rule",
  "rules": {
    "match_prefixes": ["Logic SQL:", "Actual SQL:"],
    "param_prefix": ":::",
    "enable_param_replace": true
  }
}
```

### 4. 文件上传
```
POST /api/upload
```

请求：multipart/form-data
- `file`: 文件
- `encoding`: 编码（utf-8/gbk）

### 5. 文件上传并提取
```
POST /api/upload/extract
```

请求：multipart/form-data
- `file`: 文件
- `mode`: 模式（ai/rule）
- 其他规则参数...

### 6. SQL格式化
```
POST /api/format
```

请求体：
```json
{
  "sql": "SELECT * FROM user",
  "keyword_case": "upper"
}
```

---

## 常见问题

### Q1: 启动时提示模块找不到
**解决方案**：确保在项目根目录运行，或正确设置PYTHONPATH：
```bash
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
```

### Q2: 文件上传失败
**解决方案**：
- 检查文件大小是否超过限制（默认100MB）
- 检查文件编码是否正确（支持UTF-8/GBK）
- 检查文件格式（仅支持.txt/.log）

### Q3: AI模式无法使用
**解决方案**：
- 检查是否配置了OPENAI_API_KEY
- 检查网络是否能访问OpenAI API
- 检查API额度是否充足

### Q4: SQL提取不完整
**解决方案**：
- 检查match_prefixes配置是否正确
- 检查日志格式是否符合预期
- 尝试调整sql_start_prefix配置

### Q5: 性能问题
**解决方案**：
- 对于大文件，使用文件上传接口而非文本粘贴
- 调整CHUNK_SIZE_KB参数
- 考虑使用Docker部署以获得更好的隔离性

---

## 性能优化建议

1. **使用Gunicorn + Uvicorn**
```bash
pip install gunicorn
gunicorn backend.main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
```

2. **启用缓存**
对于频繁访问的配置接口，可考虑添加Redis缓存。

3. **负载均衡**
对于高并发场景，可部署多个实例并使用Nginx进行负载均衡。

---

## 安全建议

1. **不要在代码中硬编码API Key**
2. **使用HTTPS**
3. **限制上传文件大小**
4. **定期更新依赖**
5. **配置防火墙规则**

---

## 联系支持

如有问题，请提交Issue或联系开发团队。
