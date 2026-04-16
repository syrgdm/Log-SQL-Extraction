"""
应用启动脚本

提供便捷的启动入口
"""

import uvicorn
import sys
import argparse


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='日志SQL提取工具')
    parser.add_argument('--host', default='0.0.0.0', help='监听地址')
    parser.add_argument('--port', type=int, default=8000, help='监听端口')
    parser.add_argument('--reload', action='store_true', help='启用热重载（开发模式）')
    parser.add_argument('--workers', type=int, default=1, help='工作进程数')
    
    args = parser.parse_args()
    
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║                  日志SQL提取工具 (Log SQL Extractor)          ║
╠══════════════════════════════════════════════════════════════╣
║  服务地址: http://{args.host}:{args.port:<5}                      ║
║  API文档: http://{args.host}:{args.port}/docs                   ║
║  健康检查: http://{args.host}:{args.port}/api/health            ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        workers=args.workers if not args.reload else 1,
        log_level="info"
    )


if __name__ == "__main__":
    main()
