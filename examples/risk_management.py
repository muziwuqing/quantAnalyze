#!/usr/bin/env python3
"""
风险管理模块使用示例
"""

import asyncio
import sys
from datetime import date, timedelta, datetime
from loguru import logger

sys.path.append('.')

from data.data_manager import data_manager
from risk.manager import risk_manager
from risk.base import Position, RiskLevel, AlertType


async def example_position_management():
    """示例：持仓管理"""
    logger.info("=== 持仓管理示例 ===")
    
    # 模拟买入操作
    symbol = "sz.000001"
    price = 10.5
    quantity = 1000
    
    logger.info(f"买入 {symbol}: {quantity}股 @ {price:.2f}")
    alerts = risk_manager.update_position(symbol, quantity, price, "buy")
    
    if alerts:
        for alert in alerts:
            logger.warning(f"风险警报: {alert.message}")
    
    # 查看持仓
    positions = risk_manager.positions
    if positions:
        for symbol, position in positions.items():
            logger.info(f"持仓 {symbol}:")
            logger.info(f"  数量: {position.quantity}")
            logger.info(f"  成本价: {position.avg_price:.2f}")
            logger.info(f"  当前价: {position.current_price:.2f}")
            logger.info(f"  未实现盈亏: {position.unrealized_pnl:.2f}")
            logger.info(f"  收益率: {position.return_rate:.2%}")
    
    # 模拟部分卖出
    sell_quantity = 300
    logger.info(f"卖出 {symbol}: {sell_quantity}股 @ {price:.2f}")
    alerts = risk_manager.update_position(symbol, sell_quantity, price, "sell")
    
    # 获取风险摘要
    risk_summary = risk_manager.get_risk_summary()
    logger.info(f"风险摘要: {risk_summary}")


async def example_position_sizing():
    """示例：仓位计算"""
    logger.info("=== 仓位计算示例 ===")
    
    # 计算仓位大小
    symbol = "sz.000001"
    signal_strength = 0.8
    current_price = 10.5
    stop_loss_price = 9.8
    
    result = risk_manager.calculate_position_size(
        symbol, signal_strength, current_price, stop_loss_price
    )
    
    logger.info(f"仓位计算结果:")
    logger.info(f"  建议仓位比例: {result.suggested_size:.2%}")
    logger.info(f"  建议股数: {result.quantity}")
    logger.info(f"  建议仓位价值: {result.position_value:.2f}")
    logger.info(f"  风险金额: {result.risk_amount:.2f}")
    logger.info(f"  计算原因: {result.reason}")
    logger.info(f"  置信度: {result.confidence:.2f}")
    
    if result.adjustments:
        logger.info(f"  调整说明: {', '.join(result.adjustments)}")


async def example_stop_loss():
    """示例：止损管理"""
    logger.info("=== 止损管理示例 ===")
    
    # 创建止损单
    symbol = "sz.000001"
    entry_price = 10.5
    
    stop_order = risk_manager.stop_loss_manager.create_stop_loss(
        symbol, entry_price, "long"
    )
    
    logger.info(f"创建止损单:")
    logger.info(f"  股票: {stop_order.symbol}")
    logger.info(f"  止损价: {stop_order.stop_price:.2f}")
    logger.info(f"  原始价: {stop_order.original_price:.2f}")
    logger.info(f"  止损类型: {stop_order.stop_type}")
    
    # 模拟价格变化和止损检查
    price_scenarios = [
        10.8,  # 上涨
        11.2,  # 继续上涨
        10.9,  # 回落
        10.3,  # 接近止损
        9.7,   # 触发止损
    ]
    
    for price in price_scenarios:
        logger.info(f"价格变化: {price:.2f}")
        
        alert = risk_manager.stop_loss_manager.update_stop_loss(symbol, price, "long")
        
        if alert:
            logger.error(f"止损触发: {alert.message}")
            break
        else:
            logger.info(f"止损价: {risk_manager.stop_loss_manager.stop_orders[symbol].stop_price:.2f}")
    
    # 获取止损摘要
    stop_summary = risk_manager.stop_loss_manager.get_stop_loss_summary()
    logger.info(f"止损摘要: {stop_summary}")


