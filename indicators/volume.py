from typing import List, Dict, Any
from datetime import datetime
from loguru import logger

from indicators.base import BaseIndicator, IndicatorResult, SignalPoint, sma, ema
from data.models import StockPrice


class VolumeIndicator(BaseIndicator):
    """成交量指标"""
    
    def __init__(self, period: int = 20):
        super().__init__("VOLUME")
        self.period = period
        self.parameters = {"period": period}
        self.required_period = period
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算成交量指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        volumes = [p.volume for p in prices]
        
        # 计算成交量移动平均
        volume_ma = sma(volumes, self.period)
        
        # 计算成交量比率
        volume_ratio = []
        for i in range(self.period - 1, len(prices)):
            if volume_ma[i - (self.period - 1)] > 0:
                ratio = volumes[i] / volume_ma[i - (self.period - 1)]
            else:
                ratio = 1.0
            volume_ratio.append(ratio)
        
        timestamps = self.get_timestamps(prices)[self.period - 1:]
        
        return IndicatorResult(
            name=f"{self.name}_{self.period}",
            values=volume_ratio,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成成交量交易信号"""
        signals = []
        
        if len(result.values) < 1:
            return signals
        
        timestamps = result.timestamps
        volume_ratios = result.values
        
        for i, ratio in enumerate(volume_ratios):
            # 放量信号：成交量超过平均2倍
            if ratio > 2.0:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="VOLUME_SURGE",
                    strength=min((ratio - 2.0) / 2.0, 1.0),
                    reason=f"放量 ({ratio:.2f}倍)"
                )
                signals.append(signal)
            
            # 缩量信号：成交量低于平均0.5倍
            elif ratio < 0.5:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="VOLUME_SHRINK",
                    strength=min((0.5 - ratio) / 0.5, 1.0),
                    reason=f"缩量 ({ratio:.2f}倍)"
                )
                signals.append(signal)
        
        return signals


class OBVIndicator(BaseIndicator):
    """能量潮指标"""
    
    def __init__(self):
        super().__init__("OBV")
        self.parameters = {}
        self.required_period = 2
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算OBV指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        close_prices = [p.close for p in prices]
        volumes = [p.volume for p in prices]
        
        obv_values = [volumes[0]]  # 第一天的OBV等于成交量
        
        for i in range(1, len(prices)):
            if close_prices[i] > close_prices[i-1]:
                # 上涨，加上成交量
                obv_values.append(obv_values[-1] + volumes[i])
            elif close_prices[i] < close_prices[i-1]:
                # 下跌，减去成交量
                obv_values.append(obv_values[-1] - volumes[i])
            else:
                # 平盘，OBV不变
                obv_values.append(obv_values[-1])
        
        timestamps = self.get_timestamps(prices)
        
        return IndicatorResult(
            name=self.name,
            values=obv_values,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成OBV交易信号"""
        signals = []
        
        if len(result.values) < 10:
            return signals
        
        obv_values = result.values
        timestamps = result.timestamps
        
        # 计算OBV的移动平均
        obv_ma = sma(obv_values, 10)
        
        for i in range(10, len(obv_values)):
            # OBV上穿均线：买入信号
            if obv_values[i-1] <= obv_ma[i-11] and obv_values[i] > obv_ma[i-10]:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="BUY",
                    strength=0.6,
                    reason="OBV上穿均线"
                )
                signals.append(signal)
            
            # OBV下穿均线：卖出信号
            elif obv_values[i-1] >= obv_ma[i-11] and obv_values[i] < obv_ma[i-10]:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="SELL",
                    strength=0.6,
                    reason="OBV下穿均线"
                )
                signals.append(signal)
        
        return signals


