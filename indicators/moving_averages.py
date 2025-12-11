from typing import List, Dict, Any
from datetime import datetime
from loguru import logger

from indicators.base import BaseIndicator, IndicatorResult, SignalPoint, sma, ema
from data.models import StockPrice


class SMAIndicator(BaseIndicator):
    """简单移动平均线指标"""
    
    def __init__(self, period: int = 20):
        super().__init__("SMA")
        self.period = period
        self.parameters = {"period": period}
        self.required_period = period
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算SMA指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        close_prices = self.get_close_prices(prices)
        sma_values = sma(close_prices, self.period)
        timestamps = self.get_timestamps(prices)[self.period - 1:]
        
        return IndicatorResult(
            name=f"{self.name}_{self.period}",
            values=sma_values,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成SMA交易信号"""
        signals = []
        
        if len(result.values) < 2:
            return signals
        
        # 获取对应的价格数据
        prices = result.values
        timestamps = result.timestamps
        
        for i in range(1, len(prices)):
            current_price = prices[i]
            current_sma = result.values[i]
            prev_price = prices[i-1]
            prev_sma = result.values[i-1]
            
            # 金叉：价格从下向上穿过SMA
            if prev_price < prev_sma and current_price >= current_sma:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=current_price,
                    signal_type="BUY",
                    strength=0.7,
                    reason=f"价格上穿{self.period}日均线"
                )
                signals.append(signal)
            
            # 死叉：价格从上向下穿过SMA
            elif prev_price > prev_sma and current_price <= current_sma:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=current_price,
                    signal_type="SELL",
                    strength=0.7,
                    reason=f"价格下穿{self.period}日均线"
                )
                signals.append(signal)
        
        return signals


class EMAIndicator(BaseIndicator):
    """指数移动平均线指标"""
    
    def __init__(self, period: int = 20):
        super().__init__("EMA")
        self.period = period
        self.parameters = {"period": period}
        self.required_period = period
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算EMA指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        close_prices = self.get_close_prices(prices)
        ema_values = ema(close_prices, self.period)
        timestamps = self.get_timestamps(prices)[self.period - 1:]
        
        return IndicatorResult(
            name=f"{self.name}_{self.period}",
            values=ema_values,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成EMA交易信号"""
        signals = []
        
        if len(result.values) < 2:
            return signals
        
        # 获取对应的价格数据
        timestamps = result.timestamps
        
        # 需要原始价格数据来判断交叉
        # 这里简化处理，实际使用时需要传入价格数据
        
        return signals


class MACDIndicator(BaseIndicator):
    """MACD指标"""
    
    def __init__(self, fast_period: int = 12, slow_period: int = 26, signal_period: int = 9):
        super().__init__("MACD")
        self.fast_period = fast_period
        self.slow_period = slow_period
        self.signal_period = signal_period
        self.parameters = {
            "fast_period": fast_period,
            "slow_period": slow_period,
            "signal_period": signal_period
        }
        self.required_period = slow_period + signal_period
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算MACD指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        close_prices = self.get_close_prices(prices)
        
        # 计算快速EMA
        fast_ema = ema(close_prices, self.fast_period)
        
        # 计算慢速EMA
        slow_ema = ema(close_prices, self.slow_period)
        
        # 计算MACD线 (DIF)
        macd_line = []
        start_idx = self.slow_period - self.fast_period
        for i in range(len(fast_ema)):
            if i + start_idx < len(slow_ema):
                macd_value = fast_ema[i] - slow_ema[i + start_idx]
                macd_line.append(macd_value)
        
        # 计算信号线 (DEM)
        signal_line = ema(macd_line, self.signal_period)
        
        # 计算MACD柱状图 (OSC)
        histogram = []
        start_signal_idx = len(macd_line) - len(signal_line)
        for i in range(len(signal_line)):
            hist_value = macd_line[i + start_signal_idx] - signal_line[i]
            histogram.append(hist_value)
        
        # 合并所有值（简化处理，实际应该分别存储）
        timestamps = self.get_timestamps(prices)[self.required_period - 1:]
        
        # 将MACD、信号线、柱状图合并为一个值（这里取MACD线作为主要值）
        values = macd_line[-len(histogram):]
        
        return IndicatorResult(
            name=f"{self.name}_{self.fast_period}_{self.slow_period}_{self.signal_period}",
            values=values,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成MACD交易信号"""
        signals = []
        
        if len(result.values) < 2:
            return signals
        
        # MACD金叉：MACD线上穿信号线
        # MACD死叉：MACD线下穿信号线
        # 这里简化处理，实际需要分别计算MACD线和信号线
        
        return signals


class BollingerBands(BaseIndicator):
    """布林带指标"""
    
    def __init__(self, period: int = 20, std_dev: float = 2.0):
        super().__init__("BOLL")
        self.period = period
        self.std_dev = std_dev
        self.parameters = {"period": period, "std_dev": std_dev}
        self.required_period = period
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算布林带指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        close_prices = self.get_close_prices(prices)
        
        # 计算中轨（SMA）
        middle_band = sma(close_prices, self.period)
        
        # 计算标准差
        from .base import std_dev as calculate_std
        std_values = calculate_std(close_prices, self.period)
        
        # 计算上轨和下轨
        upper_band = []
        lower_band = []
        for i, middle in enumerate(middle_band):
            upper = middle + (std_values[i] * self.std_dev)
            lower = middle - (std_values[i] * self.std_dev)
            upper_band.append(upper)
            lower_band.append(lower)
        
        timestamps = self.get_timestamps(prices)[self.period - 1:]
        
        # 将上轨、中轨、下轨合并为一个值（这里取中轨作为主要值）
        values = middle_band
        
        return IndicatorResult(
            name=f"{self.name}_{self.period}_{self.std_dev}",
            values=values,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成布林带交易信号"""
        signals = []
        
        if len(result.values) < 1:
            return signals
        
        # 布林带信号：
        # 价格触及上轨：卖出信号
        # 价格触及下轨：买入信号
        # 价格突破中轨：趋势确认信号
        
        return signals


class MultiMAIndicator(BaseIndicator):
    """多均线指标"""
    
    def __init__(self, periods: List[int] = [5, 10, 20, 30, 60]):
        super().__init__("MultiMA")
        self.periods = periods
        self.parameters = {"periods": periods}
        self.required_period = max(periods)
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算多均线指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        close_prices = self.get_close_prices(prices)
        
        # 计算各周期的均线
        ma_results = {}
        for period in self.periods:
            ma_values = sma(close_prices, period)
            ma_results[f"MA_{period}"] = ma_values
        
        timestamps = self.get_timestamps(prices)[self.required_period - 1:]
        
        # 将所有均线值合并（这里取最长周期的均线作为主要值）
        longest_ma = ma_results[f"MA_{self.required_period}"]
        
        return IndicatorResult(
            name=self.name,
            values=longest_ma,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成多均线交易信号"""
        signals = []
        
        # 多均线信号：
        # 短期均线上穿长期均线：买入信号
        # 短期均线下穿长期均线：卖出信号
        # 多头排列：持续买入信号
        # 空头排列：持续卖出信号
        
        return signals