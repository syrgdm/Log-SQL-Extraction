# 日志SQL提取工具 - 系统架构设计

## 一、系统架构图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              前端层 (Frontend)                               │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                      │
│  │   输入区     │  │   配置区     │  │   输出区     │                      │
│  │  - 文本粘贴  │  │  - 提取模式  │  │  - 结果展示  │                      │
│  │  - 文件上传  │  │  - 规则配置  │  │  - 复制导出  │                      │
│  └──────────────┘  └──────────────┘  └──────────────┘                      │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼ HTTP/REST
┌─────────────────────────────────────────────────────────────────────────────┐
│                              API层 (FastAPI)                                │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  /api/health        - 健康检查                                       │   │
│  │  /api/extract       - SQL提取 (JSON)                                 │   │
│  │  /api/extract/file  - SQL提取 (文件上传)                              │   │
│  │  /api/format        - SQL格式化                                      │   │
│  │  /api/export/sql    - 导出SQL文件                                    │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           核心业务层 (Core)                                  │
│                                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐                  │
│  │  log_parser  │───▶│ prefix_filter│───▶│sql_extractor │                  │
│  │  日志切片    │    │ 前缀过滤     │    │ SQL提取      │                  │
│  └──────────────┘    └──────────────┘    └──────────────┘                  │
│         │                                           │                       │
│         │    ┌──────────────┐    ┌──────────────┐   │                       │
│         └───▶│  ai_client   │    │ param_mapper │◀──┘                       │
│              │  AI提取      │    │ 参数替换     │                           │
│              └──────────────┘    └──────────────┘                           │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           外部服务层 (External)                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  OpenAI API  - AI智能提取 (可选)                                     │   │
│  │  sqlparse    - SQL格式化                                             │   │
│  │  chardet     - 编码检测                                              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 二、模块详细说明

### 2.1 日志解析模块 (log_parser)

**职责**：将原始日志文本切分为可处理的片段

**核心功能**：
- 编码自动检测（UTF-8/GBK等）
- 多策略日志切片：
  1. 按换行分割（优先级最高）
  2. 按时间戳正则分割
  3. 按前缀集合分割
- 大文件流式处理

**关键类**：
```python
class LogParser:
    def parse(text: str, match_prefixes: List[str]) -> List[LogFragment]
    def parse_file_stream(file_path: str) -> Generator[LogFragment]
```

### 2.2 前缀过滤模块 (prefix_filter)

**职责**：根据匹配前缀集合筛选包含SQL的日志片段

**核心功能**：
- 多前缀匹配（逗号分隔配置）
- 大小写不敏感匹配
- 匹配统计信息

**关键类**：
```python
class PrefixFilter:
    def __init__(self, match_prefixes: List[str])
    def filter_fragments(fragments: List[LogFragment]) -> List[FilterResult]
    def filter_stream(fragments: List[LogFragment]) -> List[LogFragment]
```

**匹配前缀集合配置示例**：
```
Logic SQL:,Actual SQL:
```

### 2.3 SQL提取模块 (sql_extractor)

**职责**：从日志片段中提取SQL语句

**核心功能**：
- 分号终止SQL识别
- 无分号SQL识别（前缀边界判断）
- 跨行SQL拼接
- 多SQL连续提取
- JSON/XML误提取防护

**关键类**：
```python
class SQLExtractor:
    def extract_from_fragment(fragment: LogFragment) -> List[ExtractedSQL]
    def extract_from_fragments(fragments: List[LogFragment]) -> List[ExtractedSQL]
    def merge_multiline_sql(fragments: List[LogFragment]) -> List[LogFragment]
```

### 2.4 参数映射模块 (param_mapper)

**职责**：SQL参数替换

**核心功能**：
- 占位符识别（?、:name、${name}等）
- 类型感知替换：
  - 字符串 → 加单引号
  - 数字 → 不加引号
  - null → NULL
  - 布尔 → TRUE/FALSE
- 参数数量容错

**关键类**：
```python
class ParamMapper:
    def replace_params(sql: str, params: List[Any]) -> ParamReplaceResult
    def smart_replace(sql: str, params: List[Any], sql_type: str) -> ParamReplaceResult
```

### 2.5 AI客户端模块 (ai_client)

**职责**：OpenAI API调用，智能SQL提取

**核心功能**：
- 专用SQL提取Prompt
- 限流和超时控制
- 重试机制
- 自动降级到规则模式

**关键类**：
```python
class AIClient:
    def extract_sql(log_content: str) -> List[AIExtractResult]
    
class AIExtractor:
    def extract(fragments: List[LogFragment], fallback_extractor) -> tuple
```

