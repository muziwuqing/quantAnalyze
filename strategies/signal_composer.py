from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass
import numpy as np
from loguru import logger

from .base import TradingSignal, ActionType, SignalStrength


@dataclass
class SignalWeight:
    """信号权重配置"""
    indicator_type: str
    weight: float  # 权重值 0-1
    threshold: float  # 触发阈值
    direction: int  # 方向: 1为正向, -1为反向


class SignalComposer:
    """信号合成器 - 将多个技术指标信号合成为最终交易信号"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.signal_weights = self._initialize_weights()
        self.combination_method = config.get("combination_method", "weighted_average")
        self.confidence_threshold = config.get("confidence_threshold", 0.6)
        self.contradiction_handling = config.get("contradiction_handling", "priority")
    
    def _initialize_weights(self) -> Dict[str, SignalWeight]:
        """初始化信号权重配置"""
        default_weights = {
            "trend": SignalWeight("trend", 0.4, 0.6, 1),
            "momentum": SignalWeight("momentum", 0.3, 0.5, 1),
            "oversold": SignalWeight("oversold", 0.2, 0.7, -1),
            "volume": SignalWeight("volume", 0.1, 0.6, 1)
        }
        
        # 从配置中覆盖默认权重
        weights_config = self.config.get("signal_weights", {})
        for key, weight_config in weights_config.items():
            if key in default_weights:
                default_weights[key].weight = weight_config.get("weight", default_weights[key].weight)
                default_weights[key].threshold = weight_config.get("threshold", default_weights[key].threshold)
                default_weights[key].direction = weight_config.get("direction", default_weights[key].direction)
        
        return default_weights
    
    def compose_signals(
        self,
        symbol: str,
        indicator_signals: Dict[str, List[TradingSignal]],
        market_data: Dict[str, Any]
    ) -> Optional[TradingSignal]:
        """合成多个指标信号为最终交易信号"""
        
        if not indicator_signals:
            return None
        
        # 按信号类型分组
        buy_signals = []
        sell_signals = []
        
        for indicator_type, signals in indicator_signals.items():
            if not signals:
                continue
                
            latest_signal = signals[-1]  # 取最新信号
            
            if latest_signal.action == ActionType.BUY:
                buy_signals.append((indicator_type, latest_signal))
            elif latest_signal.action == ActionType.SELL:
                sell_signals.append((indicator_type, latest_signal))
        
        # 检查信号冲突
        if buy_signals and sell_signals:
            return self._handle_contradiction(buy_signals, sell_signals, symbol, market_data)
        elif buy_signals:
            return self._compose_buy_signals(buy_signals, symbol, market_data)
        elif sell_signals:
            return self._compose_sell_signals(sell_signals, symbol, market_data)
        
        return None
    
    def _handle_contradiction(
        self,
        buy_signals: List[Tuple[str, TradingSignal]],
        sell_signals: List[Tuple[str, TradingSignal]],
        symbol: str,
        market_data: Dict[str, Any]
    ) -> Optional[TradingSignal]:
        """处理信号冲突"""
        
        if self.contradiction_handling == "priority":
            return self._priority_based_conflict_resolution(
                buy_signals, sell_signals, symbol, market_data
            )
        elif self.contradiction_handling == "weighted":
            return self._weighted_conflict_resolution(
                buy_signals, sell_signals, symbol, market_data
            )
        elif self.contradiction_handling == "cancel":
            logger.warning(f"信号冲突取消: {symbol}")
            return None
        
        return None
    
    def _priority_based_conflict_resolution(
        self,
        buy_signals: List[Tuple[str, TradingSignal]],
        sell_signals: List[Tuple[str, TradingSignal]],
        symbol: str,
        market_data: Dict[str, Any]
    ) -> Optional[TradingSignal]:
        """基于优先级的冲突解决"""
        
        # 定义指标优先级
        priority_map = {
            "trend": 4,
            "momentum": 3,
            "oversold": 2,
            "volume": 1
        }
        
        # 找出最高优先级的信号
        max_buy_priority = max([priority_map.get(ind_type, 0) for ind_type, _ in buy_signals])
        max_sell_priority = max([priority_map.get(ind_type, 0) for ind_type, _ in sell_signals])
        
        if max_buy_priority > max_sell_priority:
            return self._compose_buy_signals(buy_signals, symbol, market_data)
        elif max_sell_priority > max_buy_priority:
            return self._compose_sell_signals(sell_signals, symbol, market_data)
        else:
            # 优先级相同，按强度决定
            buy_strength = max([signal.strength for _, signal in buy_signals])
            sell_strength = max([signal.strength for _, signal in sell_signals])
            
            if buy_strength > sell_strength:
                return self._compose_buy_signals(buy_signals, symbol, market_data)
            elif sell_strength > buy_strength:
                return self._compose_sell_signals(sell_signals, symbol, market_data)
        
        return None
    
    def _weighted_conflict_resolution(
        self,
        buy_signals: List[Tuple[str, TradingSignal]],
        sell_signals: List[Tuple[str, TradingSignal]],
        symbol: str,
        market_data: Dict[str, Any]
    ) -> Optional[TradingSignal]:
        """基于权重的冲突解决"""
        
        buy_score = self._calculate_weighted_score(buy_signals)
        sell_score = self._calculate_weighted_score(sell_signals)
        
        if buy_score > sell_score:
            return self._compose_buy_signals(buy_signals, symbol, market_data)
        elif sell_score > buy_score:
            return self._compose_sell_signals(sell_signals, symbol, market_data)
        
        return None
    
    def _calculate_weighted_score(
        self, 
        signals: List[Tuple[str, TradingSignal]]
    ) -> float:
        """计算加权得分"""
        total_score = 0.0
        total_weight = 0.0
        
        for indicator_type, signal in signals:
            weight = self.signal_weights.get(indicator_type)
            if weight:
                score = signal.strength * weight.weight * weight.direction
                total_score += score
                total_weight += weight.weight
        
        return total_score / total_weight if total_weight > 0 else 0.0
    
    def _compose_buy_signals(
        self,
        buy_signals: List[Tuple[str, TradingSignal]],
        symbol: str,
        market_data: Dict[str, Any]
    ) -> TradingSignal:
        """合成买入信号"""
        
        if self.combination_method == "weighted_average":
            return self._weighted_average_composition(
                buy_signals, ActionType.BUY, symbol, market_data
            )
        elif self.combination_method == "consensus":
            return self._consensus_composition(
                buy_signals, ActionType.BUY, symbol, market_data
            )
        elif self.combination_method == "strongest":
            return self._strongest_signal_composition(
                buy_signals, ActionType.BUY, symbol, market_data
            )
        
        # 默认使用加权平均
        return self._weighted_average_composition(
            buy_signals, ActionType.BUY, symbol, market_data
        )
    
    def _compose_sell_signals(
        self,
        sell_signals: List[Tuple[str, TradingSignal]],
        symbol: str,
        market_data: Dict[str, Any]
    ) -> TradingSignal:
        """合成卖出信号"""
        
        if self.combination_method == "weighted_average":
            return self._weighted_average_composition(
                sell_signals, ActionType.SELL, symbol, market_data
            )
        elif self.combination_method == "consensus":
            return self._consensus_composition(
                sell_signals, ActionType.SELL, symbol, market_data
            )
        elif self.combination_method == "strongest":
            return self._strongest_signal_composition(
                sell_signals, ActionType.SELL, symbol, market_data
            )
        
        # 默认使用加权平均
        return self._weighted_average_composition(
            sell_signals, ActionType.SELL, symbol, market_data
        )
    
    def _weighted_average_composition(
        self,
        signals: List[Tuple[str, TradingSignal]],
        action: ActionType,
        symbol: str,
        market_data: Dict[str, Any]
    ) -> TradingSignal:
        """加权平均合成"""
        
        total_strength = 0.0
        total_weight = 0.0
        total_confidence = 0.0
        indicators_data = {}
        reasons = []
        
        current_price = market_data.get("current_price", 0.0)
        volatility = market_data.get("volatility", 0.02)
        
        for indicator_type, signal in signals:
            weight = self.signal_weights.get(indicator_type)
            if weight:
                weighted_strength = signal.strength * weight.weight
                total_strength += weighted_strength
                total_weight += weight.weight
                total_confidence += signal.confidence * weight.weight
                
                indicators_data[indicator_type] = {
                    "strength": signal.strength,
                    "confidence": signal.confidence,
                    "weight": weight.weight,
                    "reason": signal.reason
                }
                reasons.append(f"{indicator_type}: {signal.reason}")
        
        final_strength = total_strength / total_weight if total_weight > 0 else 0.0
        final_confidence = total_confidence / total_weight if total_weight > 0 else 0.0
        
        # 计算风险等级
        risk_level = self._assess_composite_risk(
            final_strength, volatility, market_data
        )
        
        # 组合原因
        combined_reason = f"合成{action.value}信号: " + "; ".join(reasons[:3])
        
        return TradingSignal(
            symbol=symbol,
            action=action,
            strength=final_strength,
            price=current_price,
            timestamp=datetime.now(),
            strategy_name="SignalComposer",
            reason=combined_reason,
            confidence=final_confidence,
            indicators=indicators_data,
            risk_level=risk_level
        )
    
    def _consensus_composition(
        self,
        signals: List[Tuple[str, TradingSignal]],
        action: ActionType,
        symbol: str,
        market_data: Dict[str, Any]
    ) -> TradingSignal:
        """共识合成"""
        
        if len(signals) == 0:
            return None
        
        # 计算共识强度和置信度
        strengths = [signal.strength for _, signal in signals]
        confidences = [signal.confidence for _, signal in signals]
        
        consensus_strength = np.mean(strengths)
        consensus_confidence = np.mean(confidences)
        
        # 检查是否达到共识阈值
        consensus_ratio = len([s for s in strengths if s > 0.5]) / len(strengths)
        
        if consensus_ratio < self.confidence_threshold:
            logger.warning(f"未达到共识阈值: {symbol}, 共识比例: {consensus_ratio:.2f}")
            return None
        
        current_price = market_data.get("current_price", 0.0)
        volatility = market_data.get("volatility", 0.02)
        
        indicators_data = {}
        reasons = []
        for indicator_type, signal in signals:
            indicators_data[indicator_type] = {
                "strength": signal.strength,
                "confidence": signal.confidence,
                "reason": signal.reason
            }
            reasons.append(f"{indicator_type}: {signal.reason}")
        
        risk_level = self._assess_composite_risk(
            consensus_strength, volatility, market_data
        )
        
        combined_reason = f"共识{action.value}信号({consensus_ratio:.1%}): " + "; ".join(reasons[:3])
        
        return TradingSignal(
            symbol=symbol,
            action=action,
            strength=consensus_strength,
            price=current_price,
            timestamp=datetime.now(),
            strategy_name="SignalComposer-Consensus",
            reason=combined_reason,
            confidence=consensus_confidence,
            indicators=indicators_data,
            risk_level=risk_level
        )
    
    def _strongest_signal_composition(
        self,
        signals: List[Tuple[str, TradingSignal]],
        action: ActionType,
        symbol: str,
        market_data: Dict[str, Any]
    ) -> TradingSignal:
        """最强信号合成"""
        
        # 找出最强的信号
        strongest_signal = max(signals, key=lambda x: x[1].strength)
        indicator_type, signal = strongest_signal
        
        current_price = market_data.get("current_price", signal.price)
        volatility = market_data.get("volatility", 0.02)
        
        indicators_data = {
            indicator_type: {
                "strength": signal.strength,
                "confidence": signal.confidence,
                "reason": signal.reason,
                "selected_as": "strongest"
            }
        }
        
        # 添加其他信号信息
        for other_type, other_signal in signals:
            if other_type != indicator_type:
                indicators_data[other_type] = {
                    "strength": other_signal.strength,
                    "confidence": other_signal.confidence,
                    "reason": other_signal.reason,
                    "selected_as": "supporting"
                }
        
        risk_level = self._assess_composite_risk(
            signal.strength, volatility, market_data
        )
        
        combined_reason = f"最强{action.value}信号({indicator_type}): {signal.reason}"
        
        return TradingSignal(
            symbol=symbol,
            action=action,
            strength=signal.strength,
            price=current_price,
            timestamp=datetime.now(),
            strategy_name="SignalComposer-Strongest",
            reason=combined_reason,
            confidence=signal.confidence,
            indicators=indicators_data,
            risk_level=risk_level
        )
    
    def _assess_composite_risk(
        self,
        signal_strength: float,
        volatility: float,
        market_data: Dict[str, Any]
    ) -> str:
        """评估合成信号的风险等级"""
        
        risk_score = 0.0
        
        # 信号强度风险
        if signal_strength < 0.4:
            risk_score += 2
        elif signal_strength < 0.7:
            risk_score += 1
        
        # 波动率风险
        if volatility > 0.05:
            risk_score += 2
        elif volatility > 0.03:
            risk_score += 1
        
        # 市场条件风险
        market_trend = market_data.get("trend", "neutral")
        market_volatility = market_data.get("market_volatility", 0.02)
        
        if market_trend == "downtrend":
            risk_score += 2
        elif market_trend == "sideways":
            risk_score += 1
        
        if market_volatility > 0.04:
            risk_score += 1
        
        if risk_score >= 5:
            return "high"
        elif risk_score >= 3:
            return "medium"
        else:
            return "low"
    
    def update_config(self, new_config: Dict[str, Any]):
        """更新配置"""
        self.config.update(new_config)
        self.signal_weights = self._initialize_weights()
        self.combination_method = self.config.get("combination_method", "weighted_average")
        self.confidence_threshold = self.config.get("confidence_threshold", 0.6)
        self.contradiction_handling = self.config.get("contradiction_handling", "priority")