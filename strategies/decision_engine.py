from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import numpy as np
from loguru import logger

from .base import BaseStrategy, StrategyConfig, TradingSignal, ActionType
from .signal_composer import SignalComposer
from data.models import StockPrice
from indicators.manager import technical_indicators


class DecisionMode(Enum):
    """决策模式"""
    CONSERVATIVE = "conservative"  # 保守模式
    BALANCED = "balanced"        # 平衡模式
    AGGRESSIVE = "aggressive"    # 激进模式


@dataclass
class DecisionCriteria:
    """决策标准"""
    min_signal_strength: float = 0.6
    min_confidence: float = 0.5
    max_risk_level: str = "medium"
    min_volume_ratio: float = 1.0
    max_position_ratio: float = 0.3
    cooldown_period: int = 300  # 冷却期(秒)
    max_signals_per_day: int = 10
    required_indicators: List[str] = None
    
    def __post_init__(self):
        if self.required_indicators is None:
            self.required_indicators = ["trend", "momentum"]


class DecisionEngine:
    """决策引擎 - 核心交易决策逻辑"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.mode = DecisionMode(config.get("mode", "balanced"))
        self.criteria = self._initialize_criteria()
        self.signal_composer = SignalComposer(config.get("signal_composer", {}))
        self.active_strategies: Dict[str, BaseStrategy] = {}
        self.decision_history: List[Dict[str, Any]] = []
        self.market_state = {
            "trend": "neutral",
            "volatility": 0.02,
            "volume_trend": "normal",
            "last_update": datetime.now()
        }
    
    def _initialize_criteria(self) -> DecisionCriteria:
        """初始化决策标准"""
        base_criteria = DecisionCriteria()
        
        # 根据模式调整标准
        if self.mode == DecisionMode.CONSERVATIVE:
            base_criteria.min_signal_strength = 0.7
            base_criteria.min_confidence = 0.6
            base_criteria.max_risk_level = "low"
            base_criteria.max_position_ratio = 0.2
            base_criteria.cooldown_period = 600
        elif self.mode == DecisionMode.AGGRESSIVE:
            base_criteria.min_signal_strength = 0.4
            base_criteria.min_confidence = 0.4
            base_criteria.max_risk_level = "high"
            base_criteria.max_position_ratio = 0.5
            base_criteria.cooldown_period = 60
        
        # 从配置覆盖
        criteria_config = self.config.get("decision_criteria", {})
        for key, value in criteria_config.items():
            if hasattr(base_criteria, key):
                setattr(base_criteria, key, value)
        
        return base_criteria
    
    def register_strategy(self, strategy: BaseStrategy):
        """注册策略"""
        self.active_strategies[strategy.name] = strategy
        logger.info(f"策略已注册: {strategy.name}")
    
    def unregister_strategy(self, strategy_name: str):
        """注销策略"""
        if strategy_name in self.active_strategies:
            del self.active_strategies[strategy_name]
            logger.info(f"策略已注销: {strategy_name}")
    
    def make_decision(
        self,
        symbol: str,
        prices: List[StockPrice],
        current_position: Optional[Dict[str, Any]] = None
    ) -> Optional[TradingSignal]:
        """做出交易决策"""
        
        try:
            # 1. 更新市场状态
            self._update_market_state(prices)
            
            # 2. 检查决策前置条件
            if not self._check_prerequisites(symbol, current_position):
                return None
            
            # 3. 计算技术指标
            indicators = self._calculate_indicators(prices)
            
            # 4. 生成各策略信号
            strategy_signals = self._generate_strategy_signals(symbol, prices, indicators)
            
            # 5. 合成信号
            composed_signal = self.signal_composer.compose_signals(
                symbol, strategy_signals, self.market_state
            )
            
            if not composed_signal:
                return None
            
            # 6. 应用决策过滤
            filtered_signal = self._apply_decision_filters(composed_signal, symbol, current_position)
            
            if filtered_signal:
                # 7. 记录决策
                self._record_decision(filtered_signal, strategy_signals, indicators)
                
                logger.info(f"决策生成: {symbol} {filtered_signal.action.value} "
                          f"强度:{filtered_signal.strength:.2f} "
                          f"置信度:{filtered_signal.confidence:.2f}")
            
            return filtered_signal
            
        except Exception as e:
            logger.error(f"决策生成失败 {symbol}: {e}")
            return None
    
    def _update_market_state(self, prices: List[StockPrice]):
        """更新市场状态"""
        if len(prices) < 20:
            return
        
        # 计算趋势
        trend_analysis = technical_indicators.get_trend_analysis(prices)
        self.market_state["trend"] = trend_analysis.get("trend_direction", "neutral")
        
        # 计算波动率
        risk_metrics = technical_indicators.get_risk_metrics(prices)
        self.market_state["volatility"] = risk_metrics.get("volatility", 0.02)
        
        # 计算成交量趋势
        if len(prices) >= 10:
            recent_volumes = [p.volume for p in prices[-10:]]
            avg_volume = np.mean(recent_volumes)
            current_volume = recent_volumes[-1]
            volume_ratio = current_volume / avg_volume if avg_volume > 0 else 1.0
            
            if volume_ratio > 1.5:
                self.market_state["volume_trend"] = "high"
            elif volume_ratio < 0.7:
                self.market_state["volume_trend"] = "low"
            else:
                self.market_state["volume_trend"] = "normal"
        
        self.market_state["last_update"] = datetime.now()
    
    def _check_prerequisites(
        self,
        symbol: str,
        current_position: Optional[Dict[str, Any]]
    ) -> bool:
        """检查决策前置条件"""
        
        # 检查冷却期
        if not self._check_cooldown(symbol):
            return False
        
        # 检查每日信号限制
        if not self._check_daily_limit(symbol):
            return False
        
        # 检查持仓限制
        if current_position and not self._check_position_limits(current_position):
            return False
        
        return True
    
    def _check_cooldown(self, symbol: str) -> bool:
        """检查冷却期"""
        cooldown_period = self.criteria.cooldown_period
        
        for decision in reversed(self.decision_history):
            if (decision["symbol"] == symbol and 
                (datetime.now() - decision["timestamp"]).total_seconds() < cooldown_period):
                return False
        
        return True
    
    def _check_daily_limit(self, symbol: str) -> bool:
        """检查每日信号限制"""
        max_signals = self.criteria.max_signals_per_day
        today = datetime.now().date()
        
        daily_count = sum(
            1 for decision in self.decision_history
            if (decision["symbol"] == symbol and 
                decision["timestamp"].date() == today)
        )
        
        return daily_count < max_signals
    
    def _check_position_limits(self, current_position: Dict[str, Any]) -> bool:
        """检查持仓限制"""
        max_ratio = self.criteria.max_position_ratio
        current_ratio = current_position.get("position_ratio", 0.0)
        
        return current_ratio <= max_ratio
    
    def _calculate_indicators(self, prices: List[StockPrice]) -> Dict[str, Any]:
        """计算技术指标"""
        indicators = {}
        
        try:
            # 趋势指标
            sma_20 = technical_indicators.calculate_sma(prices, 20)
            if sma_20 and sma_20.values:
                indicators["sma_20"] = sma_20.values[-1]
            
            ema_12 = technical_indicators.calculate_ema(prices, 12)
            if ema_12 and ema_12.values:
                indicators["ema_12"] = ema_12.values[-1]
            
            # 振荡指标
            rsi = technical_indicators.calculate_rsi(prices)
            if rsi and rsi.values:
                indicators["rsi"] = rsi.values[-1]
            
            # 成交量指标
            volume = technical_indicators.calculate_volume(prices)
            if volume and volume.values:
                indicators["volume_ratio"] = volume.values[-1]
            
            # 风险指标
            risk = technical_indicators.get_risk_metrics(prices)
            if "error" not in risk:
                indicators["volatility"] = risk["volatility"]
                indicators["atr"] = risk["atr"]
            
        except Exception as e:
            logger.error(f"指标计算失败: {e}")
        
        return indicators
    
    def _generate_strategy_signals(
        self,
        symbol: str,
        prices: List[StockPrice],
        indicators: Dict[str, Any]
    ) -> Dict[str, List[TradingSignal]]:
        """生成各策略信号"""
        strategy_signals = {}
        
        for strategy_name, strategy in self.active_strategies.items():
            if not strategy.enabled:
                continue
            
            try:
                signals = strategy.generate_signals(symbol, prices, indicators)
                if signals:
                    strategy_signals[strategy_name] = signals
            except Exception as e:
                logger.error(f"策略信号生成失败 {strategy_name}: {e}")
        
        return strategy_signals
    
    def _apply_decision_filters(
        self,
        signal: TradingSignal,
        symbol: str,
        current_position: Optional[Dict[str, Any]]
    ) -> Optional[TradingSignal]:
        """应用决策过滤"""
        
        # 1. 信号强度过滤
        if signal.strength < self.criteria.min_signal_strength:
            logger.debug(f"信号强度不足: {signal.strength:.2f} < {self.criteria.min_signal_strength}")
            return None
        
        # 2. 置信度过滤
        if signal.confidence < self.criteria.min_confidence:
            logger.debug(f"置信度不足: {signal.confidence:.2f} < {self.criteria.min_confidence}")
            return None
        
        # 3. 风险等级过滤
        risk_levels = {"low": 1, "medium": 2, "high": 3}
        max_risk_level = risk_levels.get(self.criteria.max_risk_level, 2)
        signal_risk_level = risk_levels.get(signal.risk_level, 2)
        
        if signal_risk_level > max_risk_level:
            logger.debug(f"风险等级过高: {signal.risk_level}")
            return None
        
        # 4. 成交量确认
        volume_ratio = signal.indicators.get("volume_ratio", 1.0)
        if volume_ratio < self.criteria.min_volume_ratio:
            logger.debug(f"成交量不足: {volume_ratio:.2f} < {self.criteria.min_volume_ratio}")
            return None
        
        # 5. 必需指标检查
        missing_indicators = []
        for required_indicator in self.criteria.required_indicators:
            if required_indicator not in signal.indicators:
                missing_indicators.append(required_indicator)
        
        if missing_indicators:
            logger.debug(f"缺少必需指标: {missing_indicators}")
            return None
        
        # 6. 持仓相关过滤
        if current_position:
            signal = self._apply_position_filters(signal, current_position)
        
        return signal
    
    def _apply_position_filters(
        self,
        signal: TradingSignal,
        current_position: Dict[str, Any]
    ) -> TradingSignal:
        """应用持仓相关过滤"""
        
        position_type = current_position.get("type")  # long, short, none
        position_ratio = current_position.get("position_ratio", 0.0)
        
        # 如果已有多头持仓，降低买入信号强度
        if position_type == "long" and signal.action == ActionType.BUY:
            signal.strength *= 0.5
            signal.reason += " (已有多头持仓)"
        
        # 如果已有空头持仓，降低卖出信号强度
        elif position_type == "short" and signal.action == ActionType.SELL:
            signal.strength *= 0.5
            signal.reason += " (已有空头持仓)"
        
        # 如果持仓比例过高，降低信号强度
        if position_ratio > 0.8:
            signal.strength *= 0.3
            signal.reason += " (持仓比例过高)"
        
        return signal
    
    def _record_decision(
        self,
        signal: TradingSignal,
        strategy_signals: Dict[str, List[TradingSignal]],
        indicators: Dict[str, Any]
    ):
        """记录决策"""
        decision_record = {
            "timestamp": signal.timestamp,
            "symbol": signal.symbol,
            "action": signal.action.value,
            "strength": signal.strength,
            "confidence": signal.confidence,
            "risk_level": signal.risk_level,
            "strategy_name": signal.strategy_name,
            "reason": signal.reason,
            "market_state": self.market_state.copy(),
            "indicators": indicators,
            "strategy_signals": {
                name: [s.to_dict() for s in signals] 
                for name, signals in strategy_signals.items()
            }
        }
        
        self.decision_history.append(decision_record)
        
        # 保留最近1000条记录
        if len(self.decision_history) > 1000:
            self.decision_history = self.decision_history[-1000:]
    
    def get_decision_statistics(self) -> Dict[str, Any]:
        """获取决策统计"""
        if not self.decision_history:
            return {"total_decisions": 0}
        
        total_decisions = len(self.decision_history)
        buy_decisions = sum(1 for d in self.decision_history if d["action"] == "BUY")
        sell_decisions = sum(1 for d in self.decision_history if d["action"] == "SELL")
        
        avg_strength = np.mean([d["strength"] for d in self.decision_history])
        avg_confidence = np.mean([d["confidence"] for d in self.decision_history])
        
        risk_distribution = {}
        for decision in self.decision_history:
            risk = decision["risk_level"]
            risk_distribution[risk] = risk_distribution.get(risk, 0) + 1
        
        return {
            "total_decisions": total_decisions,
            "buy_decisions": buy_decisions,
            "sell_decisions": sell_decisions,
            "buy_ratio": buy_decisions / total_decisions if total_decisions > 0 else 0,
            "avg_strength": avg_strength,
            "avg_confidence": avg_confidence,
            "risk_distribution": risk_distribution,
            "active_strategies": len(self.active_strategies),
            "current_mode": self.mode.value,
            "market_state": self.market_state
        }
    
    def update_mode(self, new_mode: DecisionMode):
        """更新决策模式"""
        self.mode = new_mode
        self.criteria = self._initialize_criteria()
        logger.info(f"决策模式已更新: {new_mode.value}")
    
    def update_criteria(self, new_criteria: DecisionCriteria):
        """更新决策标准"""
        self.criteria = new_criteria
        logger.info("决策标准已更新")