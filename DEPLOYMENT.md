# 日志SQL提取工具 - 部署说明

## 一、环境要求

### 1.1 系统要求
- Python 3.8+
- 内存：最低 512MB，推荐 1GB+
- 磁盘：最低 100MB可用空间

### 1.2 依赖包
```
fastapi==0.104.1
uvicorn[standard]==0.24.0
python-multipart==0.0.6
aiofiles==23.2.1
requests==2.31.0
sqlparse==0.4.4
python-dotenv==1.0.0
pydantic==2.5.0
pydantic-settings==2.1.0
chardet==5.2.0
```

## 二、本地部署

### 2.1 安装步骤

```bash
# 1. 克隆/下载项目
cd Log-SQL-Extraction

# 2. 创建虚拟环境
python -m venv venv

# 3. 激活虚拟环境
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# 4. 安装依赖
pip install -r requirements.txt

# 5. 配置环境变量（可选）
cp .env.example .env
# 编辑 .env 文件，配置OpenAI API Key等

# 6. 启动服务
python run.py

# 或使用uvicorn直接启动
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2.2 访问应用

启动成功后，访问以下地址：
- 应用首页：http://localhost:8000
- API文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/api/health

### 2.3 开发模式

```bash
# 启用热重载（开发调试）
python run.py --reload

# 指定端口
python run.py --port 8080

# 完整参数
python run.py --host 0.0.0.0 --port 8000 --reload --workers 4
```

## 三、服务器部署

### 3.1 使用 Gunicorn + Uvicorn

```bash
# 安装gunicorn
pip install gunicorn

# 启动（生产环境）
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
```

参数说明：
- `-w 4`: 4个工作进程
- `-k uvicorn.workers.UvicornWorker`: 使用Uvicorn worker
- `-b 0.0.0.0:8000`: 绑定地址和端口

### 3.2 使用 Systemd 服务（Linux）

创建服务文件 `/etc/systemd/system/log-sql-extractor.service`：

```ini
[Unit]
Description=Log SQL Extractor
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/log-sql-extractor
Environment="PATH=/opt/log-sql-extractor/venv/bin"
Environment="OPENAI_API_KEY=your_api_key_here"
ExecStart=/opt/log-sql-extractor/venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

启动服务：
```bash
sudo systemctl daemon-reload
sudo systemctl enable log-sql-extractor
sudo systemctl start log-sql-extractor
sudo systemctl status log-sql-extractor
```

### 3.3 使用 Nginx 反向代理

Nginx配置：

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket支持（如需）
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        
        # 大文件上传支持
        client_max_body_size 100M;
    }
}
```

### 3.4 Docker 部署

创建 `Dockerfile`：

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY . .

# 暴露端口
EXPOSE 8000

# 启动命令
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

构建和运行：

```bash
# 构建镜像
docker build -t log-sql-extractor .

# 运行容器
docker run -d \
  --name log-sql-extractor \
  -p 8000:8000 \
  -e OPENAI_API_KEY=your_api_key_here \
  log-sql-extractor

# 查看日志
docker logs -f log-sql-extractor
```

### 3.5 Docker Compose 部署

创建 `docker-compose.yml`：

```yaml
version: '3.8'

services:
  log-sql-extractor:
    build: .
    container_name: log-sql-extractor
    ports:
      - "8000:8000"
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - APP_HOST=0.0.0.0
      - APP_PORT=8000
    restart: unless-stopped
    volumes:
      - ./logs:/app/logs
```

启动：

```bash
# 创建环境变量文件
echo "OPENAI_API_KEY=your_api_key_here" > .env

# 启动服务
docker-compose up -d

# 查看状态
docker-compose ps

# 查看日志
docker-compose logs -f
```

## 四、配置说明

### 4.1 环境变量

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `OPENAI_API_KEY` | OpenAI API Key | None |
| `OPENAI_API_BASE` | API基础URL | https://api.openai.com/v1 |
| `OPENAI_MODEL` | 模型名称 | gpt-3.5-turbo |
| `APP_HOST` | 监听地址 | 0.0.0.0 |
| `APP_PORT` | 监听端口 | 8000 |
| `MAX_FILE_SIZE` | 最大文件大小 | 104857600 (100MB) |
| `CHUNK_SIZE` | 分块大小 | 8192 (8KB) |

### 4.2 配置文件

创建 `.env` 文件：

```bash
# OpenAI配置
OPENAI_API_KEY=sk-your-api-key-here
OPENAI_MODEL=gpt-3.5-turbo
OPENAI_TEMPERATURE=0.3

# 应用配置
APP_HOST=0.0.0.0
APP_PORT=8000
APP_DEBUG=false

# 文件处理
MAX_FILE_SIZE=104857600
CHUNK_SIZE=8192
```

## 五、测试

### 5.1 运行测试

```bash
# 安装测试依赖
pip install pytest pytest-asyncio httpx

# 运行所有测试
pytest

# 运行特定测试文件
pytest tests/test_log_parser.py
pytest tests/test_sql_extractor.py

# 运行并生成覆盖率报告
pytest --cov=app --cov-report=html
```

### 5.2 API测试示例

```bash
# 健康检查
curl http://localhost:8000/api/health

# SQL提取
curl -X POST http://localhost:8000/api/extract \
  -H "Content-Type: application/json" \
  -d '{
    "mode": "manual",
    "text": "Logic SQL: SELECT * FROM users WHERE id = 1",
    "enable_format": true
  }'

# 文件上传
curl -X POST http://localhost:8000/api/extract/file \
  -F "file=@test.log" \
  -F "mode=manual" \
  -F "match_prefixes=Logic SQL:,Actual SQL:"
```

## 六、常见问题

### 6.1 启动失败

**问题**：`ModuleNotFoundError: No module named 'app'`

**解决**：确保在项目根目录运行，并检查Python路径

```bash
export PYTHONPATH="${PYTHONPATH}:."
python run.py
```

### 6.2 文件上传失败

**问题**：上传大文件时超时

**解决**：调整Nginx和Uvicorn的超时设置

```nginx
# nginx.conf
proxy_read_timeout 300s;
proxy_connect_timeout 300s;
client_max_body_size 100M;
```

### 6.3 AI调用失败

**问题**：OpenAI API调用超时

**解决**：检查网络连接和API Key，或切换到手动模式

## 七、更新维护

### 7.1 更新代码

```bash
# 拉取最新代码
git pull

# 更新依赖
pip install -r requirements.txt --upgrade

# 重启服务
sudo systemctl restart log-sql-extractor
```

### 7.2 备份配置

```bash
# 备份环境变量
cp .env .env.backup

# 备份自定义配置
tar -czvf backup.tar.gz .env app/static/
```

## 八、性能优化建议

1. **生产环境使用Gunicorn多进程**
2. **启用Nginx缓存静态资源**
3. **配置日志轮转防止磁盘满**
4. **监控系统资源使用情况**

---

如有问题，请查看日志或提交Issue。