class VMAIndicator(BaseIndicator):
    """量价配合指标"""
    
    def __init__(self, period: int = 20):
        super().__init__("VMA")
        self.period = period
        self.parameters = {"period": period}
        self.required_period = period
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算VMA指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        close_prices = [p.close for p in prices]
        volumes = [p.volume for p in prices]
        
        # 计算价格变化率
        price_changes = []
        for i in range(1, len(close_prices)):
            change = (close_prices[i] - close_prices[i-1]) / close_prices[i-1]
            price_changes.append(change)
        
        # 计算成交量变化率
        volume_changes = []
        for i in range(1, len(volumes)):
            if volumes[i-1] > 0:
                change = (volumes[i] - volumes[i-1]) / volumes[i-1]
            else:
                change = 0
            volume_changes.append(change)
        
        # 计算VMA值（价格变化率 * 成交量变化率）
        vma_values = []
        for i in range(self.period - 1, len(price_changes)):
            price_window = price_changes[i - self.period + 1:i + 1]
            volume_window = volume_changes[i - self.period + 1:i + 1]
            
            vma = sum(p * v for p, v in zip(price_window, volume_window))
            vma_values.append(vma)
        
        timestamps = self.get_timestamps(prices)[self.period:]
        
        return IndicatorResult(
            name=f"{self.name}_{self.period}",
            values=vma_values,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成VMA交易信号"""
        signals = []
        
        if len(result.values) < 1:
            return signals
        
        timestamps = result.timestamps
        vma_values = result.values
        
        for i, vma in enumerate(vma_values):
            # 量价齐升：VMA > 0
            if vma > 0:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="VOLUME_PRICE_UP",
                    strength=min(vma / 0.1, 1.0),
                    reason=f"量价齐升 ({vma:.4f})"
                )
                signals.append(signal)
            
            # 量价齐跌：VMA < 0
            elif vma < 0:
                strength_val = min(-vma / 0.1, 1.0) if -vma / 0.1 < 1.0 else 1.0
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="VOLUME_PRICE_DOWN",
                    strength=strength_val,
                    reason=f"量价齐跌 ({vma:.4f})"
                )
                signals.append(signal)
        
        return signals


class MoneyFlowIndex(BaseIndicator):
    """资金流量指标"""
    
    def __init__(self, period: int = 14):
        super().__init__("MFI")
        self.period = period
        self.parameters = {"period": period}
        self.required_period = period + 1
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算MFI指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        # 计算典型价格
        tp_values = []
        for price in prices:
            tp = (price.high + price.low + price.close) / 3
            tp_values.append(tp)
        
        # 计算资金流量
        mf_values = []
        for i, price in enumerate(prices):
            mf = tp_values[i] * price.volume
            mf_values.append(mf)
        
        # 计算正负资金流量
        positive_mf = []
        negative_mf = []
        
        for i in range(1, len(prices)):
            if tp_values[i] > tp_values[i-1]:
                positive_mf.append(mf_values[i])
                negative_mf.append(0)
            elif tp_values[i] < tp_values[i-1]:
                positive_mf.append(0)
                negative_mf.append(mf_values[i])
            else:
                positive_mf.append(0)
                negative_mf.append(0)
        
        # 计算MFI
        mfi_values = []
        for i in range(self.period - 1, len(positive_mf)):
            pos_window = positive_mf[i - self.period + 1:i + 1]
            neg_window = negative_mf[i - self.period + 1:i + 1]
            
            sum_pos = sum(pos_window)
            sum_neg = sum(neg_window)
            
            if sum_neg == 0:
                mfi = 100
            else:
                money_ratio = sum_pos / sum_neg
                mfi = 100 - (100 / (1 + money_ratio))
            
            mfi_values.append(mfi)
        
        timestamps = self.get_timestamps(prices)[self.period:]
        
        return IndicatorResult(
            name=f"{self.name}_{self.period}",
            values=mfi_values,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成MFI交易信号"""
        signals = []
        
        if len(result.values) < 1:
            return signals
        
        timestamps = result.timestamps
        mfi_values = result.values
        
        for i, mfi in enumerate(mfi_values):
            # 超买信号：MFI > 80
            if mfi > 80:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="SELL",
                    strength=min((mfi - 80) / 20, 1.0),
                    reason=f"MFI超买 ({mfi:.2f})"
                )
                signals.append(signal)
            
            # 超卖信号：MFI < 20
            elif mfi < 20:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="BUY",
                    strength=min((20 - mfi) / 20, 1.0),
                    reason=f"MFI超卖 ({mfi:.2f})"
                )
                signals.append(signal)
        
        return signals