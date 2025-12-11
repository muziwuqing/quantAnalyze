from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum

from data.models import StockPrice


class RiskLevel(Enum):
    """风险等级"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertType(Enum):
    """警报类型"""
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"
    POSITION_LIMIT = "position_limit"
    DRAWDOWN_LIMIT = "drawdown_limit"
    VOLATILITY_SPIKE = "volatility_spike"
    CORRELATION_RISK = "correlation_risk"


@dataclass
class RiskMetrics:
    """风险指标"""
    symbol: str
    timestamp: datetime
    volatility: float
    max_drawdown: float
    current_drawdown: float
    var_95: float  # 95% VaR
    var_99: float  # 99% VaR
    beta: float
    correlation: Dict[str, float]
    position_risk: float
    portfolio_risk: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "timestamp": self.timestamp.isoformat(),
            "volatility": self.volatility,
            "max_drawdown": self.max_drawdown,
            "current_drawdown": self.current_drawdown,
            "var_95": self.var_95,
            "var_99": self.var_99,
            "beta": self.beta,
            "correlation": self.correlation,
            "position_risk": self.position_risk,
            "portfolio_risk": self.portfolio_risk
        }


@dataclass
class RiskAlert:
    """风险警报"""
    alert_type: AlertType
    symbol: str
    level: RiskLevel
    message: str
    current_value: float
    threshold: float
    timestamp: datetime
    action_required: bool
    suggested_action: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "alert_type": self.alert_type.value,
            "symbol": self.symbol,
            "level": self.level.value,
            "message": self.message,
            "current_value": self.current_value,
            "threshold": self.threshold,
            "timestamp": self.timestamp.isoformat(),
            "action_required": self.action_required,
            "suggested_action": self.suggested_action
        }


@dataclass
class Position:
    """持仓信息"""
    symbol: str
    quantity: int
    avg_price: float
    current_price: float
    market_value: float
    unrealized_pnl: float
    realized_pnl: float
    entry_time: datetime
    last_update: datetime
    
    @property
    def return_rate(self) -> float:
        """收益率"""
        return (self.current_price - self.avg_price) / self.avg_price
    
    @property
    def weight(self) -> float:
        """权重（需要总资产计算）"""
        return self.market_value


@dataclass
class RiskLimits:
    """风险限制配置"""
    max_position_size: float = 100000.0  # 单个持仓最大金额
    max_position_ratio: float = 0.2  # 单个持仓最大比例
    max_portfolio_risk: float = 0.15  # 最大组合风险
    max_drawdown: float = 0.1  # 最大回撤
    max_daily_loss: float = 0.05  # 最大日亏损
    max_correlation: float = 0.7  # 最大相关性
    var_limit: float = 0.02  # VaR限制
    volatility_limit: float = 0.05  # 波动率限制
    
    def validate_position(self, position: Position, total_assets: float) -> List[RiskAlert]:
        """验证持仓风险"""
        alerts = []
        
        # 持仓金额检查
        if position.market_value > self.max_position_size:
            alerts.append(RiskAlert(
                alert_type=AlertType.POSITION_LIMIT,
                symbol=position.symbol,
                level=RiskLevel.HIGH,
                message=f"持仓金额超限: {position.market_value:,.2f} > {self.max_position_size:,.2f}",
                current_value=position.market_value,
                threshold=self.max_position_size,
                timestamp=datetime.now(),
                action_required=True,
                suggested_action="减少持仓"
            ))
        
        # 持仓比例检查
        position_ratio = position.market_value / total_assets
        if position_ratio > self.max_position_ratio:
            alerts.append(RiskAlert(
                alert_type=AlertType.POSITION_LIMIT,
                symbol=position.symbol,
                level=RiskLevel.MEDIUM,
                message=f"持仓比例超限: {position_ratio:.2%} > {self.max_position_ratio:.2%}",
                current_value=position_ratio,
                threshold=self.max_position_ratio,
                timestamp=datetime.now(),
                action_required=True,
                suggested_action="分散持仓"
            ))
        
        return alerts


class BaseRiskManager(ABC):
    """风险管理器基类"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.risk_limits = RiskLimits(**config.get("risk_limits", {}))
        self.alerts: List[RiskAlert] = []
        self.risk_history: List[RiskMetrics] = []
        self.positions: Dict[str, Position] = {}
        
    @abstractmethod
    def calculate_risk_metrics(
        self, 
        symbol: str, 
        prices: List[StockPrice],
        positions: Dict[str, Position]
    ) -> RiskMetrics:
        """计算风险指标"""
        pass
    
    @abstractmethod
    def monitor_risk(
        self, 
        positions: Dict[str, Position],
        market_data: Dict[str, List[StockPrice]]
    ) -> List[RiskAlert]:
        """监控风险"""
        pass
    
    def add_alert(self, alert: RiskAlert):
        """添加风险警报"""
        self.alerts.append(alert)
        
        # 保留最近1000个警报
        if len(self.alerts) > 1000:
            self.alerts = self.alerts[-1000:]
    
    def get_active_alerts(self, level: Optional[RiskLevel] = None) -> List[RiskAlert]:
        """获取活跃警报"""
        # 最近24小时的警报
        cutoff_time = datetime.now() - timedelta(hours=24)
        active_alerts = [
            alert for alert in self.alerts 
            if alert.timestamp > cutoff_time
        ]
        
        if level:
            active_alerts = [alert for alert in active_alerts if alert.level == level]
        
        return active_alerts
    
    def get_risk_summary(self) -> Dict[str, Any]:
        """获取风险摘要"""
        if not self.risk_history:
            return {"status": "no_data"}
        
        latest_metrics = self.risk_history[-1]
        active_alerts = self.get_active_alerts()
        
        return {
            "timestamp": latest_metrics.timestamp,
            "portfolio_risk": latest_metrics.portfolio_risk,
            "max_drawdown": latest_metrics.max_drawdown,
            "current_drawdown": latest_metrics.current_drawdown,
            "var_95": latest_metrics.var_95,
            "active_alerts": len(active_alerts),
            "alert_levels": {
                level.value: len([a for a in active_alerts if a.level == level])
                for level in RiskLevel
            },
            "positions_count": len(self.positions),
            "total_market_value": sum(p.market_value for p in self.positions.values())
        }
    
    def calculate_portfolio_var(
        self, 
        positions: Dict[str, Position],
        confidence_level: float = 0.95
    ) -> float:
        """计算组合VaR"""
        if not positions:
            return 0.0
        
        total_value = sum(p.market_value for p in positions.values())
        portfolio_var = 0.0
        
        for position in positions.values():
            weight = position.market_value / total_value
            # 简化的VaR计算，实际应该考虑相关性
            position_var = abs(position.return_rate) * weight
            portfolio_var += position_var
        
        return portfolio_var
    
    def check_correlation_risk(
        self, 
        positions: Dict[str, Position],
        price_data: Dict[str, List[StockPrice]]
    ) -> List[RiskAlert]:
        """检查相关性风险"""
        alerts = []
        
        if len(positions) < 2:
            return alerts
        
        # 计算收益率相关性
        returns_data = {}
        for symbol in positions:
            if symbol in price_data and len(price_data[symbol]) >= 20:
                prices = price_data[symbol][-20:]
                returns = [
                    (prices[i].close - prices[i-1].close) / prices[i-1].close
                    for i in range(1, len(prices))
                ]
                returns_data[symbol] = returns
        
        # 检查高相关性
        symbols = list(returns_data.keys())
        for i in range(len(symbols)):
            for j in range(i+1, len(symbols)):
                symbol1, symbol2 = symbols[i], symbols[j]
                correlation = self._calculate_correlation(
                    returns_data[symbol1], 
                    returns_data[symbol2]
                )
                
                if abs(correlation) > self.risk_limits.max_correlation:
                    alerts.append(RiskAlert(
                        alert_type=AlertType.CORRELATION_RISK,
                        symbol=f"{symbol1}-{symbol2}",
                        level=RiskLevel.MEDIUM,
                        message=f"持仓相关性过高: {correlation:.3f}",
                        current_value=abs(correlation),
                        threshold=self.risk_limits.max_correlation,
                        timestamp=datetime.now(),
                        action_required=False,
                        suggested_action="考虑分散化投资"
                    ))
        
        return alerts
    
    def _calculate_correlation(self, returns1: List[float], returns2: List[float]) -> float:
        """计算相关性"""
        if len(returns1) != len(returns2) or len(returns1) < 2:
            return 0.0
        
        import numpy as np
        return np.corrcoef(returns1, returns2)[0, 1]
    
    def update_position(self, symbol: str, quantity: int, price: float, action: str):
        """更新持仓"""
        current_time = datetime.now()
        
        if symbol in self.positions:
            position = self.positions[symbol]
            
            if action == "buy":
                # 买入
                total_cost = position.avg_price * position.quantity + price * quantity
                position.quantity += quantity
                position.avg_price = total_cost / position.quantity
            elif action == "sell":
                # 卖出
                sold_quantity = min(quantity, position.quantity)
                position.quantity -= sold_quantity
                
                # 计算已实现盈亏
                realized_pnl = (price - position.avg_price) * sold_quantity
                position.realized_pnl += realized_pnl
                
                if position.quantity == 0:
                    # 清仓
                    del self.positions[symbol]
                    return
            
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
    
    def get_total_assets(self) -> float:
        """获取总资产"""
        return sum(p.market_value for p in self.positions.values())
    
    def get_portfolio_performance(self) -> Dict[str, Any]:
        """获取组合绩效"""
        if not self.positions:
            return {"total_pnl": 0.0, "total_return": 0.0}
        
        total_realized = sum(p.realized_pnl for p in self.positions.values())
        total_unrealized = sum(p.unrealized_pnl for p in self.positions.values())
        total_pnl = total_realized + total_unrealized
        total_cost = sum(p.avg_price * p.quantity for p in self.positions.values())
        
        return {
            "total_pnl": total_pnl,
            "realized_pnl": total_realized,
            "unrealized_pnl": total_unrealized,
            "total_return": total_pnl / total_cost if total_cost > 0 else 0.0,
            "positions_count": len(self.positions)
        }