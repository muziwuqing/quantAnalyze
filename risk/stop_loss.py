from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
import numpy as np
from loguru import logger

from .base import BaseRiskManager, RiskAlert, AlertType, RiskLevel, Position
from data.models import StockPrice


@dataclass
class StopLossConfig:
    """止损配置"""
    method: str = "fixed"  # fixed, trailing, atr, volatility
    fixed_percentage: float = 0.05  # 固定百分比
    trailing_percentage: float = 0.03  # 移动止损百分比
    atr_multiplier: float = 2.0  # ATR倍数
    atr_period: int = 14  # ATR周期
    volatility_multiplier: float = 2.0  # 波动率倍数
    volatility_period: int = 20  # 波动率周期
    min_profit: float = 0.02  # 最小盈利才启用止损
    max_loss: float = 0.10  # 最大亏损限制
    time_stop_days: int = 30  # 时间止损天数


@dataclass
class StopLossOrder:
    """止损单"""
    symbol: str
    stop_price: float
    original_price: float
    stop_type: str
    created_time: datetime
    last_update: datetime
    is_active: bool = True
    triggered: bool = False
    highest_price: float = 0.0
    lowest_price: float = float('inf')
    
    def update_extremes(self, current_price: float):
        """更新极值"""
        self.highest_price = max(self.highest_price, current_price)
        self.lowest_price = min(self.lowest_price, current_price)
        self.last_update = datetime.now()


