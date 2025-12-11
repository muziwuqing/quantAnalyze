#!/usr/bin/env python3
"""
股票自动交易系统启动脚本
"""

import os
import sys
import asyncio
import signal
import logging
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from config.manager import config_manager
from loguru import logger


def setup_logging():
    """设置日志"""
    log_level = config_manager.config.monitoring.log_level
    log_file = config_manager.config.monitoring.log_file
    
    # 确保日志目录存在
    log_dir = Path(log_file).parent
    log_dir.mkdir(exist_ok=True)
    
    # 配置loguru
    logger.remove()  # 移除默认处理器
    logger.add(
        sys.stdout,
        level=log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    )
    logger.add(
        log_file,
        level=log_level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation="10 MB",
        retention="30 days",
        compression="zip"
    )


async def start_api_server():
    """启动API服务器"""
    import uvicorn
    from web.api import app
    
    host = "0.0.0.0"
    port = 8000
    
    logger.info(f"启动API服务器: http://{host}:{port}")
    logger.info(f"API文档: http://{host}:{port}/docs")
    
    config = uvicorn.Config(
        app=app,
        host=host,
        port=port,
        log_level="info",
        access_log=True
    )
    
    server = uvicorn.Server(config)
    await server.serve()


async def start_background_tasks():
    """启动后台任务"""
    from data.data_manager import data_manager
    from strategies.manager import strategy_manager
    from risk.manager import risk_manager
    
    logger.info("初始化数据管理器...")
    await data_manager.initialize()
    
    logger.info("初始化策略管理器...")
    strategy_manager.initialize()
    
    logger.info("初始化风险管理器...")
    risk_manager.initialize()
    
    logger.info("后台任务初始化完成")


def signal_handler(signum, frame):
    """信号处理器"""
    logger.info("接收到停止信号，正在关闭系统...")
    sys.exit(0)


async def main():
    """主函数"""
    # 设置信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 设置日志
    setup_logging()
    
    logger.info("=" * 50)
    logger.info("股票自动交易系统启动中...")
    logger.info("=" * 50)
    
    try:
        # 验证配置
        validation_result = config_manager.validate_config()
        if not validation_result["valid"]:
            logger.error("配置验证失败:")
            for error in validation_result["errors"]:
                logger.error(f"  - {error}")
            return
        
        if validation_result["warnings"]:
            logger.warning("配置警告:")
            for warning in validation_result["warnings"]:
                logger.warning(f"  - {warning}")
        
        # 显示配置摘要
        config_summary = config_manager.get_config_summary()
        logger.info("系统配置:")
        for section, config in config_summary.items():
            logger.info(f"  {section}: {config}")
        
        # 启动后台任务
        await start_background_tasks()
        
        # 启动API服务器
        await start_api_server()
        
    except KeyboardInterrupt:
        logger.info("用户中断，正在关闭系统...")
    except Exception as e:
        logger.error(f"系统启动失败: {e}")
        raise
    finally:
        logger.info("系统已关闭")


def check_dependencies():
    """检查依赖"""
    required_packages = [
        "fastapi",
        "uvicorn",
        "pydantic",
        "loguru",
        "aiohttp",
        "pandas",
        "numpy",
        "sqlalchemy",
        "asyncpg",
        "aioredis",
        "websockets"
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        logger.error("缺少以下依赖包:")
        for package in missing_packages:
            logger.error(f"  - {package}")
        logger.error("请运行: pip install -r requirements.txt")
        return False
    
    return True


if __name__ == "__main__":
    # 检查Python版本
    if sys.version_info < (3, 8):
        logger.error("需要Python 3.8或更高版本")
        sys.exit(1)
    
    # 检查依赖
    if not check_dependencies():
        sys.exit(1)
    
    # 运行主程序
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("程序被用户中断")
    except Exception as e:
        logger.error(f"程序运行失败: {e}")
        sys.exit(1)