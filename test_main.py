#!/usr/bin/env python3
"""
股票自动交易系统测试程序（简化版）
"""

import asyncio
import sys
from datetime import date, timedelta
from loguru import logger

# 添加项目路径
sys.path.append('.')

from data.data_manager import data_manager, DataSource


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
    test_symbol = "sz.000001"  # 平安银行
    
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


async def test_technical_indicators():
    """测试技术指标计算"""
    logger.info("开始测试技术指标计算...")
    
    try:
        from indicators.manager import technical_indicators
        
        # 获取测试数据
        symbol = "sz.000001"
        end_date = date.today()
        start_date = end_date - timedelta(days=100)
        
        prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
        
        if not prices:
            logger.error("无法获取股票数据")
            return
        
        logger.info(f"获取到 {len(prices)} 条历史数据")
        
        # 测试SMA计算
        sma_20 = technical_indicators.calculate_sma(prices, 20)
        if sma_20 and sma_20.values:
            latest_sma = sma_20.values[-1]
            logger.info(f"20日均线: {latest_sma:.2f}")
        
        # 测试RSI计算
        rsi = technical_indicators.calculate_rsi(prices)
        if rsi and rsi.values:
            latest_rsi = rsi.values[-1]
            logger.info(f"RSI(14): {latest_rsi:.2f}")
            
            if latest_rsi > 70:
                logger.warning("RSI显示超买状态")
            elif latest_rsi < 30:
                logger.warning("RSI显示超卖状态")
        
        # 测试趋势分析
        analysis = technical_indicators.get_trend_analysis(prices)
        logger.info(f"趋势方向: {analysis['trend_direction']}")
        logger.info(f"趋势强度: {analysis['trend_strength']:.2f}")
        
        # 测试风险分析
        risk = technical_indicators.get_risk_metrics(prices)
        if 'error' not in risk:
            logger.info(f"波动率: {risk['volatility']:.4f}")
            logger.info(f"风险等级: {risk['risk_level']}")
        
        logger.success("技术指标测试完成")
        
    except Exception as e:
        logger.error(f"技术指标测试失败: {e}")


async def main():
    """主函数"""
    logger.info("股票自动交易系统测试启动")
    
    try:
        # 测试数据源
        await test_data_sources()
        
        # 测试股票数据获取
        await test_stock_data()
        
        # 测试股票搜索
        await test_search_stocks()
        
        # 测试技术指标
        await test_technical_indicators()
        
        logger.success("所有测试完成")
        
    except Exception as e:
        logger.error(f"程序执行失败: {e}")
        raise
    
    logger.info("股票自动交易系统测试结束")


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