async def example_risk_monitoring():
    """示例：风险监控"""
    logger.info("=== 风险监控示例 ===")
    
    # 启动监控
    await risk_manager.start_monitoring()
    
    # 模拟市场数据
    market_data = {
        "sz.000001": [
            # 模拟价格数据
            type('MockPrice', close=10.5, datetime=datetime.now()),
            type('MockPrice', close=10.3, datetime=datetime.now()),
            type('MockPrice', close=10.8, datetime.now()),
        ]
    }
    
    # 检查风险
    alerts = risk_manager.check_risks(market_data)
    
    if alerts:
        logger.info(f"发现 {len(alerts)} 个风险警报:")
        for alert in alerts:
            logger.warning(f"  [{alert.level.value.upper()}] {alert.symbol}: {alert.message}")
    else:
        logger.info("当前无风险警报")
    
    # 获取监控状态
    monitoring_status = risk_manager.risk_monitor.get_monitoring_summary()
    logger.info(f"监控状态: {monitoring_status}")
    
    # 停止监控
    await risk_manager.stop_monitoring()


async def example_portfolio_analysis():
    """示例：组合分析"""
    logger.info("=== 组合分析示例 ===")
    
    # 获取组合绩效
    performance = risk_manager.get_portfolio_performance()
    logger.info("组合绩效:")
    logger.info(f"  总盈亏: {performance['total_pnl']:.2f}")
    logger.info(f"  已实现盈亏: {performance['realized_pnl']:.2f}")
    logger.info(f"  未实现盈亏: {performance['unrealized_pnl']:.2f}")
    logger.info(f"  总收益率: {performance['total_return']:.2%}")
    logger.info(f"  持仓数量: {performance['positions_count']}")
    logger.info(f"  波动率: {performance['volatility']:.2%}")
    logger.info(f"  夏普比率: {performance['sharpe_ratio']:.2f}")
    logger.info(f"  最大回撤: {performance['max_drawdown']:.2%}")
    
    # 获取风险摘要
    risk_summary = risk_manager.get_risk_summary()
    logger.info("风险摘要:")
    logger.info(f"  总资产: {risk_summary['total_assets']:,.2f}")
    logger.info(f"  活跃警报: {risk_summary['active_alerts']}")
    logger.info(f"  警报分布: {risk_summary['alert_levels']}")
    
    # 导出风险报告
    risk_report = risk_manager.export_risk_report(days=7)
    logger.info("风险报告:")
    logger.info(f"  报告周期: {risk_report['report_period_days']} 天")
    logger.info(f"  总警报数: {risk_report['alerts_summary']['total_alerts']}")
    logger.info(f"  总交易数: {risk_report['trading_summary']['total_trades']}")
    
    if risk_report['recommendations']:
        logger.info("风险建议:")
        for i, rec in enumerate(risk_report['recommendations'], 1):
            logger.info(f"  {i}. {rec}")


async def example_risk_limits():
    """示例：风险限制"""
    logger.info("=== 风险限制示例 ===")
    
    # 测试超限场景
    symbol = "sz.000001"
    
    # 模拟超大仓位
    large_position = 100000  # 假设很大
    price = 10.5
    total_assets = 100000
    
    logger.info(f"测试超大仓位: {large_position}股 @ {price:.2f}")
    alerts = risk_manager.update_position(symbol, large_position, price, "buy")
    
    if alerts:
        for alert in alerts:
            logger.warning(f"限制警报: {alert.message}")
    
    # 检查组合总仓位
    total_position_ratio = sum(
        p.market_value / total_assets for p in risk_manager.positions.values()
    )
    
    logger.info(f"当前总仓位比例: {total_position_ratio:.2%}")
    
    if total_position_ratio > risk_manager.max_total_position:
        logger.warning(f"总仓位超限: {total_position_ratio:.2%} > {risk_manager.max_total_position:.2%}")
    
    # 模拟日亏损超限
    daily_pnl = -0.08  # -8%
    logger.info(f"模拟日亏损: {daily_pnl:.2%}")
    
    if daily_pnl < -risk_manager.max_daily_loss:
        logger.critical(f"日亏损超限: {daily_pnl:.2%} < -{risk_manager.max_daily_loss:.2%}")


async def main():
    """主函数"""
    logger.info("开始运行风险管理示例")
    
    try:
        # 持仓管理
        await example_position_management()
        
        # 仓位计算
        await example_position_sizing()
        
        # 止损管理
        await example_stop_loss()
        
        # 风险监控
        await example_risk_monitoring()
        
        # 组合分析
        await example_portfolio_analysis()
        
        # 风险限制
        await example_risk_limits()
        
        logger.success("所有风险管理示例运行完成")
        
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