## 三、数据流图

```
用户输入
    │
    ▼
┌─────────────────┐
│  1. 日志切片     │◀── 按换行/时间戳/前缀
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  2. 前缀过滤     │◀── 匹配前缀集合筛选
└────────┬────────┘
         │
    ┌────┴────┐
    ▼         ▼
┌───────┐  ┌───────┐
│AI模式 │  │规则模式│
└───┬───┘  └───┬───┘
    │          │
    └────┬─────┘
         ▼
┌─────────────────┐
│  3. SQL提取      │◀── 提取SQL语句和参数
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  4. 参数替换     │◀── 可选，替换占位符
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  5. SQL格式化    │◀── 使用sqlparse
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  6. 输出结果     │◀── 展示/复制/导出
└─────────────────┘
```

## 四、配置体系

### 4.1 手动规则配置

```yaml
match_prefixes:       # 匹配前缀集合（核心）
  - "Logic SQL:"
  - "Actual SQL:"

sql_start_prefix:     # SQL开始前缀（可选）
  - "Logic SQL:"

param_prefix:         # 参数前缀
  - ":::"

redundant_filters:    # 冗余过滤词
  - "INFO"
  - "DEBUG"

sql_end_markers:      # SQL结束标识
  - ";"
  - ":::"

enable_param_replace: # 启用参数替换
  - true
```

### 4.2 AI配置

```yaml
api_key:              # OpenAI API Key
model:                # gpt-3.5-turbo / gpt-4
temperature:          # 0.3（低随机性）
max_tokens:           # 2048
auto_fallback:        # AI失败时自动降级
```

## 五、接口定义

### 5.1 提取接口

**POST** `/api/extract`

请求体：
```json
{
  "mode": "manual",
  "text": "日志内容...",
  "manual_config": {
    "match_prefixes": ["Logic SQL:", "Actual SQL:"],
    "sql_start_prefix": null,
    "param_prefix": ":::",
    "redundant_filters": [],
    "sql_end_markers": [";"],
    "enable_param_replace": true
  },
  "ai_config": null,
  "enable_deduplication": false,
  "enable_format": true
}
```

响应体：
```json
{
  "success": true,
  "message": "成功提取 3 条SQL",
  "total_count": 3,
  "unique_count": 3,
  "results": [
    {
      "index": 1,
      "sql_type": "actual",
      "original_sql": "SELECT * FROM users WHERE id = ?",
      "formatted_sql": "SELECT *\nFROM users\nWHERE id = ?",
      "params": [123],
      "replaced_sql": "SELECT * FROM users WHERE id = 123",
      "source_fragment": "...",
      "extract_method": "rule"
    }
  ],
  "used_mode": "manual",
  "processing_time_ms": 150,
  "errors": []
}
```

### 5.2 文件上传接口

**POST** `/api/extract/file` (multipart/form-data)

参数：
- `file`: 日志文件 (.txt/.log)
- `mode`: 提取模式
- `match_prefixes`: 匹配前缀集合
- ...其他配置参数

## 六、AI Prompt设计

```
你是一个专业的日志SQL提取专家。你的任务是从日志文本中提取SQL语句。

## 任务要求

1. **识别SQL语句**：
   - 提取所有SQL语句（SELECT, INSERT, UPDATE, DELETE等）
   - 区分 Logic SQL 和 Actual SQL
   - 识别SQL类型并标注

2. **参数提取**：
   - 提取SQL参数（通常在 ::: [xxx, xxx] 格式中）
   - 保持参数原始格式

3. **清理冗余**：
   - 移除时间戳、traceId、spanId等元数据
   - 移除日志级别（INFO/DEBUG/WARN/ERROR）
   - 保留纯净的SQL语句

4. **避免误提取**：
   - 不要提取JSON、XML内容作为SQL
   - 不要提取非SQL的文本内容
   - 只提取有效的SQL语句

## 输出格式

必须以JSON格式输出...
```

## 七、安全设计

1. **API Key安全**
   - 仅存储在浏览器localStorage
   - 后端不存储用户API Key
   - 通过HTTPS传输

2. **输入过滤**
   - 防止Prompt Injection
   - 文件类型和大小限制
   - 内容长度限制

3. **限流控制**
   - API调用频率限制
   - 超时和重试机制

## 八、性能优化

1. **大文件处理**
   - 分块读取（8KB chunks）
   - 流式解析
   - 避免内存溢出

2. **AI调用优化**
   - 批量处理片段
   - 仅处理复杂片段
   - 失败快速降级

3. **缓存策略**
   - 配置本地存储
   - 输入历史记录
