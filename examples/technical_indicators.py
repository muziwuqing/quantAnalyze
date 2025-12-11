#!/usr/bin/env python3
"""
技术指标使用示例
"""

import asyncio
import sys
from datetime import date, timedelta
from loguru import logger

sys.path.append('.')

from data.data_manager import data_manager
from indicators.manager import technical_indicators
from database.connection import init_database
from database import get_db


async def example_basic_indicators():
    """示例：基础技术指标计算"""
    logger.info("=== 基础技术指标计算示例 ===")
    
    # 获取股票数据
    symbol = "000001"  # 平安银行
    end_date = date.today()
    start_date = end_date - timedelta(days=100)
    
    prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
    
    if not prices:
        logger.error("无法获取股票数据")
        return
    
    logger.info(f"获取到 {len(prices)} 条历史数据")
    
    # 计算SMA
    sma_20 = technical_indicators.calculate_sma(prices, 20)
    if sma_20:
        latest_sma = sma_20.values[-1]
        logger.info(f"20日均线: {latest_sma:.2f}")
    
    # 计算EMA
    ema_12 = technical_indicators.calculate_ema(prices, 12)
    if ema_12:
        latest_ema = ema_12.values[-1]
        logger.info(f"12日指数均线: {latest_ema:.2f}")
    
    # 计算RSI
    rsi = technical_indicators.calculate_rsi(prices)
    if rsi:
        latest_rsi = rsi.values[-1]
        logger.info(f"RSI(14): {latest_rsi:.2f}")
        
        if latest_rsi > 70:
            logger.warning("RSI显示超买状态")
        elif latest_rsi < 30:
            logger.warning("RSI显示超卖状态")
    
    # 计算MACD
    macd = technical_indicators.calculate_macd(prices)
    if macd:
        latest_macd = macd.values[-1]
        logger.info(f"MACD: {latest_macd:.4f}")
    
    # 计算布林带
    bollinger = technical_indicators.calculate_bollinger_bands(prices)
    if bollinger:
        latest_bb = bollinger.values[-1]
        logger.info(f"布林带中轨: {latest_bb:.2f}")
    
    # 计算ATR
    atr = technical_indicators.calculate_atr(prices)
    if atr:
        latest_atr = atr.values[-1]
        logger.info(f"ATR(14): {latest_atr:.2f}")


async def example_trend_analysis():
    """示例：趋势分析"""
    logger.info("=== 趋势分析示例 ===")
    
    # 获取股票数据
    symbol = "000001"
    end_date = date.today()
    start_date = end_date - timedelta(days=100)
    
    prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
    
    if not prices:
        logger.error("无法获取股票数据")
        return
    
    # 趋势分析
    analysis = technical_indicators.get_trend_analysis(prices)
    
    logger.info(f"趋势方向: {analysis['trend_direction']}")
    logger.info(f"趋势强度: {analysis['trend_strength']:.2f}")
    
    if analysis.get('support_level'):
        logger.info(f"支撑位: {analysis['support_level']:.2f}")
    
    if analysis.get('resistance_level'):
        logger.info(f"阻力位: {analysis['resistance_level']:.2f}")
    
    # 显示信号
    if analysis.get('signals'):
        logger.info("交易信号:")
        for signal in analysis['signals']:
            logger.info(f"  - {signal['message']} (强度: {signal['strength']:.2f})")


async def example_risk_analysis():
    """示例：风险分析"""
    logger.info("=== 风险分析示例 ===")
    
    # 获取股票数据
    symbol = "000001"
    end_date = date.today()
    start_date = end_date - timedelta(days=60)
    
    prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
    
    if not prices:
        logger.error("无法获取股票数据")
        return
    
    # 风险分析
    risk_metrics = technical_indicators.get_risk_metrics(prices)
    
    if 'error' in risk_metrics:
        logger.error(risk_metrics['error'])
        return
    
    logger.info(f"波动率: {risk_metrics['volatility']:.4f}")
    logger.info(f"最大回撤: {risk_metrics['max_drawdown']:.2%}")
    logger.info(f"ATR: {risk_metrics['atr']:.2f}")
    logger.info(f"风险等级: {risk_metrics['risk_level']}")
    
    price_range = risk_metrics['price_range']
    logger.info(f"价格区间: {price_range['low']:.2f} - {price_range['high']:.2f}")
    logger.info(f"当前价格: {price_range['current']:.2f}")


