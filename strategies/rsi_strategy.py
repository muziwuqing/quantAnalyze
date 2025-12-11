from typing import List, Dict, Any, Optional
from datetime import datetime
from loguru import logger

from .base import BaseStrategy, StrategyConfig, TradingSignal, ActionType
from data.models import StockPrice
from indicators.manager import technical_indicators


class RSIStrategy(BaseStrategy):
    """RSI超买超卖策略"""
    
    def __init__(self, config: StrategyConfig):
        super().__init__(config)
        
        # 策略参数
        self.rsi_period = config.get_parameter("rsi_period", 14)
        self.overbought_level = config.get_parameter("overbought_level", 70)
        self.oversold_level = config.get_parameter("oversold_level", 30)
        self.confirmation_period = config.get_parameter("confirmation_period", 3)
        self.trend_filter = config.get_parameter("trend_filter", True)
        self.volume_filter = config.get_parameter("volume_filter", True)
        
        # 状态跟踪
        self.rsi_history = {}
    
    def generate_signals(
        self, 
        symbol: str, 
        prices: List[StockPrice],
        indicators: Dict[str, Any]
    ) -> List[TradingSignal]:
        """生成RSI信号"""
        
        if len(prices) < self.rsi_period + 10:
            return []
        
        try:
            # 计算RSI
            rsi_result = technical_indicators.calculate_rsi(prices, self.rsi_period)
            
            if not rsi_result or not rsi_result.values:
                return []
            
            current_rsi = rsi_result.values[-1]
            current_price = prices[-1].close
            
            # 初始化RSI历史
            if symbol not in self.rsi_history:
                self.rsi_history[symbol] = []
            
            self.rsi_history[symbol].append(current_rsi)
            
            # 保留最近20个RSI值
            if len(self.rsi_history[symbol]) > 20:
                self.rsi_history[symbol] = self.rsi_history[symbol][-20:]
            
            signals = []
            
            # 超卖买入信号
            if current_rsi < self.oversold_level:
                signal = self._create_oversold_signal(
                    symbol, current_price, current_rsi, indicators
                )
                if signal:
                    signals.append(signal)
            
            # 超买卖出信号
            elif current_rsi > self.overbought_level:
                signal = self._create_overbought_signal(
                    symbol, current_price, current_rsi, indicators
                )
                if signal:
                    signals.append(signal)
            
            # RSI背离信号
            divergence_signal = self._check_divergence(
                symbol, current_price, current_rsi, prices, indicators
            )
            if divergence_signal:
                signals.append(divergence_signal)
            
            return signals
            
        except Exception as e:
            logger.error(f"RSI策略信号生成失败 {symbol}: {e}")
            return []
    
    def _create_oversold_signal(
        self,
        symbol: str,
        price: float,
        rsi: float,
        indicators: Dict[str, Any]
    ) -> Optional[TradingSignal]:
        """创建超卖买入信号"""
        
        # 计算信号强度
        strength = (self.oversold_level - rsi) / self.oversold_level
        strength = min(strength, 1.0)
        
        # 确认检查
        confirmed = self._check_confirmation(symbol, "oversold")
        if not confirmed:
            strength *= 0.7
        
        # 趋势过滤
        trend_allowed = True
        if self.trend_filter:
            trend_analysis = indicators.get("trend_analysis", {})
            market_trend = trend_analysis.get("trend_direction", "neutral")
            if market_trend == "downtrend":
                trend_allowed = False
                strength *= 0.5
        
        # 成交量过滤
        volume_allowed = True
        if self.volume_filter:
            volume_ratio = indicators.get("volume_ratio", 1.0)
            if volume_ratio < 0.8:
                volume_allowed = False
                strength *= 0.6
        
        if strength < 0.3:
            return None
        
        # 计算置信度
        volatility = indicators.get("volatility", 0.02)
        confidence = self.calculate_confidence(
            strength, volatility, volume_allowed and confirmed
        )
        
        # 评估风险
        market_conditions = {
            "trend": indicators.get("trend_analysis", {}).get("trend_direction", "neutral")
        }
        risk_level = self.assess_risk_level(strength, volatility, market_conditions)
        
        # 生成原因
        reason = f"RSI超卖 ({rsi:.1f})"
        if not confirmed:
            reason += " (未确认)"
        if not trend_allowed:
            reason += " (趋势不利)"
        if not volume_allowed:
            reason += " (成交量不足)"
        
        signal = TradingSignal(
            symbol=symbol,
            action=ActionType.BUY,
            strength=strength,
            price=price,
            timestamp=datetime.now(),
            strategy_name=self.name,
            reason=reason,
            confidence=confidence,
            indicators={
                "rsi": rsi,
                "oversold_level": self.oversold_level,
                "volume_ratio": indicators.get("volume_ratio", 1.0),
                "confirmed": confirmed,
                "trend_allowed": trend_allowed,
                "volume_allowed": volume_allowed
            },
            risk_level=risk_level
        )
        
        self.add_signal(signal)
        return signal
    
    def _create_overbought_signal(
        self,
        symbol: str,
        price: float,
        rsi: float,
        indicators: Dict[str, Any]
    ) -> Optional[TradingSignal]:
        """创建超买卖出信号"""
        
        # 计算信号强度
        strength = (rsi - self.overbought_level) / (100 - self.overbought_level)
        strength = min(strength, 1.0)
        
        # 确认检查
        confirmed = self._check_confirmation(symbol, "overbought")
        if not confirmed:
            strength *= 0.7
        
        # 趋势过滤
        trend_allowed = True
        if self.trend_filter:
            trend_analysis = indicators.get("trend_analysis", {})
            market_trend = trend_analysis.get("trend_direction", "neutral")
            if market_trend == "uptrend":
                trend_allowed = False
                strength *= 0.5
        
        if strength < 0.3:
            return None
        
        # 计算置信度
        volatility = indicators.get("volatility", 0.02)
        confidence = self.calculate_confidence(
            strength, volatility, confirmed
        )
        
        # 评估风险
        market_conditions = {
            "trend": indicators.get("trend_analysis", {}).get("trend_direction", "neutral")
        }
        risk_level = self.assess_risk_level(strength, volatility, market_conditions)
        
        # 生成原因
        reason = f"RSI超买 ({rsi:.1f})"
        if not confirmed:
            reason += " (未确认)"
        if not trend_allowed:
            reason += " (趋势不利)"
        
        signal = TradingSignal(
            symbol=symbol,
            action=ActionType.SELL,
            strength=strength,
            price=price,
            timestamp=datetime.now(),
            strategy_name=self.name,
            reason=reason,
            confidence=confidence,
            indicators={
                "rsi": rsi,
                "overbought_level": self.overbought_level,
                "confirmed": confirmed,
                "trend_allowed": trend_allowed
            },
            risk_level=risk_level
        )
        
        self.add_signal(signal)
        return signal
    
    def _check_divergence(
        self,
        symbol: str,
        current_price: float,
        current_rsi: float,
        prices: List[StockPrice],
        indicators: Dict[str, Any]
    ) -> Optional[TradingSignal]:
        """检查RSI背离"""
        
        if len(self.rsi_history[symbol]) < 10:
            return None
        
        rsi_history = self.rsi_history[symbol][-10:]
        price_history = [p.close for p in prices[-10:]]
        
        # 寻找价格和RSI的局部极值
        price_lows = self._find_lows(price_history)
        rsi_lows = self._find_lows(rsi_history)
        
        # 检查看涨背离
        if len(price_lows) >= 2 and len(rsi_lows) >= 2:
            price_low1, price_low2 = price_lows[-2:]
            rsi_low1, rsi_low2 = rsi_lows[-2:]
            
            # 价格创新低但RSI没有创新低
            if (price_low2 < price_low1 and rsi_low2 > rsi_low1 and
                current_rsi < self.oversold_level + 10):
                
                strength = min((rsi_low2 - rsi_low1) / 10, 0.8)
                
                signal = TradingSignal(
                    symbol=symbol,
                    action=ActionType.BUY,
                    strength=strength,
                    price=current_price,
                    timestamp=datetime.now(),
                    strategy_name=f"{self.name}_Divergence",
                    reason=f"RSI看涨背离 (价格新低但RSI未创新低)",
                    confidence=strength * 0.7,
                    indicators={
                        "rsi": current_rsi,
                        "divergence_type": "bullish",
                        "price_low1": price_low1,
                        "price_low2": price_low2,
                        "rsi_low1": rsi_low1,
                        "rsi_low2": rsi_low2
                    },
                    risk_level="medium"
                )
                
                self.add_signal(signal)
                return signal
        
        # 寻找价格和RSI的局部极值
        price_highs = self._find_highs(price_history)
        rsi_highs = self._find_highs(rsi_history)
        
        # 检查看跌背离
        if len(price_highs) >= 2 and len(rsi_highs) >= 2:
            price_high1, price_high2 = price_highs[-2:]
            rsi_high1, rsi_high2 = rsi_highs[-2:]
            
            # 价格创新高但RSI没有创新高
            if (price_high2 > price_high1 and rsi_high2 < rsi_high1 and
                current_rsi > self.overbought_level - 10):
                
                strength = min((rsi_high1 - rsi_high2) / 10, 0.8)
                
                signal = TradingSignal(
                    symbol=symbol,
                    action=ActionType.SELL,
                    strength=strength,
                    price=current_price,
                    timestamp=datetime.now(),
                    strategy_name=f"{self.name}_Divergence",
                    reason=f"RSI看跌背离 (价格新高但RSI未创新高)",
                    confidence=strength * 0.7,
                    indicators={
                        "rsi": current_rsi,
                        "divergence_type": "bearish",
                        "price_high1": price_high1,
                        "price_high2": price_high2,
                        "rsi_high1": rsi_high1,
                        "rsi_high2": rsi_high2
                    },
                    risk_level="medium"
                )
                
                self.add_signal(signal)
                return signal
        
        return None
    
    def _check_confirmation(self, symbol: str, signal_type: str) -> bool:
        """检查信号确认"""
        
        if symbol not in self.rsi_history or len(self.rsi_history[symbol]) < self.confirmation_period:
            return False
        
        recent_rsi = self.rsi_history[symbol][-self.confirmation_period:]
        
        if signal_type == "oversold":
            # 检查是否持续超卖
            return all(rsi < self.oversold_level + 5 for rsi in recent_rsi)
        
        elif signal_type == "overbought":
            # 检查是否持续超买
            return all(rsi > self.overbought_level - 5 for rsi in recent_rsi)
        
        return False
    
    def _find_lows(self, data: List[float]) -> List[float]:
        """找到局部低点"""
        lows = []
        for i in range(1, len(data) - 1):
            if data[i] < data[i-1] and data[i] < data[i+1]:
                lows.append(data[i])
        return lows
    
    def _find_highs(self, data: List[float]) -> List[float]:
        """找到局部高点"""
        highs = []
        for i in range(1, len(data) - 1):
            if data[i] > data[i-1] and data[i] > data[i+1]:
                highs.append(data[i])
        return highs
    
    def validate_signal(self, signal: TradingSignal) -> bool:
        """验证信号有效性"""
        
        # 检查信号强度
        if signal.strength < 0.3:
            return False
        
        # 检查置信度
        if signal.confidence < 0.4:
            return False
        
        # 检查RSI值合理性
        rsi = signal.indicators.get("rsi", 50)
        if signal.action == ActionType.BUY and rsi > 50:
            return False
        elif signal.action == ActionType.SELL and rsi < 50:
            return False
        
        return True