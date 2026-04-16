"""
启动脚本
用于启动FastAPI后端服务
"""
import uvicorn
import os
import sys

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.config import settings


def main():
    """
    启动FastAPI服务
    """
    print(f"""
╔════════════════════════════════════════════════════════════╗
║           日志SQL提取工具 - Log SQL Extraction Tool         ║
╠════════════════════════════════════════════════════════════╣
║  版本: {settings.APP_VERSION:<50} ║
║  API文档: http://localhost:8000/docs                       ║
║  前端页面: http://localhost:8000                           ║
╚════════════════════════════════════════════════════════════╝
    """)
    
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )


if __name__ == "__main__":
    main()
