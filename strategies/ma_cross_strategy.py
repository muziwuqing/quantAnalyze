from typing import List, Dict, Any, Optional
from datetime import datetime
from loguru import logger

from .base import BaseStrategy, StrategyConfig, TradingSignal, ActionType
from data.models import StockPrice
from indicators.manager import technical_indicators


class MACrossStrategy(BaseStrategy):
    """均线交叉策略"""
    
    def __init__(self, config: StrategyConfig):
        super().__init__(config)
        
        # 策略参数
        self.fast_period = config.get_parameter("fast_period", 10)
        self.slow_period = config.get_parameter("slow_period", 30)
        self.signal_threshold = config.get_parameter("signal_threshold", 0.02)
        self.volume_confirmation = config.get_parameter("volume_confirmation", True)
        self.trend_confirmation = config.get_parameter("trend_confirmation", True)
        
        # 信号阈值
        self.signal_thresholds = {
            "trend": {
                "buy_above": self.signal_threshold,
                "buy_range": 0.05,
                "sell_below": -self.signal_threshold,
                "sell_range": 0.05
            }
        }
    
    def generate_signals(
        self, 
        symbol: str, 
        prices: List[StockPrice],
        indicators: Dict[str, Any]
    ) -> List[TradingSignal]:
        """生成均线交叉信号"""
        
        if len(prices) < self.slow_period + 10:
            return []
        
        try:
            # 计算均线
            fast_ma = technical_indicators.calculate_sma(prices, self.fast_period)
            slow_ma = technical_indicators.calculate_sma(prices, self.slow_period)
            
            if not fast_ma or not slow_ma or len(fast_ma.values) < 2:
                return []
            
            # 获取最新数据
            current_price = prices[-1].close
            fast_current = fast_ma.values[-1]
            slow_current = slow_ma.values[-1]
            fast_prev = fast_ma.values[-2]
            slow_prev = slow_ma.values[-2]
            
            # 计算均线差值
            current_diff = (fast_current - slow_current) / slow_current
            prev_diff = (fast_prev - slow_prev) / slow_prev
            
            signals = []
            
            # 金叉信号
            if prev_diff <= 0 and current_diff > 0:
                signal = self._create_cross_signal(
                    symbol, current_price, ActionType.BUY, 
                    current_diff, fast_current, slow_current, indicators
                )
                if signal:
                    signals.append(signal)
            
            # 死叉信号
            elif prev_diff >= 0 and current_diff < 0:
                signal = self._create_cross_signal(
                    symbol, current_price, ActionType.SELL,
                    current_diff, fast_current, slow_ma.values[-1], indicators
                )
                if signal:
                    signals.append(signal)
            
            # 持续信号（均线排列）
            elif current_diff > self.signal_threshold:
                signal = self._create_trend_signal(
                    symbol, current_price, ActionType.BUY,
                    current_diff, fast_current, slow_current, indicators
                )
                if signal:
                    signals.append(signal)
            
            elif current_diff < -self.signal_threshold:
                signal = self._create_trend_signal(
                    symbol, current_price, ActionType.SELL,
                    current_diff, fast_current, slow_current, indicators
                )
                if signal:
                    signals.append(signal)
            
            return signals
            
        except Exception as e:
            logger.error(f"均线交叉策略信号生成失败 {symbol}: {e}")
            return []
    
    def _create_cross_signal(
        self,
        symbol: str,
        price: float,
        action: ActionType,
        diff: float,
        fast_ma: float,
        slow_ma: float,
        indicators: Dict[str, Any]
    ) -> Optional[TradingSignal]:
        """创建交叉信号"""
        
        # 计算信号强度
        strength = min(abs(diff) * 10, 1.0)
        
        # 成交量确认
        volume_confirmed = True
        if self.volume_confirmation:
            volume_ratio = indicators.get("volume_ratio", 1.0)
            volume_confirmed = volume_ratio > 1.2
            if not volume_confirmed:
                strength *= 0.7
        
        # 趋势确认
        trend_confirmed = True
        if self.trend_confirmation:
            rsi = indicators.get("rsi", 50)
            if action == ActionType.BUY:
                trend_confirmed = rsi < 70
            else:
                trend_confirmed = rsi > 30
            if not trend_confirmed:
                strength *= 0.8
        
        if strength < 0.3:
            return None
        
        # 计算置信度
        volatility = indicators.get("volatility", 0.02)
        confidence = self.calculate_confidence(
            strength, volatility, volume_confirmed
        )
        
        # 评估风险
        market_conditions = {
            "trend": "uptrend" if action == ActionType.BUY else "downtrend"
        }
        risk_level = self.assess_risk_level(strength, volatility, market_conditions)
        
        # 生成原因
        direction = "金叉" if action == ActionType.BUY else "死叉"
        reason = f"{self.fast_period}日均线{direction}{self.slow_period}日均线"
        
        if not volume_confirmed:
            reason += " (成交量不足)"
        if not trend_confirmed:
            reason += " (趋势不确认)"
        
        signal = TradingSignal(
            symbol=symbol,
            action=action,
            strength=strength,
            price=price,
            timestamp=datetime.now(),
            strategy_name=self.name,
            reason=reason,
            confidence=confidence,
            indicators={
                "fast_ma": fast_ma,
                "slow_ma": slow_ma,
                "diff": diff,
                "volume_ratio": indicators.get("volume_ratio", 1.0),
                "rsi": indicators.get("rsi", 50)
            },
            risk_level=risk_level
        )
        
        self.add_signal(signal)
        return signal
    
    def _create_trend_signal(
        self,
        symbol: str,
        price: float,
        action: ActionType,
        diff: float,
        fast_ma: float,
        slow_ma: float,
        indicators: Dict[str, Any]
    ) -> Optional[TradingSignal]:
        """创建趋势信号"""
        
        # 计算信号强度
        strength = min(abs(diff) * 8, 0.8)
        
        # 成交量确认
        volume_confirmed = True
        if self.volume_confirmation:
            volume_ratio = indicators.get("volume_ratio", 1.0)
            volume_confirmed = volume_ratio > 1.0
            if not volume_confirmed:
                strength *= 0.6
        
        if strength < 0.2:
            return None
        
        # 计算置信度
        volatility = indicators.get("volatility", 0.02)
        confidence = self.calculate_confidence(
            strength, volatility, volume_confirmed
        )
        
        # 评估风险
        market_conditions = {
            "trend": "uptrend" if action == ActionType.BUY else "downtrend"
        }
        risk_level = self.assess_risk_level(strength, volatility, market_conditions)
        
        # 生成原因
        arrangement = "多头排列" if action == ActionType.BUY else "空头排列"
        reason = f"{arrangement} (快线:{fast_ma:.2f}, 慢线:{slow_ma:.2f})"
        
        signal = TradingSignal(
            symbol=symbol,
            action=action,
            strength=strength,
            price=price,
            timestamp=datetime.now(),
            strategy_name=self.name,
            reason=reason,
            confidence=confidence,
            indicators={
                "fast_ma": fast_ma,
                "slow_ma": slow_ma,
                "diff": diff,
                "volume_ratio": indicators.get("volume_ratio", 1.0)
            },
            risk_level=risk_level
        )
        
        self.add_signal(signal)
        return signal
    
    def validate_signal(self, signal: TradingSignal) -> bool:
        """验证信号有效性"""
        
        # 检查信号强度
        if signal.strength < 0.2:
            return False
        
        # 检查置信度
        if signal.confidence < 0.3:
            return False
        
        # 检查风险等级
        if signal.risk_level == "high" and self.config.get_parameter("avoid_high_risk", True):
            return False
        
        return True


