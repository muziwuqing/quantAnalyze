#!/usr/bin/env python3
"""
交易决策引擎使用示例
"""

import asyncio
import sys
from datetime import date, timedelta, datetime
from loguru import logger

sys.path.append('.')

from data.data_manager import data_manager
from strategies.manager import strategy_manager, DecisionMode
from strategies.base import StrategyConfig
from strategies.ma_cross_strategy import MACrossStrategy
from strategies.rsi_strategy import RSIStrategy


async def example_decision_engine():
    """示例：决策引擎基本使用"""
    logger.info("=== 决策引擎基本使用示例 ===")
    
    # 初始化决策引擎
    engine_config = {
        "mode": "balanced",
        "decision_criteria": {
            "min_signal_strength": 0.5,
            "min_confidence": 0.4,
            "max_risk_level": "medium",
            "cooldown_period": 300
        },
        "signal_composer": {
            "combination_method": "weighted_average",
            "confidence_threshold": 0.6,
            "contradiction_handling": "priority"
        }
    }
    
    strategy_manager.initialize_decision_engine(engine_config)
    
    # 获取测试数据
    symbol = "sz.000001"  # 使用BaoStock格式
    end_date = date.today()
    start_date = end_date - timedelta(days=100)
    
    prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
    
    if not prices or len(prices) < 50:
        logger.error("无法获取足够的测试数据")
        return
    
    logger.info(f"获取到 {len(prices)} 条价格数据")
    
    # 生成交易决策
    decision = strategy_manager.decision_engine.make_decision(symbol, prices)
    
    if decision:
        logger.success(f"交易决策生成:")
        logger.info(f"  股票: {decision.symbol}")
        logger.info(f"  动作: {decision.action.value}")
        logger.info(f"  强度: {decision.strength:.2f}")
        logger.info(f"  置信度: {decision.confidence:.2f}")
        logger.info(f"  风险等级: {decision.risk_level}")
        logger.info(f"  原因: {decision.reason}")
        logger.info(f"  相关指标: {decision.indicators}")
    else:
        logger.info("未生成交易决策")
    
    # 获取决策统计
    stats = strategy_manager.get_decision_statistics()
    logger.info(f"决策统计: {stats}")


async def example_custom_strategy():
    """示例：自定义策略"""
    logger.info("=== 自定义策略示例 ===")
    
    # 创建自定义均线策略
    custom_config = StrategyConfig(
        name="Custom_MA_Cross",
        parameters={
            "fast_period": 8,
            "slow_period": 25,
            "signal_threshold": 0.015,
            "volume_confirmation": True,
            "trend_confirmation": False
        },
        enabled=True,
        max_position_size=50000.0,
        risk_level="low"
    )
    
    custom_strategy = MACrossStrategy(custom_config)
    strategy_manager.add_strategy(custom_strategy)
    
    # 创建自定义RSI策略
    rsi_config = StrategyConfig(
        name="Custom_RSI",
        parameters={
            "rsi_period": 12,
            "overbought_level": 75,
            "oversold_level": 25,
            "confirmation_period": 2,
            "trend_filter": False,
            "volume_filter": True
        },
        enabled=True,
        max_position_size=30000.0,
        risk_level="medium"
    )
    
    rsi_strategy = RSIStrategy(rsi_config)
    strategy_manager.add_strategy(rsi_strategy)
    
    # 重新初始化决策引擎以包含新策略
    engine_config = {
        "mode": "aggressive",
        "decision_criteria": {
            "min_signal_strength": 0.4,
            "min_confidence": 0.3,
            "max_risk_level": "high"
        }
    }
    
    strategy_manager.initialize_decision_engine(engine_config)
    
    # 测试新策略
    symbol = "sz.000001"
    end_date = date.today()
    start_date = end_date - timedelta(days=60)
    
    prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
    
    if prices:
        decision = strategy_manager.decision_engine.make_decision(symbol, prices)
        
        if decision:
            logger.success(f"自定义策略决策:")
            logger.info(f"  策略: {decision.strategy_name}")
            logger.info(f"  动作: {decision.action.value}")
            logger.info(f"  强度: {decision.strength:.2f}")
            logger.info(f"  原因: {decision.reason}")
    
    # 列出所有策略
    strategies = strategy_manager.list_strategies()
    logger.info("当前策略列表:")
    for strategy in strategies:
        logger.info(f"  - {strategy['name']}: {'启用' if strategy['enabled'] else '禁用'}")


