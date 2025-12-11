from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Union
import pandas as pd
import numpy as np
from dataclasses import dataclass
from datetime import datetime
from data.models import StockPrice


@dataclass
class IndicatorResult:
    """技术指标计算结果"""
    name: str
    values: List[float]
    timestamps: List[datetime]
    parameters: Dict[str, Any]
    signals: Optional[List[str]] = None  # 买卖信号: BUY, SELL, HOLD


@dataclass
class SignalPoint:
    """交易信号点"""
    timestamp: datetime
    price: float
    signal_type: str  # BUY, SELL, HOLD
    strength: float  # 信号强度 0-1
    reason: str  # 信号原因


class BaseIndicator(ABC):
    """技术指标基类"""
    
    def __init__(self, name: str):
        self.name = name
        self.parameters = {}
        self.required_period = 0  # 计算所需的最小数据周期
    
    @abstractmethod
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算技术指标"""
        pass
    
    @abstractmethod
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成交易信号"""
        pass
    
    def validate_data(self, prices: List[StockPrice]) -> bool:
        """验证数据有效性"""
        if not prices or len(prices) < self.required_period:
            return False
        return True
    
    def prices_to_dataframe(self, prices: List[StockPrice]) -> pd.DataFrame:
        """将价格数据转换为DataFrame"""
        data = {
            'datetime': [p.datetime for p in prices],
            'open': [p.open for p in prices],
            'high': [p.high for p in prices],
            'low': [p.low for p in prices],
            'close': [p.close for p in prices],
            'volume': [p.volume for p in prices],
            'amount': [p.amount for p in prices]
        }
        df = pd.DataFrame(data)
        df.set_index('datetime', inplace=True)
        return df
    
    def get_close_prices(self, prices: List[StockPrice]) -> List[float]:
        """获取收盘价列表"""
        return [p.close for p in prices]
    
    def get_timestamps(self, prices: List[StockPrice]) -> List[datetime]:
        """获取时间戳列表"""
        return [p.datetime for p in prices]


class IndicatorManager:
    """技术指标管理器"""
    
    def __init__(self):
        self.indicators: Dict[str, BaseIndicator] = {}
    
    def register_indicator(self, indicator: BaseIndicator):
        """注册技术指标"""
        self.indicators[indicator.name] = indicator
    
    def calculate_indicator(
        self, 
        indicator_name: str, 
        prices: List[StockPrice]
    ) -> Optional[IndicatorResult]:
        """计算指定指标"""
        if indicator_name not in self.indicators:
            return None
        
        indicator = self.indicators[indicator_name]
        if not indicator.validate_data(prices):
            return None
        
        return indicator.calculate(prices)
    
    def generate_signals(
        self, 
        indicator_name: str, 
        prices: List[StockPrice]
    ) -> List[SignalPoint]:
        """生成交易信号"""
        if indicator_name not in self.indicators:
            return []
        
        indicator = self.indicators[indicator_name]
        if not indicator.validate_data(prices):
            return []
        
        result = indicator.calculate(prices)
        return indicator.generate_signals(result)
    
    def calculate_multiple(
        self, 
        indicator_names: List[str], 
        prices: List[StockPrice]
    ) -> Dict[str, IndicatorResult]:
        """计算多个指标"""
        results = {}
        for name in indicator_names:
            result = self.calculate_indicator(name, prices)
            if result:
                results[name] = result
        return results
    
    def get_available_indicators(self) -> List[str]:
        """获取可用指标列表"""
        return list(self.indicators.keys())


def sma(data: List[float], period: int) -> List[float]:
    """简单移动平均线"""
    if len(data) < period:
        return []
    
    result = []
    for i in range(period - 1, len(data)):
        avg = sum(data[i - period + 1:i + 1]) / period
        result.append(avg)
    
    return result


def ema(data: List[float], period: int) -> List[float]:
    """指数移动平均线"""
    if len(data) < period:
        return []
    
    multiplier = 2 / (period + 1)
    ema_values = []
    
    # 第一个EMA值使用SMA
    first_ema = sum(data[:period]) / period
    ema_values.append(first_ema)
    
    # 计算后续EMA值
    for i in range(period, len(data)):
        ema = (data[i] - ema_values[-1]) * multiplier + ema_values[-1]
        ema_values.append(ema)
    
    return ema_values


def std_dev(data: List[float], period: int) -> List[float]:
    """标准差"""
    if len(data) < period:
        return []
    
    result = []
    for i in range(period - 1, len(data)):
        window = data[i - period + 1:i + 1]
        mean = sum(window) / period
        variance = sum((x - mean) ** 2 for x in window) / period
        result.append(variance ** 0.5)
    
    return result


def max_value(data: List[float], period: int) -> List[float]:
    """指定周期内的最大值"""
    if len(data) < period:
        return []
    
    result = []
    for i in range(period - 1, len(data)):
        window = data[i - period + 1:i + 1]
        result.append(max(window))
    
    return result


def min_value(data: List[float], period: int) -> List[float]:
    """指定周期内的最小值"""
    if len(data) < period:
        return []
    
    result = []
    for i in range(period - 1, len(data)):
        window = data[i - period + 1:i + 1]
        result.append(min(window))
    
    return result


# 全局指标管理器实例
indicator_manager = IndicatorManager()