async def example_multiple_indicators():
    """示例：多指标综合分析"""
    logger.info("=== 多指标综合分析示例 ===")
    
    # 获取股票数据
    symbol = "000001"
    end_date = date.today()
    start_date = end_date - timedelta(days=100)
    
    prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
    
    if not prices:
        logger.error("无法获取股票数据")
        return
    
    # 计算所有指标
    all_indicators = technical_indicators.calculate_all_indicators(prices)
    
    logger.info(f"计算了 {len(all_indicators)} 个技术指标")
    
    # 显示部分指标的最新值
    key_indicators = ['SMA_20', 'EMA_12', 'RSI_14', 'MACD_12_26_9', 'BOLL_20_2.0']
    
    for indicator_name in key_indicators:
        if indicator_name in all_indicators:
            indicator = all_indicators[indicator_name]
            if indicator.values:
                latest_value = indicator.values[-1]
                logger.info(f"{indicator_name}: {latest_value:.4f}")
    
    # 生成交易信号
    signals = technical_indicators.generate_signals(
        prices, 
        ['SMA_20', 'RSI_14', 'MACD_12_26_9']
    )
    
    logger.info("交易信号:")
    for indicator_name, signal_list in signals.items():
        if signal_list:
            logger.info(f"{indicator_name}:")
            for signal in signal_list[-3:]:  # 显示最近3个信号
                logger.info(f"  - {signal.signal_type} at {signal.timestamp}: {signal.reason}")


async def example_volume_analysis():
    """示例：成交量分析"""
    logger.info("=== 成交量分析示例 ===")
    
    # 获取股票数据
    symbol = "000001"
    end_date = date.today()
    start_date = end_date - timedelta(days=60)
    
    prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
    
    if not prices:
        logger.error("无法获取股票数据")
        return
    
    # 计算成交量指标
    volume_indicator = technical_indicators.calculate_volume(prices)
    
    if volume_indicator and volume_indicator.values:
        latest_volume_ratio = volume_indicator.values[-1]
        logger.info(f"成交量比率: {latest_volume_ratio:.2f}")
        
        if latest_volume_ratio > 2.0:
            logger.info("放量状态")
        elif latest_volume_ratio < 0.5:
            logger.info("缩量状态")
        else:
            logger.info("正常成交量")
    
    # 计算OBV
    from indicators.volume import OBVIndicator
    obv_indicator = OBVIndicator()
    obv_result = obv_indicator.calculate(prices)
    
    if obv_result and obv_result.values:
        latest_obv = obv_result.values[-1]
        prev_obv = obv_result.values[-2] if len(obv_result.values) > 1 else latest_obv
        
        if latest_obv > prev_obv:
            logger.info("OBV上升趋势")
        else:
            logger.info("OBV下降趋势")


async def example_custom_strategy():
    """示例：自定义策略"""
    logger.info("=== 自定义策略示例 ===")
    
    # 获取股票数据
    symbol = "000001"
    end_date = date.today()
    start_date = end_date - timedelta(days=100)
    
    prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
    
    if not prices:
        logger.error("无法获取股票数据")
        return
    
    # 简单的均线交叉策略
    sma_5 = technical_indicators.calculate_sma(prices, 5)
    sma_20 = technical_indicators.calculate_sma(prices, 20)
    
    if not sma_5 or not sma_20:
        logger.error("无法计算均线")
        return
    
    # 检查交叉信号
    if len(sma_5.values) >= 2 and len(sma_20.values) >= 2:
        prev_5 = sma_5.values[-2]
        curr_5 = sma_5.values[-1]
        prev_20 = sma_20.values[-2]
        curr_20 = sma_20.values[-1]
        
        # 金叉：短期均线上穿长期均线
        if prev_5 <= prev_20 and curr_5 > curr_20:
            logger.success("发现金叉信号！")
            logger.info(f"5日均线: {curr_5:.2f}")
            logger.info(f"20日均线: {curr_20:.2f}")
        
        # 死叉：短期均线下穿长期均线
        elif prev_5 >= prev_20 and curr_5 < curr_20:
            logger.warning("发现死叉信号！")
            logger.info(f"5日均线: {curr_5:.2f}")
            logger.info(f"20日均线: {curr_20:.2f}")
        
        else:
            logger.info("无交叉信号")
            current_price = prices[-1].close
            logger.info(f"当前价格: {current_price:.2f}")
            logger.info(f"5日均线: {curr_5:.2f}")
            logger.info(f"20日均线: {curr_20:.2f}")


async def main():
    """主函数"""
    logger.info("开始运行技术指标示例")
    
    try:
        # 初始化数据库
        init_database()
        
        # 基础技术指标计算
        await example_basic_indicators()
        
        # 趋势分析
        await example_trend_analysis()
        
        # 风险分析
        await example_risk_analysis()
        
        # 多指标综合分析
        await example_multiple_indicators()
        
        # 成交量分析
        await example_volume_analysis()
        
        # 自定义策略
        await example_custom_strategy()
        
        logger.success("所有技术指标示例运行完成")
        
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