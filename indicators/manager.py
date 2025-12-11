from typing import List, Dict, Any, Optional
from loguru import logger

from indicators.base import indicator_manager, BaseIndicator, IndicatorResult, SignalPoint
from indicators.moving_averages import SMAIndicator, EMAIndicator, MACDIndicator, BollingerBands, MultiMAIndicator
from indicators.oscillators import RSIIndicator, KDJIndicator, WilliamsRIndicator, CCIIndicator, ATRIndicator
from indicators.volume import VolumeIndicator, OBVIndicator, VMAIndicator, MoneyFlowIndex
from data.models import StockPrice


class TechnicalIndicators:
    """技术指标集合类"""
    
    def __init__(self):
        self._register_default_indicators()
    
    def _register_default_indicators(self):
        """注册默认技术指标"""
        # 移动平均线类
        indicator_manager.register_indicator(SMAIndicator(5))
        indicator_manager.register_indicator(SMAIndicator(10))
        indicator_manager.register_indicator(SMAIndicator(20))
        indicator_manager.register_indicator(SMAIndicator(30))
        indicator_manager.register_indicator(SMAIndicator(60))
        
        indicator_manager.register_indicator(EMAIndicator(12))
        indicator_manager.register_indicator(EMAIndicator(26))
        
        indicator_manager.register_indicator(MACDIndicator())
        indicator_manager.register_indicator(BollingerBands())
        indicator_manager.register_indicator(MultiMAIndicator())
        
        # 振荡指标类
        indicator_manager.register_indicator(RSIIndicator())
        indicator_manager.register_indicator(KDJIndicator())
        indicator_manager.register_indicator(WilliamsRIndicator())
        indicator_manager.register_indicator(CCIIndicator())
        indicator_manager.register_indicator(ATRIndicator())
        
        # 成交量指标类
        indicator_manager.register_indicator(VolumeIndicator())
        indicator_manager.register_indicator(OBVIndicator())
        indicator_manager.register_indicator(VMAIndicator())
        indicator_manager.register_indicator(MoneyFlowIndex())
        
        logger.info("技术指标注册完成")
    
    def calculate_sma(self, prices: List[StockPrice], period: int = 20) -> Optional[IndicatorResult]:
        """计算简单移动平均线"""
        return indicator_manager.calculate_indicator(f"SMA_{period}", prices)
    
    def calculate_ema(self, prices: List[StockPrice], period: int = 20) -> Optional[IndicatorResult]:
        """计算指数移动平均线"""
        return indicator_manager.calculate_indicator(f"EMA_{period}", prices)
    
    def calculate_macd(self, prices: List[StockPrice]) -> Optional[IndicatorResult]:
        """计算MACD指标"""
        return indicator_manager.calculate_indicator("MACD_12_26_9", prices)
    
    def calculate_rsi(self, prices: List[StockPrice], period: int = 14) -> Optional[IndicatorResult]:
        """计算RSI指标"""
        return indicator_manager.calculate_indicator(f"RSI_{period}", prices)
    
    def calculate_kdj(self, prices: List[StockPrice]) -> Optional[IndicatorResult]:
        """计算KDJ指标"""
        return indicator_manager.calculate_indicator("KDJ_9_3_3", prices)
    
    def calculate_bollinger_bands(self, prices: List[StockPrice]) -> Optional[IndicatorResult]:
        """计算布林带指标"""
        return indicator_manager.calculate_indicator("BOLL_20_2.0", prices)
    
    def calculate_volume(self, prices: List[StockPrice]) -> Optional[IndicatorResult]:
        """计算成交量指标"""
        return indicator_manager.calculate_indicator("VOLUME_20", prices)
    
    def calculate_atr(self, prices: List[StockPrice]) -> Optional[IndicatorResult]:
        """计算ATR指标"""
        return indicator_manager.calculate_indicator("ATR_14", prices)
    
    def calculate_all_indicators(self, prices: List[StockPrice]) -> Dict[str, IndicatorResult]:
        """计算所有技术指标"""
        return indicator_manager.calculate_multiple(
            indicator_manager.get_available_indicators(),
            prices
        )
    
    def generate_signals(self, prices: List[StockPrice], indicators: List[str]) -> Dict[str, List[SignalPoint]]:
        """生成多个指标的交易信号"""
        signals = {}
        for indicator_name in indicators:
            indicator_signals = indicator_manager.generate_signals(indicator_name, prices)
            signals[indicator_name] = indicator_signals
        return signals
    
    def get_trend_analysis(self, prices: List[StockPrice]) -> Dict[str, Any]:
        """获取趋势分析结果"""
        if len(prices) < 60:
            return {"error": "数据不足，需要至少60条数据"}
        
        # 计算关键指标
        sma_5 = self.calculate_sma(prices, 5)
        sma_20 = self.calculate_sma(prices, 20)
        sma_60 = self.calculate_sma(prices, 60)
        rsi = self.calculate_rsi(prices)
        macd = self.calculate_macd(prices)
        
        analysis = {
            "trend_direction": "unknown",
            "trend_strength": 0,
            "support_level": None,
            "resistance_level": None,
            "signals": []
        }
        
        # 趋势方向判断
        if sma_5 and sma_20 and sma_60:
            latest_sma_5 = sma_5.values[-1] if sma_5.values else 0
            latest_sma_20 = sma_20.values[-1] if sma_20.values else 0
            latest_sma_60 = sma_60.values[-1] if sma_60.values else 0
            
            if latest_sma_5 > latest_sma_20 > latest_sma_60:
                analysis["trend_direction"] = "uptrend"
                analysis["trend_strength"] = 0.8
            elif latest_sma_5 < latest_sma_20 < latest_sma_60:
                analysis["trend_direction"] = "downtrend"
                analysis["trend_strength"] = 0.8
            else:
                analysis["trend_direction"] = "sideways"
                analysis["trend_strength"] = 0.3
        
        # RSI超买超卖判断
        if rsi and rsi.values:
            latest_rsi = rsi.values[-1]
            if latest_rsi > 70:
                analysis["signals"].append({
                    "type": "overbought",
                    "strength": (latest_rsi - 70) / 30,
                    "message": f"RSI超买 ({latest_rsi:.2f})"
                })
            elif latest_rsi < 30:
                analysis["signals"].append({
                    "type": "oversold",
                    "strength": (30 - latest_rsi) / 30,
                    "message": f"RSI超卖 ({latest_rsi:.2f})"
                })
        
        # 支撑阻力位计算
        if len(prices) >= 20:
            recent_prices = [p.close for p in prices[-20:]]
            analysis["support_level"] = min(recent_prices)
            analysis["resistance_level"] = max(recent_prices)
        
        return analysis
    
    def get_risk_metrics(self, prices: List[StockPrice]) -> Dict[str, Any]:
        """获取风险指标"""
        if len(prices) < 20:
            return {"error": "数据不足，需要至少20条数据"}
        
        close_prices = [p.close for p in prices]
        
        # 计算波动率
        returns = []
        for i in range(1, len(close_prices)):
            ret = (close_prices[i] - close_prices[i-1]) / close_prices[i-1]
            returns.append(ret)
        
        # 计算标准差
        import statistics
        volatility = statistics.stdev(returns) if len(returns) > 1 else 0
        
        # 计算最大回撤
        max_price = max(close_prices)
        current_price = close_prices[-1]
        max_drawdown = (max_price - current_price) / max_price
        
        # 计算ATR
        atr_result = self.calculate_atr(prices)
        atr_value = atr_result.values[-1] if atr_result and atr_result.values else 0
        
        return {
            "volatility": volatility,
            "max_drawdown": max_drawdown,
            "atr": atr_value,
            "price_range": {
                "high": max(close_prices),
                "low": min(close_prices),
                "current": current_price
            },
            "risk_level": self._calculate_risk_level(volatility, max_drawdown)
        }
    
    def _calculate_risk_level(self, volatility: float, max_drawdown: float) -> str:
        """计算风险等级"""
        risk_score = volatility * 100 + max_drawdown * 100
        
        if risk_score < 5:
            return "low"
        elif risk_score < 15:
            return "medium"
        else:
            return "high"


# 全局技术指标实例
technical_indicators = TechnicalIndicators()