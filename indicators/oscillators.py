from typing import List, Dict, Any, Tuple
from datetime import datetime
from loguru import logger
import math

from indicators.base import BaseIndicator, IndicatorResult, SignalPoint, ema
from data.models import StockPrice


class RSIIndicator(BaseIndicator):
    """相对强弱指标"""
    
    def __init__(self, period: int = 14):
        super().__init__("RSI")
        self.period = period
        self.parameters = {"period": period}
        self.required_period = period + 1
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算RSI指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        close_prices = self.get_close_prices(prices)
        
        # 计算价格变化
        price_changes = []
        for i in range(1, len(close_prices)):
            change = close_prices[i] - close_prices[i-1]
            price_changes.append(change)
        
        # 分离涨跌
        gains = [change if change > 0 else 0 for change in price_changes]
        losses = [-change if change < 0 else 0 for change in price_changes]
        
        # 计算平均涨跌幅
        avg_gains = []
        avg_losses = []
        
        # 第一个平均值使用简单平均
        initial_avg_gain = sum(gains[:self.period]) / self.period
        initial_avg_loss = sum(losses[:self.period]) / self.period
        avg_gains.append(initial_avg_gain)
        avg_losses.append(initial_avg_loss)
        
        # 后续使用指数平滑
        for i in range(self.period, len(gains)):
            avg_gain = (avg_gains[-1] * (self.period - 1) + gains[i]) / self.period
            avg_loss = (avg_losses[-1] * (self.period - 1) + losses[i]) / self.period
            avg_gains.append(avg_gain)
            avg_losses.append(avg_loss)
        
        # 计算RS和RSI
        rsi_values = []
        for i in range(len(avg_gains)):
            if avg_losses[i] == 0:
                rsi = 100
            else:
                rs = avg_gains[i] / avg_losses[i]
                rsi = 100 - (100 / (1 + rs))
            rsi_values.append(rsi)
        
        timestamps = self.get_timestamps(prices)[self.period:]
        
        return IndicatorResult(
            name=f"{self.name}_{self.period}",
            values=rsi_values,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成RSI交易信号"""
        signals = []
        
        if len(result.values) < 1:
            return signals
        
        timestamps = result.timestamps
        rsi_values = result.values
        
        for i, rsi in enumerate(rsi_values):
            # 超买信号：RSI > 70
            if rsi > 70:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,  # 需要传入实际价格
                    signal_type="SELL",
                    strength=min((rsi - 70) / 30, 1.0),
                    reason=f"RSI超买 ({rsi:.2f})"
                )
                signals.append(signal)
            
            # 超卖信号：RSI < 30
            elif rsi < 30:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,  # 需要传入实际价格
                    signal_type="BUY",
                    strength=min((30 - rsi) / 30, 1.0),
                    reason=f"RSI超卖 ({rsi:.2f})"
                )
                signals.append(signal)
        
        return signals


class KDJIndicator(BaseIndicator):
    """随机指标KDJ"""
    
    def __init__(self, period: int = 9, k_period: int = 3, d_period: int = 3):
        super().__init__("KDJ")
        self.period = period
        self.k_period = k_period
        self.d_period = d_period
        self.parameters = {
            "period": period,
            "k_period": k_period,
            "d_period": d_period
        }
        self.required_period = period
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算KDJ指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        # 获取最高价、最低价、收盘价
        high_prices = [p.high for p in prices]
        low_prices = [p.low for p in prices]
        close_prices = [p.close for p in prices]
        
        # 计算RSV (Raw Stochastic Value)
        rsv_values = []
        for i in range(self.period - 1, len(prices)):
            high_window = high_prices[i - self.period + 1:i + 1]
            low_window = low_prices[i - self.period + 1:i + 1]
            
            highest_high = max(high_window)
            lowest_low = min(low_window)
            
            if highest_high == lowest_low:
                rsv = 50
            else:
                rsv = (close_prices[i] - lowest_low) / (highest_high - lowest_low) * 100
            
            rsv_values.append(rsv)
        
        # 计算K值 (使用指数移动平均)
        k_values = []
        if rsv_values:
            # 第一个K值
            k_values.append(rsv_values[0])
            
            # 后续K值
            for i in range(1, len(rsv_values)):
                k = (2/3) * k_values[-1] + (1/3) * rsv_values[i]
                k_values.append(k)
        
        # 计算D值 (K值的移动平均)
        d_values = []
        if k_values:
            # 第一个D值
            d_values.append(k_values[0])
            
            # 后续D值
            for i in range(1, len(k_values)):
                d = (2/3) * d_values[-1] + (1/3) * k_values[i]
                d_values.append(d)
        
        # 计算J值
        j_values = []
        for i in range(len(d_values)):
            j = 3 * k_values[i] - 2 * d_values[i]
            j_values.append(j)
        
        timestamps = self.get_timestamps(prices)[self.period - 1:]
        
        # 将K、D、J值合并（这里取K值作为主要值）
        values = k_values
        
        return IndicatorResult(
            name=f"{self.name}_{self.period}_{self.k_period}_{self.d_period}",
            values=values,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成KDJ交易信号"""
        signals = []
        
        if len(result.values) < 2:
            return signals
        
        # KDJ信号：
        # K线上穿D线：买入信号
        # K线下穿D线：卖出信号
        # J值 > 100：超买信号
        # J值 < 0：超卖信号
        
        return signals


class WilliamsRIndicator(BaseIndicator):
    """威廉指标 %R"""
    
    def __init__(self, period: int = 14):
        super().__init__("WILLIAMS_R")
        self.period = period
        self.parameters = {"period": period}
        self.required_period = period
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算威廉指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        high_prices = [p.high for p in prices]
        low_prices = [p.low for p in prices]
        close_prices = [p.close for p in prices]
        
        williams_r_values = []
        
        for i in range(self.period - 1, len(prices)):
            high_window = high_prices[i - self.period + 1:i + 1]
            low_window = low_prices[i - self.period + 1:i + 1]
            
            highest_high = max(high_window)
            lowest_low = min(low_window)
            
            if highest_high == lowest_low:
                williams_r = -50
            else:
                williams_r = (highest_high - close_prices[i]) / (highest_high - lowest_low) * -100
            
            williams_r_values.append(williams_r)
        
        timestamps = self.get_timestamps(prices)[self.period - 1:]
        
        return IndicatorResult(
            name=f"{self.name}_{self.period}",
            values=williams_r_values,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成威廉指标交易信号"""
        signals = []
        
        if len(result.values) < 1:
            return signals
        
        timestamps = result.timestamps
        williams_r_values = result.values
        
        for i, wr in enumerate(williams_r_values):
            # 超买信号：威廉指标 < -80
            if wr < -80:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="SELL",
                    strength=min((-80 - wr) / 20, 1.0),
                    reason=f"威廉指标超买 ({wr:.2f})"
                )
                signals.append(signal)
            
            # 超卖信号：威廉指标 > -20
            elif wr > -20:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="BUY",
                    strength=min((wr + 20) / 20, 1.0),
                    reason=f"威廉指标超卖 ({wr:.2f})"
                )
                signals.append(signal)
        
        return signals


class CCIIndicator(BaseIndicator):
    """商品通道指标"""
    
    def __init__(self, period: int = 20):
        super().__init__("CCI")
        self.period = period
        self.parameters = {"period": period}
        self.required_period = period
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算CCI指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        # 计算典型价格 (TP)
        tp_values = []
        for price in prices:
            tp = (price.high + price.low + price.close) / 3
            tp_values.append(tp)
        
        cci_values = []
        
        for i in range(self.period - 1, len(prices)):
            tp_window = tp_values[i - self.period + 1:i + 1]
            
            # 计算简单移动平均
            sma_tp = sum(tp_window) / self.period
            
            # 计算平均绝对偏差
            mad = sum(abs(tp - sma_tp) for tp in tp_window) / self.period
            
            # 计算CCI
            if mad == 0:
                cci = 0
            else:
                cci = (tp_values[i] - sma_tp) / (0.015 * mad)
            
            cci_values.append(cci)
        
        timestamps = self.get_timestamps(prices)[self.period - 1:]
        
        return IndicatorResult(
            name=f"{self.name}_{self.period}",
            values=cci_values,
            timestamps=timestamps,
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """生成CCI交易信号"""
        signals = []
        
        if len(result.values) < 1:
            return signals
        
        timestamps = result.timestamps
        cci_values = result.values
        
        for i, cci in enumerate(cci_values):
            # 超买信号：CCI > 100
            if cci > 100:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="SELL",
                    strength=min((cci - 100) / 100, 1.0),
                    reason=f"CCI超买 ({cci:.2f})"
                )
                signals.append(signal)
            
            # 超卖信号：CCI < -100
            elif cci < -100:
                signal = SignalPoint(
                    timestamp=timestamps[i],
                    price=0,
                    signal_type="BUY",
                    strength=min((-100 - cci) / 100, 1.0),
                    reason=f"CCI超卖 ({cci:.2f})"
                )
                signals.append(signal)
        
        return signals


class ATRIndicator(BaseIndicator):
    """平均真实波动范围"""
    
    def __init__(self, period: int = 14):
        super().__init__("ATR")
        self.period = period
        self.parameters = {"period": period}
        self.required_period = period + 1
    
    def calculate(self, prices: List[StockPrice]) -> IndicatorResult:
        """计算ATR指标"""
        if not self.validate_data(prices):
            logger.error(f"数据不足，需要至少 {self.required_period} 条数据")
            return IndicatorResult(
                name=self.name,
                values=[],
                timestamps=[],
                parameters=self.parameters
            )
        
        # 计算真实波动范围
        tr_values = []
        
        for i in range(1, len(prices)):
            high = prices[i].high
            low = prices[i].low
            prev_close = prices[i-1].close
            
            # TR = max(H-L, abs(H-PC), abs(L-PC))
            tr1 = high - low
            tr2 = abs(high - prev_close)
            tr3 = abs(low - prev_close)
            
            tr = max(tr1, tr2, tr3)
            tr_values.append(tr)
        
        # 计算ATR (TR的移动平均)
        if len(tr_values) >= self.period:
            atr_values = []
            # 第一个ATR值使用简单平均
            initial_atr = sum(tr_values[:self.period]) / self.period
            atr_values.append(initial_atr)
            
            # 后续使用指数平滑
            for i in range(self.period, len(tr_values)):
                atr = (atr_values[-1] * (self.period - 1) + tr_values[i]) / self.period
                atr_values.append(atr)
            
            timestamps = self.get_timestamps(prices)[self.period:]
            
            return IndicatorResult(
                name=f"{self.name}_{self.period}",
                values=atr_values,
                timestamps=timestamps,
                parameters=self.parameters
            )
        
        return IndicatorResult(
            name=self.name,
            values=[],
            timestamps=[],
            parameters=self.parameters
        )
    
    def generate_signals(self, result: IndicatorResult) -> List[SignalPoint]:
        """ATR主要用于风险管理和止损，不直接产生交易信号"""
        return []