async def example_backtest():
    """示例：回测系统"""
    logger.info("=== 回测系统示例 ===")
    
    # 获取回测数据
    symbol = "sz.000001"
    end_date = date.today()
    start_date = end_date - timedelta(days=200)
    
    prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
    
    if not prices or len(prices) < 100:
        logger.error("无法获取足够的回测数据")
        return
    
    logger.info(f"获取到 {len(prices)} 条回测数据")
    
    # 配置回测
    backtest_config = {
        "start_date": datetime.combine(start_date, datetime.min.time()),
        "end_date": datetime.combine(end_date, datetime.min.time()),
        "initial_capital": 100000.0,
        "commission_rate": 0.001,
        "slippage": 0.001,
        "position_size": 0.3,
        "stop_loss": 0.05,
        "take_profit": 0.15
    }
    
    # 运行回测
    price_data = {symbol: prices}
    symbols = [symbol]
    
    try:
        results = strategy_manager.run_backtest(symbols, price_data, backtest_config)
        
        if "error" not in results:
            logger.success("回测结果:")
            logger.info(f"  初始资金: {results['initial_capital']:,.2f}")
            logger.info(f"  最终资金: {results['final_equity']:,.2f}")
            logger.info(f"  总收益率: {results['total_return']:.2%}")
            logger.info(f"  年化收益率: {results['annual_return']:.2%}")
            logger.info(f"  最大回撤: {results['max_drawdown']:.2%}")
            logger.info(f"  夏普比率: {results['sharpe_ratio']:.2f}")
            logger.info(f"  总交易次数: {results['total_trades']}")
            logger.info(f"  胜率: {results['win_rate']:.2%}")
            
            # 获取权益曲线
            equity_df = strategy_manager.backtest_engine.get_equity_curve_df()
            if not equity_df.empty:
                logger.info(f"权益曲线数据点: {len(equity_df)}")
                logger.info(f"权益区间: {equity_df['equity'].min():.2f} - {equity_df['equity'].max():.2f}")
        else:
            logger.error(f"回测失败: {results['error']}")
    
    except Exception as e:
        logger.error(f"回测执行失败: {e}")


async def example_strategy_optimization():
    """示例：策略参数优化"""
    logger.info("=== 策略参数优化示例 ===")
    
    # 获取优化数据
    symbol = "sz.000001"
    end_date = date.today()
    start_date = end_date - timedelta(days=150)
    
    prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
    
    if not prices or len(prices) < 100:
        logger.error("无法获取足够的优化数据")
        return
    
    logger.info(f"获取到 {len(prices)} 条优化数据")
    
    # 定义参数范围
    parameter_ranges = {
        "fast_period": [5, 8, 10, 12],
        "slow_period": [20, 25, 30, 35],
        "signal_threshold": [0.01, 0.015, 0.02, 0.025]
    }
    
    # 准备优化数据
    optimization_data = {
        "symbols": [symbol],
        "price_data": {symbol: prices},
        "start_date": datetime.combine(start_date, datetime.min.time()),
        "end_date": datetime.combine(end_date, datetime.min.time())
    }
    
    try:
        # 运行参数优化
        results = strategy_manager.optimize_strategy_parameters(
            "ma_cross_10_30",
            parameter_ranges,
            optimization_data,
            "sharpe_ratio"
        )
        
        if "error" not in results:
            logger.success("参数优化结果:")
            logger.info(f"  最佳参数: {results['best_parameters']}")
            logger.info(f"  最佳得分: {results['best_score']:.4f}")
            logger.info(f"  测试组合数: {len(results['optimization_results'])}")
            
            # 显示前3个最佳结果
            sorted_results = sorted(
                results['optimization_results'], 
                key=lambda x: x['score'], 
                reverse=True
            )[:3]
            
            logger.info("前3个最佳参数组合:")
            for i, result in enumerate(sorted_results, 1):
                logger.info(f"  {i}. 参数: {result['parameters']}, 得分: {result['score']:.4f}")
        else:
            logger.error(f"参数优化失败: {results['error']}")
    
    except Exception as e:
        logger.error(f"参数优化执行失败: {e}")


async def example_decision_modes():
    """示例：不同决策模式对比"""
    logger.info("=== 决策模式对比示例 ===")
    
    # 获取测试数据
    symbol = "sz.000001"
    end_date = date.today()
    start_date = end_date - timedelta(days=60)
    
    prices = await data_manager.get_historical_prices(symbol, start_date, end_date)
    
    if not prices:
        logger.error("无法获取测试数据")
        return
    
    modes = [DecisionMode.CONSERVATIVE, DecisionMode.BALANCED, DecisionMode.AGGRESSIVE]
    
    for mode in modes:
        logger.info(f"测试 {mode.value} 模式:")
        
        # 配置决策引擎
        engine_config = {
            "mode": mode.value,
            "decision_criteria": {
                "min_signal_strength": 0.5,
                "min_confidence": 0.4
            }
        }
        
        strategy_manager.initialize_decision_engine(engine_config)
        
        # 生成决策
        decision = strategy_manager.decision_engine.make_decision(symbol, prices)
        
        if decision:
            logger.info(f"  决策: {decision.action.value}")
            logger.info(f"  强度: {decision.strength:.2f}")
            logger.info(f"  置信度: {decision.confidence:.2f}")
            logger.info(f"  风险等级: {decision.risk_level}")
        else:
            logger.info("  无决策")
        
        logger.info("")


async def main():
    """主函数"""
    logger.info("开始运行交易决策引擎示例")
    
    try:
        # 决策引擎基本使用
        await example_decision_engine()
        
        # 自定义策略
        await example_custom_strategy()
        
        # 回测系统
        await example_backtest()
        
        # 参数优化
        await example_strategy_optimization()
        
        # 决策模式对比
        await example_decision_modes()
        
        logger.success("所有交易决策引擎示例运行完成")
        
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