class EMAcrossStrategy(BaseStrategy):
    """指数均线交叉策略"""
    
    def __init__(self, config: StrategyConfig):
        super().__init__(config)
        
        self.fast_period = config.get_parameter("fast_period", 12)
        self.slow_period = config.get_parameter("slow_period", 26)
        self.signal_period = config.get_parameter("signal_period", 9)
        
    def generate_signals(
        self, 
        symbol: str, 
        prices: List[StockPrice],
        indicators: Dict[str, Any]
    ) -> List[TradingSignal]:
        """生成EMA交叉信号"""
        
        if len(prices) < self.slow_period + 10:
            return []
        
        try:
            # 计算EMA
            fast_ema = technical_indicators.calculate_ema(prices, self.fast_period)
            slow_ema = technical_indicators.calculate_ema(prices, self.slow_period)
            
            if not fast_ema or not slow_ema or len(fast_ema.values) < 2:
                return []
            
            # 获取最新数据
            current_price = prices[-1].close
            fast_current = fast_ema.values[-1]
            slow_current = slow_ema.values[-1]
            fast_prev = fast_ema.values[-2]
            slow_prev = slow_ema.values[-2]
            
            # 检测交叉
            prev_diff = fast_prev - slow_prev
            current_diff = fast_current - slow_current
            
            signals = []
            
            # 金叉
            if prev_diff <= 0 and current_diff > 0:
                strength = min(abs(current_diff) / slow_current * 20, 0.9)
                
                signal = TradingSignal(
                    symbol=symbol,
                    action=ActionType.BUY,
                    strength=strength,
                    price=current_price,
                    timestamp=datetime.now(),
                    strategy_name=self.name,
                    reason=f"EMA{self.fast_period}上穿EMA{self.slow_period}",
                    confidence=strength * 0.8,
                    indicators={
                        "fast_ema": fast_current,
                        "slow_ema": slow_current,
                        "diff": current_diff
                    },
                    risk_level="medium"
                )
                signals.append(signal)
                self.add_signal(signal)
            
            # 死叉
            elif prev_diff >= 0 and current_diff < 0:
                strength = min(abs(current_diff) / slow_current * 20, 0.9)
                
                signal = TradingSignal(
                    symbol=symbol,
                    action=ActionType.SELL,
                    strength=strength,
                    price=current_price,
                    timestamp=datetime.now(),
                    strategy_name=self.name,
                    reason=f"EMA{self.fast_period}下穿EMA{self.slow_period}",
                    confidence=strength * 0.8,
                    indicators={
                        "fast_ema": fast_current,
                        "slow_ema": slow_current,
                        "diff": current_diff
                    },
                    risk_level="medium"
                )
                signals.append(signal)
                self.add_signal(signal)
            
            return signals
            
        except Exception as e:
            logger.error(f"EMA交叉策略信号生成失败 {symbol}: {e}")
            return []
    
    def validate_signal(self, signal: TradingSignal) -> bool:
        return signal.strength >= 0.3 and signal.confidence >= 0.4