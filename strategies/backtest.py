from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
import pandas as pd
import numpy as np
from loguru import logger

from .base import BaseStrategy, TradingSignal, ActionType
from .decision_engine import DecisionEngine
from data.models import StockPrice


@dataclass
class BacktestConfig:
    """回测配置"""
    start_date: datetime
    end_date: datetime
    initial_capital: float = 100000.0
    commission_rate: float = 0.001  # 手续费率
    slippage: float = 0.001  # 滑点
    position_size: float = 0.3  # 每次交易仓位比例
    max_positions: int = 5  # 最大持仓数量
    stop_loss: float = 0.05  # 止损比例
    take_profit: float = 0.10  # 止盈比例


@dataclass
class Trade:
    """交易记录"""
    symbol: str
    action: ActionType
    quantity: int
    price: float
    timestamp: datetime
    commission: float
    slippage: float


@dataclass
class Position:
    """持仓信息"""
    symbol: str
    quantity: int
    avg_price: float
    current_price: float
    unrealized_pnl: float
    realized_pnl: float
    entry_time: datetime
    last_update: datetime


class BacktestEngine:
    """回测引擎"""
    
    def __init__(self, config: BacktestConfig, decision_engine: DecisionEngine):
        self.config = config
        self.decision_engine = decision_engine
        
        # 回测状态
        self.current_capital = config.initial_capital
        self.positions: Dict[str, Position] = {}
        self.trades: List[Trade] = []
        self.equity_curve: List[Tuple[datetime, float]] = []
        self.daily_returns: List[float] = []
        
        # 统计数据
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.max_drawdown = 0.0
        self.max_drawdown_duration = 0
        self.current_drawdown_duration = 0
        self.peak_equity = config.initial_capital
        self.peak_time = config.start_date
        
    def run_backtest(
        self,
        symbols: List[str],
        price_data: Dict[str, List[StockPrice]]
    ) -> Dict[str, Any]:
        """运行回测"""
        
        logger.info(f"开始回测: {self.config.start_date} 到 {self.config.end_date}")
        logger.info(f"初始资金: {self.config.initial_capital:,.2f}")
        
        try:
            # 生成交易日期序列
            trading_dates = self._generate_trading_dates(price_data)
            
            # 逐日回测
            for current_date in trading_dates:
                self._process_trading_day(current_date, symbols, price_data)
            
            # 最终统计
            results = self._calculate_results()
            
            logger.info(f"回测完成: 最终资金 {self.current_capital:,.2f}")
            logger.info(f"总收益率: {results['total_return']:.2%}")
            logger.info(f"胜率: {results['win_rate']:.2%}")
            
            return results
            
        except Exception as e:
            logger.error(f"回测失败: {e}")
            raise
    
    def _generate_trading_dates(
        self, 
        price_data: Dict[str, List[StockPrice]]
    ) -> List[datetime]:
        """生成交易日期序列"""
        
        all_dates = set()
        for symbol, prices in price_data.items():
            for price in prices:
                if (self.config.start_date <= price.datetime <= self.config.end_date):
                    all_dates.add(price.datetime.date())
        
        trading_dates = sorted([datetime.combine(d, datetime.min.time()) for d in all_dates])
        return trading_dates
    
    def _process_trading_day(
        self,
        current_date: datetime,
        symbols: List[str],
        price_data: Dict[str, List[StockPrice]]
    ):
        """处理单个交易日"""
        
        # 更新持仓价格
        self._update_positions(current_date, price_data)
        
        # 计算当前权益
        total_equity = self._calculate_total_equity()
        self.equity_curve.append((current_date, total_equity))
        
        # 更新最大回撤
        self._update_drawdown(total_equity, current_date)
        
        # 生成交易信号
        for symbol in symbols:
            if symbol not in price_data:
                continue
            
            # 获取当日及历史数据
            symbol_prices = [
                p for p in price_data[symbol]
                if p.datetime <= current_date
            ]
            
            if len(symbol_prices) < 50:  # 需要足够的历史数据
                continue
            
            current_price = symbol_prices[-1].close
            current_position = self.positions.get(symbol)
            
            # 生成决策
            signal = self.decision_engine.make_decision(
                symbol, symbol_prices, 
                self._position_to_dict(current_position)
            )
            
            if signal:
                # 执行交易
                self._execute_signal(signal, current_price, current_date)
        
        # 检查止损止盈
        self._check_stop_loss_take_profit(current_date, price_data)
    
    def _update_positions(
        self,
        current_date: datetime,
        price_data: Dict[str, List[StockPrice]]
    ):
        """更新持仓价格"""
        
        for symbol, position in self.positions.items():
            if symbol in price_data:
                # 找到最近的价格
                recent_prices = [
                    p for p in price_data[symbol]
                    if p.datetime.date() <= current_date.date()
                ]
                
                if recent_prices:
                    position.current_price = recent_prices[-1].close
                    position.unrealized_pnl = (
                        (position.current_price - position.avg_price) * position.quantity
                    )
                    position.last_update = current_date
    
    def _calculate_total_equity(self) -> float:
        """计算总权益"""
        
        cash = self.current_capital
        position_value = sum(
            position.quantity * position.current_price
            for position in self.positions.values()
        )
        
        return cash + position_value
    
    def _update_drawdown(self, current_equity: float, current_date: datetime):
        """更新最大回撤"""
        
        if current_equity > self.peak_equity:
            self.peak_equity = current_equity
            self.peak_time = current_date
            self.current_drawdown_duration = 0
        else:
            drawdown = (self.peak_equity - current_equity) / self.peak_equity
            self.max_drawdown = max(self.max_drawdown, drawdown)
            self.current_drawdown_duration += 1
            self.max_drawdown_duration = max(
                self.max_drawdown_duration, 
                self.current_drawdown_duration
            )
    
    def _position_to_dict(self, position: Optional[Position]) -> Optional[Dict[str, Any]]:
        """将持仓转换为字典"""
        
        if not position:
            return None
        
        return {
            "type": "long" if position.quantity > 0 else "short",
            "position_ratio": abs(position.quantity * position.current_price) / self._calculate_total_equity()
        }
    
    def _execute_signal(
        self,
        signal: TradingSignal,
        current_price: float,
        current_date: datetime
    ):
        """执行交易信号"""
        
        # 计算交易数量
        position_value = self._calculate_total_equity() * self.config.position_size
        quantity = int(position_value / current_price)
        
        if quantity <= 0:
            return
        
        # 应用滑点
        execution_price = self._apply_slippage(current_price, signal.action)
        
        # 计算手续费
        commission = execution_price * quantity * self.config.commission_rate
        
        # 检查资金充足性
        required_capital = execution_price * quantity + commission
        
        if signal.action == ActionType.BUY:
            if self.current_capital < required_capital:
                logger.debug(f"资金不足，无法买入 {signal.symbol}")
                return
            
            # 执行买入
            self._execute_buy(signal, quantity, execution_price, commission, current_date)
        
        elif signal.action == ActionType.SELL:
            current_position = self.positions.get(signal.symbol)
            if not current_position or current_position.quantity <= 0:
                logger.debug(f"无持仓，无法卖出 {signal.symbol}")
                return
            
            # 限制卖出数量
            sell_quantity = min(quantity, current_position.quantity)
            self._execute_sell(signal, sell_quantity, execution_price, commission, current_date)
    
    def _apply_slippage(self, price: float, action: ActionType) -> float:
        """应用滑点"""
        
        if action == ActionType.BUY:
            return price * (1 + self.config.slippage)
        else:
            return price * (1 - self.config.slippage)
    
    def _execute_buy(
        self,
        signal: TradingSignal,
        quantity: int,
        price: float,
        commission: float,
        timestamp: datetime
    ):
        """执行买入"""
        
        # 扣除资金
        total_cost = price * quantity + commission
        self.current_capital -= total_cost
        
        # 更新持仓
        if signal.symbol in self.positions:
            position = self.positions[signal.symbol]
            # 加仓
            total_value = position.avg_price * position.quantity + price * quantity
            position.quantity += quantity
            position.avg_price = total_value / position.quantity
        else:
            # 新建仓位
            self.positions[signal.symbol] = Position(
                symbol=signal.symbol,
                quantity=quantity,
                avg_price=price,
                current_price=price,
                unrealized_pnl=0.0,
                realized_pnl=0.0,
                entry_time=timestamp,
                last_update=timestamp
            )
        
        # 记录交易
        trade = Trade(
            symbol=signal.symbol,
            action=ActionType.BUY,
            quantity=quantity,
            price=price,
            timestamp=timestamp,
            commission=commission,
            slippage=price - signal.price
        )
        self.trades.append(trade)
        self.total_trades += 1
        
        logger.debug(f"买入 {signal.symbol}: {quantity}股 @ {price:.2f}")
    
    def _execute_sell(
        self,
        signal: TradingSignal,
        quantity: int,
        price: float,
        commission: float,
        timestamp: datetime
    ):
        """执行卖出"""
        
        position = self.positions[signal.symbol]
        
        # 计算收益
        proceeds = price * quantity - commission
        cost = position.avg_price * quantity
        pnl = proceeds - cost
        
        # 增加资金
        self.current_capital += proceeds
        
        # 更新持仓
        position.quantity -= quantity
        position.realized_pnl += pnl
        
        if position.quantity <= 0:
            # 清仓
            del self.positions[signal.symbol]
        
        # 更新统计
        if pnl > 0:
            self.winning_trades += 1
        else:
            self.losing_trades += 1
        
        # 记录交易
        trade = Trade(
            symbol=signal.symbol,
            action=ActionType.SELL,
            quantity=quantity,
            price=price,
            timestamp=timestamp,
            commission=commission,
            slippage=price - signal.price
        )
        self.trades.append(trade)
        self.total_trades += 1
        
        logger.debug(f"卖出 {signal.symbol}: {quantity}股 @ {price:.2f}, 收益: {pnl:.2f}")
    
    def _check_stop_loss_take_profit(
        self,
        current_date: datetime,
        price_data: Dict[str, List[StockPrice]]
    ):
        """检查止损止盈"""
        
        positions_to_close = []
        
        for symbol, position in self.positions.items():
            if symbol not in price_data:
                continue
            
            current_price = price_data[symbol][-1].close
            pnl_ratio = (current_price - position.avg_price) / position.avg_price
            
            # 止损
            if pnl_ratio <= -self.config.stop_loss:
                positions_to_close.append((symbol, "止损"))
            
            # 止盈
            elif pnl_ratio >= self.config.take_profit:
                positions_to_close.append((symbol, "止盈"))
        
        # 执行平仓
        for symbol, reason in positions_to_close:
            position = self.positions[symbol]
            current_price = price_data[symbol][-1].close
            
            # 创建卖出信号
            signal = TradingSignal(
                symbol=symbol,
                action=ActionType.SELL,
                strength=0.8,
                price=current_price,
                timestamp=current_date,
                strategy_name="StopLossTakeProfit",
                reason=reason,
                confidence=0.9,
                indicators={"pnl_ratio": (current_price - position.avg_price) / position.avg_price},
                risk_level="low"
            )
            
            self._execute_signal(signal, current_price, current_date)
    
    def _calculate_results(self) -> Dict[str, Any]:
        """计算回测结果"""
        
        if not self.equity_curve:
            return {"error": "无权益数据"}
        
        final_equity = self.equity_curve[-1][1]
        total_return = (final_equity - self.config.initial_capital) / self.config.initial_capital
        
        # 计算日收益率
        if len(self.equity_curve) > 1:
            for i in range(1, len(self.equity_curve)):
                prev_equity = self.equity_curve[i-1][1]
                curr_equity = self.equity_curve[i][1]
                daily_return = (curr_equity - prev_equity) / prev_equity
                self.daily_returns.append(daily_return)
        
        # 计算统计指标
        annual_return = total_return * (365 / len(self.equity_curve)) if self.equity_curve else 0
        volatility = np.std(self.daily_returns) * np.sqrt(252) if self.daily_returns else 0
        sharpe_ratio = annual_return / volatility if volatility > 0 else 0
        win_rate = self.winning_trades / self.total_trades if self.total_trades > 0 else 0
        
        # 计算最大回撤期间
        max_drawdown_days = self.max_drawdown_duration
        
        return {
            "initial_capital": self.config.initial_capital,
            "final_equity": final_equity,
            "total_return": total_return,
            "annual_return": annual_return,
            "volatility": volatility,
            "sharpe_ratio": sharpe_ratio,
            "max_drawdown": self.max_drawdown,
            "max_drawdown_days": max_drawdown_days,
            "total_trades": self.total_trades,
            "winning_trades": self.winning_trades,
            "losing_trades": self.losing_trades,
            "win_rate": win_rate,
            "equity_curve": self.equity_curve,
            "trades": self.trades,
            "positions": list(self.positions.values())
        }
    
    def get_equity_curve_df(self) -> pd.DataFrame:
        """获取权益曲线DataFrame"""
        
        if not self.equity_curve:
            return pd.DataFrame()
        
        df = pd.DataFrame(self.equity_curve, columns=["date", "equity"])
        df.set_index("date", inplace=True)
        return df
    
    def get_trade_analysis(self) -> Dict[str, Any]:
        """获取交易分析"""
        
        if not self.trades:
            return {}
        
        # 按交易对分组
        buy_trades = [t for t in self.trades if t.action == ActionType.BUY]
        sell_trades = [t for t in self.trades if t.action == ActionType.SELL]
        
        # 计算平均持仓时间
        holding_periods = []
        # ... (可以进一步分析持仓时间等指标)
        
        return {
            "total_trades": len(self.trades),
            "buy_trades": len(buy_trades),
            "sell_trades": len(sell_trades),
            "avg_commission": np.mean([t.commission for t in self.trades]),
            "avg_slippage": np.mean([abs(t.slippage) for t in self.trades])
        }