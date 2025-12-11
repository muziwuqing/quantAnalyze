#!/usr/bin/env python3
"""
基础使用示例
"""

import asyncio
import sys
from datetime import date, timedelta
from loguru import logger

sys.path.append('.')

from data.data_manager import data_manager, DataSource
from database.repository import StockRepository
from database import get_db


async def example_get_stock_info():
    """示例：获取股票基本信息"""
    logger.info("=== 获取股票基本信息示例 ===")
    
    # 获取平安银行信息
    stock_info = await data_manager.get_stock_info("000001")
    if stock_info:
        logger.info(f"股票代码: {stock_info.symbol}")
        logger.info(f"股票名称: {stock_info.name}")
        logger.info(f"所属市场: {stock_info.market}")
        logger.info(f"所属行业: {stock_info.industry}")
        logger.info(f"是否ST: {stock_info.is_st}")
    else:
        logger.error("获取股票信息失败")


async def example_get_historical_data():
    """示例：获取历史价格数据"""
    logger.info("=== 获取历史价格数据示例 ===")
    
    # 获取最近30天的数据
    end_date = date.today()
    start_date = end_date - timedelta(days=30)
    
    prices = await data_manager.get_historical_prices(
        "000001", start_date, end_date
    )
    
    if prices:
        logger.info(f"获取到 {len(prices)} 条数据")
        
        # 显示最近5天的数据
        logger.info("最近5天价格:")
        for price in prices[-5:]:
            logger.info(
                f"日期: {price.datetime.strftime('%Y-%m-%d')} | "
                f"开盘: {price.open:.2f} | "
                f"最高: {price.high:.2f} | "
                f"最低: {price.low:.2f} | "
                f"收盘: {price.close:.2f} | "
                f"成交量: {price.volume}"
            )
        
        # 计算涨跌幅
        if len(prices) >= 2:
            latest = prices[-1]
            previous = prices[-2]
            change_pct = (latest.close - previous.close) / previous.close * 100
            logger.info(f"日涨跌幅: {change_pct:.2f}%")
    else:
        logger.error("获取历史数据失败")


async def example_financial_data():
    """示例：获取财务数据"""
    logger.info("=== 获取财务数据示例 ===")
    
    financial_data = await data_manager.get_financial_data("000001")
    
    if financial_data:
        logger.info(f"获取到 {len(financial_data)} 期财务数据")
        
        for data in financial_data[:2]:  # 显示最近2期
            logger.info(f"报告期: {data.report_date.strftime('%Y-%m')}")
            logger.info(f"营业收入: {data.revenue:,.0f}" if data.revenue else "营业收入: N/A")
            logger.info(f"净利润: {data.net_profit:,.0f}" if data.net_profit else "净利润: N/A")
            logger.info(f"ROE: {data.roe:.2f}%" if data.roe else "ROE: N/A")
            logger.info(f"市盈率: {data.pe_ratio:.2f}" if data.pe_ratio else "市盈率: N/A")
            logger.info("---")
    else:
        logger.warning("获取财务数据失败")


async def example_search_stocks():
    """示例：搜索股票"""
    logger.info("=== 搜索股票示例 ===")
    
    # 搜索银行股
    keyword = "银行"
    stocks = await data_manager.search_stocks(keyword)
    
    if stocks:
        logger.info(f"搜索到 {len(stocks)} 只银行股:")
        for i, stock in enumerate(stocks[:10]):  # 显示前10个
            logger.info(f"{i+1:2d}. {stock.name:8s} ({stock.symbol})")
    else:
        logger.warning(f"搜索股票无结果: {keyword}")


async def example_database_operations():
    """示例：数据库操作"""
    logger.info("=== 数据库操作示例 ===")
    
    # 获取数据库会话
    db = next(get_db())
    try:
        repo = StockRepository(db)
        
        # 保存股票信息
        stock_info = await data_manager.get_stock_info("000001")
        if stock_info:
            success = repo.save_stock_info(stock_info)
            logger.info(f"保存股票信息: {'成功' if success else '失败'}")
        
        # 保存价格数据
        end_date = date.today()
        start_date = end_date - timedelta(days=5)
        
        prices = await data_manager.get_historical_prices(
            "000001", start_date, end_date
        )
        
        if prices:
            success = repo.save_stock_prices(prices)
            logger.info(f"保存价格数据: {'成功' if success else '失败'}")
        
        # 从数据库读取
        saved_prices = repo.get_stock_prices("000001", limit=3)
        logger.info(f"从数据库读取到 {len(saved_prices)} 条价格数据")
        
        for price in saved_prices:
            logger.info(
                f"{price.datetime.strftime('%Y-%m-%d')} | "
                f"收盘: {price.close:.2f}"
            )
        
    finally:
        db.close()


async def example_data_source_status():
    """示例：查看数据源状态"""
    logger.info("=== 数据源状态示例 ===")
    
    status = data_manager.get_provider_status()
    
    for source, info in status.items():
        logger.info(f"数据源: {source}")
        logger.info(f"  可用性: {'✓' if info['available'] else '✗'}")
        logger.info(f"  限制: {info['rate_limit']}")
        logger.info("---")


async def main():
    """主函数"""
    logger.info("开始运行基础使用示例")
    
    try:
        # 查看数据源状态
        await example_data_source_status()
        
        # 获取股票基本信息
        await example_get_stock_info()
        
        # 获取历史价格数据
        await example_get_historical_data()
        
        # 获取财务数据
        await example_financial_data()
        
        # 搜索股票
        await example_search_stocks()
        
        # 数据库操作
        await example_database_operations()
        
        logger.success("所有示例运行完成")
        
    except Exception as e:
        logger.error(f"示例运行失败: {e}")
        raise


if __name__ == "__main__":
    # 配置日志
    logger.remove()
    logger.add(
        sys.stderr,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
        level="INFO"
    )
    
    # 运行示例
    asyncio.run(main())