class StopLossManager(BaseRiskManager):
    """止损管理器"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.stop_loss_config = StopLossConfig(**config.get("stop_loss", {}))
        self.stop_orders: Dict[str, StopLossOrder] = {}
        self.atr_cache: Dict[str, List[float]] = {}
        
    def create_stop_loss(
        self, 
        symbol: str, 
        entry_price: float, 
        position_type: str,
        config: Optional[StopLossConfig] = None
    ) -> StopLossOrder:
        """创建止损单"""
        
        config = config or self.stop_loss_config
        
        if position_type == "long":
            stop_price = self._calculate_stop_price(symbol, entry_price, "long", config)
        else:
            stop_price = self._calculate_stop_price(symbol, entry_price, "short", config)
        
        stop_order = StopLossOrder(
            symbol=symbol,
            stop_price=stop_price,
            original_price=entry_price,
            stop_type=config.method,
            created_time=datetime.now(),
            last_update=datetime.now(),
            highest_price=entry_price if position_type == "long" else 0.0,
            lowest_price=entry_price if position_type == "short" else float('inf')
        )
        
        self.stop_orders[symbol] = stop_order
        logger.info(f"创建止损单: {symbol} @ {stop_price:.2f} ({config.method})")
        
        return stop_order
    
    def _calculate_stop_price(
        self, 
        symbol: str, 
        entry_price: float, 
        position_type: str,
        config: StopLossConfig
    ) -> float:
        """计算止损价格"""
        
        if config.method == "fixed":
            if position_type == "long":
                return entry_price * (1 - config.fixed_percentage)
            else:
                return entry_price * (1 + config.fixed_percentage)
        
        elif config.method == "trailing":
            if position_type == "long":
                return entry_price * (1 - config.trailing_percentage)
            else:
                return entry_price * (1 + config.trailing_percentage)
        
        elif config.method == "atr":
            atr_value = self._get_atr(symbol, config.atr_period)
            if atr_value > 0:
                atr_stop = config.atr_multiplier * atr_value
                if position_type == "long":
                    return entry_price - atr_stop
                else:
                    return entry_price + atr_stop
            else:
                # ATR不可用时使用固定止损
                if position_type == "long":
                    return entry_price * (1 - config.fixed_percentage)
                else:
                    return entry_price * (1 + config.fixed_percentage)
        
        elif config.method == "volatility":
            volatility = self._get_volatility(symbol, config.volatility_period)
            vol_stop = config.volatility_multiplier * volatility
            if position_type == "long":
                return entry_price * (1 - vol_stop)
            else:
                return entry_price * (1 + vol_stop)
        
        # 默认固定止损
        if position_type == "long":
            return entry_price * (1 - config.fixed_percentage)
        else:
            return entry_price * (1 + config.fixed_percentage)
    
    def update_stop_loss(
        self, 
        symbol: str, 
        current_price: float, 
        position_type: str
    ) -> Optional[RiskAlert]:
        """更新止损价格"""
        
        if symbol not in self.stop_orders:
            return None
        
        stop_order = self.stop_orders[symbol]
        if not stop_order.is_active:
            return None
        
        stop_order.update_extremes(current_price)
        original_stop = stop_order.stop_price
        
        if stop_order.stop_type == "trailing":
            # 移动止损
            if position_type == "long":
                # 多头：价格上涨时上移止损
                new_stop = stop_order.highest_price * (1 - self.stop_loss_config.trailing_percentage)
                if new_stop > stop_order.stop_price:
                    stop_order.stop_price = new_stop
                    logger.debug(f"上移止损: {symbol} {stop_order.stop_price:.2f}")
            else:
                # 空头：价格下跌时下移止损
                new_stop = stop_order.lowest_price * (1 + self.stop_loss_config.trailing_percentage)
                if new_stop < stop_order.stop_price:
                    stop_order.stop_price = new_stop
                    logger.debug(f"下移止损: {symbol} {stop_order.stop_price:.2f}")
        
        elif stop_order.stop_type == "atr":
            # ATR动态止损
            atr_value = self._get_atr(symbol, self.stop_loss_config.atr_period)
            if atr_value > 0:
                atr_stop = self.stop_loss_config.atr_multiplier * atr_value
                if position_type == "long":
                    new_stop = stop_order.highest_price - atr_stop
                    if new_stop > stop_order.stop_price:
                        stop_order.stop_price = new_stop
                else:
                    new_stop = stop_order.lowest_price + atr_stop
                    if new_stop < stop_order.stop_price:
                        stop_order.stop_price = new_stop
        
        # 检查是否触发止损
        triggered = self._check_stop_triggered(stop_order, current_price, position_type)
        if triggered:
            stop_order.triggered = True
            stop_order.is_active = False
            
            return RiskAlert(
                alert_type=AlertType.STOP_LOSS,
                symbol=symbol,
                level=RiskLevel.HIGH,
                message=f"止损触发: {current_price:.2f} (止损价: {stop_order.stop_price:.2f})",
                current_value=current_price,
                threshold=stop_order.stop_price,
                timestamp=datetime.now(),
                action_required=True,
                suggested_action="立即平仓"
            )
        
        return None
    
    def _check_stop_triggered(
        self, 
        stop_order: StopLossOrder, 
        current_price: float, 
        position_type: str
    ) -> bool:
        """检查止损是否触发"""
        
        # 检查最大亏损限制
        max_loss_price = stop_order.original_price * (1 - self.stop_loss_config.max_loss)
        if position_type == "long" and current_price <= max_loss_price:
            return True
        
        # 标准止损检查
        if position_type == "long":
            return current_price <= stop_order.stop_price
        else:
            return current_price >= stop_order.stop_price
    
    def _get_atr(self, symbol: str, period: int) -> float:
        """获取ATR值"""
        
        # 这里应该从数据管理器获取ATR
        # 简化实现，返回默认值
        return 0.0
    
    def _get_volatility(self, symbol: str, period: int) -> float:
        """获取波动率"""
        
        # 这里应该从技术指标获取波动率
        # 简化实现，返回默认值
        return 0.02
    
    def check_time_stop(self, symbol: str, position: Position) -> Optional[RiskAlert]:
        """检查时间止损"""
        
        if not self.stop_loss_config.time_stop_days:
            return None
        
        holding_days = (datetime.now() - position.entry_time).days
        
        if holding_days >= self.stop_loss_config.time_stop_days:
            return RiskAlert(
                alert_type=AlertType.STOP_LOSS,
                symbol=symbol,
                level=RiskLevel.MEDIUM,
                message=f"时间止损触发: 持仓{holding_days}天",
                current_value=holding_days,
                threshold=self.stop_loss_config.time_stop_days,
                timestamp=datetime.now(),
                action_required=True,
                suggested_action="考虑平仓"
            )
        
        return None
    
    def cancel_stop_loss(self, symbol: str):
        """取消止损单"""
        
        if symbol in self.stop_orders:
            stop_order = self.stop_orders[symbol]
            stop_order.is_active = False
            logger.info(f"取消止损单: {symbol}")
    
    def get_active_stop_losses(self) -> Dict[str, StopLossOrder]:
        """获取活跃止损单"""
        
        return {
            symbol: order for symbol, order in self.stop_orders.items()
            if order.is_active and not order.triggered
        }
    
    def calculate_risk_metrics(
        self, 
        symbol: str, 
        prices: List[StockPrice],
        positions: Dict[str, Position]
    ) -> 'RiskMetrics':
        """计算风险指标"""
        
        if not prices:
            return RiskMetrics(
                symbol=symbol,
                timestamp=datetime.now(),
                volatility=0.0,
                max_drawdown=0.0,
                current_drawdown=0.0,
                var_95=0.0,
                var_99=0.0,
                beta=1.0,
                correlation={},
                position_risk=0.0,
                portfolio_risk=0.0
            )
        
        # 计算收益率
        returns = []
        for i in range(1, len(prices)):
            ret = (prices[i].close - prices[i-1].close) / prices[i-1].close
            returns.append(ret)
        
        if not returns:
            volatility = 0.0
        else:
            volatility = np.std(returns)
        
        # 计算最大回撤
        max_price = max(p.close for p in prices)
        current_price = prices[-1].close
        max_drawdown = (max_price - min(p.close for p in prices)) / max_price
        current_drawdown = (max_price - current_price) / max_price
        
        # 计算VaR (简化版)
        if returns:
            var_95 = np.percentile(returns, 5)
            var_99 = np.percentile(returns, 1)
        else:
            var_95 = var_99 = 0.0
        
        # 计算持仓风险
        position_risk = 0.0
        if symbol in positions:
            position = positions[symbol]
            position_risk = abs(position.return_rate) * volatility
        
        # 计算组合风险 (简化版)
        portfolio_risk = position_risk
        
        metrics = RiskMetrics(
            symbol=symbol,
            timestamp=datetime.now(),
            volatility=volatility,
            max_drawdown=max_drawdown,
            current_drawdown=current_drawdown,
            var_95=var_95,
            var_99=var_99,
            beta=1.0,
            correlation={},
            position_risk=position_risk,
            portfolio_risk=portfolio_risk
        )
        
        self.risk_history.append(metrics)
        
        # 保留最近1000条记录
        if len(self.risk_history) > 1000:
            self.risk_history = self.risk_history[-1000:]
        
        return metrics
    
    def monitor_risk(
        self, 
        positions: Dict[str, Position],
        market_data: Dict[str, List[StockPrice]]
    ) -> List[RiskAlert]:
        """监控风险"""
        
        alerts = []
        
        # 检查止损
        for symbol, position in positions.items():
            if symbol in market_data and market_data[symbol]:
                current_price = market_data[symbol][-1].close
                
                # 更新止损
                stop_alert = self.update_stop_loss(symbol, current_price, "long")
                if stop_alert:
                    alerts.append(stop_alert)
                
                # 检查时间止损
                time_alert = self.check_time_stop(symbol, position)
                if time_alert:
                    alerts.append(time_alert)
        
        # 检查持仓限制
        total_assets = self.get_total_assets()
        for position in positions.values():
            position_alerts = self.risk_limits.validate_position(position, total_assets)
            alerts.extend(position_alerts)
        
        # 检查相关性风险
        correlation_alerts = self.check_correlation_risk(positions, market_data)
        alerts.extend(correlation_alerts)
        
        return alerts
    
    def get_stop_loss_summary(self) -> Dict[str, Any]:
        """获取止损摘要"""
        
        active_stops = self.get_active_stop_losses()
        triggered_stops = [
            order for order in self.stop_orders.values()
            if order.triggered
        ]
        
        return {
            "active_count": len(active_stops),
            "triggered_count": len(triggered_stops),
            "active_stops": {
                symbol: {
                    "stop_price": order.stop_price,
                    "original_price": order.original_price,
                    "type": order.stop_type,
                    "created_time": order.created_time.isoformat()
                }
                for symbol, order in active_stops.items()
            },
            "config": {
                "method": self.stop_loss_config.method,
                "fixed_percentage": self.stop_loss_config.fixed_percentage,
                "trailing_percentage": self.stop_loss_config.trailing_percentage,
                "atr_multiplier": self.stop_loss_config.atr_multiplier
            }
        }