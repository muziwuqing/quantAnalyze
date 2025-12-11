from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass
from enum import Enum

from data.models import StockPrice
from indicators.base import SignalPoint


class ActionType(Enum):
    """交易动作类型"""
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class SignalStrength(Enum):
    """信号强度等级"""
    VERY_WEAK = 0.2
    WEAK = 0.4
    NORMAL = 0.6
    STRONG = 0.8
    VERY_STRONG = 1.0


@dataclass
class TradingSignal:
    """交易信号"""
    symbol: str
    action: ActionType
    strength: float  # 0-1
    price: float
    timestamp: datetime
    strategy_name: str
    reason: str
    confidence: float  # 0-1 信号置信度
    indicators: Dict[str, Any]  # 相关指标值
    risk_level: str  # low, medium, high
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "symbol": self.symbol,
            "action": self.action.value,
            "strength": self.strength,
            "price": self.price,
            "timestamp": self.timestamp.isoformat(),
            "strategy_name": self.strategy_name,
            "reason": self.reason,
            "confidence": self.confidence,
            "indicators": self.indicators,
            "risk_level": self.risk_level
        }


@dataclass
class StrategyConfig:
    """策略配置"""
    name: str
    parameters: Dict[str, Any]
    enabled: bool = True
    max_position_size: float = 100000.0  # 最大持仓金额
    risk_level: str = "medium"
    update_interval: int = 300  # 更新间隔(秒)
    
    def get_parameter(self, key: str, default: Any = None) -> Any:
        """获取参数值"""
        return self.parameters.get(key, default)
    
    def set_parameter(self, key: str, value: Any):
        """设置参数值"""
        self.parameters[key] = value


class BaseStrategy(ABC):
    """策略基类"""
    
    def __init__(self, config: StrategyConfig):
        self.config = config
        self.name = config.name
        self.enabled = config.enabled
        self.last_signals: List[TradingSignal] = []
        self.performance_metrics = {
            "total_signals": 0,
            "successful_signals": 0,
            "success_rate": 0.0,
            "avg_profit": 0.0,
            "max_profit": 0.0,
            "max_loss": 0.0
        }
    
    @abstractmethod
    def generate_signals(
        self, 
        symbol: str, 
        prices: List[StockPrice],
        indicators: Dict[str, Any]
    ) -> List[TradingSignal]:
        """生成交易信号"""
        pass
    
    @abstractmethod
    def validate_signal(self, signal: TradingSignal) -> bool:
        """验证信号有效性"""
        pass
    
    def update_config(self, new_config: StrategyConfig):
        """更新策略配置"""
        self.config = new_config
        self.enabled = new_config.enabled
    
    def add_signal(self, signal: TradingSignal):
        """添加信号到历史记录"""
        self.last_signals.append(signal)
        # 保留最近100个信号
        if len(self.last_signals) > 100:
            self.last_signals = self.last_signals[-100:]
    
    def get_last_signal(self, symbol: str) -> Optional[TradingSignal]:
        """获取指定股票的最新信号"""
        for signal in reversed(self.last_signals):
            if signal.symbol == symbol:
                return signal
        return None
    
    def calculate_signal_strength(
        self, 
        indicators: Dict[str, Any], 
        thresholds: Dict[str, Dict[str, float]]
    ) -> float:
        """计算信号强度"""
        total_strength = 0.0
        count = 0
        
        for indicator_name, value in indicators.items():
            if indicator_name in thresholds:
                threshold = thresholds[indicator_name]
                if isinstance(value, (int, float)):
                    # 根据阈值计算强度
                    if "buy_above" in threshold and value > threshold["buy_above"]:
                        strength = min((value - threshold["buy_above"]) / threshold.get("buy_range", 1.0), 1.0)
                        total_strength += strength
                        count += 1
                    elif "sell_below" in threshold and value < threshold["sell_below"]:
                        strength = min((threshold["sell_below"] - value) / threshold.get("sell_range", 1.0), 1.0)
                        total_strength += strength
                        count += 1
        
        return total_strength / count if count > 0 else 0.0
    
    def calculate_confidence(
        self, 
        signal_strength: float,
        price_volatility: float,
        volume_confirmation: bool
    ) -> float:
        """计算信号置信度"""
        base_confidence = signal_strength * 0.6
        
        # 波动率影响
        volatility_factor = max(0.3, 1.0 - price_volatility * 10)
        
        # 成交量确认
        volume_factor = 1.2 if volume_confirmation else 0.8
        
        confidence = base_confidence * volatility_factor * volume_factor
        return min(max(confidence, 0.0), 1.0)
    
    def assess_risk_level(
        self, 
        signal_strength: float,
        price_volatility: float,
        market_conditions: Dict[str, Any]
    ) -> str:
        """评估风险等级"""
        risk_score = 0.0
        
        # 信号强度风险
        if signal_strength < 0.4:
            risk_score += 2
        elif signal_strength < 0.7:
            risk_score += 1
        
        # 波动率风险
        if price_volatility > 0.05:
            risk_score += 2
        elif price_volatility > 0.03:
            risk_score += 1
        
        # 市场条件风险
        market_trend = market_conditions.get("trend", "neutral")
        if market_trend == "downtrend":
            risk_score += 2
        elif market_trend == "sideways":
            risk_score += 1
        
        if risk_score >= 4:
            return "high"
        elif risk_score >= 2:
            return "medium"
        else:
            return "low"
    
    def update_performance(self, signal: TradingSignal, profit_loss: float):
        """更新策略绩效"""
        self.performance_metrics["total_signals"] += 1
        
        if profit_loss > 0:
            self.performance_metrics["successful_signals"] += 1
            self.performance_metrics["max_profit"] = max(
                self.performance_metrics["max_profit"], 
                profit_loss
            )
        else:
            self.performance_metrics["max_loss"] = min(
                self.performance_metrics["max_loss"], 
                profit_loss
            )
        
        # 更新成功率
        total = self.performance_metrics["total_signals"]
        successful = self.performance_metrics["successful_signals"]
        self.performance_metrics["success_rate"] = successful / total if total > 0 else 0.0
        
        # 更新平均收益
        current_avg = self.performance_metrics["avg_profit"]
        self.performance_metrics["avg_profit"] = (
            (current_avg * (total - 1) + profit_loss) / total
        )
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """获取绩效摘要"""
        return {
            "strategy_name": self.name,
            "enabled": self.enabled,
            "performance": self.performance_metrics.copy(),
            "last_signal_time": self.last_signals[-1].timestamp if self.last_signals else None,
            "signal_count_24h": len([
                s for s in self.last_signals 
                if (datetime.now() - s.timestamp).total_seconds() <= 86400
            ])
        }