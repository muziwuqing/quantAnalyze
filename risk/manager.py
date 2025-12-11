from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from loguru import logger

from .base import BaseRiskManager, RiskAlert, AlertType, RiskLevel, Position, RiskMetrics
from .stop_loss import StopLossManager, StopLossConfig, StopLossOrder
from .position_sizer import PositionSizingManager, PositionSizingConfig, PositionSizingResult
from .monitor import RiskMonitor, MonitoringConfig
from data.models import StockPrice


class RiskManager:
    """风险管理统一管理器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # 初始化各个子模块
        self.stop_loss_manager = StopLossManager(config)
        self.position_sizer = PositionSizingManager(config)
        self.risk_monitor = RiskMonitor(config)
        
        # 风险状态
        self.positions: Dict[str, Position] = {}
        self.risk_metrics: Dict[str, RiskMetrics] = {}
        self.alerts: List[RiskAlert] = []
        
        # 风险限制
        self.max_total_position = config.get("max_total_position", 0.8)  # 最大总仓位
        self.max_daily_loss = config.get("max_daily_loss", 0.05)  # 最大日亏损
        self.emergency_stop_loss = config.get("emergency_stop_loss", 0.15)  # 紧急止损
        
        # 统计数据
        self.daily_pnl_history: List[Tuple[datetime, float]] = []
        self.trading_history: List[Dict[str, Any]] = []
        
        logger.info("风险管理器初始化完成")
    
    def update_position(
        self,
        symbol: str,
        quantity: int,
        price: float,
        action: str
    ) -> List[RiskAlert]:
        """更新持仓"""
        
        alerts = []
        
        # 更新持仓信息
        self.stop_loss_manager.update_position(symbol, quantity, price, action)
        self.position_sizer.update_position(symbol, quantity, price, action)
        
        # 更新本地持仓
        current_time = datetime.now()
        
        if symbol in self.positions:
            position = self.positions[symbol]
            
            if action == "buy":
                total_cost = position.avg_price * position.quantity + price * quantity
                position.quantity += quantity
                position.avg_price = total_cost / position.quantity
            elif action == "sell":
                sold_quantity = min(quantity, position.quantity)
                position.quantity -= sold_quantity
                
                # 计算已实现盈亏
                realized_pnl = (price - position.avg_price) * sold_quantity
                position.realized_pnl += realized_pnl
                
                if position.quantity == 0:
                    del self.positions[symbol]
                    # 创建止损单
                    if action == "buy":
                        self.stop_loss_manager.create_stop_loss(symbol, price, "long")
            
            # 更新当前价格和盈亏
            if symbol in self.positions:
                position = self.positions[symbol]
                position.current_price = price
                position.market_value = position.quantity * price
                position.unrealized_pnl = (price - position.avg_price) * position.quantity
                position.last_update = current_time
        else:
            # 新建仓位
            if action == "buy":
                self.positions[symbol] = Position(
                    symbol=symbol,
                    quantity=quantity,
                    avg_price=price,
                    current_price=price,
                    market_value=quantity * price,
                    unrealized_pnl=0.0,
                    realized_pnl=0.0,
                    entry_time=current_time,
                    last_update=current_time
                )
                # 创建止损单
                self.stop_loss_manager.create_stop_loss(symbol, price, "long")
        
        # 检查风险限制
        alerts.extend(self._check_position_limits(symbol))
        
        # 记录交易历史
        self.trading_history.append({
            "timestamp": current_time,
            "symbol": symbol,
            "action": action,
            "quantity": quantity,
            "price": price,
            "total_positions": len(self.positions)
        })
        
        return alerts
    
    def calculate_position_size(
        self,
        symbol: str,
        signal_strength: float,
        current_price: float,
        stop_loss_price: Optional[float] = None,
        volatility: Optional[float] = None
    ) -> PositionSizingResult:
        """计算仓位大小"""
        
        total_capital = self.get_total_assets()
        
        result = self.position_sizer.calculate_position_size(
            symbol, signal_strength, current_price, total_capital,
            stop_loss_price, volatility, self.positions
        )
        
        # 验证仓位大小
        alerts = self.position_sizer.validate_position_size(
            symbol, result.suggested_size, total_capital, self.positions
        )
        
        if alerts:
            self.alerts.extend(alerts)
        
        return result
    
    def check_risks(
        self,
        market_data: Dict[str, List[StockPrice]]
    ) -> List[RiskAlert]:
        """检查所有风险"""
        
        all_alerts = []
        
        # 检查止损风险
        for symbol, position in self.positions.items():
            if symbol in market_data and market_data[symbol]:
                current_price = market_data[symbol][-1].close
                
                # 更新止损
                stop_alert = self.stop_loss_manager.update_stop_loss(
                    symbol, current_price, "long"
                )
                if stop_alert:
                    all_alerts.append(stop_alert)
        
        # 检查仓位限制
        total_assets = self.get_total_assets()
        for position in self.positions.values():
            position_alerts = self.stop_loss_manager.risk_limits.validate_position(
                position, total_assets
            )
            all_alerts.extend(position_alerts)
        
        # 检查组合风险
        portfolio_alerts = self._check_portfolio_risks()
        all_alerts.extend(portfolio_alerts)
        
        # 检查市场风险
        market_alerts = self._check_market_risks(market_data)
        all_alerts.extend(market_alerts)
        
        # 记录警报
        self.alerts.extend(all_alerts)
        if len(self.alerts) > 10000:
            self.alerts = self.alerts[-10000:]
        
        return all_alerts
    
    def _check_position_limits(self, symbol: str) -> List[RiskAlert]:
        """检查单个持仓限制"""
        
        alerts = []
        
        if symbol not in self.positions:
            return alerts
        
        position = self.positions[symbol]
        total_assets = self.get_total_assets()
        
        # 检查单个持仓比例
        position_ratio = position.market_value / total_assets
        max_single_position = self.config.get("max_single_position", 0.2)
        
        if position_ratio > max_single_position:
            alerts.append(RiskAlert(
                alert_type=AlertType.POSITION_LIMIT,
                symbol=symbol,
                level=RiskLevel.HIGH,
                message=f"单个持仓比例过高: {position_ratio:.2%}",
                current_value=position_ratio,
                threshold=max_single_position,
                timestamp=datetime.now(),
                action_required=True,
                suggested_action="减少持仓"
            ))
        
        return alerts
    
    def _check_portfolio_risks(self) -> List[RiskAlert]:
        """检查组合风险"""
        
        alerts = []
        
        if not self.positions:
            return alerts
        
        total_assets = self.get_total_assets()
        total_position_ratio = sum(
            p.market_value / total_assets for p in self.positions.values()
        )
        
        # 检查总仓位比例
        if total_position_ratio > self.max_total_position:
            alerts.append(RiskAlert(
                alert_type=AlertType.POSITION_LIMIT,
                symbol="portfolio",
                level=RiskLevel.HIGH,
                message=f"总仓位比例过高: {total_position_ratio:.2%}",
                current_value=total_position_ratio,
                threshold=self.max_total_position,
                timestamp=datetime.now(),
                action_required=True,
                suggested_action="减少总仓位"
            ))
        
        # 检查日亏损
        daily_pnl = self._calculate_daily_pnl()
        if daily_pnl < -self.max_daily_loss:
            alerts.append(RiskAlert(
                alert_type=AlertType.DRAWDOWN_LIMIT,
                symbol="portfolio",
                level=RiskLevel.CRITICAL,
                message=f"日亏损超限: {daily_pnl:.2%}",
                current_value=abs(daily_pnl),
                threshold=self.max_daily_loss,
                timestamp=datetime.now(),
                action_required=True,
                suggested_action="考虑止损"
            ))
        
        return alerts
    
    def _check_market_risks(self, market_data: Dict[str, List[StockPrice]]) -> List[RiskAlert]:
        """检查市场风险"""
        
        alerts = []
        
        # 检查持仓股票的市场风险
        for symbol in self.positions:
            if symbol in market_data and len(market_data[symbol]) >= 20:
                prices = market_data[symbol][-20:]
                current_price = prices[-1].close
                
                # 计算价格变化
                price_change = (current_price - prices[0].close) / prices[0].close
                
                # 检查紧急止损
                if symbol in self.stop_loss_manager.stop_orders:
                    stop_order = self.stop_loss_manager.stop_orders[symbol]
                    loss_ratio = (stop_order.original_price - current_price) / stop_order.original_price
                    
                    if loss_ratio > self.emergency_stop_loss:
                        alerts.append(RiskAlert(
                            alert_type=AlertType.STOP_LOSS,
                            symbol=symbol,
                            level=RiskLevel.CRITICAL,
                            message=f"紧急止损: 亏损{loss_ratio:.2%}",
                            current_value=loss_ratio,
                            threshold=self.emergency_stop_loss,
                            timestamp=datetime.now(),
                            action_required=True,
                            suggested_action="立即平仓"
                        ))
        
        return alerts
    
    def get_total_assets(self) -> float:
        """获取总资产"""
        
        cash = self.config.get("initial_capital", 100000.0)
        
        # 减去已用资金
        used_cash = sum(
            p.avg_price * p.quantity for p in self.positions.values()
        )
        
        # 加上持仓当前价值
        position_value = sum(p.market_value for p in self.positions.values())
        
        return cash - used_cash + position_value
    
    def _calculate_daily_pnl(self) -> float:
        """计算日盈亏"""
        
        today = datetime.now().date()
        today_pnl = 0.0
        
        for position in self.positions.values():
            if position.last_update.date() == today:
                today_pnl += position.unrealized_pnl
        
        # 从交易历史中获取今日已实现盈亏
        for trade in self.trading_history:
            if trade["timestamp"].date() == today and trade["action"] == "sell":
                # 简化计算，实际应该从position获取
                pass
        
        return today_pnl
    
    def get_risk_summary(self) -> Dict[str, Any]:
        """获取风险摘要"""
        
        total_assets = self.get_total_assets()
        active_alerts = [
            alert for alert in self.alerts
            if (datetime.now() - alert.timestamp).total_seconds() < 3600  # 最近1小时
        ]
        
        # 计算组合指标
        total_pnl = sum(p.unrealized_pnl + p.realized_pnl for p in self.positions.values())
        total_return = total_pnl / self.config.get("initial_capital", 100000.0)
        
        return {
            "total_assets": total_assets,
            "total_positions": len(self.positions),
            "total_pnl": total_pnl,
            "total_return": total_return,
            "active_alerts": len(active_alerts),
            "alert_levels": {
                level.value: len([a for a in active_alerts if a.level == level])
                for level in RiskLevel
            },
            "stop_loss_summary": self.stop_loss_manager.get_stop_loss_summary(),
            "position_sizing_stats": self.position_sizer.get_position_sizing_statistics(),
            "monitoring_status": self.risk_monitor.get_monitoring_summary()
        }
    
    def get_portfolio_performance(self) -> Dict[str, Any]:
        """获取组合绩效"""
        
        if not self.positions:
            return {
                "total_pnl": 0.0,
                "total_return": 0.0,
                "positions_count": 0
            }
        
        total_realized = sum(p.realized_pnl for p in self.positions.values())
        total_unrealized = sum(p.unrealized_pnl for p in self.positions.values())
        total_pnl = total_realized + total_unrealized
        
        total_cost = sum(p.avg_price * p.quantity for p in self.positions.values())
        total_return = total_pnl / total_cost if total_cost > 0 else 0.0
        
        # 计算每日收益率
        daily_returns = []
        for i in range(1, len(self.daily_pnl_history)):
            prev_value = self.daily_pnl_history[i-1][1]
            curr_value = self.daily_pnl_history[i][1]
            daily_return = (curr_value - prev_value) / abs(prev_value) if prev_value != 0 else 0
            daily_returns.append(daily_return)
        
        import numpy as np
        volatility = np.std(daily_returns) * np.sqrt(252) if daily_returns else 0.0
        sharpe_ratio = (total_return * 252 / len(daily_returns)) / volatility if volatility > 0 else 0.0
        
        return {
            "total_pnl": total_pnl,
            "realized_pnl": total_realized,
            "unrealized_pnl": total_unrealized,
            "total_return": total_return,
            "positions_count": len(self.positions),
            "volatility": volatility,
            "sharpe_ratio": sharpe_ratio,
            "max_drawdown": self._calculate_max_drawdown(),
            "daily_returns_count": len(daily_returns)
        }
    
    def _calculate_max_drawdown(self) -> float:
        """计算最大回撤"""
        
        if len(self.daily_pnl_history) < 2:
            return 0.0
        
        peak = max(pnl for _, pnl in self.daily_pnl_history)
        current = self.daily_pnl_history[-1][1]
        
        return (peak - current) / abs(peak) if peak != 0 else 0.0
    
    async def start_monitoring(self):
        """启动风险监控"""
        await self.risk_monitor.start_monitoring()
    
    async def stop_monitoring(self):
        """停止风险监控"""
        await self.risk_monitor.stop_monitoring()
    
    def export_risk_report(self, days: int = 30) -> Dict[str, Any]:
        """导出风险报告"""
        
        cutoff_date = datetime.now() - timedelta(days=days)
        
        # 筛选历史数据
        recent_alerts = [
            alert for alert in self.alerts
            if alert.timestamp > cutoff_date
        ]
        
        recent_trades = [
            trade for trade in self.trading_history
            if trade["timestamp"] > cutoff_date
        ]
        
        # 统计分析
        alerts_by_type = {}
        alerts_by_level = {}
        
        for alert in recent_alerts:
            alert_type = alert.alert_type.value
            level = alert.level.value
            
            alerts_by_type[alert_type] = alerts_by_type.get(alert_type, 0) + 1
            alerts_by_level[level] = alerts_by_level.get(level, 0) + 1
        
        performance = self.get_portfolio_performance()
        
        return {
            "report_period_days": days,
            "generated_at": datetime.now().isoformat(),
            "alerts_summary": {
                "total_alerts": len(recent_alerts),
                "by_type": alerts_by_type,
                "by_level": alerts_by_level
            },
            "trading_summary": {
                "total_trades": len(recent_trades),
                "trades_by_symbol": {}
            },
            "performance": performance,
            "risk_summary": self.get_risk_summary(),
            "recommendations": self._generate_recommendations()
        }
    
    def _generate_recommendations(self) -> List[str]:
        """生成风险建议"""
        
        recommendations = []
        
        # 基于当前风险状况生成建议
        active_alerts = self.get_risk_summary()["active_alerts"]
        
        if active_alerts > 10:
            recommendations.append("建议减少交易频率，当前风险警报过多")
        
        critical_alerts = [
            alert for alert in self.alerts
            if alert.level == RiskLevel.CRITICAL and
            (datetime.now() - alert.timestamp).total_seconds() < 3600
        ]
        
        if critical_alerts > 0:
            recommendations.append("存在严重风险警报，建议立即检查仓位")
        
        total_position_ratio = sum(
            p.market_value / self.get_total_assets() 
            for p in self.positions.values()
        )
        
        if total_position_ratio > 0.8:
            recommendations.append("建议降低总仓位比例，当前仓位过高")
        
        return recommendations
    
    def initialize(self):
        """初始化风险管理器"""
        logger.info("风险管理器初始化中...")
        
        # 启动风险监控
        import asyncio
        asyncio.create_task(self.start_monitoring())
        
        logger.info("风险管理器初始化完成")


# 全局风险管理器实例
risk_manager = RiskManager({
    "max_total_position": 0.8,
    "max_daily_loss": 0.05,
    "emergency_stop_loss": 0.15,
    "initial_capital": 100000.0
})