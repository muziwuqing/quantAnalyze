#!/usr/bin/env python3
"""
股票自动交易系统主程序
"""

import asyncio
import sys
from datetime import date, timedelta
from loguru import logger

# 添加项目路径
sys.path.append('.')

from data.data_manager import data_manager, DataSource
from database.connection import init_database
from database.repository import StockRepository
from database import get_db


async def test_data_sources():
    """测试数据源连接"""
    logger.info("开始测试数据源连接...")
    
    status = data_manager.get_provider_status()
    for source, info in status.items():
        if info["available"]:
            logger.success(f"{source}: 可用 (限制: {info['rate_limit']})")
        else:
            logger.warning(f"{source}: 不可用")


async def test_stock_data():
    """测试股票数据获取"""
    logger.info("开始测试股票数据获取...")
    
    # 测试股票代码
    test_symbol = "000001"  # 平安银行
    
    # 获取股票基本信息
    stock_info = await data_manager.get_stock_info(test_symbol)
    if stock_info:
        logger.success(f"股票信息: {stock_info.name} ({stock_info.symbol})")
    else:
        logger.error(f"获取股票信息失败: {test_symbol}")
        return
    
    # 获取历史价格数据
    end_date = date.today()
    start_date = end_date - timedelta(days=30)
    
    prices = await data_manager.get_historical_prices(
        test_symbol, start_date, end_date
    )
    
    if prices:
        logger.success(f"获取到 {len(prices)} 条历史价格数据")
        latest_price = prices[-1]
        logger.info(f"最新价格: {latest_price.close} (日期: {latest_price.datetime})")
    else:
        logger.error("获取历史价格数据失败")
    
    # 获取财务数据
    financial_data = await data_manager.get_financial_data(test_symbol)
    if financial_data:
        logger.success(f"获取到 {len(financial_data)} 条财务数据")
        latest = financial_data[0]
        logger.info(f"最新财务数据: ROE={latest.roe}%, PE={latest.pe_ratio}")
    else:
        logger.warning("获取财务数据失败")


async def test_search_stocks():
    """测试股票搜索"""
    logger.info("开始测试股票搜索...")
    
    # 搜索关键词
    keyword = "银行"
    
    stocks = await data_manager.search_stocks(keyword)
    if stocks:
        logger.success(f"搜索到 {len(stocks)} 只股票")
        for i, stock in enumerate(stocks[:5]):  # 显示前5个
            logger.info(f"{i+1}. {stock.name} ({stock.symbol})")
    else:
        logger.warning(f"搜索股票无结果: {keyword}")


async def save_to_database():
    """测试数据存储"""
    logger.info("开始测试数据存储...")
    
    # 获取数据库会话
    db = next(get_db())
    try:
        repo = StockRepository(db)
        
        # 测试股票代码
        test_symbol = "000001"
        
        # 获取并保存股票信息
        stock_info = await data_manager.get_stock_info(test_symbol)
        if stock_info:
            success = repo.save_stock_info(stock_info)
            if success:
                logger.success("股票信息保存成功")
            else:
                logger.error("股票信息保存失败")
        
        # 获取并保存历史价格数据
        end_date = date.today()
        start_date = end_date - timedelta(days=10)
        
        prices = await data_manager.get_historical_prices(
            test_symbol, start_date, end_date
        )
        
        if prices:
            success = repo.save_stock_prices(prices)
            if success:
                logger.success(f"保存了 {len(prices)} 条价格数据")
            else:
                logger.error("价格数据保存失败")
        
        # 从数据库读取数据
        saved_prices = repo.get_stock_prices(test_symbol, limit=5)
        if saved_prices:
            logger.success(f"从数据库读取到 {len(saved_prices)} 条价格数据")
            for price in saved_prices[:3]:
                logger.info(f"日期: {price.datetime}, 收盘价: {price.close}")
        
    finally:
        db.close()


async def main():
    """主函数"""
    logger.info("股票自动交易系统启动")
    
    try:
        # 初始化数据库
        logger.info("初始化数据库...")
        init_database()
        logger.success("数据库初始化完成")
        
        # 测试数据源
        await test_data_sources()
        
        # 测试股票数据获取
        await test_stock_data()
        
        # 测试股票搜索
        await test_search_stocks()
        
        # 测试数据存储
        await save_to_database()
        
        logger.success("所有测试完成")
        
    except Exception as e:
        logger.error(f"程序执行失败: {e}")
        raise
    
    logger.info("股票自动交易系统结束")


if __name__ == "__main__":
    # 配置日志
    logger.remove()
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO"
    )
    
    # 运行主程序
    asyncio.run(main())